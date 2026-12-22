"""Measure the local API against the loaded development database. Windows only.

Run from the repository root, with PostgreSQL started and the API stopped:
    backend\\.venv\\Scripts\\python.exe scripts\\benchmark_api.py --output <file outside Git>

It starts one API process, sends a fixed mix of read-only requests from 10 clients at once, and
stops the API again. Each client sends its next request as soon as the last one is answered, so
the request rate follows from the response times. A percentile is the nearest-rank value: P95 is
the smallest measured time that at least 95 % of the requests did not exceed.
"""

import argparse
import ctypes
import http.client
import json
import math
import os
import random
import re
import subprocess
import sys
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from itertools import pairwise
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "-f", str(ROOT / "infrastructure" / "compose.backend.yml")]
PORT = 8000
DEMO = "16e5528b-7468-5d22-a75c-7973924f38b9"
CAMPUS = "/api/v1/campuses/f61370cf-74ab-5f49-bf49-1c4110a62f98"
BUILDING = "building_id=52d86923-45ca-52cc-9221-e1b7ec77f609"

# Every entry has the same share of the requests. The number is its P95 target in milliseconds.
MIX = {
    "Campus list": ("/api/v1/campuses", 200),
    "Building list": (f"{CAMPUS}/buildings", 200),
    "Overview 24h, campus": (f"{CAMPUS}/energy/overview?period=24h", 500),
    "Overview 7d, campus": (f"{CAMPUS}/energy/overview?period=7d", 500),
    "Overview 30d, campus": (f"{CAMPUS}/energy/overview?period=30d", 500),
    "Overview 24h, building": (f"{CAMPUS}/energy/overview?period=24h&{BUILDING}", 500),
    "Overview 7d, building": (f"{CAMPUS}/energy/overview?period=7d&{BUILDING}", 500),
    "Overview 30d, building": (f"{CAMPUS}/energy/overview?period=30d&{BUILDING}", 500),
    "Alert list": ("/api/v1/alerts", 300),
    "One alert": ("/api/v1/alerts/3f14a70c-1cb2-5ee9-996e-d1869c9c526f", 300),
}
MINIMUM_FREE_MIB, MAXIMUM_COMMIT = 2048, 85.0  # the project's limits for this laptop

Sample = tuple[str, int, float, int]  # category, status, milliseconds, bytes


def percentile(ordered: list[float], percent: float) -> float:
    return ordered[max(math.ceil(percent / 100 * len(ordered)), 1) - 1]


def summary(samples: list[Sample], seconds: float) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[Sample]] = defaultdict(list)
    for sample in samples:
        groups[sample[0]].append(sample)
        groups["All"].append(sample)
    result = {}
    for name in [*MIX, "All"]:
        times = sorted(sample[2] for sample in groups[name])
        if not times:
            continue
        statuses = Counter(sample[1] for sample in groups[name])
        result[name] = {
            "requests": len(times),
            "succeeded": statuses[200],
            "statuses": dict(statuses),
            "min": times[0],
            "mean": sum(times) / len(times),
            "p50": percentile(times, 50),
            "p95": percentile(times, 95),
            "p99": percentile(times, 99),
            "max": times[-1],
            "per_second": len(times) / seconds,
            "bytes": max(sample[3] for sample in groups[name]),
            "target": MIX[name][1] if name in MIX else None,
        }
    return result


# Windows measurements, without another dependency.

kernel, psapi = (
    (ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")) if sys.platform == "win32" else (None, None)
)


def system_memory() -> tuple[int, float]:
    """Available memory in MiB, and committed memory as a percentage of its limit."""
    info = (ctypes.c_size_t * 20)()
    psapi.GetPerformanceInfo(ctypes.byref(info), ctypes.sizeof(info))
    return info[5] * info[10] // 2**20, 100 * info[1] / info[2]


def on_mains_power() -> bool:
    status = (ctypes.c_ubyte * 12)()
    kernel.GetSystemPowerStatus(status)
    return status[0] == 1


class Process:
    """Processor time and memory of one running process."""

    def __init__(self, pid: int) -> None:
        kernel.OpenProcess.restype = ctypes.c_void_p
        self.handle = ctypes.c_void_p(kernel.OpenProcess(0x1000 | 0x0010, False, pid))

    def cpu_seconds(self) -> float:
        times = (ctypes.c_ulonglong * 4)()
        pointers = [ctypes.byref(times, 8 * index) for index in range(4)]
        kernel.GetProcessTimes(self.handle, *pointers)
        return (times[2] + times[3]) / 1e7

    def resident_mib(self) -> float:
        counters = (ctypes.c_size_t * 10)()
        psapi.GetProcessMemoryInfo(self.handle, ctypes.byref(counters), ctypes.sizeof(counters))
        return counters[2] / 2**20


def listener() -> int | None:
    """The process that serves the port. The venv's python.exe is only a launcher for it."""
    table = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True)  # noqa: S607
    found = re.search(rf"127\.0\.0\.1:{PORT}\s+\S+\s+LISTENING\s+(\d+)", table.stdout)
    return int(found[1]) if found else None


@contextmanager
def api(log: Path) -> Iterator[int]:
    if listener():
        raise SystemExit(f"Port {PORT} is in use. Stop the API first.")
    identity = {"TWINOPS_LOCAL_PRINCIPAL": "benchmark", "TWINOPS_LOCAL_ORGANIZATION_ID": DEMO}
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            [sys.executable, "-m", "app"],
            cwd=ROOT / "backend",
            env=os.environ | identity,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 30
            while (pid := listener()) is None:
                if process.poll() is not None or time.monotonic() > deadline:
                    raise SystemExit(f"The API did not start. See {log}")
                time.sleep(0.2)
            yield pid
        finally:
            process.terminate()
            process.wait(15)


@contextmanager
def database_samples(command: list[str]) -> Iterator[list[str]]:
    """Lines printed about once a second by one long-running command in the container."""
    lines: list[str] = []
    process = subprocess.Popen(  # noqa: S603
        [*COMPOSE, "exec", "-T", "postgres", *command], stdout=subprocess.PIPE, text=True
    )
    assert process.stdout  # noqa: S101
    reader = threading.Thread(target=lambda: lines.extend(process.stdout), daemon=True)  # type: ignore[arg-type]
    reader.start()
    try:
        yield lines
    finally:
        process.terminate()
        reader.join(10)


# "timeout" ends each command by itself, because stopping "docker exec" does not reach inside.
def usage_command(seconds: int) -> list[str]:
    loop = (
        "while sleep 1; do echo $(sed -n 's/^usage_usec //p' /sys/fs/cgroup/cpu.stat)"
        " $(cat /sys/fs/cgroup/memory.current) $(sed -n 's/^anon //p' /sys/fs/cgroup/memory.stat)"
        " $(date +%s%N); done"
    )
    return ["timeout", str(seconds), "sh", "-c", loop]


def connection_command(seconds: int) -> list[str]:
    query = (
        "SELECT count(*), count(*) FILTER (WHERE state = 'active') FROM pg_stat_activity"
        " WHERE application_name = 'twinops-api' \\watch 1"
    )
    loop = f'echo "{query}" | psql -U twinops_bootstrap -d twinops -Atq'
    return ["timeout", str(seconds), "sh", "-c", loop]


def run_clients(count: int, seconds: float, seed: int, stop: threading.Event) -> list[Sample]:
    """Each client repeats all requests in its own fixed random order."""
    results: list[list[Sample]] = [[] for _ in range(count)]
    barrier = threading.Barrier(count + 1)

    def client(index: int) -> None:
        deck = list(MIX)
        order = random.Random(seed + index)  # noqa: S311
        connection = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
        connection.connect()
        barrier.wait()
        end = time.perf_counter() + seconds
        while time.perf_counter() < end and not stop.is_set():
            order.shuffle(deck)
            for name in deck:
                started = time.perf_counter()
                try:
                    connection.request("GET", MIX[name][0])
                    response = connection.getresponse()
                    status, size = response.status, len(response.read())
                except (OSError, http.client.HTTPException):
                    status, size = 0, 0  # no answer at all
                    connection.close()
                elapsed = (time.perf_counter() - started) * 1000
                results[index].append((name, status, elapsed, size))
                if time.perf_counter() >= end:
                    break
        connection.close()

    threads = [threading.Thread(target=client, args=(index,)) for index in range(count)]
    for thread in threads:
        thread.start()
    barrier.wait()
    for thread in threads:
        thread.join()
    return [sample for result in results for sample in result]


def spread(values: list[float]) -> dict[str, float]:
    return {"mean": sum(values) / len(values), "max": max(values)} if values else {}


def measure(clients: int, seconds: int, warm_up: int, log: Path) -> dict[str, Any]:
    stop = threading.Event()
    seen: dict[str, list[float]] = defaultdict(list)
    lifetime = warm_up + seconds + 15
    with (
        api(log) as pid,
        database_samples(usage_command(lifetime)) as usage,
        database_samples(connection_command(lifetime)) as connections,
    ):
        process = Process(pid)
        idle = process.resident_mib()
        run_clients(clients, warm_up, 1000, stop)

        def watch() -> None:
            last = (time.perf_counter(), process.cpu_seconds())
            while not finished.wait(1):
                now = (time.perf_counter(), process.cpu_seconds())
                seen["api_cpu"].append(100 * (now[1] - last[1]) / (now[0] - last[0]))
                last = now
                seen["api_mib"].append(process.resident_mib())
                free, commit = system_memory()
                seen["free"].append(free)
                seen["commit"].append(commit)
                if free < MINIMUM_FREE_MIB or commit >= MAXIMUM_COMMIT or not on_mains_power():
                    stop.set()

        finished = threading.Event()
        watcher = threading.Thread(target=watch)
        first = (len(usage), len(connections))
        watcher.start()
        started = time.perf_counter()
        samples = run_clients(clients, seconds, 1, stop)
        duration = time.perf_counter() - started
        finished.set()
        watcher.join()
        rows = [list(map(int, line.split())) for line in usage[first[0] :]]
        in_use = [line.split("|") for line in connections[first[1] :] if "|" in line]

    pairs = list(pairwise(rows))
    return {
        "clients": clients,
        "seconds": duration,
        "warm_up_seconds": warm_up,
        "interrupted": stop.is_set(),
        "endpoints": summary(samples, duration),
        "resources": {
            "API idle memory, MiB": {"mean": idle, "max": idle},
            "API memory, MiB": spread(seen["api_mib"]),
            "API processor, % of one core": spread(seen["api_cpu"]),
            "PostgreSQL memory, MiB": spread([row[1] / 2**20 for row in rows]),
            "PostgreSQL memory without file cache, MiB": spread([row[2] / 2**20 for row in rows]),
            "PostgreSQL processor, % of one core": spread(
                [100 * (b[0] - a[0]) * 1000 / (b[3] - a[3]) for a, b in pairs]
            ),
            "API database connections": spread([int(total) for total, _ in in_use]),
            "Connections running a query": spread([int(active) for _, active in in_use]),
            "Committed memory, %": spread(seen["commit"]),
        },
        "lowest_free_mib": min(seen["free"]),
    }


def report(result: dict[str, Any]) -> bool:
    print(f"{result['clients']} clients, {result['seconds']:.1f} s, "
          f"after {result['warm_up_seconds']} s of warm-up. Times in milliseconds.\n")  # fmt: skip
    print("| Request | Count | Failed | Min | Mean | P50 | P95 | P99 | Max | Per s | Bytes |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    passed = not result["interrupted"]
    for name, row in result["endpoints"].items():
        times = " | ".join(f"{row[key]:.1f}" for key in ("min", "mean", "p50", "p95", "p99", "max"))
        failed = row["requests"] - row["succeeded"]
        met = failed == 0 and (row["target"] is None or row["p95"] < row["target"])
        passed &= met
        note = "" if met else " (MISSED)"
        print(f"| {name}{note} | {row['requests']} | {failed} | {times}"
              f" | {row['per_second']:.1f} | {row['bytes']:,} |")  # fmt: skip
    print("\n| Resource | Mean | Highest |\n| --- | --- | --- |")
    for name, value in result["resources"].items():
        if value:
            print(f"| {name} | {value['mean']:.1f} | {value['max']:.1f} |")
    print(f"\nLowest free memory: {result['lowest_free_mib']} MiB")
    if result["interrupted"]:
        print("INTERRUPTED by a memory or power limit. These numbers are not a valid result.")
    print("Every target was met." if passed else "At least one target was missed.")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the local API.")
    parser.add_argument("--clients", type=int, default=10)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--warm-up", type=int, default=10)
    parser.add_argument("--output", type=Path, required=True, help="JSON file, outside Git")
    options = parser.parse_args()
    if options.output.resolve().is_relative_to(ROOT):
        parser.error("choose an output file outside the repository")
    result = measure(
        options.clients, options.seconds, options.warm_up, options.output.with_suffix(".log")
    )
    options.output.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0 if report(result) else 1


if __name__ == "__main__":
    sys.exit(main())
