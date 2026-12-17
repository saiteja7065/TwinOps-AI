# TwinOps AI — Software Requirements Specification v1.0

> Canonical development reference converted from the approved 33-page Phase 1 PDF. Requirements are frozen; implementation has not started. Numerical targets and unresolved decisions remain provisional.

## TwinOps AI

## Software Requirements Specification

AI-Powered Digital Twin for Intelligent Building Energy Management and Optimization

| Document control | Baseline |
| --- | --- |
| Version | 1.0 \| Phase 1 |
| Date | 13 December 2026 |
| Owner | Saiteja Garlapati |
| Status | Requirements confirmed; implementation not started |
| Classification | Private development |
| Scope | SRS, traceability, release roadmap and acceptance criteria |

Local-first development • Educational institutions • Simulation-only operational execution

This document consolidates the six approved rounds. Proposed numerical targets and technical

choices remain subject to feasibility validation.

## 00 Contents

| Section | Title |
| --- | --- |
| SRS-01 | Introduction and purpose |
| SRS-02 | Problem and objectives |
| SRS-03 | Product scope and USP |
| SRS-04 | Users and permissions |
| SRS-05 | Operational workflows |
| SRS-06 | Functional requirements |
| SRS-07 | Data engineering |
| SRS-08 | AI and machine learning |
| SRS-09 | Digital twin and 3D |
| SRS-10 | Simulation and optimization |
| SRS-11 | Agentic AI |
| SRS-12 | UI/UX |
| SRS-13 | Non-functional requirements |
| SRS-14 | Security |
| SRS-15 | Technology baseline |
| SRS-16 | Requirements traceability |
| SRS-17 | Release roadmap |
| SRS-18 | Development methodology |
| SRS-19 | Testing and acceptance |
| SRS-20 | Risks and constraints |
| SRS-21 | Documentation |
| SRS-22 | Scope freeze and completion |

## 01 Introduction and purpose

TwinOps AI is a full-stack building operations platform connecting interactive virtual assets to

historical measurements, simulated IoT and building simulation. It predicts demand, detects

anomalies, estimates missing measurements, evaluates operational strategies and supports governed

AI-assisted decisions.

Purpose: demonstrate full-stack engineering, multi-tenant databases, time-series ML, digital twins, 3D,

mathematical optimization, agentic AI, real-time communication, security and testing in a defensible

flagship resume project.

| Constraint | Baseline |
| --- | --- |
| Team | Individual developer |
| Time | 2–3 hours/day; flexible deadline |
| Hardware | Normal laptop; no dedicated GPU |
| Tools | Codex and Claude Code; existing ChatGPT Plus and Claude Pro |
| Additional budget | ₹0 preferred; up to ₹500/month if necessary |
| Deployment | Deferred; local-first |
| Physical IoT | Not mandatory |
| Novelty | Interview differentiation; no patent or publication claims |

## 02 Problem and objectives

Educational institutions operate classrooms, laboratories, libraries, offices and HVAC/lighting

equipment. Limited monitoring, abnormal consumption and incomplete sensor readings can make

energy decisions difficult. TwinOps aims to move beyond passive monitoring toward predictive and

prescriptive decisions.

| Objective | Capability |
| --- | --- |
| Monitor | Energy, conditions and equipment status |
| Diagnose | Anomalies, sensor health and operational issues |
| Predict | Demand and uncertainty |
| Simulate | Evaluate changes before execution |
| Optimize | Energy, cost, comfort and constraints |
| Explain | Evidence-backed recommendations |

## 03 Product scope and USP

Primary customers: educational institutions; future applicability to other buildings. Multi-tenant SaaS,

hybrid control centre, progressive campus-to-equipment scope. Prescriptive intelligence is the core,

supported by predictive, diagnostic and autonomous intelligence.

### Five-pillar USP

Interactive operational 3D digital twin; predictive and diagnostic ML; fault-tolerant decisions under

incomplete data; simulation-driven constrained optimization; governed agentic AI. The combination is

a portfolio differentiation target, not a claim of global originality or commercial superiority.

### Out of scope

Physical equipment control, mandatory proprietary hardware, photorealistic CAD replacement,

enterprise distributed infrastructure, guaranteed savings and patent-level novelty.

## 04 Users and permissions

| Role | Responsibility |
| --- | --- |
| Platform administrator | Platform health and administration; no automatic tenant data access |
| Organization administrator | Workspace, users, roles, assets and policies |
| Facility manager | Monitor, investigate, simulate and approve |
| Energy analyst | Analysis, forecasts and optimization |
| Maintenance technician | Assigned incidents and maintenance |
| Viewer | Authorized read-only information |
| AI facility agent | Restricted system identity; authorized tools only |
| Guest | Isolated resettable demonstration workspace |

The six human roles above follow the consolidated SRS; the earlier Round 2 role list counted the AI

identity instead of an energy analyst. Preserve the AI identity separately and confirm the human-role

distinction during design. All six human roles are planned from R1.

Custom permission engine: configurable roles, individual permissions, organization and resource

scopes, delegation, revocation and audit. Backend enforcement is mandatory. Organization

self-registration plus member invitations.

Hierarchy: Organization → Campus/Site → Building → Floor → Room/Zone → Equipment →

Sensor/Meter. Full data model, progressive operational implementation.

| Capability | Default authorized roles |
| --- | --- |
| Platform administration | Platform admin |
| Membership and settings | Organization admin |
| Assets and sensors | Organization admin, manager; technician scoped |
| Analytics and reports | Authorized roles, viewer read-only |
| Simulations | Admin, manager, analyst; technician scoped; AI tool policy |
| Approval | Manager; configurable organization admin |
| Incidents | Admin, manager, technician; analyst scoped |
| Permissions | Platform or organization admin within scope |

## 05 Operational workflows

| Mode | Execution boundary |
| --- | --- |
| Advisory | Recommend only |
| Human-approved | Authorized approval before simulated execution |
| Bounded autonomous | Deterministic policy permits simulated action only |

Workflow: ingest → validate → detect anomaly → investigate and recover missing data → forecast →

simulate candidates → evaluate costs and constraints → validate policy → recommend or execute in

simulator → verify and audit. Withhold execution if data quality, authorization or constraints fail. No

physical equipment control.

## 06 Functional requirements

R0 = prototype; R1 = core MVP; R2 = advanced; R3 = extended. All 16 modules remain in scope. Each

row is a traceable functional requirement.

### Module 01 — Organization management

| ID | Requirement | Release |
| --- | --- | --- |
| FR-01.01 | Register organizations and workspaces | R1 |
| FR-01.02 | Isolate tenant resources | R1 |
| FR-01.03 | Invite/remove/manage members | R1 |
| FR-01.04 | Manage campuses and buildings | R1 |
| FR-01.05 | Organization preferences | R1 |
| FR-01.06 | Platform administration | R2 |
| FR-01.07 | Operational policies | R2 |

### Module 02 — Authentication and authorization

| ID | Requirement | Release |
| --- | --- | --- |
| FR-02.01 | Email/password authentication | R1 |
| FR-02.02 | Google OAuth | R1 |
| FR-02.03 | Verification and password recovery | R1 |
| FR-02.04 | Secure sessions and revocation | R1 |
| FR-02.05 | Six predefined human roles | R1 |
| FR-02.06 | Custom permission engine | R2 |
| FR-02.07 | Resource-scoped authorization | R1 |
| FR-02.08 | Progressive MFA | R3 |
| FR-02.09 | Optional GitHub OAuth | R3 |

### Module 03 — Asset management

| ID | Requirement | Release |
| --- | --- | --- |
| FR-03.01 | Full hierarchical data model | R1 |
| FR-03.02 | Create/update/archive buildings | R1 |
| FR-03.03 | Floors, rooms and equipment | R1 |
| FR-03.04 | Register sensors/meters | R1 |
| ID | Requirement | Release |
| FR-03.05 | Map measurements to assets | R1 |
| FR-03.06 | GLTF/GLB import | R2 |
| FR-03.07 | Custom operational 3D editor | R3 |
| FR-03.08 | Progressive IFC/BIM import | R3 |

### Module 04 — Data ingestion and IoT

| ID | Requirement | Release |
| --- | --- | --- |
| FR-04.01 | Historical dataset ingestion | R0 |
| FR-04.02 | Validation and normalization | R0 |
| FR-04.03 | Deduplication | R1 |
| FR-04.04 | Synthetic IoT generation | R1 |
| FR-04.05 | Historical replay | R1 |
| FR-04.06 | SSE updates | R1 |
| FR-04.07 | MQTT ingestion | R2 |
| FR-04.08 | Sensor health/connectivity | R1 |
| FR-04.09 | Provenance and quality | R1 |
| FR-04.10 | Retention/aggregation/archive | R2 |

### Module 05 — Energy control centre

| ID | Requirement | Release |
| --- | --- | --- |
| FR-05.01 | Organization/campus overview | R1 |
| FR-05.02 | Energy dashboard | R0 |
| FR-05.03 | Historical trends | R1 |
| FR-05.04 | Asset filters | R1 |
| FR-05.05 | Electricity/HVAC analytics | R1 |
| FR-05.06 | Cost analysis | R1 |
| FR-05.07 | Solar and battery analytics | R3 |
| FR-05.08 | Water and gas monitoring | R3 |
| FR-05.09 | Status and alerts | R1 |

### Module 06 — Interactive 3D twin

| ID | Requirement | Release |
| --- | --- | --- |
| FR-06.01 | Interactive building | R0 |
| FR-06.02 | Campus navigation | R1 |
| FR-06.03 | Building selection | R1 |
| FR-06.04 | Floor visualization | R2 |
| FR-06.05 | Room/equipment interaction | R2 |
| FR-06.06 | Measurement overlays | R1 |
| FR-06.07 | Energy/temperature heatmaps | R2 |
| FR-06.08 | Anomaly highlighting | R1 |
| FR-06.09 | Exploded floors/visibility | R1 |
| FR-06.10 | Adaptive quality | R1 |
| FR-06.11 | 2D fallback | R1 |

### Module 07 — Forecasting

| ID | Requirement | Release |
| --- | --- | --- |
| FR-07.01 | Statistical baselines | R0 |
| FR-07.02 | XGBoost | R0 |
| FR-07.03 | Next-hour forecast | R1 |
| FR-07.04 | Next-24-hour forecast | R1 |
| FR-07.05 | Weather/time features | R1 |
| FR-07.06 | Prediction intervals | R2 |
| FR-07.07 | Weekly/monthly forecasts | R3 |
| FR-07.08 | Deep learning experiments | R3 |
| FR-07.09 | Evaluation/versioning | R1 |

### Module 08 — Anomaly detection

| ID | Requirement | Release |
| --- | --- | --- |
| FR-08.01 | Statistical methods | R0 |
| FR-08.02 | Forecast residuals | R0 |
| FR-08.03 | Isolation Forest | R2 |
| FR-08.04 | Severity classification | R1 |
| ID | Requirement | Release |
| FR-08.05 | Missing/stale/invalid detection | R1 |
| FR-08.06 | Asset association | R1 |
| FR-08.07 | Incident creation | R1 |
| FR-08.08 | False-positive and accuracy evaluation | R2 |

### Module 09 — Fault-tolerant intelligence

| ID | Requirement | Release |
| --- | --- | --- |
| FR-09.01 | Detect incomplete data | R1 |
| FR-09.02 | Basic recovery | R1 |
| FR-09.03 | Adaptive imputation | R2 |
| FR-09.04 | Uncertainty estimation | R2 |
| FR-09.05 | Reliability indicators | R1 |
| FR-09.06 | Restrict unreliable recommendations | R2 |
| FR-09.07 | Missing-data experiments | R2 |
| FR-09.08 | Preserve original/imputed provenance | R1 |

### Module 10 — Building simulation

| ID | Requirement | Release |
| --- | --- | --- |
| FR-10.01 | Basic mathematical model | R0 |
| FR-10.02 | Equipment scheduling | R1 |
| FR-10.03 | Baseline comparison | R1 |
| FR-10.04 | Thermal RC model | R2 |
| FR-10.05 | HVAC setpoints | R2 |
| FR-10.06 | BOPTEST integration | R2 |
| FR-10.07 | Comfort/operational constraints | R2 |
| FR-10.08 | Save/reproduce scenarios | R1 |
| FR-10.09 | Optional EnergyPlus | R3 |
| FR-10.10 | Asynchronous jobs | R1 |

### Module 11 — Optimization

| ID | Requirement | Release |
| --- | --- | --- |
| FR-11.01 | Candidate search | R1 |
| FR-11.02 | Energy/cost evaluation | R1 |
| FR-11.03 | Reject infeasible strategies | R1 |
| FR-11.04 | Comfort | R2 |
| FR-11.05 | Equipment constraints | R2 |
| FR-11.06 | Uncertainty | R2 |
| FR-11.07 | SciPy/OR-Tools | R2 |
| FR-11.08 | Baseline comparison | R2 |
| FR-11.09 | Progressive MPC | R3 |
| FR-11.10 | Multi-resource optimization | R3 |

### Module 12 — Agentic AI

| ID | Requirement | Release |
| --- | --- | --- |
| FR-12.01 | Natural language queries | R1 |
| FR-12.02 | Authorized building data | R1 |
| FR-12.03 | Forecast/analytics tools | R1 |
| FR-12.04 | Anomaly investigation | R2 |
| FR-12.05 | Authorized simulations | R2 |
| FR-12.06 | Explain recommendations | R1 |
| FR-12.07 | Stateful workflows | R2 |
| FR-12.08 | Provider-independent LLM | R1 |
| FR-12.09 | Progressive LangGraph | R2 |
| FR-12.10 | Optional MCP | R3 |
| FR-12.11 | Streaming | R1 |
| FR-12.12 | Evidence-backed explanations | R1 |

### Module 13 — Autonomous operations

| ID | Requirement | Release |
| --- | --- | --- |
| FR-13.01 | Advisory mode | R1 |
| FR-13.02 | Human-approved simulation | R1 |
| ID | Requirement | Release |
| FR-13.03 | Bounded autonomous simulation | R2 |
| FR-13.04 | Deterministic policies | R1 |
| FR-13.05 | Constraint enforcement | R1 |
| FR-13.06 | Emergency stop | R2 |
| FR-13.07 | Execution limits | R2 |
| FR-13.08 | Idempotency | R1 |
| FR-13.09 | Execution history/audit | R1 |
| FR-13.10 | Outcome evaluation | R2 |

### Module 14 — Incidents and maintenance

| ID | Requirement | Release |
| --- | --- | --- |
| FR-14.01 | Automatic/manual creation | R1 |
| FR-14.02 | Severity and priority | R1 |
| FR-14.03 | Assignment | R1 |
| FR-14.04 | Acknowledge/investigate/resolve | R1 |
| FR-14.05 | Maintenance history | R2 |
| FR-14.06 | Comments/evidence | R2 |
| FR-14.07 | In-app notifications | R1 |
| FR-14.08 | Email notifications | R2 |
| FR-14.09 | Full lifecycle/escalation | R2 |

### Module 15 — Reporting and audit

| ID | Requirement | Release |
| --- | --- | --- |
| FR-15.01 | Energy reports | R1 |
| FR-15.02 | Forecast/anomaly reports | R1 |
| FR-15.03 | Scenario comparisons | R1 |
| FR-15.04 | CSV exports | R1 |
| FR-15.05 | PDF exports | R2 |
| FR-15.06 | ML benchmark dashboard | R2 |
| FR-15.07 | Optimization reports | R2 |
| ID | Requirement | Release |
| FR-15.08 | Security/operational audit | R1 |
| FR-15.09 | Data quality reports | R2 |

### Module 16 — Recruiter demo

| ID | Requirement | Release |
| --- | --- | --- |
| FR-16.01 | Isolated guest workspace | R1 |
| FR-16.02 | Preconfigured campus | R1 |
| FR-16.03 | Guided anomaly investigation | R1 |
| FR-16.04 | Scenario comparison | R1 |
| FR-16.05 | AI-assisted execution demo | R2 |
| FR-16.06 | Reset/expiry | R1 |
| FR-16.07 | Tenant isolation | R1 |
| FR-16.08 | Real/simulated labels | R1 |

## 07 Data engineering

| Source | Purpose |
| --- | --- |
| BDG2 | Historical energy, forecasts and missing-data tests; github.com/buds-lab/building-data-genome-project-2 |
| BOPTEST | Virtual building control experiments; github.com/ibpsa/project1-boptest |
| Synthetic IoT | Controlled failures, equipment states and sensor scenarios |
| ASHRAE | Supplementary forecasting; kaggle.com/c/ashrae-energy-prediction |

Validate schema, timestamps, units and asset IDs; normalize timezones; deduplicate; detect

invalid/missing readings; preserve provenance; store, aggregate, generate features and publish

authorized updates. Distinguish historical observed, replay, synthetic, simulated, imputed, predicted

and optional physical live data. Never label replay as physical live. BDG2 and BOPTEST buildings are

separate contexts unless calibration is demonstrated.

Proposed configurable retention: high-frequency raw 30 days; hourly aggregates 2 years; daily

long-term; audit at least 90 days; incidents configurable; simulations until archived/deleted; guest

expiry; versioned benchmark datasets.

## 08 AI and machine learning

Forecasting: persistence, seasonal naive, historical averages and regression baselines; XGBoost

candidate; next hour and 24 hours initially, weekly/monthly and deep learning later. Weather and

temporal features, SHAP, prediction intervals, model versioning. Choose model by measured accuracy

and efficiency.

Anomaly detection: statistical methods, residuals and Isolation Forest; record asset, time, severity,

evidence and detector. Anomaly does not prove equipment fault. Imputation: compare forward fill,

interpolation, seasonal and model-based methods; estimate uncertainty; abstain when reliability is

inadequate.

| Capability | Metrics |
| --- | --- |
| Forecast | MAE, RMSE, normalized error |
| Anomaly | Precision, recall, F1, false-positive rate |
| Imputation | MAE/RMSE on masked observations |
| Intervals | Coverage and width |
| Optimization | Simulated energy, cost, violations |
| Efficiency | Latency and memory |
| Robustness | Degradation under missing data |

Chronological train/validation/test splits; prevent future leakage and test-set tuning. Test 10%, 30%,

50% missing data and contiguous outages. No claimed improvements until measured.

## 09 Digital twin and 3D

Mandatory interactive 3D: campus navigation, building selection, floor/room/equipment views, live or

replay overlays, energy/temperature heatmaps, incident highlighting and exploded floors. Use React

Three Fiber, Three.js and Drei; JSON operational models, GLTF/GLB and progressive IFC imports.

Custom editor supports geometry, floors, rooms, equipment placement, sensor mapping, uploads and

persistence; not full CAD. Optimize geometry, LOD, lazy loading, instancing, compression and

resource disposal; adaptive quality and accessible 2D fallback.

## 10 Simulation and optimization

Simulation progresses from mathematical energy calculations to thermal RC and BOPTEST; optional

EnergyPlus. Support schedules, operating hours, HVAC setpoints, baseline comparisons,

reproducibility and asynchronous jobs. Optimize energy and tariff cost while respecting comfort,

equipment constraints and uncertainty. Candidate search first, SciPy/OR-Tools next, progressive MPC

and multi-resource scheduling later.

| Illustrative scenario | Energy | Cost | Comfort violations |
| --- | --- | --- | --- |
| Current | 1000 kWh | ₹9,000 | 0 h |
| Balanced | 890 kWh | ₹8,010 | 0 h |
| Aggressive | 750 kWh | ₹6,750 | 4 h — reject |

Fictional example only; not measured savings. Reject infeasible strategies even if cheaper.

## 11 Agentic AI

Provider-independent tool calling; progressive LangGraph stateful orchestration; optional MCP. LLM

interprets requests and explains evidence; deterministic services calculate, authorize and execute.

Tools: building/sensor data, forecasts, anomaly investigation, simulation, optimization, incident

updates, approval requests, simulated execution and reporting. Stream responses and progress.

Enforce tool permissions, policies, limits, audit, idempotency and emergency stop; no physical control.

## 12 UI/UX

Premium industrial SaaS, desktop-first responsive web, light/dark themes, custom design system,

accessible controls, keyboard navigation, loading/empty/error/success states, consistent units and

genuine data. Optional PWA later. Provisional colors: dark #0B1120, surface #141E2E, light #F1F5F9,

teal #14B8A6, blue #3B82F6, green #22C55E, amber #F59E0B, red #EF4444, neutral #94A3B8.

Screens: landing, authentication, onboarding, control centre, campus explorer, 3D workspace, building

editor, energy analytics, forecasts, anomalies, sensor health, simulation lab, optimization, AI assistant,

automation, incidents, reports, administration, settings and guest workspace.

UI competition: GPT-6.2, GPT-6.3 and Opus 5.5 if available; identical brief for control centre, 3D

workspace and scenario comparison. Evaluate rendered results.

| Criterion | Weight |
| --- | --- |
| Visual quality | 20% |
| Information hierarchy | 15% |
| Consistency | 15% |
| Usability | 15% |
| 3D integration | 10% |
| Responsive behavior | 10% |
| Maintainability | 10% |
| Accessibility | 5% |

## 13 Non-functional requirements

### Performance

| ID | Target / requirement |
| --- | --- |
| NFR-01 | API p95 <500 ms |
| NFR-02 | Dashboard load <3 s |
| NFR-03 | Sensor updates <2 s |
| NFR-04 | Pretrained inference <2 s |
| NFR-05 | Basic scenario <3 s |
| NFR-06 | Complex simulations asynchronous |
| NFR-07 | AI streaming |
| NFR-08 | Standard 3D scene ≥30 FPS |
| NFR-09 | Standard model load <5 s |

### Scalability

| ID | Target / requirement |
| --- | --- |
| NFR-10 | 10 organizations |
| NFR-11 | 10 buildings per organization |
| NFR-12 | 25 concurrent active users |
| NFR-13 | 1,000 virtual sensors |
| NFR-14 | 5 million historical measurements |
| NFR-15 | 100 ingestion events/sec |

### Reliability

| ID | Target / requirement |
| --- | --- |
| NFR-16 | LLM failure degradation |
| NFR-17 | Forecast fallback |
| NFR-18 | Stale/disconnected sensor detection |
| NFR-19 | SSE reconnect and missed-event recovery |
| NFR-20 | Bounded retries/timeouts |
| NFR-21 | Background job recovery |
| NFR-22 | Idempotency |
| ID | Target / requirement |
| NFR-23 | Safe database failure |
| NFR-24 | Simulation failure reporting |
| NFR-25 | 2D fallback |

### Maintainability

| ID | Target / requirement |
| --- | --- |
| NFR-26 | Modular monolith |
| NFR-27 | Background workers |
| NFR-28 | Structured logs/request IDs |
| NFR-29 | Health checks |
| NFR-30 | Metrics |
| NFR-31 | AI/simulation tracing |
| NFR-32 | Model versioning/monitoring |
| NFR-33 | Migrations |
| NFR-34 | Reproducible local setup |
| NFR-35 | Central configuration |

### Quality

| ID | Target / requirement |
| --- | --- |
| NFR-36 | Unit/integration tests |
| NFR-37 | E2E tests |
| NFR-38 | Security tests |
| NFR-39 | ML/fault tests |
| NFR-40 | Load tests |
| NFR-41 | 80% critical backend coverage target |
| NFR-42 | WCAG 2.2 AA design target |
| NFR-43 | Responsive light/dark UI |
| NFR-44 | Tested commits and CI |

Targets are provisional; document reference hardware, workloads and measurement methodology.

## 14 Security

| ID | Requirement |
| --- | --- |
| SEC-01 | Managed authentication |
| SEC-02 | Backend identity verification |
| SEC-03 | Membership validation |
| SEC-04 | Tenant isolation |
| SEC-05 | Resource scopes |
| SEC-06 | Custom permissions |
| SEC-07 | Database protection/RLS |
| SEC-08 | Schema validation |
| SEC-09 | SQL injection prevention |
| SEC-10 | XSS prevention |
| SEC-11 | Rate limits |
| SEC-12 | Secure sessions |
| SEC-13 | Secrets |
| SEC-14 | Secure uploads |
| SEC-15 | BIM/3D processing limits |
| SEC-16 | Dependency checks |
| SEC-17 | Audit logs |
| SEC-18 | Prompt-injection resistance |
| SEC-19 | AI tool permissions |
| SEC-20 | Deterministic policies |
| SEC-21 | Agent step/time limits |
| SEC-22 | Token/API budgets |
| SEC-23 | Human approval |
| SEC-24 | Emergency stop |
| SEC-25 | Guest isolation |
| SEC-26 | Sensitive data minimization |
| SEC-27 | Unauthorized action rejection |
| SEC-28 | Duplicate execution prevention |

OWASP-aligned practices; prove security through tests, not library selection.

## 15 Technology baseline

| Layer | Approved planning baseline |
| --- | --- |
| Frontend | React, TypeScript, Tailwind, Radix/shadcn, Lucide, ECharts or Recharts, TanStack Query/Table, React Hook Form, Zod, Motion |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, PostgreSQL, proposed Supabase Auth, object storage; optional Redis/TimescaleDB |
| ML/simulation | Pandas, NumPy, scikit-learn, XGBoost, SHAP, SciPy, OR-Tools, BOPTEST, optional EnergyPlus |
| Agent | Provider-independent LLM, progressive LangGraph, optional MCP |
| 3D/communication | Three.js, R3F, Drei, GLTF/GLB, IFC, REST, SSE, MQTT, WebSockets where needed |
| DevOps/testing | Git, GitHub, Docker Compose, GitHub Actions, Pytest, Vitest, Playwright, Locust, progressive ZAP, optional OpenTelemetry/Prometheus/Grafana |

Exact versions and alternatives resolved in Phase 2. Development/testing/production-demo

environments; staging progressively.

## 16 Requirements traceability

| Requirement group | Rounds | Releases | Test |
| --- | --- | --- | --- |
| FR-01.* Organization management | 1,2,5 | R1, R2 | AT-01 |
| FR-02.* Authentication and authorization | 2,5 | R1, R2, R3 | AT-02 |
| FR-03.* Asset management | 2,3,4 | R1, R2, R3 | AT-03 |
| FR-04.* Data ingestion and IoT | 1,4,5 | R0, R1, R2 | AT-04 |
| FR-05.* Energy control centre | 1,3,6 | R0, R1, R3 | AT-05 |
| FR-06.* Interactive 3D twin | 1,3,4,5 | R0, R1, R2 | AT-06 |
| FR-07.* Forecasting | 3,4 | R0, R1, R2, R3 | AT-07 |
| FR-08.* Anomaly detection | 4 | R0, R1, R2 | AT-08 |
| FR-09.* Fault-tolerant intelligence | 1,4 | R1, R2 | AT-09 |
| FR-10.* Building simulation | 3,4 | R0, R1, R2, R3 | AT-10 |
| FR-11.* Optimization | 1,3,4 | R1, R2, R3 | AT-11 |
| FR-12.* Agentic AI | 3,4 | R1, R2, R3 | AT-12 |
| FR-13.* Autonomous operations | 1–5 | R1, R2 | AT-13 |
| FR-14.* Incidents and maintenance | 2,3 | R1, R2 | AT-14 |
| FR-15.* Reporting and audit | 3–5 | R1, R2 | AT-15 |
| FR-16.* Recruiter demo | 2,6 | R1, R2 | AT-16 |
| NFR-01–09 | 5 | R0–R2 | AT-17 |
| NFR-10–15 | 5 | R2 | AT-18 |
| NFR-16–25 | 5 | R1–R2 | AT-19 |
| NFR-26–35 | 5 | R1–R2 | AT-20 |
| NFR-36–44 | 5,6 | All | AT-21 |
| SEC-01–28 | 2,5 | R1–R3 | AT-22 |
| UX | 3,5,6 | All | AT-23 |
| Ownership | 6 | All | AT-24 |
| Documentation | 5,6 | All | AT-25 |
| Deployment deferral | 5,6 | All | AT-26 |

All status: approved, not implemented. Individual executable test IDs and evidence links are to be

added during implementation.

## 17 Release roadmap

| Release | Scope | Cumulative effort |
| --- | --- | --- |

| R0 | BDG2 subset, validated ingestion, baseline/XGBoost, one interactive building, dashboard, residual anomaly and basic scheduling |
| --- | --- |

20–35 h

| R1 | Full-stack core, multi-tenancy, six roles, asset hierarchy, 3D campus, replay, forecasts, anomalies, basic recovery, scenarios, approval, incidents, audit, guest demo |
| --- | --- |

120–180 h

| R2 | Adaptive imputation, SHAP/intervals, RC/BOPTEST, optimization, custom permissions, complete incidents, all modes, stateful agent, PDF/benchmarks, room/equipment 3D |
| --- | --- |

250–400 h

| R3 | Editor/BIM, solar/battery/water/gas, longer forecasts, MPC, optional MCP/PWA/MFA and deep learning |
| --- | --- |

450–700+ h

Estimates are rough and may be substantially exceeded. At 15 hours/week, full scope is roughly

30–47+ weeks. Early demonstrable milestones take priority over fixed deadlines.

## 18 Development methodology

Primary model allocation: GPT-6.3 frontend/UI/3D/ML/simulation; Opus 5.5

architecture/backend/database/agent; reciprocal review. GPT-6.2 routine work; ChatGPT interview

prep. Both independently review security. Availability and UI competition must be verified; allocation

is provisional.

Cycle: define → understand → plan → implement feature branch → independent review →

automated/manual tests → ownership assessment → commit/push/merge → document. Private GitHub;

conventional commits; stable main; no secrets or large raw data; separate branches/worktrees for

parallel AI editing; CI.

Proposed repository: AGENTS.md, CLAUDE.md, README.md, .gitignore, .env.example,

.github/workflows, frontend, backend, ml, simulation, infrastructure, tests, scripts, docs/{requirement

s,architecture,design-system,decisions,api,datasets,benchmarks,development-log,interview-preparati

on}.

Local-first; defer hosting, domain and production infrastructure decisions. Maintain dependency locks,

migrations, reproducible configuration, Docker and build validation.

## 19 Testing and acceptance

| Test group | Acceptance |
| --- | --- |
| AT-01 | Organization isolation and memberships |
| AT-02 | Authentication, invitations and permission enforcement |
| AT-03 | Valid persistent asset hierarchy |
| AT-04 | Valid ingestion; duplicates/invalid handled |
| AT-05 | Dashboard matches authorized stored data |
| AT-06 | 3D assets linked to operational data |
| AT-07 | Chronological forecasting baselines |
| AT-08 | Documented anomaly evaluation |
| AT-09 | Measured imputation and uncertainty |
| AT-10 | Reproducible simulation |
| AT-11 | Reject infeasible strategies |
| AT-12 | Authorized evidence-backed agent tools |
| AT-13 | Three modes enforce policy |
| AT-14 | Complete supported incident lifecycle |
| AT-15 | Reports/exports match data |
| AT-16 | Guest isolation |
| AT-17 | Documented performance tests |
| AT-18 | Reproducible load tests |
| AT-19 | Failure/recovery tests |
| AT-20 | Setup/migrations/logging/observability |
| AT-21 | Quality checks and critical-path tests |
| AT-22 | Security and unauthorized-action tests |
| AT-23 | UI/UX and accessibility checks |
| AT-24 | Independent developer ownership |
| AT-25 | Technical documentation complete |
| AT-26 | Reproducible local setup without cloud deployment |

### Critical security cases

Deny cross-tenant access, viewer mutations, unauthorized approvals, prohibited agent tools, prompt

injection overrides and constraint violations. Emergency stop prevents further affected execution;

duplicate requests have no duplicate side effects; guest cannot cross tenants; invalid 3D uploads

rejected or quarantined.

### Ownership and release gates

Explain purpose, architecture, data flow, source code, technology choices, complexity, alternatives,

security, failure handling, benchmarks and limitations. Demonstrate actual outputs, independently

debug and reimplement core algorithm, answer unexpected questions. Release requires implemented

scope, passing critical tests, reproducible benchmarks, documented limitations, working demo and

GitHub commits. Failed targets must be reported or formally revised.

## 20 Risks and constraints

| Risk | Mitigation |
| --- | --- |
| Excess scope / AI dependency | Vertical releases, freeze, independent exercises |
| Missing granular data / dataset mismatch | Label synthetic data; separate simulator contexts |
| Invalid simulation / BOPTEST resources | Document assumptions and test locally early |
| Tenant leaks / unsafe AI | Isolation tests, deterministic simulation-only policies |
| 3D performance | Lightweight assets and adaptive quality |
| LLM failure / model disagreement | Provider abstraction, shared specs, cross-review |
| Poor UI / merge conflicts | UI competition, design system, isolated branches |
| Hosting / placement interruptions | Defer hosting; early demo milestones |
| Unsupported novelty | Evidence-based positioning |

Feasibility gates: inspect data and licenses, test laptop simulation/3D, verify authentication/local

infrastructure, validate budget and model availability. Replace infeasible technologies through change

control.

## 21 Documentation

| ID | Deliverable |
| --- | --- |
| DOC-01 | SRS |
| DOC-02 | RTM |
| DOC-03 | Feature roadmap |
| DOC-04 | High-level design |
| DOC-05 | Low-level design |
| DOC-06 | Architecture diagrams |
| DOC-07 | ER diagrams |
| DOC-08 | Database schema |
| DOC-09 | API documentation |
| DOC-10 | Architecture decision records |
| DOC-11 | UI design system |
| DOC-12 | Dataset documentation |
| DOC-13 | ML model documentation |
| DOC-14 | Model evaluation |
| DOC-15 | Simulation equations/assumptions |
| DOC-16 | Optimization documentation |
| DOC-17 | Agent/tools documentation |
| DOC-18 | Security/threat model |
| DOC-19 | Automated testing reports |
| DOC-20 | Performance benchmarks |
| DOC-21 | Local installation guide |
| DOC-22 | Deployment guide when required |
| DOC-23 | Development/change logs |
| DOC-24 | Recruiter demo guide |
| DOC-25 | Interview handbook |
| DOC-26 | Resume description based on implemented features |

Maintain documentation alongside development.

## 22 Scope freeze and completion

All six rounds form the frozen v1.0 baseline. Advanced features remain in the roadmap. Any significant

addition or replacement requires a change ID, description, rationale, affected requirement IDs,

technical/effort/risk/release impact and approved/rejected/deferred decision.

### Phase 1 completion

Requirements confirmed; 16 modules, six human roles plus restricted AI identity, three operating

modes, four releases, five USP pillars and 26 acceptance groups. No repository or code has been

created. Phase 2 has not started.

### Outstanding validations and consolidation notes

Dataset licensing and suitability, BOPTEST/BIM and laptop performance, UI model comparison,

numerical targets, effort estimates and customer benefits remain unverified. Role naming discrepancy

is explicitly retained for resolution. The user requested all roles, custom permissions and complete

incidents from the beginning; the later approved phased roadmap places advanced

permission/incident features in R2. This is a sequencing decision, not deletion of scope. Exact library

versions, schemas, APIs and permission identifiers remain Phase 2 decisions. This PDF is a

consolidated static specification, not a verbatim transcript; interactive examples and visual references

are represented in text.

### Next phase (not started)

Technical architecture and system design: feasibility, architecture, database, APIs, technology

selection, UI competition, repository initialization and shared Codex/Claude instructions. Subsequent

phases: data/ML; full-stack; 3D/virtual sensors; decision engine; agentic AI;

testing/benchmarking/deployment readiness; resume/interview preparation.

