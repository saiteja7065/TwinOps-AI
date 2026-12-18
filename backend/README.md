# TwinOps AI backend

A local FastAPI service backed by PostgreSQL 17 in Docker. So far it provides configuration, database connections, logging, error handling and two health endpoints. Building and energy data arrive in later stages.

Run every command in PowerShell from the repository root unless a step says otherwise. You need Docker Desktop running, about 2 GB of free disk and ports 5432 and 8000 free.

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

**3. Create local passwords.** This writes `backend/.env` and `infrastructure/.env`, which Git ignores. It never overwrites them.

```powershell
backend\.venv\Scripts\python.exe scripts\create_backend_env.py
```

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
```

Press Ctrl+C to stop the API. From the repository root, `docker compose -f infrastructure/compose.backend.yml stop` stops PostgreSQL and keeps its data. Adding `-v` to `docker compose down` **deletes the database**.

| Endpoint | 200 means | 503 means |
| --- | --- | --- |
| `/health/live` | The process can answer requests | Not used |
| `/health/ready` | PostgreSQL 17 answered through an unprivileged role | The database is down, frozen, the wrong version or the role has too much power |

## Test

From `backend`:

```powershell
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m coverage run -m pytest
.venv\Scripts\python.exe -m coverage report -m
```

The suite starts its own temporary PostgreSQL on port 55432 and removes it afterwards. It never touches the development database. Add `-m "not integration"` to pytest to skip the tests that need Docker.

## Settings

`backend/.env` holds the API's settings, each prefixed with `TWINOPS_`. [app/config.py](app/config.py) lists them all with their limits. The API refuses to start if a required value is missing, the environment is not `development` or `test`, an address is not loopback or the database user is an administrator.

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
- **Readiness returns 503.** Check `docker compose -f infrastructure/compose.backend.yml ps`. The API log line with the same `request_id` names the error type.
- **Password authentication failed after recreating `.env`.** The database volume keeps the password it was first created with. Restore the old `.env` files.
