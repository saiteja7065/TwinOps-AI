"""Starts the API exactly as a developer does, in its own process."""

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

BACKEND = Path(__file__).resolve().parents[2]
PORT = 58080


def test_real_process_serves_liveness_without_database():
    env = os.environ | {
        "TWINOPS_ENVIRONMENT": "test",
        "TWINOPS_API_PORT": str(PORT),
        "TWINOPS_DB_PORT": "55439",
        "TWINOPS_DB_NAME": "absent",
        "TWINOPS_DB_USER": "twinops_runtime",
        "TWINOPS_DB_PASSWORD": "process-test-password",
    }
    process = subprocess.Popen(
        [sys.executable, "-m", "app"],
        cwd=BACKEND,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + 20
        while True:
            try:
                response = httpx.get(f"http://127.0.0.1:{PORT}/health/live?token=query-text")
                break
            except httpx.ConnectError:
                assert process.poll() is None and time.monotonic() < deadline, "API did not start"
                time.sleep(0.2)
    finally:
        process.terminate()
        output, _ = process.communicate(timeout=15)
    assert response.status_code == 200
    assert "server" not in response.headers
    assert '"route": "/health/live"' in output
    assert "query-text" not in output and "process-test-password" not in output
