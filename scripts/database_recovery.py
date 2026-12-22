"""Back up the local database, and prove that a backup can be restored.

Run from the repository root with backend\\.venv\\Scripts\\python.exe:
    scripts\\database_recovery.py backup          read the development database, write a dump
    scripts\\database_recovery.py verify <dump>   restore it into a separate, temporary server

"backup" only reads. "verify" always creates its own Compose project, port, passwords and in-memory
storage, and removes them afterwards. Neither can restore over the development database.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base  # noqa: E402
from seeding.dataset import build  # noqa: E402
from tests.conftest import TestDatabase  # noqa: E402

FOLDER = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "TwinOps" / "backups"
DEVELOPMENT = ["docker", "compose", "-f", str(ROOT / "infrastructure/compose.backend.yml")]
PROJECT, PORT, DATABASE = "twinops-backend-restore", 55434, "twinops"
ADMIN = ["-U", "twinops_bootstrap", "-d", DATABASE]

Psql = Callable[[str], str]

# What a restore has to bring back besides the rows. Each query returns one text per object.
CATALOG = {
    "columns": """
        SELECT concat_ws(' ', attrelid::regclass, attname, format_type(atttypid, atttypmod),
            attnotnull, NULLIF(attidentity, ''), pg_get_expr(adbin, adrelid))
        FROM pg_attribute JOIN pg_class c ON c.oid = attrelid
        LEFT JOIN pg_attrdef ON adrelid = attrelid AND adnum = attnum
        WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
            AND attnum > 0 AND NOT attisdropped""",
    "constraints": """
        SELECT concat_ws(' ', conrelid::regclass, conname, convalidated, pg_get_constraintdef(oid))
        FROM pg_constraint WHERE connamespace = 'public'::regnamespace""",
    "indexes": "SELECT indexdef FROM pg_indexes WHERE schemaname = 'public'",
    "triggers": """
        SELECT concat_ws(' ', tgenabled, pg_get_triggerdef(t.oid), md5(pg_get_functiondef(tgfoid)))
        FROM pg_trigger t JOIN pg_class c ON c.oid = tgrelid
        WHERE relnamespace = 'public'::regnamespace AND NOT tgisinternal""",
    "row-level security": """
        SELECT concat_ws(' ', relname, relowner::regrole, relrowsecurity, relforcerowsecurity)
        FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'""",
    "policies": "SELECT p::text FROM pg_policies p WHERE schemaname = 'public'",
    "table grants": """
        SELECT concat_ws(' ', relname, grantee::regrole, privilege_type, is_grantable)
        FROM pg_class, aclexplode(relacl)
        WHERE relnamespace = 'public'::regnamespace AND grantee <> relowner""",
    "database rights": """
        SELECT concat_ws(' ', rolname, right_name,
            has_database_privilege(r.oid, current_database(), right_name))
        FROM pg_roles r, unnest(ARRAY['CONNECT', 'CREATE', 'TEMPORARY']) right_name
        WHERE rolname LIKE 'twinops_%'""",
    "callable large object functions": """
        SELECT concat_ws(' ', rolname, count(*) FILTER (
            WHERE has_function_privilege(r.oid, p.oid, 'EXECUTE')))
        FROM pg_roles r, pg_proc p
        WHERE rolname LIKE 'twinops_%' AND pronamespace = 'pg_catalog'::regnamespace
            AND proname ~ '^(lo_|loread|lowrite|pg_logical_emit_message)' GROUP BY rolname""",
    "revision": "SELECT version_num FROM alembic_version",
    "next reading ID": "SELECT last_value || ' ' || is_called FROM energy_readings_id_seq",
}


def plain(definition: str) -> str:
    """The same rule can be printed with other parentheses and text casts after a restore."""
    return re.sub(r"::(character varying|text)|\[\]|[()]", "", definition)


def fingerprint(psql: Psql) -> dict[str, Any]:
    """Rows per table and organization with a hash of their content, and the whole schema."""
    rows = {}
    for table in sorted(Base.metadata.tables):
        owner = "id" if table == "organizations" else "organization_id"
        found = psql(
            f"SELECT {owner}, count(*), md5(string_agg(md5(t::text), '' ORDER BY md5(t::text)))"  # noqa: S608
            f" FROM {table} t GROUP BY 1 ORDER BY 1"
        )
        for organization, count, digest in (line.split("|") for line in found.splitlines()):
            rows[f"{table} of {organization}"] = [int(count), digest]
    catalog = {name: sorted(map(plain, psql(sql).splitlines())) for name, sql in CATALOG.items()}
    return {"rows": rows, "catalog": catalog}


def answers(settings: Settings) -> dict[str, Any]:
    """What the API returns for each organization, through its own role and code."""
    result: dict[str, Any] = {}
    for organization in build():
        identity = {"local_principal": "recovery", "local_organization_id": organization.id}
        app = create_app(settings.model_copy(update=identity))
        with TestClient(app, base_url="http://127.0.0.1") as client:

            def read(path: str, client: TestClient = client, name: str = organization.name) -> Any:
                response = client.get(path, headers={"X-Request-ID": "recovery-check"})
                result[f"{name} {path}"] = [response.status_code, response.json()]
                return response.json().get("data")

            read("/health/ready")
            read("/api/v1/context")
            for campus in read("/api/v1/campuses"):
                base = f"/api/v1/campuses/{campus['id']}"
                buildings = read(f"{base}/buildings")
                read(f"/api/v1/buildings/{buildings[0]['id']}/meters")
                for period in ("24h", "7d", "30d"):
                    read(f"{base}/energy/overview?period={period}")
                read(f"{base}/energy/overview?period=30d&building_id={buildings[0]['id']}")
            for alert in read("/api/v1/alerts"):
                read(f"/api/v1/alerts/{alert['id']}")
    return result


def size(psql: Psql) -> int:
    return int(psql("SELECT pg_database_size(current_database())"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def development_psql(sql: str) -> str:
    query = ["exec", "-T", "postgres", "psql", *ADMIN, "-v", "ON_ERROR_STOP=1", "-Atq", "-c", sql]
    done = subprocess.run(  # noqa: S603
        [*DEVELOPMENT, *query], check=True, capture_output=True, text=True, timeout=60
    )
    return done.stdout.strip()


def backup(folder: Path) -> Path:
    if folder.resolve().is_relative_to(ROOT):
        raise SystemExit("Choose a folder outside the repository. A backup must never reach Git.")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"twinops-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.dump"
    started = time.perf_counter()
    with target.open("xb") as file:
        dump = ["exec", "-T", "postgres", "pg_dump", "-Fc", *ADMIN]
        subprocess.run([*DEVELOPMENT, *dump], check=True, stdout=file, timeout=300)  # noqa: S603
    seconds = round(time.perf_counter() - started, 2)
    manifest = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sha256": sha256(target),
        "bytes": target.stat().st_size,
        "seconds": seconds,
        "server": development_psql("SHOW server_version"),
        "database_bytes": size(development_psql),
        **fingerprint(development_psql),
        "answers": answers(Settings()),
    }
    target.with_suffix(".json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"Wrote {target}")
    print(
        f"  {manifest['bytes']:,} bytes in {seconds} s, from {manifest['database_bytes']:,} bytes"
    )
    return target


def verify(dump: Path) -> bool:
    manifest = json.loads(dump.with_suffix(".json").read_text(encoding="utf-8"))
    results: list[bool] = []

    def report(name: str, passed: bool, note: str = "") -> None:
        results.append(passed)
        print(f"{'ok  ' if passed else 'FAIL'}  {name}{f': {note}' if note else ''}")

    report("the file is the one that was written", sha256(dump) == manifest["sha256"])
    if not all(results):
        return False
    begun = time.perf_counter()
    with TestDatabase(project=PROJECT, port=PORT).running() as server:

        def psql(sql: str) -> str:
            return server.psql(sql, database=DATABASE)

        ready = time.perf_counter()
        # The same steps as in backend/README.md. The dump grants rights to the roles, so
        # bootstrap.sql has to create them first.
        server.create(DATABASE)
        server.compose("cp", str(dump), "postgres:/restore.dump")
        restore = ["pg_restore", "--exit-on-error", "--single-transaction", *ADMIN]
        server.compose("exec", "-T", "postgres", *restore, "/restore.dump")
        server.bootstrap(DATABASE)  # who may connect is not part of a dump
        psql("ANALYZE")  # neither are planner statistics
        restored = time.perf_counter()

        found = fingerprint(psql)
        rows, expected = found["rows"], manifest["rows"]
        report("rows and content hashes", rows == expected, f"{sum(n for n, _ in rows.values())}")
        for name, objects in manifest["catalog"].items():
            report(name, found["catalog"][name] == objects, f"{len(objects)} compared")

        settings = Settings(
            _env_file=None,  # type: ignore[call-arg]
            environment="test",
            db_port=PORT,
            db_name=DATABASE,
            db_user="twinops_runtime",
            db_password=server.secret("runtime"),
        )
        replies = answers(settings)
        bad = [path for path, reply in manifest["answers"].items() if replies.get(path) != reply]
        report("API answers", not bad and len(replies) == len(manifest["answers"]),
               ", ".join(bad) or f"{len(replies)} identical")  # fmt: skip
        statuses = {status for status, _ in replies.values()}
        report("readiness and every request succeed", statuses == {200})

        for arguments in (["--check"], []):
            done = server.seeding(*arguments, database=DATABASE)
            same = "Loaded" not in done.stdout
            report(
                f"python -m seeding {' '.join(arguments)}".strip(), done.returncode == 0 and same
            )
        try:
            server.migrate("check", database=DATABASE)
            report("alembic check", True)
        except subprocess.CalledProcessError:
            report("alembic check", False)
        checked = time.perf_counter()
        print(
            f"Temporary server {ready - begun:.1f} s, restore {restored - ready:.1f} s, "
            f"checks {checked - restored:.1f} s\n"
            f"Database size {manifest['database_bytes']:,} bytes before, {size(psql):,} after"
        )
    print("The backup can be restored." if all(results) else "The backup is NOT proven.")
    return all(results)


def main() -> int:
    parser = argparse.ArgumentParser(description="Back up the local database or verify a backup.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("backup").add_argument("--folder", type=Path, default=FOLDER)
    commands.add_parser("verify").add_argument("dump", type=Path)
    options = parser.parse_args()
    if options.command == "backup":
        backup(options.folder)
        return 0
    return 0 if verify(options.dump) else 1


if __name__ == "__main__":
    sys.exit(main())
