# TwinOps AI | F03 Machine Learning Feasibility Protocol
Version 0.1 | 13 December 2026 | Phase 2.1 | DRAFT — NOT AUTHORIZED FOR EXECUTION

## 1. Authority and objective
Establish reproducible CPU forecasting feasibility on the reference laptop using seasonal naive baselines and XGBoost. Measure MAE, RMSE, WAPE, coverage, runtime and peak memory. XGBoost need not win. This is an isolated feasibility spike, not production ML, model selection for deployment or application implementation.

Basis: TWINOPS_SRS.md (v1.0), TwinOps_Phase_2_Stage_2.1.md, TwinOps_F01_Environment_v1.0.md, TwinOps_F02_Dataset_Validation_v1.0.md and AGENTS.md, inspected locally for this draft. F01 PASS inventory only; F02 PASS bounded dataset only. D01/D02, all 16 modules, simulation-only policy and frozen SRS remain unchanged. F03–F08 NOT RUN. Stage 2.1 supersedes older agent phase-status wording only for approved planning/spikes.

F02 established 720/720 finite hourly readings for Robin_education_Kiera, January 1–30 2016; 346 distinct values, no observed gaps or duplicates. It did not establish annual completeness, meter health, physical clock alignment or ML accuracy. Weather is excluded from F03 initial scope; ASHRAE is not independent validation. Licensing redistribution hold applies to raw and transformed data and public extracts; model/metric publication requires review.

## 2. Owner decisions and execution gates
All limits below are proposals, not measured capacity or permissions. Approve this protocol only after Claude independently reviews it and Codex resolves material findings. Record owner approval and approved revision/hash. No command execution, acquisition, installation or training is authorized by this draft.

| Gate | Required before proceeding |
|---|---|
| G0 | Preserve F02 evidence outside Git; verify original SHA-256 and redact shared copy. Confirm F02 v1.0 is available locally. |
| G1 | Owner approves reviewed F03 scope, budgets, private scratch location and read-only preflight. |
| G2 | Verify Python, installed libraries, disk, power, memory and process monitoring. If dependencies missing, obtain separate install approval and repeat preflight. |
| G3 | Owner explicitly authorizes bounded acquisition and validation after G2 passes. |
| G4 | Full integrity and data-quality checks pass; owner approves training after reviewing train/validation quality and sealed holdout eligibility status. Fresh baseline required. |
| G5 | Freeze model choices, code, update policy and evaluation rules; owner authorizes final holdout run. |
| G6 | Claude audits evidence; owner records final PASS, FAIL or BLOCKED in v1.0. |

Default: one building only. No fallback or panel without amendment. No weather, ASHRAE, deep learning, anomaly fitting, masking/imputation experiments, hyperparameter search, Docker, GPU, API calls to paid models, Git changes or deployment. No full app files. No Phase 3.

## 3. Proposed resource envelope
Reference: Windows 11 Home, i5-1135G7 (4 cores/8 threads), 16 GiB installed, Python 3.11.9, Iris Xe shared memory. F02 parser peak 50 MiB is not an ML memory estimate. Run one coding agent and one experiment at a time, on AC power; close unused apps safely. Do not change pagefile, antivirus, BIOS, drivers or WSL configuration.

| Resource | Proposed hard limit / prerequisite |
|---|---|
| Available physical RAM | Two readings >=4096 MiB 60 s apart and immediate precheck before acquisition and fitting; stop below 2048 MiB during run. |
| Commit utilization | Start below 75%; stop at >=85% of current commit limit. Record paging counters; no claim of sustained paging from one reading. |
| Acquisition process tree | Peak summed working set <=256 MiB; record private bytes separately. |
| ML process tree | Peak summed working set <=1024 MiB; CPU threads <=2; no parallel folds. |
| Network payload | 170 MiB = 178,257,920 bytes total electricity acquisition including probes, discarded bytes and retries; no weather or package downloads. |
| Scratch storage | <=100 MiB total experiment files including extracts, scripts, logs and models; never store full wide CSV. |
| Free disk | >=2 GiB on scratch and system drives before each stage; stop below 1 GiB. |
| Time | Acquisition <=10 min wall clock, socket timeout 18 s; all fitting/evaluation <=30 min cumulative; each fit <=5 min. |
| Spend | INR 0. No paid services. |

Monitor system available RAM, commit, process-tree working set/private bytes, disk usage, elapsed time and transfer. Use external watchdog (target 250 ms polling, plus per-chunk checks), terminate only experiment process tree on breach; verify termination and clean partial outputs. Validate watchdog on harmless synthetic workload before acquisition. Sampled peaks are not guaranteed instantaneous maxima; if monitor unavailable, BLOCKED. Keep failure evidence; do not retry automatically or relax limits. Count child processes conservatively (shared pages may be double-counted).

## 4. Read-only preflight (after G1 only)
Record timestamp, AC power, CPU load, free disk, Docker/WSL processes, Python executable/version/architecture and package versions using importlib.metadata (numpy, pandas, scikit-learn, xgboost, pip). Check CPU compatibility and imports in monitored subprocess only after approval. Do not install or upgrade globally. Existing compatible libraries may be used; exact versions recorded and frozen. Missing/incompatible libraries: BLOCKED pending a separate pinned wheel/venv plan with download, installed size, disk, memory and license budgets. No implicit pip install or network resolution. Environment storage is not covered by the 100 MiB scratch allowance.

PowerShell baseline (run only after approval):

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

Record immediate precheck separately. Earlier F02 readings cannot substitute. Use owner-approved private scratch directory outside Git, not volatile TEMP alone. Redact usernames and absolute private paths in reports. Verify no raw data or credentials are included in shared logs.

## 5. Bounded acquisition and integrity
Source: BDG2 raw electricity, pinned revision 9b97ccbe90096aff42ed4fd6493bf7ae692d7118. Expected object length 174,239,039 bytes (166.17 MiB); expected LFS SHA-256 from F02 v1.0:

`039d909d8981e2d69eaeb366144e6ab7e84fa5e7e216aee42bddd95384a66418`

Pinned URL:
https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/9b97ccbe90096aff42ed4fd6493bf7ae692d7118/data/meters/raw/electricity.csv

Before body read, validate HTTPS destination (approved GitHub media host only), identity encoding, status 206 and exact Content-Range bytes 0-174239038/174239039, Content-Length 174239039. Alternatively accept 200 only for explicitly requested full-object GET with exact length and identity encoding; choose method before request. No automatic redirects/retries. Reject unexpected headers, unknown lengths or changed source. Stream <=64 KiB chunks; count actual payload bytes and update full SHA-256 before decoding. Enforce cap on every read. A full retry cannot fit remaining budget; stop on failure. No full-file buffering or pandas wide-file load.

Use standard-library streaming CSV parser with correct newline/quoted-field handling and bounded record size (proposed 256 KiB). Verify unique 1,579-column header, timestamp and selected building by name (not assumed index), all row widths, chronological grid, no extra records outside declared interval without flagging. Extract only original timestamp and Kiera raw token to private staging file; preserve blanks and invalid tokens. No silent deduplication or normalization. Atomically promote only after exact byte count, EOF and full hash match. Quarantine/delete incomplete extract according to owner-approved cleanup; retain aggregate failure log. Hash extract, record source revision, headers, byte count, parser version and timestamps. No data rows in report.

## 6. Data-quality gate before fitting
Expected source-clock grid: 2016-01-01 00:00 inclusive to 2018-01-01 00:00 exclusive, 17,544 hourly slots. Treat timestamps as source-clock labels; do not assert UTC, physical interval alignment or DST correctness. No weather join. Forecast claims are retrospective source-clock experiments only.

Audit each train/validation partition for row count, unique/absent timestamps, duplicate/reversed/out-of-grid rows, blank/nonnumeric/nonfinite, zero/negative, min/max, distinct ratio, longest unavailable run, longest identical consecutive finite run and distribution of runs >=6/24/168 hours. Missing timestamp breaks identical run. Preserve zeros as valid, exclude negative energy from eligible targets/features pending semantics; report separately. Flag long flatlines, don't automatically label faults or delete. Document holiday/closure context without inventing occupancy. No interpolation or forward fill in initial experiment. Build explicit hourly grid; missing/invalid values remain unavailable.

Proposed quality screen: >=90% finite nonnegative expected slots in each partition; no unresolved duplicate, order, schema or clock-grid ambiguity affecting lag construction; nonconstant training target; sufficient eligible origins (section 8). If any fails, BLOCKED pending reviewed amendment, not fallback or silent cleaning. Holdout quality audit is isolated: before model freeze expose only pass/fail eligibility and integrity, not target summaries, ranges or model errors; seal detailed test statistics and extract hash. If holdout fails, stop; do not tune against it. Release detailed holdout quality after final evaluation. Investigate clock convention separately before operational claims; no DST conversion in this spike.

## 7. Chronological evaluation and forecast contract
| Partition | Inclusive start / exclusive end | Potential hours |
|---|---|---|
| Initial train | 2016-01-01 / 2017-01-01 | 8,784 |
| Validation 1 | 2017-01-01 / 2017-04-01 | 2,160 |
| Validation 2 | 2017-04-01 / 2017-07-01 | 2,184 |
| Validation 3 | 2017-07-01 / 2017-10-01 | 2,208 |
| Final test | 2017-10-01 / 2018-01-01 | 2,208 |

Expanding history at fold boundaries; train through preceding partition only. Origin t means last available completed hourly reading, assumed available immediately for retrospective experiment; forecast t+1 or t+1..t+24. No target at or before t. Next-hour origins every hour; 24-hour origins once daily at source-clock 23:00 (first origin may precede partition). Target window must lie entirely in evaluation partition. Actual observations up to each origin may update lag features, but model weights remain frozen within fold/test. No future measured weather or annual statistics. Fit preprocessing and calendar averages only on training history. No random split. Final test model refit once on all pre-Oct 2017 history after validation freeze. No test-driven tuning or repeat test for improvement.

## 8. Models, features and common origins
Compare five methods on identical origins for each horizon: persistence (last observed value at t for all steps); daily seasonal naive (target minus 24h); weekly seasonal naive (target minus 168h); historical calendar average (training-only mean by weekday/hour, fallback hour mean then global training mean); XGBoost CPU regression.

Proposed fixed XGBoost configuration: objective reg:squarederror, tree_method hist, device cpu (verify version supports parameter), n_estimators 100, max_depth 3, learning_rate 0.05, subsample 1, colsample_bytree 1, random_state 42, n_jobs 2, max_bin 128. No search or early stopping. Use one one-step model per fold; for 24h recursively feed its predictions into future lag/rolling features, never actual future readings. Train features for target s: lags s-1, s-24, s-168; mean of previous 24 and 168 hours ending s-1; target hour and weekday (cyclic sine/cosine), weekend flag. Require complete finite nonnegative 168-hour context and valid target. No scaler needed. Exclude metadata annual consumption, weather, future occupancy. Clip all model predictions to >=0 under fixed policy; report clipping count. Baselines use same context eligibility. Model inputs must not contain target or future values; assert max source index <= origin for observed inputs and tag recursive predictions separately.

For each fold/horizon, denominator = all scheduled origins with target window within partition, regardless of missingness. Eligible origin requires full 168-hour context and all target values valid. Common eligible origins fixed before scoring, no model-specific dropping; failed prediction counts as failure, not exclusion. Proposed minimum >=80% eligible origin coverage in every fold/horizon, >=500 next-hour and >=20 daily 24h origins per fold; training >=1000 valid one-step examples per fit. Report exclusions by reason, forecast success coverage and per-model counts. If threshold fails, BLOCKED before final test. Test eligibility status only before freeze.

## 9. Metrics, tests and reproducibility
MAE = mean absolute error (kWh); RMSE = square root of mean squared error (kWh); WAPE = 100 * sum absolute error / sum absolute actual, undefined if denominator zero. Report next-hour and 24h separately; 24h pooled across all 24 steps and per lead 1–24. Report each fold and pooled validation (aggregate errors, not unweighted average of fold RMSE/WAPE), final test separately. Record sample counts, coverage, bias (mean prediction minus actual), clipping, training/inference wall time, peak process-tree working set, minimum system RAM, commit peak, package versions, CPU threads, seed, code/config/extract hashes. No performance superiority threshold; compare honestly against best validation baseline.

Before real fitting, run synthetic unit checks: exact seasonal lag indexing, rolling window excludes target, fold boundaries, missing context rejection, zero WAPE denominator, duplicate rejection, flatline run calculation, 24h recursion with future actuals perturbed (predictions unchanged), calendar averages fitted only on train. Verify reproducibility by repeating one small synthetic fit with fixed seed and comparing predictions within absolute tolerance 1e-6 kWh; report tolerance failures. Freeze scripts/config before holdout; record exact commands and outputs. No rerun of final test for tuning; interrupted final run requires owner review and disclosure of any exposed results.

## 10. Acceptance ledger and decision
| ID | Mandatory evidence for PASS |
|---|---|
| A01 | Reviewed protocol, explicit approvals G0–G5 and fresh prechecks. |
| A02 | Exact full-object bytes and SHA-256 match; private extract hash and provenance. |
| A03 | Quality screens and common-origin coverage pass; limitations documented. |
| A04 | Synthetic leakage and reproducibility tests pass. |
| A05 | Seasonal naive and XGBoost plus other declared baselines complete both horizons and all folds/test on CPU. |
| A06 | MAE/RMSE/WAPE or explicit undefined reason, coverage, runtime and peak memory recorded. |
| A07 | All resource caps met; no unapproved installs, data publication or scope expansion. |
| A08 | Reproducible scripts/config/commands and redacted evidence preserved; independent Claude review and owner acceptance. |

PASS = all criteria met, even if XGBoost loses. FAIL = completed authorized test demonstrates a criterion failure (e.g. leakage or nonreproducibility); BLOCKED = prerequisite, integrity, resource, quality or dependency prevents valid completion; NOT RUN = no authorized experiment. Report partial evidence without claiming PASS. FR-07.01/02/03/04/09 feasibility only; FR-07.05 calendar subset only; FR-04 and FR-08.05 quality evidence only. AT-07 and production NFRs remain untested. No anomaly accuracy, imputation, uncertainty, cross-building or Indian generalization claims.

## 11. Evidence and ownership
Keep private scripts, config, environment manifest, checksums, redacted commands/output, per-fold aggregate metrics and resource trace in approved scratch location; preserve F02 original log separately outside Git. Record source attribution: Miller et al., Scientific Data 7, 368 (2020), https://doi.org/10.1038/s41597-020-00712-x; dataset https://doi.org/10.5281/zenodo.3887306. Licensing hold unchanged. No public model or metric release pending review. Final report must include actual vs proposed limits, failures, corrections, acceptance ledger and next gate recommendation. No automatic F04 authorization.

Ownership exercise: independently implement weekly seasonal naive, MAE and longest identical finite run on synthetic data. Explain why random splitting leaks time information, why recursive 24h forecasts cannot use future actuals, why a complete meter can be stuck, and why a baseline can beat XGBoost. Explain WAPE denominator and physical versus committed memory.

## 12. Codex handoff prompt (draft review now; execution only later)
Read AGENTS.md, TWINOPS_SRS.md, TwinOps_Phase_2_Stage_2.1.md, TwinOps_F01_Environment_v1.0.md, TwinOps_F02_Dataset_Validation_v1.0.md and this F03 v0.1 protocol completely. Phase 2.1 planning only. Review the proposed limits, exact source/hash, streaming parser, watchdog, dependency strategy, sealed holdout, origin eligibility, recursive forecast and acceptance criteria. Identify contradictions, feasibility blockers and required amendments. Return a read-only review and proposed command plan; do not run preflight, download, install, create scripts/files, train, edit project, commit or push. Wait for explicit owner approval of the reviewed revision.

After separate owner authorization of G1, perform only G2 preflight and report evidence; stop. After explicit G3 approval, run only bounded acquisition and quality audit, seal holdout and report; stop. After G4 approval and fresh baseline, run synthetic checks and validation fitting under caps; stop and submit frozen config and validation evidence. Only after G5 approval execute final test once. At each stage enforce watchdog, stop on breach, preserve redacted evidence and report exact commands, measured results, blockers and requirement IDs. Do not self-authorize any stage. No application development.

## 13. Claude Code independent review prompt
Read CLAUDE.md and the same SRS, Stage 2.1, F01/F02 final documents and F03 v0.1. Independently audit the draft before any execution: recompute byte and calendar arithmetic; check source integrity, parser/monitor assumptions, resource caps, package approval, missingness rules, common-origin denominator, fold boundaries, recursive leakage, test sealing and acceptance criteria. Distinguish blocking issues from nonblocking improvements. Return APPROVE DRAFT or REVISE with numbered corrections and rationale. No commands beyond reading documents, no downloads, installs, edits or training. After authorized Codex stages, inspect exact scripts, hashes, logs and aggregate metrics without rerunning acquisition/test unless owner separately approves. Verify watchdog and leakage tests, resource compliance, common-origin scoring and final decision. State what was audited versus independently reproduced. Do not grant execution permission or begin F04.

## 14. Open decisions and current status
Owner must approve one-building scope, 170 MiB electricity-only transfer, 100 MiB scratch, 256 MiB parser and 1 GiB ML tree caps, two CPU threads, runtime limits, quality/coverage screens, private evidence location and staged approvals. Dependency availability, watchdog behavior, full-series quality, clock semantics, CPU runtime and actual memory remain unverified. Proposed caps and model settings are author-selected conservative defaults, not prior measured results. No experiment has been run in preparing this document. F03 NOT RUN; execution blocked until reviewed protocol and separate resource prerequisites are satisfied.
