# TwinOps AI backend

A local FastAPI service backed by PostgreSQL 17 in Docker. It has two health endpoints, [seven read-only endpoints](../docs/api/core-domain-api.md) for campuses, buildings, meters and site plans, [three more](../docs/api/energy-and-alerts-api.md) for energy and alerts, a tenant-isolated database and a command that loads [synthetic sample data](../docs/datasets/synthetic-dataset.md). The [schema](../docs/architecture/database-schema.md) and [security](../docs/architecture/database-security.md) guides explain the database.

Run every command in PowerShell from the repository root unless a step says otherwise. You need Docker Desktop running, about 2 GB of free disk and ports 5432 and 8000 free. On a 16 GB laptop, close other large programs before starting Docker.

## Set up once

**1. Get Python 3.11.18.** python.org publishes no Windows installer for 3.11 after 3.11.9, so this project uses Astral's portable build of CPython. It changes neither PATH nor the registry. Do not use Microsoft Store Python.

```powershell
$archive = "$env:TEMP\twinops-cpython-3.11.18.tar.gz"
$runtime = "$env:LOCALAPPDATA\TwinOps\runtimes\cpython-3.11.18"
curl.exe -fL -o $archive "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.11.18%2B20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"
(Get-FileHash $archive).Hash -eq "6d08094757f2f7a0dc7bd6f64bdbd4cab2210c4ba203344cd496b1d506c0379e"
```

Continue only if the last line prints `True`.

```powershell
New-Item -ItemType Directory -Force $runtime
tar.exe -xzf $archive -C $runtime --strip-components=1
```

**2. Create the environment from the lock file.** Every package is checked against a recorded hash.

```powershell
& "$runtime\python.exe" -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary :all: -r backend\requirements-dev.lock
```

**3. Create local passwords.** This writes `infrastructure/.env`, `backend/.env`, `backend/.env.migration` and `backend/.env.seed`, which Git ignores. Running it again adds missing passwords and never changes existing ones.

```powershell
backend\.venv\Scripts\python.exe scripts\create_backend_env.py
```

**4. Create the tables.** The API never does this by itself.

```powershell
docker compose -f infrastructure/compose.backend.yml up -d --wait
Set-Location backend
.venv\Scripts\python.exe -m alembic upgrade head
Set-Location ..
```

### Upgrade an existing database

Do this after pulling a change to `bootstrap.sql`, and for any database created before migration `0002`. It updates the roles and keeps all data. **It also ends every open connection of the API, Alembic and the loader to this database**, so let a running migration or load finish first.

Run step 3, start the container, run this command, then do step 4. Restart the API afterwards.

```powershell
docker compose -f infrastructure/compose.backend.yml exec postgres psql -U twinops_bootstrap -d twinops -f /docker-entrypoint-initdb.d/bootstrap.sql
```

An error that starts with "the roles are repaired, but" names something a person has to decide. See the [security guide](../docs/architecture/database-security.md#roles).

### Load the sample data

Nothing loads data automatically. Run this from `backend` after step 4:

```powershell
.venv\Scripts\python.exe -m seeding --check
.venv\Scripts\python.exe -m seeding
```

The first command checks that the database is safe to load and changes nothing. The second repeats the check, then loads everything or nothing. It connects as `twinops_seed`.

| Output | Meaning |
| --- | --- |
| `Loaded` | The data was added |
| `Already present and identical` | Every stored row was compared and matches. Nothing was changed |
| `The database is not safe to load` | Privileges, policies or the schema differ from the design. Run the role command under [Upgrade an existing database](#upgrade-an-existing-database). Policies and table structure need a person to review them |
| `... does not match` | Different data is already there. The loader never overwrites or deletes it. Find out where it came from first |

PostgreSQL studies new data by itself within a few minutes. To make it do so now, run this from the repository root:

```powershell
docker compose -f infrastructure/compose.backend.yml exec postgres psql -U twinops_bootstrap -d twinops -c ANALYZE
```

To let the API read the demo organization, uncomment the two `TWINOPS_LOCAL_` lines of `backend/.env`. An older file may not have the ID. Copy it from `backend/.env.example`.

## Start and stop

```powershell
docker compose -f infrastructure/compose.backend.yml up -d --wait
Set-Location backend
.venv\Scripts\python.exe -m app
```

In a second terminal:

```powershell
curl.exe -i http://127.0.0.1:8000/health/live
curl.exe -i http://127.0.0.1:8000/health/ready
curl.exe http://127.0.0.1:8000/api/v1/campuses
```

The last one needs the sample data and the local identity from [above](#load-the-sample-data). The [API guide](../docs/api/core-domain-api.md#try-it) has more requests and an optional page for trying them.

Press Ctrl+C to stop the API. From the repository root, `docker compose -f infrastructure/compose.backend.yml stop` stops PostgreSQL and keeps its data. Adding `-v` to `docker compose down` **deletes the database**.

| Endpoint | 200 means | 503 means |
| --- | --- | --- |
| `/health/live` | The process can answer requests | Not used |
| `/health/ready` | PostgreSQL 17 answered through an unprivileged role, with the expected schema | The database is down, frozen, the wrong version or not migrated, or the role's privileges or the integrity triggers are not exactly as designed |

## Test

From `backend`:

```powershell
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m coverage run -m pytest
.venv\Scripts\python.exe -m coverage report -m
```

The suite starts its own temporary PostgreSQL on port 55432 and removes it afterwards. The test that stops a server uses a second one on port 55433. It never touches the development database. Add `-m "not integration"` to pytest to skip the tests that need Docker.

## Settings

`backend/.env` holds the API's settings, each prefixed with `TWINOPS_`. [app/config.py](app/config.py) lists them all with their limits. The API refuses to start if a required value is missing, the environment is not `development` or `test`, an address is not loopback or the database user is not `twinops_runtime`.

`TWINOPS_LOCAL_PRINCIPAL` and `TWINOPS_LOCAL_ORGANIZATION_ID` choose the one organization this server may read. Set both or neither. Without them, tenant data is refused. `TWINOPS_LOCAL_CAPABILITIES` can reduce what it may read, for example `["context:read","campuses:read"]`.

`TWINOPS_API_DOCS=true` serves `/docs` and `/openapi.json`. The `/docs` page loads scripts from the internet.

## Change the database schema

Run these from `backend`. Alembic connects as `twinops_migrator`.

```powershell
.venv\Scripts\python.exe -m alembic current
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m alembic check
```

`check` reports tables and columns that differ between the models and the database.

To add a migration:

1. Change the models, then run `.venv\Scripts\python.exe -m alembic revision --autogenerate --rev-id 0003 -m "what changes"`.
2. Read the file. Alembic does not notice changed `CHECK` or overlap rules, and never writes triggers, policies or grants. Add those by hand. A new tenant table needs forced row-level security, a policy and explicit grants.
3. Set `REQUIRED_REVISION` in [app/modules/system/service.py](app/modules/system/service.py) to the new revision. If a trigger changed, update `TRIGGERS` in the same file.
4. Run the tests. They compare models with migrations and check every table's protection.

`alembic downgrade base` removes the whole schema. Every downgrade refuses to run once any organization exists.

An upgrade can also refuse. **"Run bootstrap.sql first"** means the roles are out of date, so follow [Upgrade an existing database](#upgrade-an-existing-database). **"The database holds ..."** means older rules let in rows that a person has to review. See [When an upgrade is refused](../docs/architecture/database-schema.md#when-an-upgrade-is-refused).

## Change an endpoint

Run `backend\.venv\Scripts\python.exe scripts\export_api_contract.py` from the repository root after any change to a route or response. It rewrites the OpenAPI and TypeScript files in `docs/api`, and a test fails if they are out of date. See [Change the contract](../docs/api/core-domain-api.md#change-the-contract).

## Change a dependency

Edit `pyproject.toml`, then rebuild both locks from `backend` and reinstall.

```powershell
$options = "--generate-hashes", "--strip-extras", "--allow-unsafe", "--no-emit-index-url", "--pip-args=--only-binary=:all:"
.venv\Scripts\python.exe -m piptools compile @options -o requirements.lock pyproject.toml
.venv\Scripts\python.exe -m piptools compile @options --extra dev -c requirements.lock -o requirements-dev.lock pyproject.toml
.venv\Scripts\python.exe -m pip_audit --require-hashes --disable-pip -r requirements-dev.lock
```

## If something fails

- **Port 5432 or 8000 is in use.** Find the owner with `Get-NetTCPConnection -LocalPort 5432`. Do not stop a program you do not recognize.
- **Readiness returns `DATABASE_SCHEMA_MISMATCH`.** Run `alembic upgrade head` from `backend`.
- **Readiness returns `DATABASE_BASELINE_INVALID`.** The role's privileges or stored settings have changed, or a connection arrived with an organization already set. Stop the API, run the role command under [Upgrade an existing database](#upgrade-an-existing-database) and start the API again. **Do not skip the script because readiness returns 200 again.** The script also ends old connections. If readiness still fails, a table privilege or its row-level security is missing.
- **Readiness returns another 503.** Check `docker compose -f infrastructure/compose.backend.yml ps`. The API log line with the same `request_id` names the error type.
- **Password authentication failed for `twinops_bootstrap`.** The volume keeps the administrator password it was created with. Restore the old `infrastructure/.env`.
- **Password authentication failed for another role.** Run the role command under [Upgrade an existing database](#upgrade-an-existing-database). It sets the passwords from `infrastructure/.env`.
