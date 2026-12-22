# TwinOps AI

TwinOps AI is a planned local-first digital twin for energy management in educational buildings. It will help facility teams find unusual electricity use, assess gaps in sensor data and compare operating schedules before acting in a simulator. Physical equipment control is out of scope.

## Current status

**R0.1D · Accepted hybrid frontend.** In Overview, switch campuses, buildings and time ranges, compare energy use, inspect alerts, switch between chart and table, or export CSV. Digital Twin offers a selectable SVG campus with angled and plan views, energy share and a building inspector. Both screens support light and dark themes.

The browser uses fixed synthetic readings and illustrative geometry. There are no live meters or connected models. Connected 3D is planned for R0.4. See the [acceptance record and deferred work](docs/development-log/R0.1D-acceptance.md).

**R0.1B.7 · Backend tested for reliability, speed and recovery, on its feature branch, waiting for a last limited independent check.** A local FastAPI service reports its health and connects to PostgreSQL 17, which keeps each organization's data separate. One command loads 60 days of synthetic readings that match the frontend's demo. Ten read-only endpoints serve campuses, buildings, meters, site plans, an energy overview and alerts. The frontend does not use them yet. Ten clients at once met every local speed target, and a backup was restored and compared completely. The CI workflow is written but has not run. See the [backend guide](backend/README.md), [domain API](docs/api/core-domain-api.md), [energy and alerts API](docs/api/energy-and-alerts-api.md), [dataset](docs/datasets/synthetic-dataset.md), [database schema](docs/architecture/database-schema.md), [database security](docs/architecture/database-security.md), [benchmark](docs/benchmarks/R0.1B.7-performance.md), [results](docs/development-log/R0.1B.7.md), [recovery correction](docs/development-log/R0.1B.7-F1.md), [test correction](docs/development-log/R0.1B.7-F2.md) and [interview notes](docs/interview-preparation/R0.1B.7.md).

### Run the frontend locally

Use Node.js 22.20 or a compatible release with npm. From the repository root run

```powershell
Set-Location frontend
npm.cmd ci --no-audit
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [the local dashboard](http://127.0.0.1:5173/). Run `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd run build` and `npm.cmd test` in `frontend`. The browser tests use installed Chrome and port 5187. See the [hybrid development note](docs/development-log/R0.1D-hybrid.md) for coverage and screenshots.

[Environment inventory](docs/feasibility/F01-environment/TwinOps_F01_Environment_v1.0.md) and [bounded dataset feasibility](docs/feasibility/F02-dataset/TwinOps_F02_Dataset_Validation_v1.0.md) passed within their documented limits. **F03 remains blocked** on Windows interpreter containment. [ADR-001](docs/decisions/ADR-001-prototype-first-development.md) allows independent prototype work to proceed.

## Five planned capabilities

1. **Interactive 3D twin** — select a building and inspect energy measurements in context.
2. **Predictive and diagnostic ML** — forecast demand and flag unusual consumption.
3. **Fault-tolerant decisions** — identify unreliable readings and withhold recommendations when confidence is insufficient.
4. **Simulation-driven optimization** — compare schedules against cost, comfort and equipment constraints.
5. **Governed agentic AI** — explain recommendations using scoped tools, approval rules and an audit trail.

## Planned technology

| Area | Candidates from the requirements baseline |
| --- | --- |
| Web and 3D | React, TypeScript, Tailwind CSS, React Three Fiber, Three.js, Drei |
| Services and data | Python, FastAPI, SQLAlchemy, PostgreSQL, REST and server-sent events |
| Forecasting and simulation | NumPy, SciPy, scikit-learn, XGBoost, mathematical models and later BOPTEST |
| Testing and local infrastructure | Pytest, Vitest, Playwright, Docker Compose and GitHub Actions |

## Repository map

| Location | Purpose |
| --- | --- |
| `frontend/`, `frontend/tests/` | Web client and Playwright tests |
| `backend/` | [FastAPI service](backend/README.md) and its tests |
| `infrastructure/`, `scripts/` | PostgreSQL containers and setup tooling |
| `ml/`, `simulation/` | Reserved for models and simulation |
| `tests/`, `.github/workflows/` | Reserved for shared tests and automation |
| [docs](docs/) | [Frozen SRS](docs/requirements/TWINOPS_SRS.md), architecture, [decisions](docs/decisions/), design, API, datasets, benchmarks, development log and interview preparation |

## Development workflow

Start with the [Codex](AGENTS.md) or [Claude Code](CLAUDE.md) instructions. Select one approved milestone, map it to SRS acceptance tests and work on a dedicated branch. Cross-review changes, run relevant checks and commit verified results. Push only to a verified private GitHub remote with authorization. Keep credentials, raw datasets and private experiments outside Git.

## Feasibility references

The [Stage 2.1 plan](docs/feasibility/TwinOps_Phase_2_Stage_2.1.md) records the original sequence. Historical documents retain their original filenames and commands. Resolve old root-relative references through this map before any separately authorized use.

- [F01 environment](docs/feasibility/F01-environment/) and [F02 dataset versions](docs/feasibility/F02-dataset/)
- [F03 protocols](docs/feasibility/F03-ml/protocols/), including [frozen v0.4](docs/feasibility/F03-ml/protocols/TwinOps_F03_ML_Feasibility_Protocol_v0.4.md)
- [G0 evidence acceptance](docs/feasibility/F03-ml/approvals/TwinOps_F03_G0_Acceptance_v1.0.md) and [G1 protocol approval](docs/feasibility/F03-ml/approvals/TwinOps_F03_G1_Approval_Record_v1.0.md)
