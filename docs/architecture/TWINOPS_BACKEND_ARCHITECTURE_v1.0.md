# TwinOps AI | Backend Architecture Specification

**Version 1.0 · R0.1B.1 · 18 December 2026**

**Status: OWNER APPROVED - FROZEN PLANNING BASELINE**

Private development | Educational institutions | Local-first | Synthetic prototype

| Document control | Baseline |
| --- | --- |
| Owner | Saiteja Garlapati |
| Scope | R0.1B backend foundation: architecture, data, API, security, implementation and acceptance |
| Authority | Owner decisions, Rounds 1-5 (78 decisions) |
| Canonical content | This Markdown; PDF is a synchronized reading edition |
| Product source of truth | Frozen SRS v1.0; all 16 modules retained |
| Starting Git reference | main: 7d131dfa16fa0e70436a6b667a14fcefe94a0e0d (reported R0.1D closure) |
| Execution status | R0.1B.1 planning approved; R0.1B.2 is the first implementation task, not yet run |
| Distribution | Private project; no public publication or deployment; ₹0 incremental spend |

## 01 | Executive decision and release boundary

The approved hybrid frontend is complete for its synthetic scope. This milestone builds the **real local backend beneath that interface**: reproducible database records, tenant-scoped queries, correct energy calculations, documented read-only REST APIs and evidence that the system fails safely.

By R0.1B closure, a developer can start PostgreSQL and FastAPI locally, initialize the schema and deterministic seed, open OpenAPI documentation, query the 12 endpoints, run the test suite and explain the result. The existing frontend remains visually and functionally unchanged until R0.2 explicitly integrates the HTTP service.

| Included in R0.1B | Explicitly deferred |
| --- | --- |
| Modular FastAPI, PostgreSQL 17 candidate, synchronous SQLAlchemy | Microservices, Redis, task queues, TimescaleDB, cloud |
| Organizations, campuses, buildings, meters and tenant isolation | Registration, OAuth, full six-role RBAC, custom permissions, sessions |
| Synthetic electricity and demand, provenance, alerts, flat tariff | BDG2 ingestion/training, real telemetry, MQTT/SSE, other resources |
| Versioned read APIs and synthetic geometry manifest | Real/connected 3D (R0.4), BIM, floor/room/equipment models |
| Test harness, migrations, backup/restore, local benchmarks | ML, optimization, simulation, AI agent, autonomous actions |
| OpenAPI contract and TypeScript contract verification | Live frontend service, CSV changes, frontend P2/P3 fixes (R0.2) |

**Current status:** F01 PASS (environment inventory); F02 PASS (bounded dataset feasibility); F03 BLOCKED (prior interpreter containment), not an ML result. F03 is a separate feasibility track: neither backend runtime setup nor a successful API test resolves it. R0.1D frontend acceptance reported 42/42 automated tests and private baseline verification; neither has been rerun in this planning task.

The final six human roles are retained from the SRS: platform administrator, organization administrator, facility manager, energy analyst, maintenance technician and viewer. AI and guest identities are separate. Only local read capabilities are implemented now. No physical equipment control, public demo or claim of production-ready authentication.

**Reading guide:** sections 02-09 define the design; 10-12 cover implementation and acceptance; 13-17 record all owner decisions; 18 provides the first Claude Code prompt; 19 contains references and freeze controls.

## 02 | Architecture and runtime

The modular monolith has one deployable API process, with domain boundaries rather than separate services. Infrastructure is deliberately small for the 16 GiB, CPU-only development laptop.

```text
Accepted React frontend (demo mode, port 5173)
             |   HTTP integration in R0.2 only
             v
FastAPI /api/v1 (127.0.0.1:8000)
  routes -> identity / capability -> service -> repository
              |                     |
       validation / errors     request transaction
                                    v
              PostgreSQL (Docker, 127.0.0.1:5432)
                  roles + RLS + constraints
```

| Layer | Selected direction |
| --- | --- |
| Language | Conventional Windows x64 CPython 3.11, not Store alias; separate backend venv |
| API | FastAPI, Pydantic v2 / Settings, Uvicorn, one worker |
| Database | PostgreSQL 17 major-line candidate with maintained patched image; exact tag/digest recorded at setup |
| Persistence | SQLAlchemy 2 synchronous sessions, Psycopg 3, Alembic migrations |
| Quality | pytest, httpx, coverage tooling, Ruff; tzdata where needed for Windows IANA zones |
| Dependencies | pyproject.toml plus pinned reproducible runtime/dev lock(s), hashes where supported; pip check, provenance and vulnerability review |
| Infrastructure | Native host API, one PostgreSQL container, Compose, separate test database/volume; no runtime AI dependencies |

Python 3.11 is approved, but the upstream 3.11 series moved to source-only security releases after 3.11.9 [R2]. Do not silently adopt the old official Windows installer as a fully patched runtime. Inventory existing conventional builds; establish origin, patch level, security and package compatibility. If no acceptable build exists, propose a verified acquisition or a change request (e.g., a maintained newer conventional CPython) and seek approval before system installation or changing the frozen minor line. Do not reuse the Store/F03 environment, modify global PATH, or imply that this is an F03 retest.

Suggested runtime layout (names may be refined without changing domain boundaries):
```text
backend/
  pyproject.toml, requirements*.lock
  app/{main,config,db,errors,logging,security}/
  app/modules/{organizations,assets,energy,alerts,twin}/
  alembic/                 # introduced in schema stage
  tests/{unit,integration,security}/
infrastructure/compose.backend.yml
docs/{architecture,api,datasets,benchmarks,development-log,interview-preparation}/
```

Routes validate and enforce capabilities; services own business calculations and orchestration; repositories own tenant-scoped SQL; request unit of work owns transaction lifetime. No ORM objects exposed directly in JSON; no SQL in route handlers; no circular domain imports. A small shared kernel contains config, IDs, time, quality and errors. Do not build generic frameworks before needed.

## 03 | Data model: identity, assets and provenance

Separate typed tables, shared schema. UUID domain IDs are server/seed generated; each tenant-owned row carries organization_id. BIGINT generated identity is reserved for readings. All timestamps use UTC instants (TIMESTAMPTZ); campus stores IANA timezone. Every tenant table has a unique (organization_id, id) key (organizations uses id as tenant key); composite foreign keys carry the tenant, not just the target UUID.

```text
organizations 1 -- N campuses 1 -- N buildings 1 -- N meters
      |                  |           |                 |
      |                  |           +-- N alerts      +-- N energy_readings
      |                  +-- N tariffs                     |
      +-- N data_sources 1 -- N ingestion_batches <--------+
                                  +-- optional alert provenance
```

| Table | Columns and rules (besides id and organization_id as applicable) |
| --- | --- |
| organizations | name, slug (unique), status, created_at, updated_at; active/archived |
| campuses | name, code, timezone, status, timestamps; code unique per org; valid IANA zone |
| buildings | campus_id, name, code, building_type, area_m2 and floor_count nullable, status, timestamps; unique code per campus; positive area/count if present |
| meters | building_id, name, external_key, resource, measurement_kind, unit, interval_seconds, aggregation_role, status, timestamps; unique external key per org |
| data_sources | name, source_type, reference (optional), attribution/licence (optional), created_at; source type distinguishes provenance, not sensor quality |
| ingestion_batches | data_source_id, seed/generator_version (nullable for other source types), content_sha256, status, row_count, started_at, completed_at; canonical unique source/version/seed/content identity |

**Keys and invariants:** parent existence, organization equality and hierarchy are enforced in DDL; an alert meter must belong to its stated building (composite FK including building_id or equivalent constrained relationship). No orphan records or destructive cascades. Tenant and hierarchy changes are not exposed via API. Archive status is not an automatic deletion or data erasure operation.

Domain resources in this seed are electricity only. Meter measurements are separate streams: interval energy (kWh, sum) and interval-average demand (kW, time-aware peak/latest). One total stream of each type per building, not multiple additive totals; future submeter streams use explicit non-overlapping aggregation roles. Any future resources, floors, rooms, equipment and geometry persistence need additive reviewed migrations. Versioned synthetic geometry is a backend-owned manifest keyed by campus/building UUIDs, not a tenth business table.

## 04 | Data model: measurements, tariffs and alerts

| Table | Columns and rules |
| --- | --- |
| energy_readings | BIGINT id, organization_id, meter_id, interval_start, interval_end, value NUMERIC(18,6) nullable, quality, ingestion_batch_id, ingested_at; unique (org, meter, interval_start); interval_end > interval_start |
| tariffs | UUID id, organization_id, campus_id, resource, currency, rate NUMERIC(12,6), effective_from, effective_to nullable, created_at; nonnegative rate, valid date range, no overlaps per org/campus/resource |
| alerts | UUID id, organization_id, building_id, meter_id nullable, type, severity, status, title, description, occurred_at, resolved_at nullable, ingestion_batch_id nullable, created_at; valid status/severity and chronology |

Use database constraints for recognized units and measurement roles, finite decimal values, allowable quality states, valid timestamps/status, unique readings and references. Reject NaN/infinities explicitly, not just with nonnegativity. For the hourly prototype, validate interval duration/alignment with stream metadata, prevent overlap even if starts differ, and reject negative electricity consumption/demand (no export stream here). Use non-overlap constraints for tariffs (range exclusion or equivalently enforced and concurrency-tested mechanism). If btree_gist is selected, enable it only in controlled migration. Cross-row invariants that plain CHECK cannot express must be enforced robustly by constraints/triggers or a serialized write path, with negative tests.

Quality values: valid, missing, suspect, invalid (extend only by approved decision). Valid data must have a finite measured value; missing has null; suspect/invalid preserve finite raw values if meaningful but are excluded from metrics. Missing expected rows and explicit null/missing rows are counted separately without double counting. Provenance labels: historical_observed, replayed, synthetic, simulated, imputed, predicted, physical_live; this release returns synthetic only. Geometry is synthetic/illustrative, never surveyed.

Indexes to validate with EXPLAIN: tenant/campus buildings, tenant/building meters; unique tenant/meter/time readings (range scan); tenant/building/time alerts and tenant/time alerts with id tie-breaker; tariff tenant/campus/resource/effective times; indexes for FK lookups. Resist duplicate or blanket indexes. No partitioning or automatic purge in the prototype. A schema migration must prove restrictive deletes and read/write privilege boundaries. Maintain Alembic revision history; no ad-hoc untracked DDL.

## 05 | Seed dataset and data quality

| Item | Frozen prototype scope |
| --- | --- |
| Organizations | Two: demo organization and separate isolation-test organization |
| Demo assets | Two campuses, eight buildings (4 per campus as in accepted fixture shape), 16 hourly streams |
| Main dataset | 60 completed calendar days hourly; 1,440 observations per stream; 23,040 expected rows |
| Isolation dataset | Separate minimal campus/building with two streams, independently seeded; do not mix into demo metrics |
| Snapshot | Fixed synthetic reference through 16 December 2026, Asia/Kolkata; canonical end-exclusive boundary 17 Dec 00:00 IST (16 Dec 18:30 UTC) |
| Seed reproducibility | Versioned generator, fixed seeds, UUID namespace, canonical sorted content hash, deterministic alerts/tariffs/geometry |

The midnight boundary is a design clarification of the frontend's reported 16 Dec 23:59 display: the entire final calendar day is included and 60 days suffice for two complete 30-day windows. Record the semantic/display difference when comparing the accepted frontend. Do not claim exact equivalence to the old fixture without measuring it. If source fixtures establish another required snapshot or shape, report the discrepancy for owner review before changing the boundary.

Use the accepted frontend fixture code as compatibility input where mathematically correct; verify all campus/building/period combinations (2 campuses x 5 selections x 3 periods = 30). No fabricated values; document every intended difference. Build deterministic synthetic missing/invalid scenarios in isolated tests without contaminating the reference seed. Snapshot is fixed, not wall-clock "live"; expose source, generated date/version, snapshot and quality. Do not publish raw external data or alter F02 licensing holds.

Seeder runs only with a seed role and explicit local command. Transactional insert-or-verify semantics: unique batch identity, stable IDs, canonical content hash, equal counts and existing values on rerun. Same input is a no-op; conflicting existing content fails and rolls back, never silently overwrites/deletes. Compare fixture version, row counts by tenant/stream, grid completeness, min/max, units, duplicated timestamps, cross-tenant references, null/invalid/zero counts and geometry coverage. Preserve timestamp provenance. No automatic reseed on app startup. Backup existing prototype before destructive test/migration; tests only in a clearly separate disposable database.

## 06 | Time windows and authoritative calculations

Use half-open intervals [start, end), explicit UTC timestamps and the selected campus timezone. 24h = last 24 elapsed completed hours; 7d/30d = completed campus-local calendar days, not blindly 168/720 hours in DST zones. Previous window abuts current and is constructed by the same rule. Daily bins use local calendar boundaries converted to UTC, with actual duration; hourly bins use elapsed UTC intervals, disambiguate repeated local labels by offset. Reject unsupported timezone/window/period parameters. Prototype campuses use IST. Tests also cover a DST transition and comparison with unequal expected durations.

| Metric | Canonical rule |
| --- | --- |
| Energy | Sum valid total-stream interval kWh over scope/window; sum coincident buildings, never double-count submeter totals |
| Current demand | Coincident sum of valid kW at latest completed hourly interval at snapshot; independent of period, null/partial if scope incomplete; no silently stale substitution |
| Peak demand | Maximum coincident scope demand across complete hourly bins in current window; if incomplete, label an observed lower/partial bound, not a definitive peak |
| Cost | Sum each valid interval kWh x applicable flat rate, with matching currency. No time-varying allocation guess, no missing tariff treated as zero. Round only for presentation/export, not intermediate arithmetic. |
| Change % | (current - previous) / previous x 100 if baseline > 0 and like-for-like complete comparable windows. Otherwise null with reason (partial, unequal duration as applicable, zero baseline or no data). |
| Building share | Building available energy / scope available energy; disclose partial coverage, suppress percent where not comparable or total not positive; use unrounded values. |
| Alerts | Count scoped alerts with occurred_at in window, independent of measurement presence; organization notification list is independently queried. |

Expected slots derive from grid and active streams, not from observed count. Return expected, observed, valid, absent, explicit_missing, suspect, invalid and coverage by relevant metric/series; define observed as present rows; coverage = valid / expected, null if expected=0. Counts reconcile. Valid zero is zero, no valid data is null. Subtotals from incomplete streams receive partial=true and are not complete totals. For cost, additionally report tariff coverage; if an interval spans a tariff change with no reliable subinterval allocation, mark cost unavailable for it. No conversion of missing/invalid values into zeros, extrapolation, imputation, or cross-currency sums.

Graphs expose each expected interval even when value null; no positional lookup. Group daily energy by calendar bin; peak/current as defined above; previous series has its own timestamps and aligned comparison index only if comparable. Alerts include occurred_at, interval_id and count/list, including intervals without energy. Empty/missing series never silently erase alerts. Use Decimal for calculations, canonical monetary strings (currency + decimal amount); finite JSON numbers or null for energy/demand/numeric comparison. Include unit and quality. Fixed expected numbers, hand-calculated independent test oracle, exact decimal assertions and documented float serialization tolerance are required.

## 07 | REST endpoint inventory

Base URL http://127.0.0.1:8000. All 12 operations are GET/read-only; two system endpoints plus ten versioned domain endpoints. All domain queries require an explicit validated server-side local identity and read capability. Scope derives from that identity, not client organization input.

| ID | Route | Purpose / implementation stage |
| --- | --- | --- |
| H01 | /health/live | Process liveness; no DB dependency (.2) |
| H02 | /health/ready | DB connectivity and expected schema readiness (.2, extend .3) |
| D01 | /api/v1/context | Identity, org summary, capabilities, snapshot/source (.5) |
| D02 | /api/v1/campuses | Authorized campuses; pagination (.5) |
| D03 | /api/v1/campuses/{campus_id} | Campus identity/timezone/status (.5) |
| D04 | /api/v1/campuses/{campus_id}/buildings | Scoped building list; pagination (.5) |
| D05 | /api/v1/buildings/{building_id} | Building details and status (.5) |
| D06 | /api/v1/buildings/{building_id}/meters | Authorized measurement-stream metadata; pagination (.5) |
| D07 | /api/v1/campuses/{campus_id}/digital-twin | Versioned illustrative geometry + asset identifiers (.5) |
| D08 | /api/v1/campuses/{campus_id}/energy/overview | Consolidated overview; optional building_id, period=24h/7d/30d (.6) |
| D09 | /api/v1/alerts | Org-wide paginated alerts; optional authorized asset, status, severity and date filters (.6) |
| D10 | /api/v1/alerts/{alert_id} | Authorized single alert (.6) |

Lists: default limit 25, max 100, offset 0-10,000; stable order code/name + id for asset lists and occurred_at DESC, id DESC for alerts. Return pagination with limit, offset, returned, total (same scoped snapshot). Alert range capped at 90 days, default fixed snapshot-relative 30 days; validate filters, not raw SQL fragments. No unsupported sorting or unbounded scans. Foreign tenant and nonexistent IDs return indistinguishable 404. A building outside the requested campus also returns 404; do not disclose existence across tenants. No arbitrary time ranges in overview beyond approved periods.

System endpoints intentionally omit tenant payloads; liveness responds 200 if process can respond; readiness 200 only if dependency checks pass, 503 otherwise, with no secrets. In .2, readiness checks bootstrap expectations only (explicitly no domain migrations); in .3 onward also checks exact expected schema revision and required runtime connection.

## 08 | API contract and response semantics

Success: JSON envelope with data and meta (request_id, schema_version="1.0", source when applicable, snapshot_at UTC when applicable). Lists add pagination to meta. Use snake_case, opaque UUID strings, ISO 8601 UTC instants, explicit IANA timezone, finite numbers or null, Decimal strings for currency. Date/time labels are presentation only. Domain data source reflects the stored source, not a hardcoded UI badge. Geometry manifest returns geometry_version, campus_id, illustrative=true, coordinate convention/unit, components keyed by building_id; validate ownership and references, serve no external URLs. Alert response carries id, building_id, optional meter_id, type, severity, status, title, description, occurred_at, resolved_at and provenance. No unread count masquerading as user state; per-user receipt storage is deferred.

Energy overview contract (normative field groups; OpenAPI fixes exact types during .6):
| Field group | Required contents |
| --- | --- |
| scope | org_id, campus_id, building_id or null, timezone, period |
| window / previous_window | start, end, interval granularity, expected duration; explicit comparison eligibility |
| metrics | current demand, peak demand, energy, cost, alert count and previous values / delta where comparable; value, unit, partial, quality, comparison reason |
| series / previous_series | interval_start/end, interval_id, actual kWh or null, quality and expected/valid counts; no inferred positions |
| building_breakdown | id, name/code, energy, share %, demand, status incl unknown, quality; no fixed four-building assumptions |
| alert_markers | interval_id, occurred_at, id/count and alert summaries, keyed by timestamp; available even when reading missing |
| tariff / quality | rate(s) with effective bounds, currency, coverage and missing reasons; counts and quality by metric/window |
| meta | request_id, schema_version, source, snapshot_at, seed/batch provenance where safe |

Errors: application/problem+json with type, title, status, detail (safe), instance (safe route identifier), code, request_id and optional field errors. Example:
```json
{"type":"about:blank","title":"Not found","status":404,
 "detail":"Resource not found","code":"RESOURCE_NOT_FOUND",
 "instance":"/api/v1/buildings/{building_id}","request_id":"opaque-id"}
```
Map malformed/unsupported input 400 or 422 consistently, missing/invalid identity 401, capability denial 403, hidden/not found 404, resource limits 429, unexpected 500, unavailable dependency/timeout 503. Do not echo credentials, invalid raw inputs, SQL, tracebacks or tenant-specific existence hints. Reject malformed response shapes in integration tests.

OpenAPI is generated from Pydantic response models; versioned contract example fixtures and TS types checked against it. R0.2 will implement HTTP service, runtime response validation, typed errors, AbortSignal and tenant/user cache keys: explicit demo/http modes, no silent fallback. Preserve chart/table focus and values by exact scope, secure CSV against spreadsheet injection, UTF-8 and provenance; fix deferred panel focus, fifth-building colours and missing interval warnings in R0.2. No frontend source modifications in R0.1B besides a standalone contract artifact if required in docs (do not activate live HTTP mode).

## 09 | Security, trust boundaries and reliability

**Local-only identity is not production authentication.** Development identity is explicitly enabled via validated environment configuration, fixed authorized local principal and organization; tests may configure a second identity in isolated processes or dependency overrides unavailable at runtime. No client-selected tenant header, query, token bypass, default identity or proxy trust. Missing/invalid config fails closed; non-development mode refuses this identity mechanism until real authentication exists. Bind API and DB to loopback only, no forwarded headers; no LAN, public tunnel, remote access or TLS claims. Explicit frontend origin allowlist (configured local port 5173), no wildcard/credentials. CORS is not authorization. Any local process/user able to access the development service is within its trust boundary.

| Database role | Authority |
| --- | --- |
| Bootstrap | Provision database and bounded roles; admin credential never in API config |
| Migration | Controlled DDL / ownership, no routine API use |
| Seed | Narrow synthetic ingestion writes, approved tenant-scoped context; no DDL |
| Runtime | CONNECT, schema USAGE, SELECT only on required tables; no ownership, superuser, BYPASSRLS, role switching to privileged roles, DDL/DML or TRUNCATE |

Enable and force RLS on every tenant-owned table; organization table policy uses its id. All queries use explicit organization predicates and composite FKs even with RLS. Table owners and privileged roles require special attention [R1]. Grant only required role privileges, revoke unsafe PUBLIC privileges (including schema creation as applicable). Migrations and backups use separate credentials; runtime never uses postgres/admin. Missing context returns no data; invalid context fails closed. Set tenant context only from a validated identity in the active transaction using parameterized set_config(..., true) [R3]. Policies safely handle absent/empty context, e.g. compare UUID column with NULLIF(current_setting('app.organization_id', true), '') safely cast after validation; verify malformed context fails safely. Transaction-local state must not leak through pool reuse. Do not assert RLS protects from a fully compromised API process that can set its own tenant context.

Request-scoped session; begin explicit transaction, set context before tenant queries, use read-only repeatable-read snapshot for consolidated overview [R4], commit/rollback and close in finally. No session-level tenant setting or global session. Validate same pooled physical connection under A/B/no context, including success, exception, cancellation, timeout and rollback. Policy tests must query with actual runtime role and include unscoped SQL, cross-tenant joins, write attempts, FK violations and legitimate reads.

Capabilities: context:read, campuses:read, buildings:read, meters:read, energy:read, alerts:read, digital_twin:read. Central interface independently checks each operation/scope; no role engine, memberships or credential storage yet. All SQL parameterized, identifiers/sort fields allowlisted, UUIDs and inputs validated, strings bounded, problem details sanitized. Future AI tools must be narrow, typed, capability scoped and deterministic; no LLM authorization, direct SQL or physical execution.

## 10 | Operational limits and failure design

| Setting | Initial approved target / design |
| --- | --- |
| API process and pool | One worker; pool_size=5, max_overflow=2; pool wait 5 s, pre-ping, rollback on return |
| Request bounds | 16 concurrent requests initial cap, predictable overload response; no unbounded queue |
| DB timeouts | Statement 5 s, lock 2 s, connect 5 s initial; transaction cancellation and cleanup tested |
| API work | Read-only routes; 30-day max overview; 90-day alert range; bounded pagination; request body max 1 MiB where relevant; reject unsupported bodies |
| Network | 127.0.0.1 only, API 8000, PG 5432 if free; don't stop unknown processes or silently reassign ports |
| Local limits | PostgreSQL 1 GiB container / 2 logical CPUs target; API target 256 MiB RSS, frontend target 512 MiB; measure Docker/WSL overhead too |
| Laptop prechecks | Prefer at least 4 GiB available, AC power, at least 2 GiB free relevant disk plus estimated install/image space. Avoid sustained RAM below 2 GiB or commit ≥85%; pause safely, report. Targets are operational safeguards, not F03 containment claims. |
| Cost | No new spend; use existing subscriptions and free CI allowance only; no paid runners/services |

Configuration is environment-based; .env.example placeholders only, local actual secrets ignored. Separate test database secrets; never log connection URLs, passwords, authorization headers or raw payloads. Log structured request ID, safe route template, method, status, elapsed duration, sanitized error code; validate or generate request ID, propagate response header. No secrets in screenshots or test output. Readiness should be bounded and return 503 when DB offline, schema outdated or startup prerequisites invalid. Liveness remains independent. Database failure yields explicit 503 and no synthetic fallback. No automatic application read retries; pool may validate a connection before use, user/client retries explicitly; retries don't duplicate work. Enforce deadlines for readiness and queries, release sessions after failure; measure actual limits rather than asserting.

Compose named volume; do not remove another project's volumes, run global prune or execute destructive restore against development. Separate test DB/volume and scoped project names. Alembic explicit upgrade only; check exact revision; backup before risky migration. Validate logical backup/restore into a separate local database, verify row counts/hash and tenant policies/roles re-provisioned. Backup contains synthetic data only; still stored privately. No scheduled retention or destructive deletion. Use GitHub Actions basic lint/test and real PostgreSQL service if within verified free allowance; no uploading data or secrets to external services.

## 11 | Eight-stage implementation roadmap

Stage .1 is this completed planning effort. Estimates below are remaining focused owner hours (including learning/review), not measured durations. No schedule guarantee; installation blockers can extend them. At 2-3 hours/day, 23-39 hours = roughly 8-20 working days.

| Stage / status | Scope and tangible output | Estimate |
| --- | --- | --- |
| .1 APPROVED | Five rounds, this frozen MD/PDF, prompt | Complete |
| .2 READY | Runtime inventory/setup, pins, Compose PG, API shell, config/logging/error/health; no domain tables | 3-5 h |
| .3 NOT RUN | Nine domain tables, roles, Alembic, RLS, real PostgreSQL negative tests; Codex gate A | 4-7 h |
| .4 NOT RUN | Deterministic seed, tariff/geometry, provenance and data quality audit; fixture comparison | 3-5 h |
| .5 NOT RUN | Seven core domain endpoints, tenant/context/geometry read paths, OpenAPI | 3-5 h |
| .6 NOT RUN | Three overview/alert endpoints, calculations, timestamp/partial states, contract tests; Codex gate B | 4-7 h |
| .7 NOT RUN | Reliability, security regression, performance, backup/restore, coverage/CI; Codex gate C | 4-7 h |
| .8 NOT RUN | Resolve blockers, consolidate evidence, owner learning assessment, closure, approved main integration | 2-3 h |

**Execution method:** Claude Code implements one bounded stage, runs its tests, commits and reports; Codex independently reviews major gates A (.3), B (.6), C (.7), including real database paths. Routine stages need focused tests/report and owner decision, not a prolonged feasibility bureaucracy. Preserve prior evidence and report unexpected blockers; no automatic transition or silent scope expansion. Target 70% coding/testing, 20% understanding, 10% docs/review.

Git branch feature/r0.1b-backend-foundation from verified origin/main; inspect branch/worktree state and local diffs first. Preserve all existing branches and historical bytes. Conventional milestone commits; push only verified clean checkpoint to the confirmed private repository, after checking visibility and scanning new changes/history for secrets, generated artifacts and restricted data. Never force-push. No main merge before final owner acceptance. No changes to F03 files/private evidence, frontend design, the SRS or prior frozen protocol. Run baseline frontend tests at final acceptance if possible; unchanged UI is not evidence of HTTP integration.

## 12 | Acceptance, evidence and learning

No unresolved P0 (critical safety/security/data loss) or P1 (material correctness/security/functionality) findings. Document P2 with reproduction, workaround, affected requirement and planned milestone. P3 recorded as optional. Acceptance requires actual reproducible test outcomes, not planned targets. Any deviation from a frozen target requires owner-approved change.

| ID | Required evidence for backend acceptance |
| --- | --- |
| B-01 | Clean setup from lock and documented environment; configured native interpreter and loopback PG; health/readiness tests and no leaked secrets |
| B-02 | Nine tables, migrations, constraints, indexes, idempotent seed; two organizations isolated in actual PostgreSQL; roles/grants/RLS checked under runtime role |
| B-03 | 12 GET operations documented in OpenAPI, correct status, envelope, timestamp/units/provenance, validation, bounded pages and scope; TS contract artifacts match schemas |
| B-04 | 30 fixture selections reconciled; independent hand-calculated totals, latest/peak, decimal cost, previous window, quality, DST, zero/negative/missing, tariff boundaries, alert association |
| B-05 | Negative tests: spoofed identity, unscoped/other-tenant queries, connection reuse and rollback, invalid IDs, cross-campus meter, privilege/write denial, hostile strings and invalid sort/filter |
| B-06 | DB outage/timeout or stale schema -> readiness 503, liveness survives, safe error bodies, pool recovery, request ID/redaction, bounded concurrency, no fallback |
| B-07 | Unit + PostgreSQL integration + API + security + reliability suite; >=80% overall backend statements and >=90% critical calculation logic statements; critical negative and branch cases matter beyond coverage |
| B-08 | Local benchmark, measured memory/CPU/storage; backup/restore isolated verified; CI status or documented blocker within free allowance |
| B-09 | Gate A/B/C PASS, no P0/P1, P2 deferrals with owner disposition, documentation/traceability updated, private feature checkpoint verified; owner acceptance before main |
| B-10 | Developer ownership: explain, demonstrate, independently debug and implement small core behavior; final assessment target 75/100, remediate weak topics before closure |

Benchmark target (not achieved results): warm up, then 10 concurrent local clients for 60 seconds; fixed fixture and request mix recorded. Measure p50/p95/error count/throughput with CPU/RAM, DB and process metrics. Local p95 targets: campus/building list <200 ms, overview <500 ms, alerts <300 ms; zero unexpected errors on authorized valid workload. Use isolated test for overload separately; report all failures/repetitions. No claim to SRS production-scale targets. Capture commands, tool versions, Git SHA, seed/hash, environment, workload and actual results; don't expose secrets.

Ownership rubric (100): architecture/data flow 20; SQL/schema/RLS 25; time/energy/cost 20; API/error/testing/security 20; independent debugging/code explanation 15. Examples: implement health response and failure test (.2), explain composite FK and malicious join (.3), reproduce seed hash (.4), design endpoint contract (.5), calculate a partial window by hand (.6), diagnose pool/restore failure (.7). Self-explain before reviewing AI's answer.

SRS traceability: partial foundations for FR-01.02, FR-02.07, FR-03.01/.04/.05, FR-04.02/.09, FR-05.01-.06/.09, FR-06.01-.03/.06, FR-08.05/.06, FR-09.01/.05, FR-16.07/.08; NFR-20/23/26/28/29/33-36/38/40/41/44; SEC-04/05/07-09/11/13/16/26/27. Map B-01-10 to AT-01-06, AT-17/19-22/24-26 as applicable. CSV FR-15.04 and full UI AT-23 remain R0.2 work. Full SRS acceptance is not implied: deferred requirements remain unimplemented.

## 13 | Approved decisions: Round 1 (10)

All listed selections were explicitly approved by the owner. IDs in this register are stable shorthand for the conversation decisions; implementation clarifications in sections 02-12 do not broaden the approved scope.

| ID | Topic | Approved selection |
| --- | --- | --- |
| R1-01 | Architecture | Modular monolith |
| R1-02 | Python runtime | Conventional CPython 3.11 |
| R1-03 | Database environment | PostgreSQL in Docker |
| R1-04 | Access strategy | Synchronous SQLAlchemy initially |
| R1-05 | Authentication | Tenant-aware foundation with local-only development identity |
| R1-06 | Synthetic data | Persist reproducible synthetic fixtures in PostgreSQL |
| R1-07 | API | Versioned REST API /api/v1 |
| R1-08 | Infrastructure | FastAPI and PostgreSQL only |
| R1-09 | Method | Vertical implementation with tests and learning |
| R1-10 | Completion | Backend APIs, persistence and tests; frontend integration in R0.2 |

## 14 | Approved decisions: Round 2 (14)

| ID | Topic | Approved selection |
| --- | --- | --- |
| R2-01 | Asset hierarchy | Separate typed tables, progressively expanded |
| R2-02 | Tenancy | Shared tables with organization IDs |
| R2-03 | Isolation | Tenant-scoped queries + composite foreign keys + PostgreSQL RLS |
| R2-04 | Keys | UUID domain entities + BIGINT reading IDs |
| R2-05 | Measurements | Separate streams with explicit units and aggregation roles |
| R2-06 | Timestamps | UTC instants with campus IANA timezone |
| R2-07 | Missing data | Nullable values, quality flags and expected-interval coverage |
| R2-08 | Provenance | Dedicated source and ingestion batch tables |
| R2-09 | Tariffs | Effective-dated flat tariffs with decimal arithmetic |
| R2-10 | Seed dataset | 2 organizations, 2 demo campuses, 8 demo buildings, 60 days hourly |
| R2-11 | Time series | Standard PostgreSQL and targeted indexes |
| R2-12 | Aggregation | On-demand SQL aggregation initially |
| R2-13 | Alerts | Separate persistent alerts with read-only APIs initially |
| R2-14 | Retention | Restrict destructive deletes; preserve prototype history |

## 15 | Approved decisions: Round 3 (16)

| ID | Topic | Approved selection |
| --- | --- | --- |
| R3-01 | Endpoints | 12 read-only system and domain endpoints |
| R3-02 | Dashboard | Single consolidated energy overview endpoint |
| R3-03 | Format | Lightweight data and metadata envelope |
| R3-04 | Windows | Fixed synthetic snapshot with aligned current and previous windows |
| R3-05 | Calculations | Backend authoritative for metrics and calculations |
| R3-06 | Incomplete data | Label partial aggregates and suppress incomparable percentages |
| R3-07 | Alerts in charts | Explicit timestamp and interval-based association |
| R3-08 | Geometry | Versioned synthetic geometry manifest served by backend |
| R3-09 | Notifications | Independent organization-wide alerts API |
| R3-10 | Errors | Problem Details-style errors with machine-readable codes |
| R3-11 | Pagination | Bounded offset pagination with stable sorting |
| R3-12 | Money | Decimal strings with explicit currency and units |
| R3-13 | Contracts | OpenAPI schemas and contract-verified TypeScript types |
| R3-14 | Integration | Explicit demo and HTTP modes; no silent fallback |
| R3-15 | CSV | Preserve frontend export and secure it during R0.2 |
| R3-16 | Communication | REST initially; streaming and MQTT later |

## 16 | Approved decisions: Round 4 (20)

| ID | Topic | Approved selection |
| --- | --- | --- |
| R4-01 | Security | Defense in depth across network, application and database |
| R4-02 | Development identity | Explicit local-only mode with fail-closed production configuration |
| R4-03 | Authorization | Capability-based authorization interface, full RBAC later |
| R4-04 | RLS context | Transaction-local context with connection-reuse tests |
| R4-05 | Roles | Separate bootstrap, migration, seed and read-only runtime roles |
| R4-06 | Secrets | Environment configuration, ignored secrets and startup validation |
| R4-07 | Network | Loopback-only services and explicit CORS allowlist |
| R4-08 | Input/SQL | Strict Pydantic validation, parameterized queries and allowlists |
| R4-09 | Resource protection | Bounded queries, concurrency and timeouts; distributed rate limiting later |
| R4-10 | Pooling | One worker, pool size 5, overflow 2 initially |
| R4-11 | Transactions | Request-scoped sessions and consistent overview snapshots |
| R4-12 | Failures | Explicit errors and partial-data states; no silent fallback |
| R4-13 | Health | Separate liveness and readiness endpoints |
| R4-14 | Retries | Bounded recovery, rollback and explicit request retries |
| R4-15 | Observability | Structured logs, request IDs, timing and redaction |
| R4-16 | Local resources | Lightweight resource budgets and measured adjustments |
| R4-17 | Migrations/backups | Controlled migrations, persistent volumes and tested backup/restore |
| R4-18 | Seed reliability | Deterministic, transactional and idempotent seeding |
| R4-19 | Security verification | Real PostgreSQL integration and negative security tests |
| R4-20 | Future AI security | Restricted tool interfaces and deterministic policy enforcement later |

## 17 | Approved decisions: Round 5 (18)

| ID | Topic | Approved selection |
| --- | --- | --- |
| R5-01 | Sequence | Eight bounded stages, R0.1B.1-R0.1B.8 |
| R5-02 | Method | 70% implementation/testing, 20% learning, 10% documentation/review |
| R5-03 | Runtime setup | Separate conventional CPython environment and pinned dependencies |
| R5-04 | Dependencies | Standard venv, pip, pyproject.toml, reproducible lock workflow |
| R5-05 | Compatibility | Reproduce accepted frontend fixtures where correct; document differences |
| R5-06 | AI allocation | Claude Code implementation and Codex independent review |
| R5-07 | Git | Dedicated backend feature branch with milestone commits |
| R5-08 | Publication | Verified private feature-branch checkpoint pushes; main after acceptance |
| R5-09 | Tests | Unit, PostgreSQL integration, API, security and reliability tests |
| R5-10 | Coverage | 80% overall, 90% critical calculation logic, meaningful negative tests |
| R5-11 | Performance | Bounded local benchmark with measured resource usage |
| R5-12 | CI | Basic GitHub Actions within existing free allowance |
| R5-13 | Reviews | Three major gates: database security, API correctness, final acceptance |
| R5-14 | Findings | Zero unresolved P0/P1; documented P2 deferrals |
| R5-15 | Ownership | Stage-wise exercises and final interview readiness assessment |
| R5-16 | Docs | Synchronized Markdown and PDF architecture specification |
| R5-17 | Freeze | Backend scope frozen after Round 5; changes require approval |
| R5-18 | Closure | Close R0.1B after backend acceptance; frontend integration in R0.2 |

**Decision reconciliation:** 10 + 14 + 16 + 20 + 18 = 78 approved. No new product module or architectural substitution was made.

## 18 | Claude Code implementation prompt - R0.1B.2

Copy from the start to the end of this section into Claude Code in the primary TwinOps-AI repository after saving this Markdown at docs/architecture/TWINOPS_BACKEND_ARCHITECTURE_v1.0.md.

**Task: implement R0.1B.2 runtime and backend foundation only.**

Owner has approved all 78 R0.1B.1 decisions and the prototype-first workflow. Read AGENTS.md, CLAUDE.md, README.md, docs/requirements/TWINOPS_SRS.md, docs/architecture/TWINOPS_BACKEND_ARCHITECTURE_v1.0.md, docs/decisions/ADR-001-prototype-first-development.md and docs/development-log/R0.1D-acceptance.md before editing. Treat current repository instructions and frozen docs as authoritative; report discrepancies, do not rewrite historical artifacts. Start from accepted main, reported SHA 7d131dfa16fa0e70436a6b667a14fcefe94a0e0d. Check actual branch, worktree, remote/privacy and current commit; if conflicting changes exist, preserve them and ask. Use feature/r0.1b-backend-foundation. Report a short plan and file list, then implement within this scope; no extra per-file approval gates.

1. Inventory native Windows CPython candidates, actual executable/prefix/architecture/version, installed Docker/Compose, available RAM, free disk, commit, power and ports 8000/5432. Distinguish Store alias from conventional x64 CPython. CPython 3.11 is frozen; 3.11.9 was the last upstream binary installer, so verify provenance, patch status, support and dependencies. Reuse an acceptable conventional runtime if present. If absent or unsafe, present exact official/trusted acquisition plan (version, source, integrity, install scope, expected footprint) or a change request; stop before system installation or minor-version substitution. Do not touch F03 environment or global Python/PATH.
2. On a valid runtime, create dedicated backend/.venv and configure pyproject.toml plus reproducible pinned runtime/dev lock(s) for minimal FastAPI, Pydantic/Settings, Uvicorn, SQLAlchemy, Psycopg, Alembic, pytest/httpx, coverage, Ruff and tzdata if needed. Verify compatible Windows CPU wheels, source and available licenses, dependency consistency and actual import. Use trusted official package index, no arbitrary scripts, global installs, ML packages or unapproved paid/external service. Confirm package/image download and installed size estimates fit free space and measured resources. Use ordinary bounded local setup; no F03 watchdog reimplementation.
3. Create a small Compose file for PostgreSQL 17 maintained image (verify exact tag/digest before use), named volume, loopback-only binding, healthcheck, scoped project name and 1 GiB/2 CPU initial limits. Use env-only secret values and .env.example placeholders. Do not stop unrelated containers, overwrite existing volumes or delete data. Start only approved local PG service. Set up separate disposable test DB or isolated test project; establish minimal connectivity credential without exposing admin to API. Full role grants, nine domain tables, Alembic revisions and seed are .3/.4, not now. Record how bootstrap access remains separate.
4. Build a minimal modular FastAPI application under backend/app: settings with startup validation and fail-closed local-only configuration; synchronous engine/session factory with reviewed pool/timeouts and rollback; explicit CORS allowlist and loopback execution; structured redacted logging, request IDs and sanitized Problem Details errors; GET /health/live and /health/ready only. Readiness uses bounded actual database connectivity and bootstrap baseline, not a fake schema check; document extension to migration revision in .3. No user/tenant data endpoints or placeholder success responses. Do not expose public docs or bind to 0.0.0.0. Provide documented PowerShell setup/start/stop commands and environment variables.
5. Add tests for config invalid/missing and non-dev rejection, liveness without DB, readiness with real PostgreSQL and safe 503 when unavailable, malformed inputs/error shape, request IDs/redaction, CORS rejection, pool configuration and cleanup. Prove actual connection through non-admin connectivity role; verify no secrets in logs. Use separate isolated test service to test outage rather than interrupt active unrelated services. Run Ruff, pytest, coverage report, pip check and health smoke test. Record exact commands, tool versions, actual tests and untested limitations. Record resource measurements (RAM/commit/CPU/disk, Docker/WSL plus app footprint), no made-up numbers.
6. Write docs/development-log/R0.1B.2.md with changes, tests, resource data, requirement mapping (NFR-20/23/26/28/29/34/35/36, SEC-08/13/16, AT-19/20/21/22/26), known blockers and the learning exercise. Update only relevant setup docs, ignore rules and .env.example safely. Provide a short architecture explanation, 3 interview questions, and an exercise: write a health check that separates liveness and readiness, then explain why a DB outage must not kill liveness.
7. Confirm git diff/check and secret scan, preserving SRS/F03/hybrid frontend bytes; commit verified bounded changes using conventional message and private feature branch. Push that checkpoint only if tests pass, worktree clean, origin confirmed private and no excluded data/secrets. Never merge main, force-push, expose repo or enable paid CI. Report commit SHA, local/remote comparison and working-tree state.

**Acceptance for .2:** conventional runtime verified, isolated pinned environment reproducible, actual local PostgreSQL reachable, loopback FastAPI running with correct liveness/readiness behavior, secure configuration/clean failure path, tests passing, setup docs and resource report present. Mark BLOCKED honestly if runtime acquisition, dependency compatibility, database resource constraint or security issue prevents completion; preserve useful work. Do not claim domain isolation/RLS or backend acceptance yet.

**Stop after R0.1B.2.** No domain tables, migrations, seed, energy endpoints, frontend integration, ML, F03 recovery, simulation, AI, Docker infrastructure beyond PostgreSQL, deployment, main merge or spending. Report PASS/BLOCKED, next action and owner decisions only. The next stage will be R0.1B.3 database design implementation; do not start it.

## 19 | Freeze, sources and known limitations

The product SRS v1.0 is not modified. This v1.0 freezes the backend prototype decisions; exact dependency/image versions, SQL constraints/index measurements and executable OpenAPI are implementation evidence, not falsely reported results. The suggested snapshot midnight normalization, isolated test-tenant seed size and illustrative manifest storage, response field conventions, implementation safeguards and stage estimates are documented design clarifications; validate them against the actual repository fixtures during implementation and seek approval if material changes are necessary.

Primary sources:
- Owner's approved R0.1B.1 decisions in this conversation (Rounds 1-5).
- TWINOPS_SRS.md, v1.0, 13 December 2026; read complete supplied Library copy, including final consolidation notes.
- AGENTS.md and CLAUDE.md, supplied original planning copies; the repository's updated versions must be read by Claude before code changes.
- R0.1D closure and independent acceptance reports supplied in conversation; reported baseline only, not live repository verification.
- F01/F02/F03 statuses and prototype-first ADR as established in conversation; no new feasibility execution.

Technical references checked for implementation-sensitive caveats:
- [R1] PostgreSQL 17, Row Security Policies: https://www.postgresql.org/docs/17/ddl-rowsecurity.html
- [R2] Python 3.11 security release and source-only installer policy: https://www.python.org/downloads/release/python-31111/
- [R3] PostgreSQL 17, configuration settings functions: https://www.postgresql.org/docs/17/functions-admin.html
- [R4] PostgreSQL 17, SET TRANSACTION: https://www.postgresql.org/docs/17/sql-set-transaction.html
- [R5] PostgreSQL 17, constraints / exclusion: https://www.postgresql.org/docs/17/ddl-constraints.html

Change control: assign a change ID, record rationale, affected decisions/SRS IDs, scope, security, time and acceptance impact and obtain owner approval. Keep prior version immutable; issue matching MD/PDF revisions. Stage evidence belongs in development log with test IDs, raw aggregate results and Git SHAs; never include secrets, private F03 logs, raw restricted datasets or user-specific paths in a pushed artifact.

**R0.1B.1 planning: APPROVED / FROZEN. R0.1B.2: READY TO IMPLEMENT. R0.1B.3-.8 and R0.2: NOT RUN.** No code, dependency installation, DB startup, Git operation, data acquisition or model training took place while generating this specification.
