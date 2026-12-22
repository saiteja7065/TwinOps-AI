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
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from functools import reduce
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

# Raised when the manifest changes. Older ones held shortened definitions and prove nothing.
MANIFEST_FORMAT = 2

# What a restore has to bring back besides the rows. Each query returns one JSON array per object,
# so no value can be mistaken for its neighbour. Definitions are compared character by character.
CATALOG = {
    "PostgreSQL version": """
        SELECT json_build_array(current_setting('server_version_num')::int / 10000)""",
    "columns": """
        SELECT json_build_array(attrelid::regclass::text, attname, format_type(atttypid, atttypmod),
            attnotnull, attidentity::text, attgenerated::text, pg_get_expr(adbin, adrelid))
        FROM pg_attribute JOIN pg_class c ON c.oid = attrelid
        LEFT JOIN pg_attrdef ON adrelid = attrelid AND adnum = attnum
        WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
            AND attnum > 0 AND NOT attisdropped""",
    # The last value is the state of the triggers with which PostgreSQL enforces a foreign key.
    "constraints": """
        SELECT json_build_array(nspname, conrelid::regclass::text, conname, convalidated,
            pg_get_constraintdef(c.oid), (SELECT string_agg(DISTINCT tgenabled::text, '')
                FROM pg_trigger WHERE tgconstraint = c.oid))
        FROM pg_constraint c JOIN pg_namespace n ON n.oid = connamespace
        WHERE nspname NOT IN ('pg_catalog', 'information_schema')""",
    "indexes": """
        SELECT json_build_array(indexrelid::regclass::text, indisvalid, pg_get_indexdef(indexrelid))
        FROM pg_index JOIN pg_class c ON c.oid = indexrelid
        WHERE relnamespace = 'public'::regnamespace""",
    "triggers": """
        SELECT json_build_array(tgrelid::regclass::text, tgname, tgenabled::text,
            pg_get_triggerdef(t.oid), pg_get_functiondef(tgfoid))
        FROM pg_trigger t JOIN pg_class c ON c.oid = tgrelid
        WHERE relnamespace = 'public'::regnamespace AND NOT tgisinternal""",
    "row-level security": """
        SELECT json_build_array(relname, relowner::regrole::text, relrowsecurity,
            relforcerowsecurity)
        FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'""",
    "policies": "SELECT row_to_json(p) FROM pg_policies p WHERE schemaname = 'public'",
    "table grants": """
        SELECT json_build_array(relname, grantee::regrole::text, privilege_type, is_grantable)
        FROM pg_class, aclexplode(relacl)
        WHERE relnamespace = 'public'::regnamespace AND grantee <> relowner""",
    "database rights": """
        SELECT json_build_array(rolname, right_name,
            has_database_privilege(r.oid, current_database(), right_name))
        FROM pg_roles r, unnest(ARRAY['CONNECT', 'CREATE', 'TEMPORARY']) right_name
        WHERE rolname LIKE 'twinops_%'""",
    "callable large object functions": """
        SELECT json_build_array(rolname, count(*) FILTER (
            WHERE has_function_privilege(r.oid, p.oid, 'EXECUTE')))
        FROM pg_roles r, pg_proc p
        WHERE rolname LIKE 'twinops_%' AND pronamespace = 'pg_catalog'::regnamespace
            AND proname ~ '^(lo_|loread|lowrite|pg_logical_emit_message)' GROUP BY rolname""",
    "revision": "SELECT json_build_array(version_num) FROM alembic_version",
    "next reading ID": """
        SELECT json_build_array(last_value, is_called) FROM energy_readings_id_seq""",
}

# PostgreSQL 17 stores eleven rules a little differently after pg_restore has read their text back.
# These are those rules, and nothing else may differ. Never add a general rewriting of SQL here:
# removing casts or parentheses once made a weakened rule look correct (C-01).
VALUE_LISTS = {
    ("alerts", "severity"): ("low", "medium", "high"),
    ("alerts", "status"): ("open", "acknowledged", "resolved"),
    ("buildings", "status"): ("active", "archived"),
    ("campuses", "status"): ("active", "archived"),
    ("data_sources", "source_type"): (
        "historical_observed", "replayed", "synthetic", "simulated", "imputed", "predicted",
        "physical_live",
    ),
    ("energy_readings", "quality"): ("valid", "missing", "suspect", "invalid"),
    ("ingestion_batches", "status"): ("running", "completed", "failed"),
    ("meters", "aggregation_role"): ("total", "submeter"),
    ("meters", "status"): ("active", "archived"),
    ("organizations", "status"): ("active", "archived"),
}  # fmt: skip
FIXED_METER_COLUMNS = (
    "(old.organization_id IS DISTINCT FROM new.organization_id)",
    "(old.building_id IS DISTINCT FROM new.building_id)",
    "((old.resource)::text IS DISTINCT FROM (new.resource)::text)",
    "((old.measurement_kind)::text IS DISTINCT FROM (new.measurement_kind)::text)",
    "((old.unit)::text IS DISTINCT FROM (new.unit)::text)",
    "(old.interval_seconds IS DISTINCT FROM new.interval_seconds)",
    "((old.aggregation_role)::text IS DISTINCT FROM (new.aggregation_role)::text)",
)


def reviewed_forms() -> dict[tuple[str, str, str], str]:
    """For a table, a rule and its exact restored text: the exact text the migration gives it."""
    forms = {}
    for (table, column), values in VALUE_LISTS.items():
        # The cast to text is applied to the whole list, or to each value. The values are the same.
        whole = ", ".join(f"'{value}'::character varying" for value in values)
        each = ", ".join(f"('{value}'::character varying)::text" for value in values)
        start = f"CHECK ((({column})::text = ANY ("
        forms[table, f"ck_{table}_{column}", f"{start}ARRAY[{each}])))"] = (
            f"{start}(ARRAY[{whole}])::text[])))"
        )
    # Seven comparisons joined only by OR, as one list or nested in pairs (B5-05).
    nested = reduce(lambda left, right: f"({left} OR {right})", FIXED_METER_COLUMNS)
    trigger = (
        "CREATE TRIGGER fixed_columns BEFORE UPDATE ON public.meters FOR EACH ROW"
        " WHEN ({}) EXECUTE FUNCTION reject_fixed_column_change()"
    )
    flat = f"({' OR '.join(FIXED_METER_COLUMNS)})"
    forms["meters", "fixed_columns", trigger.format(flat)] = trigger.format(nested)
    return forms


REVIEWED = reviewed_forms()


def as_migrated(kind: str, item: Any) -> Any:
    """The same object, with the migration's text if its own is one of the reviewed forms."""
    if kind == "constraints":
        schema, table, name, validated, definition, enforced = item
        if schema == "public":
            definition = REVIEWED.get((table, name, definition), definition)
        return [schema, table, name, validated, definition, enforced]
    if kind == "triggers":
        table, name, enabled, definition, function = item
        return [table, name, enabled, REVIEWED.get((table, name, definition), definition), function]
    return item


def catalog(psql: Psql) -> dict[str, list[Any]]:
    """Every object of the schema, with its definition exactly as PostgreSQL prints it."""
    parts = [
        f"SELECT json_build_array('{kind}', x) FROM ({sql}) q(x)"  # noqa: S608
        for kind, sql in CATALOG.items()
    ]
    found: dict[str, list[Any]] = {kind: [] for kind in CATALOG}
    for line in psql(" UNION ALL ".join(parts)).splitlines():
        kind, item = json.loads(line)
        found[kind].append(item)
    return {kind: sorted(items, key=json.dumps) for kind, items in found.items()}


def differences(kind: str, expected: list[Any], found: list[Any]) -> list[str]:
    """Objects that are missing, unexpected or changed. Empty only if both are proven equal."""
    before, after = (
        Counter(json.dumps(as_migrated(kind, item), sort_keys=True) for item in items)
        for items in (expected, found)
    )
    missing, unexpected = (before - after).elements(), (after - before).elements()
    return [f"expected {item}" for item in missing] + [f"found {item}" for item in unexpected]


def row_hashes(psql: Psql) -> dict[str, list[Any]]:
    """The number of rows per table and organization, with a hash of their content."""
    rows = {}
    for table in sorted(Base.metadata.tables):
        owner = "id" if table == "organizations" else "organization_id"
        found = psql(
            f"SELECT {owner}, count(*), md5(string_agg(md5(t::text), '' ORDER BY md5(t::text)))"  # noqa: S608
            f" FROM {table} t GROUP BY 1 ORDER BY 1"
        )
        for organization, count, digest in (line.split("|") for line in found.splitlines()):
            rows[f"{table} of {organization}"] = [int(count), digest]
    return rows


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
        "format": MANIFEST_FORMAT,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sha256": sha256(target),
        "bytes": target.stat().st_size,
        "seconds": seconds,
        "server": development_psql("SHOW server_version"),
        "database_bytes": size(development_psql),
        "rows": row_hashes(development_psql),
        "catalog": catalog(development_psql),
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
    if manifest.get("format") != MANIFEST_FORMAT or set(manifest["catalog"]) != set(CATALOG):
        print(
            "This backup was described by another version of this script, so it cannot be proven."
        )
        print("Make a new backup.")
        return False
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

        rows, schema = row_hashes(psql), catalog(psql)
        total = sum(count for count, _ in rows.values())
        report("rows and content hashes", rows == manifest["rows"], f"{total}")
        for kind, objects in manifest["catalog"].items():
            changed = differences(kind, objects, schema[kind])
            report(kind, not changed, "; ".join(changed) or f"{len(objects)} compared")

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
