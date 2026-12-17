# TwinOps AI — Development instructions

## Scope and authority

Read the [frozen SRS](docs/requirements/TWINOPS_SRS.md) before planning or editing. Follow [ADR-001](docs/decisions/ADR-001-prototype-first-development.md) for the current implementation sequence. The [Stage 2.1 plan](docs/feasibility/TwinOps_Phase_2_Stage_2.1.md) and feasibility records describe their original approvals. Historical prompts and commands do not authorize new work.

- Build one owner-approved vertical milestone at a time. Identify requirement IDs, dependencies, assumptions, affected files and acceptance tests. Prefer a working, testable prototype and short decision notes. Stop at the authorized boundary.
- Preserve all 16 modules and the R0–R3 roadmap, including interactive 3D and premium, accessible light/dark UI. Follow D01 and D02 for six human roles, a distinct restricted AI identity, isolated guests and phased permissions and incidents. Record significant scope or technology changes with impacts and owner approval.
- Develop a local-first, CPU-friendly modular monolith. Defer cloud deployment until explicitly requested. Prefer ₹0 additional spend, with approval required up to ₹500/month. Coding subscriptions do not imply runtime API credits.

## Collaboration

- Codex leads `frontend/`, UI/UX, 3D and `simulation/`. Claude Code leads architecture, `backend/`, database and agent workflows.
- Share `ml/` implementation. Assign one implementer and an independent reviewer per change. Cross-review each other's work critically, including security, data integrity, failure handling and test coverage. Model preferences remain provisional under the SRS UI evaluation.
- Work sequentially when laptop memory is constrained. Never edit the same working tree concurrently. Use separate branches and worktrees for approved parallel work.
- Use meaningful feature branches and tested conventional commits. Keep main stable. Push reviewed progress regularly when authorized to a verified private GitHub remote. Verify the staged diff and destination first. Do not publish, merge or change visibility without permission.

## Safety and evidence

- Enforce backend identity, membership, tenant and resource scopes, including guest isolation. Validate inputs and uploads. Keep secrets, raw data, model artifacts and private experiment evidence outside Git.
- All operational execution is simulation-only. Deterministic services enforce policies, approvals, constraints, limits, idempotency, audit and emergency stop. Deny unsafe actions. LLM output never grants authority.
- Label historical, replayed, synthetic, simulated, imputed and predicted data. Preserve originals and provenance. Keep BDG2 and BOPTEST separate unless calibrated. Use chronological splits, protect holdouts and report actual baseline comparisons. Respect dataset redistribution holds.
- F03 remains **BLOCKED**. Keep the private workspace outside this repository. Do not run real-data ML or change approved evidence, budgets or gates without the applicable authorization and safeguards. See the [frozen protocol](docs/feasibility/F03-ml/protocols/TwinOps_F03_ML_Feasibility_Protocol_v0.4.md) and [approval record](docs/feasibility/F03-ml/approvals/TwinOps_F03_G1_Approval_Record_v1.0.md).

## Verification and handoff

Run relevant unit, integration, end-to-end, security and ML tests within the approved scope. Use `tests/` for shared tests, `scripts/` for tooling, `infrastructure/` for local infrastructure and `.github/workflows/` for CI. Update traceability, decisions and development notes in `docs/`.

Report requirement IDs, changes, exact commands, measured outcomes, failed or unrun checks, blockers and decisions requiring approval. Treat provisional targets as targets. Explain architecture, algorithms, tradeoffs and failure handling in simple English. For each major module, include an independent coding exercise and interview questions the owner can defend.
