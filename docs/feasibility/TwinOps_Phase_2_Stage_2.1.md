# TwinOps AI | Phase 2.1

Feasibility validation and architecture planning — v0.1 | 13 December 2026

Status: IN PROGRESS. Phase 1 SRS v1.0 remains frozen. This is a validation plan, not a completed feasibility report. Phase 2 is authorized; the older phase-status statements in AGENTS.md and CLAUDE.md are superseded only for planning and approved isolated experiments. No production application implementation or cloud deployment is authorized.

## 1. Baseline and architecture hypothesis

Retain all 16 modules, four releases, mandatory interactive 3D, premium accessible light/dark UI, local-first development, private GitHub, and simulation-only execution. Additional operating spend is zero preferred, up to INR 500/month only with approval. Use CPU-friendly workloads.

Proposed architecture: React/TypeScript and React Three Fiber browser client -> FastAPI modular monolith -> PostgreSQL and object storage. REST handles commands and queries; SSE delivers authorized updates; MQTT feeds validated virtual sensor ingestion. Background workers handle long jobs; ML, simulation and optimization remain explicit modules. The LLM uses scoped tools through deterministic authorization and execution policies. Redis and additional services are conditional, not prerequisites. This is a hypothesis, not final system design.

## 2. Feasibility gates

- F01 | Environment: record OS, CPU, RAM, available disk, GPU, Python, Node, Git and Docker/WSL availability. Evidence: command output. No installation yet.
- F02 | Data (FR-04, FR-07–09): inspect a small BDG2 subset, schema, units, missingness, timestamps, licensing and chronological splits. Check ASHRAE overlap. Pass: documented usable subset and leakage-safe baseline plan.
- F03 | ML: run seasonal naive and XGBoost on a bounded subset; record MAE, RMSE, runtime and peak memory. Pass: reproducible CPU experiment; no requirement that XGBoost wins.
- F04 | 3D (FR-06, NFR-08–09): isolated lightweight building scene with asset selection; measure FPS and loading on reference laptop. Target 30 FPS and load under 5 seconds under documented conditions. No final UI yet.
- F05 | Simulation (FR-10–11): verify BOPTEST setup requirements, run one virtual case if feasible, record resource use and comfort/energy outputs; validate basic schedule math separately. Keep BDG2 and BOPTEST contexts separate. If blocked, retain RC model pathway and record blocker; do not claim BOPTEST integration.
- F06 | Local infrastructure (FR-01–04, NFR-26–35): verify local PostgreSQL/auth options, worker execution, SSE and MQTT compatibility. Demonstrate tenant-scoped access in a later isolated spike. No cloud deployment.
- F07 | AI (FR-12–13, SEC-18–28): verify available runtime provider/quota separately from coding subscriptions. Test a mock tool contract and deterministic deny/allow logic before live API use. No physical control.
- F08 | BIM: inspect IFC/GLB tooling, licensing, sample file size and memory requirements; advanced import remains R3. No CAD implementation.

Each gate records PASS, FAIL, BLOCKED or NOT RUN, commands, environment, measured results, limitations and decision. All gates currently NOT RUN. Failed gates trigger a documented alternative or approved change, not silent scope deletion.

## 3. First action: read-only Windows environment inventory

Open the VS Code PowerShell terminal. Run these commands and return the output. Missing commands are acceptable. Do not install anything yet. Redact usernames, private paths or device identifiers if present.

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select-Object @{N='RAM_GB';E={[math]::Round($_.TotalPhysicalMemory/1GB,1)}}
Get-CimInstance Win32_VideoController | Select-Object Name
Get-PSDrive -PSProvider FileSystem | Select-Object Name,@{N='Free_GB';E={[math]::Round($_.Free/1GB,1)}}
python --version
node --version
npm --version
git --version
docker --version
wsl --status
```

Also report whether the TwinOps folder is created, the three Phase 1 Markdown files are present, and Codex and Claude Code are available in VS Code. Do not share credentials or API keys.

## 4. Agent collaboration

Codex leads environment inventory review, data/ML and 3D feasibility planning. Claude Code independently reviews architecture, simulation dependencies, local infrastructure and security risks. Both use the same SRS and this plan. Model assignments are provisional pending availability and UI competition. No concurrent edits to the same working tree.

Initial prompt for either agent: Read TWINOPS_SRS.md, your instruction file, and TwinOps_Phase_2_Stage_2.1.md. Phase 2.1 planning is authorized. Review feasibility gates and the environment inventory. Report requirement IDs, evidence, blockers, assumptions and the smallest next experiment. Do not install dependencies, scaffold the app, edit files, commit, push or deploy. Wait for approval.

## 5. Decisions requiring confirmation

D01: The SRS records six human roles plus a restricted AI identity; Round 2 originally counted the AI identity among six roles instead of an energy analyst. Recommend retaining the consolidated six human roles plus AI service identity and isolated guest. Confirm before permission design.

D02: Earlier requests for complete permissions and incidents from the beginning conflict with the later approved phased roadmap. Recommend following the latest R1 core / R2 advanced sequencing, while designing extensible foundations in R1.

D03: Local hardware, dataset contents/licenses, simulator compatibility, model availability and runtime API costs remain unverified. Exact library versions and performance claims are deferred until evidence is collected.

## 6. Exit criteria and next stage

Complete the environment inventory first, then approve and run bounded experiments in dependency order. Record evidence and resolve blockers; advanced gates may be conditionally deferred with explicit rationale and owner approval. Produce the final feasibility report in matching PDF and Markdown versions before finalizing the technology stack. Do not start Phase 3 or full application development.
