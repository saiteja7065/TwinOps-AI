# TwinOps AI

TwinOps AI is a planned local-first digital twin for energy management in educational buildings. It will help facility teams find unusual electricity use, assess gaps in sensor data and compare operating schedules before acting in a simulator. Physical equipment control is out of scope.

## Current status

**R0.1A · Frontend foundation.** Explore a synthetic energy dashboard and selectable campus illustration. All data is local. No meter, backend or model is connected.

### Run locally

Use Node.js 22.20 or a compatible release with npm. From the repository root run

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open the loopback URL printed by Vite. Run `npm.cmd run typecheck`, `npm.cmd run lint`, `npm.cmd run build` and `npm.cmd test` in `frontend`. The browser tests use installed Chrome and port 5187. See the [development note](docs/development-log/R0.1A.md) for coverage and limitations.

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
| `frontend/`, `backend/` | Web client, 3D experience, API and database |
| `ml/`, `simulation/` | Forecasting, diagnostics and simulated scenarios |
| `infrastructure/`, `scripts/` | Local infrastructure and development tooling |
| `tests/`, `.github/workflows/` | Shared tests and automation |
| [docs](docs/) | [Frozen SRS](docs/requirements/TWINOPS_SRS.md), architecture, [decisions](docs/decisions/), design, API, datasets, benchmarks, development log and interview preparation |

## Development workflow

Start with the [Codex](AGENTS.md) or [Claude Code](CLAUDE.md) instructions. Select one approved milestone, map it to SRS acceptance tests and work on a dedicated branch. Cross-review changes, run relevant checks and commit verified results. Push only to a verified private GitHub remote with authorization. Keep credentials, raw datasets and private experiments outside Git.

## Feasibility references

The [Stage 2.1 plan](docs/feasibility/TwinOps_Phase_2_Stage_2.1.md) records the original sequence. Historical documents retain their original filenames and commands. Resolve old root-relative references through this map before any separately authorized use.

- [F01 environment](docs/feasibility/F01-environment/) and [F02 dataset versions](docs/feasibility/F02-dataset/)
- [F03 protocols](docs/feasibility/F03-ml/protocols/), including [frozen v0.4](docs/feasibility/F03-ml/protocols/TwinOps_F03_ML_Feasibility_Protocol_v0.4.md)
- [G0 evidence acceptance](docs/feasibility/F03-ml/approvals/TwinOps_F03_G0_Acceptance_v1.0.md) and [G1 protocol approval](docs/feasibility/F03-ml/approvals/TwinOps_F03_G1_Approval_Record_v1.0.md)
