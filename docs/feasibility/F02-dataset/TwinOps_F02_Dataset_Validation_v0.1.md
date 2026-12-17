# F02 | BDG2 dataset feasibility protocol
Version 0.1 | 13 December 2026 | Phase 2.1

## Authorization and scope
F01 inventory passed. F02 is authorized for bounded source and sample inspection only. F02 results are NOT RUN; no dataset has been independently downloaded or inspected in this report. SRS v1.0 remains frozen; FR-04, FR-07-09 are the primary traceability groups. No application implementation, model training, package installs, Docker pulls, paid services, commits or deployment.

## Source and inspection sequence
- Primary source: https://github.com/buds-lab/building-data-genome-project-2
- Inspect repository README, data documentation, release/file listing and actual dataset license. Record source URLs, revision/date, attribution and restrictions; distinguish code license from data license. If ambiguous, stop redistribution and report.
- Record file names, compressed/uncompressed sizes if available, schema, meter types, units, timestamps, timezone/DST policy, weather sources and join keys. Do not infer units or convert them without evidence.
- Select one educational-use building with electricity readings and matching weather if available. Record building ID, selection rationale and provenance. If no suitable building is found, report alternatives rather than silently changing the target.
- Inspect a bounded sample (initial target up to 30 days hourly, about 720 observations if hourly). Report actual rows, coverage, duplicates, missing values and contiguous gaps, invalid values and weather join coverage. Do not equate missing with zero. Do not assume negative values invalid without meter semantics.
- Inspect ASHRAE overlap using source documentation and available identifiers; do not claim independent evaluation without evidence. Keep historical meter observations, synthetic IoT and BOPTEST virtual buildings separate. Do not claim equipment-level fault labels from whole-building meters.

## Resource guardrails
Start with metadata only. No Docker needed. Use standard-library streaming CSV/zip tools if suitable; no dependency installation. Proposed sample transfer cap 25 MiB and local temporary storage cap 100 MiB, peak process memory cap 256 MiB for F02. These are conservative experiment limits, not product targets. Do not download full archives or bypass caps; if a small sample cannot be accessed, report BLOCKED for sample inspection and request approval. Use an OS temporary folder for bounded samples, no raw data in Git; record paths and clean only files created for this experiment with permission. Stop sample processing if available RAM falls below 2 GiB; metadata inspection may continue. Heavy F03-F05 require controlled baseline with proposed 4 GiB available.

## Leakage-safe baseline plan (no training)
Propose chronological train/validation/test boundaries (e.g. 70/15/15 on a longer usable series, not the 30-day inspection sample). Record actual date boundaries and minimum history requirements in F03. Fit preprocessing on train only; compute lag/rolling features from past observations only; use only weather information available at forecast issue time or label retrospective weather experiments. Seasonal naive baseline before XGBoost. Evaluate MAE, RMSE and WAPE where denominator is valid. Do not fabricate fault labels or metrics.

## Codex lead task
Read AGENTS.md, TWINOPS_SRS.md, TwinOps_Phase_2_Stage_2.1.md, TwinOps_F01_Environment_v1.0.md and this protocol. Inspect the official BDG2 source and bounded sample within the guardrails. Return exact source URLs, revision, license evidence, file/schema inventory, sample statistics, resource use, limitations, leakage-safe plan and PASS/FAIL/BLOCKED recommendation. Do not install, train, scaffold, edit tracked files, commit or push. If access or limits block sampling, stop and report. Return findings for review.

## Claude Code independent review
Read CLAUDE.md, the SRS, F01 v1.0, this protocol and Codex findings. Independently verify source/license, units, time handling, missingness, selection bias, weather availability, ASHRAE overlap, leakage, sample limits and provenance. Separate measured evidence from assumptions. Avoid duplicate downloads. Return corrections, unresolved blockers and gate recommendation; do not modify files or train models.

## Gate acceptance and output
PASS only when a usable bounded subset is documented with licensing evidence, schema/units/time coverage, actual quality statistics and a leakage-safe baseline plan. Metadata-only findings are partial, not PASS. Record source revision, commands, sample size, elapsed time, peak memory if measurable, transfer/storage, results, limitations and decision. If any mandatory evidence is absent, report BLOCKED or partial and request the smallest next experiment. F03 remains unauthorized until F02 review and memory baseline. Final F02 report will be issued in matching PDF and Markdown after evidence review.
