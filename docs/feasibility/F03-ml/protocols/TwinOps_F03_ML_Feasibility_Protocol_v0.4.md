# TwinOps AI | F03 Machine Learning Feasibility Protocol
Version 0.4 | 13 December 2026 | Phase 2.1 | OWNER-SELECTED REVISION — PENDING TARGETED DIFF REVIEW — NOT AUTHORIZED FOR EXECUTION

## 1. Authority and objective
Establish reproducible CPU forecasting feasibility on the reference laptop using seasonal naive baselines and XGBoost. Measure MAE, RMSE, WAPE, coverage, runtime and peak memory. XGBoost need not win. This is an isolated feasibility spike, not production ML, model selection for deployment or application implementation.

Basis: TWINOPS_SRS.md (v1.0), TwinOps_Phase_2_Stage_2.1.md, TwinOps_F01_Environment_v1.0.md, TwinOps_F02_Dataset_Validation_v1.0.md and AGENTS.md, inspected locally for this draft. F01 PASS inventory only; F02 PASS bounded dataset only. D01/D02, all 16 modules, simulation-only policy and frozen SRS remain unchanged. F03–F08 NOT RUN. Stage 2.1 supersedes older agent phase-status wording only for approved planning/spikes.

F02 established 720/720 finite hourly readings for Robin_education_Kiera, January 1–30 2016; 346 distinct values, no observed gaps or duplicates. It did not establish annual completeness, meter health, physical clock alignment or ML accuracy. Weather is excluded from F03 initial scope; ASHRAE is not independent validation. Licensing redistribution hold applies to raw and transformed data and public extracts; model/metric publication requires review.

## 2. Owner decisions and execution gates
Owner decisions dated 13 December 2026: D-F03-a revise; D-F03-b dedicated private venv; D-F03-c private storage; D-F03-d approve B1–B4 and N1–N10; D-F03-e two contiguous ranges; D-F03-f five-minute G5 reserve; D-F03-g all R1 and consolidated clarifications. Proposed root %USERPROFILE%/TwinOps-Private/F03, outside Git, TEMP and cloud sync; verify actual resolved path and permissions before creation. Use separate environment, scratch and preserved-evidence directories. These decisions authorize document preparation only. All execution budgets remain pending G1 approval after targeted Codex and Claude diff reviews. Record canonical Markdown SHA-256 and owner approval for each gate. No automatic progression.

| Gate | Authorized activity only after separate approval; stop and report |
|---|---|
| G0 | Owner preserves original F02 evidence and redacted copy; verify hash and F02 v1.0 availability. |
| G1 | Approve reviewed revision/hash, scope, budgets, private paths and environment plan. |
| G2a | Read-only inventory; no imports of numerical packages or file creation. |
| G2b | Create private stdlib harness, quality auditor and origin counter; pass watchdog, parser and pre-G3 synthetic quality/confidentiality tests; no real data or installs. |
| G2d-plan | If needed, read-only package-index metadata queries under a separately approved metadata budget; no wheels or installs. |
| G2d-execute | Separately approve exact wheel manifest, budgets, private wheelhouse and hash-required binary-only offline venv installation. |
| G2b-repeat | Repeat containment subset using exact approved venv interpreter before G2c, even if venv already exists; final metadata-only inventory under containment. |
| G2c | Create only private scratch import-check scripts and run monitored imports/constructor checks; no fitting. |
| G3 | Two contiguous electricity ranges and isolated quality audit using the tested, hash-bound G2b auditor only; no fitting. |
| G4 | Create only private scratch ML worker/configuration, run synthetic ML checks then expanding validation; freeze manifest. |
| G5 | One final refit and holdout evaluation bound to frozen manifest. |
| G6 | Claude evidence audit and owner final decision; no automatic rerun. |

G2d-plan and G2d-execute are conditional and independently approved. G2b-repeat is mandatory before G2c. G2b, G2c and G4 script creation is limited to the respective gate, within scratch budget; submit scripts and hashes for review. G1 freezes protocol and budget policy, not an as-yet unknown wheel manifest; approve that manifest separately at G2d-execute. G0 original evidence: TwinOps_F02_v02_20261213_2248_review.txt; expected SHA-256 C9B2E0BD646FE2ED450D4A2D1FBC38ED4DA61A1BCBC7947EFC314BBD999DB1A4. If missing or changed, report discrepancy; do not silently reopen F02. No copying until approved.

R1 prerequisite: G2b explicitly authorizes private standard-library quality auditor and origin-counter creation only after separate gate approval. Before G3, pass synthetic tests for continuous identical runs across every partition boundary; missing/invalid breaks; clock exceptions (one absent, exactly two, three or more, reversal); out-of-grid and duplicate rejection; issuable/scorable origin counts at fold boundaries; deterministic development/sealed split and extract hashes; and confidentiality of all development-facing logs, reports, stdout/stderr and exception text. Plant unique sealed values, lengths and locations, including cross-boundary runs and failure paths; assert no marker or derived detail escapes. A holdout-dependent failure emits only generic holdout BLOCKED and stops, without a development flag derived from sealed continuation. Record test results and exact auditor/counter hashes; G3 must verify these hashes before any real-data request. Any change requires separately approved synthetic retest before real access. Failed tests are implementation FAIL and F03 BLOCKED. G4 retains ML-specific synthetic tests and may repeat quality tests but cannot substitute for pre-G3 tests.

One building only. No fallback, weather, ASHRAE, deep learning, anomaly fitting, imputation, hyperparameter search, Docker, GPU, paid API, Git changes, deployment, application development or Phase 3.

## 3. Proposed resource envelope
Reference: Windows 11 Home, i5-1135G7 (4 cores/8 threads), 16 GiB installed, Python 3.11.9, Iris Xe shared memory. F02 parser peak 50 MiB is not an ML memory estimate. Run one coding agent and one experiment at a time, on AC power; close unused apps safely. Do not change pagefile, antivirus, BIOS, drivers or WSL configuration.

| Resource | Proposed hard limit / prerequisite |
|---|---|
| Available physical RAM | Two readings >=4096 MiB 60 s apart and immediate precheck before acquisition and fitting; stop below 2048 MiB during run. |
| Commit utilization | Start below 75%; stop at >=85% of current commit limit. Record paging counters; no claim of sustained paging from one reading. |
| Acquisition process tree | Windows Job Object aggregate committed-memory hard cap 256 MiB. |
| ML process tree | Windows Job Object aggregate committed-memory hard cap 1024 MiB; CPU computational parallelism <=2; no parallel folds. |
| Network payload | 170 MiB = 178,257,920 bytes total electricity acquisition including probes, discarded bytes and retries; electricity only; no weather. Dependency metadata and wheel transfers are budgeted solely under separately approved G2d gates. |
| Scratch storage | <=100 MiB peak concurrent retained scratch bytes including extracts, scripts, logs, models and partial outputs; never store full wide CSV. Track cumulative writes separately. Preserved evidence outside scratch: proposed separate 10 MiB peak allowance, subject to G1 approval; count all copies, no unaccounted duplication. |
| Free disk | >=2 GiB on scratch and system drives before each stage; stop below 1 GiB. |
| Time | Acquisition <=10 min wall clock, socket timeout 18 s; all fitting/evaluation <=30 min cumulative; each fit <=5 min. |
| Spend | INR 0. No paid services. |

Use an external supervisor with Windows Job Object job-memory limit, kill-on-close and active-process limit (proposed four; validate before use). Launch worker suspended, assign to job before resuming; prohibit breakaway and fail closed on assignment failure. Verify actual packaged Python/venv process containment. Supervisor owns non-inherited job handle; supervisor failure closes handle and kills job. Allocation failure or cap notification stops stage. Associate job with an I/O completion port; treat job-memory-limit notification as breach regardless of worker exit code. Test a worker that catches allocation failure and exits zero; stage must still fail closed. Before success verify all assigned processes exited, drain pending completion-port notifications, reconcile resource accounting and persistent ledger, and confirm no unresolved breach or monitor failure. No fallback to polling-only containment. Sample system RAM/commit, simultaneous summed working set, private bytes, job peak committed memory, free disk and elapsed time at target 250 ms; record maximum polling interval and supervisor overhead separately. Sampled system/working-set peaks are not instantaneous guarantees. Check before imports/fits, each read/write; reserve scratch bytes before writes. Stop on AC loss, monitor failure or breach, terminate only job, verify all descendants exited, preserve aggregate evidence and quarantine partial artifacts under approved cleanup. Never kill unrelated processes.

Maintain persistent ledger across stages: all acquisition payload including failed/discarded reads, scratch including logs/models/failed outputs, all ML preparation/fitting/prediction/scoring wall time including G2c import/constructor stage time, synthetic fits and failed attempts (30 min total), individual fits 5 min, reserve at least 5 minutes for G5; G4 and earlier chargeable ML work may consume at most 25 minutes combined. G5 may use remaining time within 30 minutes and each fit remains <=5 minutes. Supervisor must refuse to start a G4 operation without a bounded deadline within remaining pre-G5 allowance; enforce actual deadline, not estimated completion. If G4 cannot complete within 25 minutes or reserve is insufficient, BLOCKED; never consume G5 reserve to finish validation. No reset on restart. Sequential workers only. G2b test normal completion, lowered synthetic memory and timeout caps, child containment, supervisor loss, registration failure, simulated disk/transfer exhaustion, interrupted promotion and unrelated process unaffected. No actual system exhaustion. Record commands and results. Failure blocks subsequent gates. G2b-repeat verifies memory cap, child containment, kill-on-close, breakaway refusal and unrelated-process safety using exact venv interpreter. Account for launcher and child (potentially two processes per invocation) within four-process cap; measure actual topology, including nested-job compatibility. Failure BLOCKED; alternate interpreter or cap change requires owner approval. Supervisor owns persistent ledger, reserves bytes before reads/writes, persists stage-start marker before launch and reconciles on completion. Unresolved marker or reservation is charged in full and blocks further work pending review; no silent reset.

## 4. Environment and preflight
G2a records timestamp, AC power, CPU load, free disk on system and scratch drives, Docker/WSL presence, Python executable/version/architecture, sys.path and distribution metadata for numpy, scipy, scikit-learn, xgboost, pip, joblib, threadpoolctl and optional pandas. Existing interpreter inventory is not proof of venv compatibility. Dedicated venv is required; no global changes. G2d-plan permits only approved package-index metadata queries for compatible versions, hashes, sizes, licences and full transitive closure, with explicit metadata request/byte/time caps approved before queries. No wheel bodies. CPU-only XGBoost distribution may be investigated, not assumed compatible. G2d-execute requires separate approval of exact interpreter, pinned wheel manifest and hashes, dependency/licence inventory, wheelhouse/download/installed disk budgets and installation temporary storage separately from scratch and electricity transfer. Download only approved wheels, verify hashes, then install offline with --no-index --require-hashes --only-binary=:all: and approved local wheelhouse; no implicit resolution or global installation. If no approved compatible venv exists, use these gates or remain BLOCKED. G2b-repeat performs final metadata-only inventory under containment before G2c. Use identical absolute venv interpreter and -I -B invocation for final inventory, imports and fits. Record native library loading and declared constructor parameters at G2c; trained effective parameters at G4; XGBRegressor API fixed, CPU device support required. G2c imports only; actual synthetic CPU fit at G4.

Before numerical imports set process-local OMP_NUM_THREADS=2, OMP_THREAD_LIMIT=2, OPENBLAS_NUM_THREADS=1, MKL_NUM_THREADS=1, NUMEXPR_NUM_THREADS=1, BLIS_NUM_THREADS=1; XGBoost n_jobs=2. Verify effective nthread and numerical backend configuration plus observed CPU use; environment variables alone do not prove enforcement. Housekeeping threads distinct from computational parallelism. Unsupported configuration blocks execution.

After approval only, collect two fresh readings 60 seconds apart before each active stage and immediate precheck before imports/acquisition/fits:

```powershell
1..2 | ForEach-Object {
    Get-Date -Format o
    Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory |
        Select-Object AvailableMBytes,CommittedBytes,CommitLimit,PagesInputPersec |
        Format-List
    if ($_ -eq 1) { Start-Sleep -Seconds 60 }
}
Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free
python --version
```

Use importlib.metadata without numerical imports for inventory. Record sys.executable and sys.path privately, redact usernames/paths in shared evidence. No earlier F02 baseline substitutes.

## 5. Bounded acquisition and integrity
Source: BDG2 raw electricity, pinned revision 9b97ccbe90096aff42ed4fd6493bf7ae692d7118. Expected object length 174,239,039 bytes (166.17 MiB); expected LFS SHA-256 from F02 v1.0:

`039d909d8981e2d69eaeb366144e6ab7e84fa5e7e216aee42bddd95384a66418`

Pinned URL:
https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/9b97ccbe90096aff42ed4fd6493bf7ae692d7118/data/meters/raw/electricity.csv

Freeze two sequential requests with Accept-Encoding: identity. Validate HTTPS destination (approved GitHub media host only), status 206, exact Content-Range and Content-Length, identity encoding and nonconflicting framing before each body read.

| Request | Inclusive byte range | Expected payload bytes |
|---|---|---|
| 1 | 0-8388607 | 8,388,608 |
| 2 | 8388608-174239038 | 165,850,431 |
| Total | 0-174239038 | 174,239,039 |

Both Content-Range totals must be 174239039. Verify Range 1 SHA-256 and F02 January statistics against the known sample before requesting Range 2; if incomplete or mismatched, BLOCKED. Record ETag and Last-Modified for both responses when present; if a validator appears on both, require equality; inconsistent presence is reported and blocks pending review. Validators are supplementary; full SHA-256 remains authoritative. Range 1 shape was demonstrated in F02; Range 2 remains untested. Preserve one incremental full-object hash and decoder/parser state across the boundary, including partial records and multibyte sequences. Verify exact response lengths and EOF for each response, then full-object hash. Total allowance 178,257,920 bytes; remaining 4,018,881 bytes (3.83 MiB). Reject HTTP 200, quota errors, compression, redirects, conflicting framing, premature EOF, excess bytes, HTML or LFS pointer. No automatic retries or method switching. Stream <=64 KiB chunks; reserve and count actual payload before decoding, including discarded bytes. Stop on any failure; no full-file buffering or pandas wide-file load.

Use standard-library streaming CSV parser with correct newline/quoted-field handling and bounded logical record size 256 KiB, individual field 64 KiB, maximum 1,579 columns. Use incremental decoding and record-aware bounded iterator; csv.field_size_limit alone is insufficient. Enforce record and field limits in encoded bytes, not decoded character counts. Before G3, test quoted commas, embedded newlines, range splits inside numeric tokens, quoted fields, CRLF and multibyte characters, malformed records, correct prefix followed by corrupt suffix, wrong second-range offset and checksum failure. Account bytes before decoding, including discarded data; do not retain wide object. Verify unique 1,579-column header, timestamp and selected building by name (not assumed index), all row widths, chronological grid under section 6; reject out-of-range records. Compute first 8,388,608-byte SHA-256 01de9cfe08bebc39fae49b973277e73e82e5ffc6a9b3a0ba1dd6a797d7743cff and verify F02 January 1–30 statistics: 720 finite, 346 distinct, min 23.3036 and max 152.0 kWh, no gaps/duplicates. Mismatch BLOCKED. Extract only original timestamp and Kiera raw token to private staging file; preserve blanks and invalid tokens. No silent deduplication or normalization. Atomically promote only after exact byte count, EOF and full hash match. Quarantine/delete incomplete extract according to owner-approved cleanup; retain aggregate failure log. Serialize extracts as UTF-8 without BOM, LF record terminators, header timestamp,Robin_education_Kiera, CSV minimal quoting with doubled embedded quotes, original decoded timestamp and measurement tokens preserved; hash exact serialized bytes after close and before promotion. Hash extract, record source revision, headers, byte count, parser version and timestamps. No data rows in report.

## 6. Data-quality gate before fitting
Expected source-clock grid: 2016-01-01 00:00 inclusive to 2018-01-01 00:00 exclusive, 17,544 hourly slots. Treat timestamps as source-clock labels; do not assert UTC, physical interval alignment or DST correctness. No weather join. Clock irregularities can still affect lag eligibility and interval semantics. A single unavailable slot can exclude up to 168 subsequent hourly issuance contexts plus its own target and affected daily windows; actual losses depend on overlap and boundaries, and are not measured yet. Forecast claims are retrospective source-clock experiments only.

Audit each train/validation partition for row count, unique/absent timestamps, duplicate/reversed/out-of-grid rows, blank/nonnumeric/nonfinite, zero/negative, min/max, distinct ratio, longest unavailable run, longest identical consecutive finite run and distribution of runs >=6/24/168 hours. Missing timestamp breaks identical run. Preserve zeros as valid, exclude negative energy from eligible targets/features pending semantics; report separately. Flag long flatlines, don't automatically label faults or delete. Document holiday/closure context without inventing occupancy. No interpolation or forward fill in initial experiment. Build explicit hourly grid; missing/invalid values remain unavailable.

Proposed quality screen: >=90% finite nonnegative expected slots in each partition; no unresolved duplicate, order, schema or clock-grid ambiguity affecting lag construction; nonconstant training target; sufficient eligible origins (section 8). If any fails, BLOCKED pending reviewed amendment, not fallback or silent cleaning. Holdout quality audit is isolated: before model freeze expose only pass/fail eligibility and integrity, not target summaries, ranges or model errors; seal detailed test statistics and extract hash. If holdout fails, stop; do not tune against it. Release detailed holdout quality after final evaluation. Investigate clock convention separately before operational claims; no DST conversion in this spike.

Pre-registered clock rule: only one absent expected slot or exactly two records at a duplicated label exactly at 2016-03-27 01:00, 2016-10-30 01:00, 2017-03-26 01:00, 2017-10-29 01:00 may be classified as candidate clock anomalies, marked unavailable without choosing a duplicate. This is not proof of UK wall-clock semantics. Three or more records at any label or any reversal blocks. Other missing timestamps count against quality thresholds; other duplicates, reversed rows or structural ambiguity block. Preserve original labels and tokens. Do not shift timestamps.

Quality denominators: expected slots for timestamp/finite nonnegative coverage and blank rate; eligible finite nonnegative values for zero/distinct ratios and flatline occupancy. Report distinct duplicate keys and source records separately. Compute identical runs on the continuous chronological series across all partition boundaries, not independently by partition. Every touched partition inherits threshold flags. Isolated auditor must suppress holdout-side lengths, values and boundary-derived details; if a cross-holdout run blocks, disclose only generic holdout BLOCKED and stop; do not disclose a development flag, diagnostic count, location or length derived from sealed continuation. Identical runs use exact parsed numeric equality at consecutive eligible hours; gaps/invalids break runs. Report maximum, cumulative >=6/24/168h counts, distinct runs and affected hours, separately zero/nonzero. Nonzero >=168h or zero >=24h triggers BLOCKED pending review; for sealed holdout apply automatic pass/block only, no detailed human inspection. Shorter >=6h diagnostic, >=24h elevated concern. Repeated daily/weekly profiles, low variation and precision shifts descriptive only. No automatic fault labels or removal.

G3 writes separate development (pre-Oct 2017) and sealed holdout extracts, hashes both; validation launcher supplies development path only. Isolated auditor exposes only holdout integrity and eligibility PASS/BLOCKED, suppresses detailed values in logs/errors. Procedural separation, not OS security isolation. Record access through launcher; freeze hashes and code before G5. Holdout failure blocks, no tuning. G3 reports actual development training and origin counts before G4.

## 7. Chronological evaluation and forecast contract
| Partition | Inclusive start / exclusive end | Potential hours |
|---|---|---|
| Initial train | 2016-01-01 / 2017-01-01 | 8,784 |
| Validation 1 | 2017-01-01 / 2017-04-01 | 2,160 |
| Validation 2 | 2017-04-01 / 2017-07-01 | 2,184 |
| Validation 3 | 2017-07-01 / 2017-10-01 | 2,208 |
| Final test | 2017-10-01 / 2018-01-01 | 2,208 |

Expanding history at fold boundaries; train through preceding partition only. Origin t is a fixed scheduled source-clock position, never moved backward by missing readings; completed reading at t is assumed available immediately for retrospective experiment; forecast t+1 or t+1..t+24. No target at or before t. Next-hour origins every hour; 24-hour origins once daily at source-clock 23:00 (first origin may precede partition). Target window must lie entirely in evaluation partition. Actual observations up to each origin may update lag features, but model weights remain frozen within fold/test. No future measured weather or annual statistics. Fit preprocessing and calendar averages only on training history. No random split. Final test model refit once on all pre-Oct 2017 history after validation freeze. No test-driven tuning or repeat test for improvement.

## 8. Models, features and common origins
Compare five methods on identical origins for each horizon: persistence (last observed value at t for all steps); daily seasonal naive (target minus 24h); weekly seasonal naive (target minus 168h); historical calendar average (training-only mean by weekday/hour, fallback hour mean then global training mean); XGBoost CPU regression.

Proposed fixed XGBoost configuration: objective reg:squarederror, tree_method hist, device cpu (verify version supports parameter), n_estimators 100, max_depth 3, learning_rate 0.05, subsample 1, colsample_bytree 1, random_state 42, n_jobs 2, max_bin 128. No search or early stopping. Use one one-step model per fold; for 24h recursively feed its predictions into future lag/rolling features, never actual future readings. Train features for target s: lags s-1, s-24, s-168; mean of previous 24 and 168 hours ending s-1; target hour and weekday (cyclic sine/cosine), weekend flag. Require complete finite nonnegative 168-hour context and valid target. No scaler needed. Exclude metadata annual consumption, weather, future occupancy. Clip all model predictions to >=0 under fixed policy; report clipping count. Baselines use same context eligibility. Model inputs must not contain target or future values; assert max source index <= origin for observed inputs and tag recursive predictions separately.

For each fold/horizon, denominator = all scheduled origins with target window within partition, regardless of missingness. Issuable origin requires full 168-hour context only; generate predictions without access to future target availability. Scorable origin is issuable with all required future targets valid. Common scoring lists fixed independently of model predictions and hashed. Common eligible origins fixed before scoring, no model-specific dropping; failed prediction counts as failure, not exclusion. Proposed minimum >=80% common scorable origin coverage in every fold/horizon, >=500 next-hour and >=20 daily 24h origins per fold; training >=1000 valid one-step examples per fit. Report exclusions by reason, forecast success coverage and per-model counts. If threshold fails, BLOCKED before final test. Test eligibility status only before freeze.

Exact next-hour indexing: lag1=y[t], lag24=y[t-23], lag168=y[t-167]; means y[t-23..t] and y[t-167..t]. For recursive step h, target s=t+h, observed inputs only through t; later inputs only prior predictions for that origin. Recompute rolling means, advance calendar, reset state per origin. Validate finite prediction, clip negative to zero, count clipping, append clipped prediction. Nonfinite prediction is failure. Lead 1 matches hourly prediction at same origin within 1e-6 kWh. Training targets strictly before fold start; preceding history may cross boundary, no artificial purge gap. No future observed weather. Retrospective immediate availability assumption is not operational latency evidence.

Scheduled hourly/daily origins by fold: 2160/90, 2184/91, 2208/92, 2208/92. Minimum scorable counts (ceil 80%): 1728/72, 1748/73, 1767/74, 1767/74. Report issuable/scheduled, scorable/scheduled, scorable/issuable, successful/issuable and scored/scorable; all models must complete common set. Strict history may reduce coverage sharply; no assumption of independent missingness. Baseline ranking per horizon: pooled validation MAE, then RMSE, then fixed order persistence, daily, weekly, calendar. Rank using unrounded metrics; round only for presentation. Freeze before G5; report all five. All 24 leads use the same complete-window scoring set. Record exclusion reasons with overlap explicitly labelled. Shared history requirement understates simpler baseline availability.

## 9. Metrics, tests and reproducibility
MAE = mean absolute error (kWh); RMSE = square root of mean squared error (kWh); WAPE = 100 * sum absolute error / sum absolute actual, undefined if denominator zero. Report next-hour and 24h separately; 24h pooled across all 24 steps and per lead 1–24. Report each fold and pooled validation (aggregate errors, not unweighted average of fold RMSE/WAPE), final test separately. Record sample counts, coverage, bias (mean prediction minus actual), clipping, training/inference wall time, peak process-tree working set, minimum system RAM, commit peak, package versions, CPU threads, seed, code/config/extract hashes. No performance superiority threshold; compare honestly against best validation baseline.

Before real fitting, run synthetic unit checks: exact seasonal lag indexing, rolling window excludes target, fold boundaries, missing context rejection, zero WAPE denominator, duplicate rejection, flatline run calculation, 24h recursion with future actuals perturbed (predictions unchanged), calendar averages fitted only on train. Verify reproducibility by repeating one small synthetic fit in independent processes with fixed seed and comparing predictions within absolute tolerance 1e-6 kWh, relative tolerance zero; report tolerance failures. Freeze scripts/config before holdout; record exact commands and outputs. No rerun of final test for tuning; interrupted final run requires owner review and disclosure of any exposed results.

Preserve n, sum absolute errors, squared errors, absolute actuals and signed errors per fold/model/horizon/lead; use precise accumulation. Report complete windows, per-lead bias/WAPE when defined, clipping by horizon/lead. Separate import, feature, baseline preparation, fit, prediction, scoring and total stage timing. Batch hourly or by recursive lead only if equivalent to sequential reference; record calls and batch sizes. Record feature order/dtypes, effective model config, native runtime, protocol/script/config/extract/origin hashes. Additional synthetic assertions: missing future targets affect scoring only, calendar fallback order, pooled arithmetic, missing timestamp and flatline breaks, clipping, state reset, common-origin equality, lead-1 equality, historical perturbation sensitivity and future perturbation invariance. Use a deterministic stub predictor (identity on lag 1) through the same recursive harness for sensitivity tests with known expected changes; do not require arbitrary perturbations to change a trained tree prediction. Watchdog/parser and all R1 quality/confidentiality tests must already pass before G3; G4 checks cannot replace them. Synthetic repeatability does not establish full real-data replication.

G5 verify frozen manifest (environment, code, config, development/sealed hashes, baseline ranking, origin rules), remaining budgets and fresh baseline. Persist single-use NOT_STARTED -> STARTED -> COMPLETED state before/after run. Interrupted STARTED remains auditable; disclose exposed results, cause and remaining budgets; separate approval required for any restart, never call it untouched again.

## 10. Acceptance ledger and decision
| ID | Mandatory evidence for PASS |
|---|---|
| A01 | Reviewed protocol, explicit approvals for all applicable G0–G5 subgates and fresh prechecks. |
| A02 | Exact full-object bytes and SHA-256 match; private extract hash and provenance. |
| A03 | Quality screens and common-origin coverage pass; limitations documented. |
| A04 | Watchdog (including exact venv repeat and swallowed allocation failure), parser and R1 quality auditor/origin counter/confidentiality tests pass before G3 with verified code hashes; synthetic ML leakage, indexing and independent-process reproducibility tests pass before real fitting. |
| A05 | Seasonal naive and XGBoost plus other declared baselines complete both horizons and all folds/test on CPU. |
| A06 | MAE/RMSE/WAPE or explicit undefined reason, coverage, runtime and peak memory recorded. |
| A07 | All resource caps met; no unapproved installs, data publication or scope expansion. |
| A08 | Reproducible scripts/config/commands and redacted evidence preserved; independent Claude review and owner acceptance. |

PASS = all criteria met, even if XGBoost loses. FAIL = verified correctly implemented authorized experiment demonstrates infeasibility (e.g. cannot fit within approved caps); BLOCKED = prerequisite, integrity, quality, dependency, unclassified resource breach or implementation defect prevents valid completion. Synthetic test failure is implementation FAIL but F03 BLOCKED; preserve evidence and require reviewed fix/retest; NOT RUN = no authorized experiment. Report partial evidence without claiming PASS. FR-07.01/02/03/04/09 feasibility only; FR-07.05 calendar subset only; FR-04 and FR-08.05 quality evidence only. AT-07 and production NFRs remain untested. No anomaly accuracy, imputation, uncertainty, cross-building or Indian generalization claims.

## 11. Evidence and ownership
Keep private scripts, config, environment manifest, checksums, redacted commands/output, per-fold aggregate metrics and resource trace in approved scratch location; preserve F02 original log separately outside Git. Record source attribution: Miller et al., Scientific Data 7, 368 (2020), https://doi.org/10.1038/s41597-020-00712-x; dataset https://doi.org/10.5281/zenodo.3887306. Licensing hold unchanged. No public model or metric release pending review. Final report must include actual vs proposed limits, failures, corrections, acceptance ledger and next gate recommendation. No automatic F04 authorization.

Ownership exercise: independently implement weekly seasonal naive, MAE and longest identical finite run on synthetic data. Explain why random splitting leaks time information, why recursive 24h forecasts cannot use future actuals, why a complete meter can be stuck, and why a baseline can beat XGBoost. Explain WAPE denominator and physical versus committed memory.

## 12. Codex targeted diff verification — read-only
Read AGENTS.md, F03 v0.3 and v0.4, both latest review reports and relevant frozen references. Compare only changed paragraphs. Verify R1 pre-G3 auditor creation authority, synthetic quality/origin/split/confidentiality tests, hash binding and A04; verify all eleven clarifications in section 16 and no regression to B1–B4, N1–N10, C01–C16 or approved budgets. Return amendment ledger, material blockers, nonblocking notes, APPROVE DRAFT or REVISE and compliance declaration. Do not reopen settled design unless material safety, validity, authorization or feasibility issue exists. No commands, preflight, scripts, files, package queries, downloads, installs, fitting, Git or execution authorization. F03 NOT RUN; await Claude review and owner approval.

## 13. Claude Code independent targeted diff review — read-only
Read CLAUDE.md, F03 v0.3/v0.4, original R1 review, Codex latest diff and relevant frozen references. Verify R1 and section 16 only, including pre-G3 timing, exact tested auditor hashes, planted-marker confidentiality, cross-boundary suppression, A04 and budget wording. Confirm M1–M9, B1–B4, N1–N10 and C01–C16 are not regressed. Return targeted ledger, disagreements, material blockers, APPROVE DRAFT or REVISE and compliance declaration. Distinguish document verification from runtime evidence. No commands, files, preflight, queries, downloads, installs, training or authorization. After separately approved execution, audit evidence without duplicate acquisition or holdout rerun. No automatic F04 progression.

## 14. Revision history, correction ledger and status
v0.1: initial draft. v0.2: consolidated C01–C16, D-F03-a/b/c. v0.3: targeted revision after Codex APPROVE DRAFT and Claude REVISE; D-F03-d/e/f approved for documentation only. v0.4: D-F03-g approved R1 and all consolidated clarifications after Codex APPROVE DRAFT and Claude REVISE on v0.3. Supersedes v0.3 for planning only. Archive v0.1, v0.2 and v0.3; do not modify frozen SRS.

| Amendment | Retained resolution in v0.4 |
|---|---|
| C01 harness authorization | G2b, section 2 |
| C02 committed-memory containment | Job Object, section 3 |
| C03 private venv | Sections 2, 4 |
| C04 API and threads | Sections 4, 8 |
| C05 two contiguous HTTP ranges (D-F03-e) | Section 5 |
| C06 bounded parser and integrity | Section 5 |
| C07 F02 continuity | Section 5 |
| C08 clock and stale policy | Section 6 |
| C09 issuance/scoring | Sections 7, 8 |
| C10 recursive indexing | Section 8 |
| C11 coverage/ranking | Section 8 |
| C12 sealed holdout/manifest | Sections 6, 9 |
| C13 cumulative budgets | Section 3 |
| C14 synthetic tests | Sections 3, 9 |
| C15 aggregate metrics | Section 9 |
| C16 failure classification | Section 10 |

Remaining unverified: Job Object compatibility, venv packages and install footprint, LFS quota, full-series quality, clock semantics, native thread behavior, runtime and actual memory. Proposed active-process limit, parser field limit, automatic stale blocking policy and conditional dependency planning/installation ordering are author-selected implementation defaults for re-review, not measured facts or separately approved execution decisions. No holiday/term calendar, no direct multi-horizon model, no generalization or production claim. Source reviews: Codex F03 technical review and Claude independent review, 13 December 2026. F01 PASS inventory only; F02 PASS bounded feasibility only; F03–F08 NOT RUN. G0 preservation confirmation pending. No experiment or local environment change performed. All execution gates remain unauthorized.


## 15. Targeted revision ledger
| ID | v0.3 resolution |
|---|---|
| B1 | Sections 2–4: mandatory exact-venv containment repeat. |
| B2 | Section 2: G2b auditor/counter and G2c/G4 gate-specific private script authority. |
| B3 | Sections 2, 4: separate metadata plan and offline installation approvals. |
| B4 | Section 6: continuous stale runs, sealed boundary details. |
| N1 | Section 3: completion-port breach detection and swallowed-error test. |
| N2 | Section 5: two ranges, early prefix verification, full hash. |
| N3 | Section 6: exact multiplicity and reversal rejection. |
| N4 | Section 3: supervisor reservations and interruption markers. |
| N5 | Section 3: five-minute G5 reserve, 25-minute prior ceiling. |
| N6 | Section 5: deterministic extract serialization. |
| N7 | Section 9: deterministic recursive stub test. |
| N8 | Section 3: peak scratch accounting and proposed separate evidence allowance. |
| N9 | Section 6: clock/coverage caveats; no physical alignment claim. |
| N10 | Sections 4, 7: CPU-only package candidate and typo correction. |

Author-selected clarification: proposed 10 MiB preserved-evidence allowance, exact CSV serialization, metadata caps to be approved before G2d-plan, and mandatory repeat gate even for existing venv. These are not measured or execution-approved. Range 2, completion-port delivery, exact interpreter topology, dependency availability, full data quality and ML runtime remain unverified. Source basis: actual v0.2 Markdown and supplied Codex/Claude re-review reports. Targeted review pending; no canonical G1 approval hash established. No commands on the owner's laptop, acquisition, installs, model training or application development authorized or performed.

## 16. v0.4 targeted amendment ledger
| ID | Resolution |
|---|---|
| R1 | Sections 2, 9, 10: tested stdlib auditor/counter before G3; hash binding; A04. |
| Q01 | Section 3: electricity and dependency budgets separated. |
| Q02 | Sections 2, 4: final venv metadata inventory at G2b-repeat. |
| Q03 | Section 5: F02 January statistics verified before Range 2. |
| Q04 | Section 5: response validators recorded and checked; full hash authoritative. |
| Q05 | Section 6: generic holdout BLOCKED only for cross-boundary failure. |
| Q06 | Section 3: G2c time charged to ML budget. |
| Q07 | Section 3: completion-port and ledger reconciliation before success. |
| Q08 | Section 3: enforce pre-G5 deadline and reserve. |
| Q09 | Section 5: synthetic range-boundary and corrupt-suffix fixtures before G3. |
| Q10 | Section 2: retain G0 discrepancy reporting without silently reopening F02. |
| Q11 | Section 14: C05 terminology updated. |

Source basis: actual v0.3 Markdown and supplied Codex and Claude v0.3 targeted reviews. D-F03-g authorizes documentation only. Conservative author-selected details: hash-bind auditor/counter and require approved retest on change; block on inconsistent validator presence; charge the entire G2c stage to ML time. These are policy defaults, not measured results. No G1 hash approval, runtime test or execution authorization. F03 NOT RUN; F01/F02 accepted within existing bounds. Intended final planning revision, subject to targeted review; only material defects justify further revision.
