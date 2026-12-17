# TwinOps AI | F02 final dataset feasibility decision
Version 1.0 | 13 December 2026 | Phase 2.1

## 1. Decision and authority
**PASS — bounded dataset feasibility only.** Supersedes F02 v0.2 interim BLOCKED status. F01 remains PASS (inventory only). F03 protocol drafting may proceed; execution is NOT AUTHORIZED. F04–F08 remain NOT RUN. SRS v1.0, D01/D02, all 16 modules and simulation-only policy remain unchanged. No application implementation, installation, training, Git changes or deployment is authorized by this decision.

Basis: original F02 v0.1 and revised v0.2 Markdown protocols and Stage 2.1 plan directly inspected; owner PowerShell output; Codex initial and continuation reports; Claude initial and final independent reviews supplied in conversation. Claude reports checking the complete evidence log and its hash, reviewing scripts and matching outputs. This review did not access the Windows log, rerun scripts or retrieve source data. Measurements are agent-reported and audited, not independently reproduced here.

## 2. Acceptance ledger
| Criterion | Evidence | Decision |
|---|---|---|
| Source, revision, inventory | Pinned BDG2, metadata and LFS pointers | PASS |
| Licensing evidence | Three records; redistribution held | PASS |
| Schema, units, time coverage | Actual hourly sample; kWh; clock limitations recorded | PASS |
| Usable educational subset | 720/720 finite; minimum 648/720 | PASS |
| Quality statistics | Missingness, gaps, duplicates, invalid, zero, negative, range | PASS |
| Weather availability and join | Robin 720/720 keys; feature gaps measured | PASS |
| ASHRAE overlap | Building 105/site 1; no independent claim | PASS |
| Leakage-safe baseline plan | Raw-first, chronological rolling origins, final holdout | PASS |
| Resource and command evidence | Within caps; log audited by Claude | PASS |
| Independent review | Claude PASS with corrections E1–E9 | PASS |

The v0.1 criterion requires a usable bounded subset, licensing evidence, schema/units/time coverage, actual quality statistics and leakage-safe plan. v0.2 preserves these and adds continuation controls. DST windows and extra buildings were optional and owner-gated; omission is compliant. License resolution is not required for this gate. Full-year quality and ML performance are not accepted.

## 3. Source and provenance
Repository: https://github.com/buds-lab/building-data-genome-project-2

Pinned revision: `9b97ccbe90096aff42ed4fd6493bf7ae692d7118` (2023-10-14). Publication: Miller et al., Scientific Data 7, 368 (2020), https://doi.org/10.1038/s41597-020-00712-x. Dataset: https://doi.org/10.5281/zenodo.3887306. Weather: NOAA NCEI ISD-Lite via BDG2; Robin, January 2016, accessed 13 December 2026.

Metadata: 1,636 unique buildings, 19 sites, 32 columns, 3,053 meter associations; 1,578 electricity buildings, 604 educational electricity buildings across 15 sites, 542 mapped to ASHRAE. 1,449 mapped buildings overall. Documented 2016–2017 hourly coverage gives 17,544 potential slots per meter, not measured completeness. Raw electricity wide CSV 174,239,039 bytes; weather long CSV 19,457,782 bytes. Energy kWh; volume litres per BDG2 documentation. Meter interval start/end and DST conventions unknown.

Primary: Robin_education_Kiera, college classroom, Robin, 4,703 m², five floors, Europe/London, steam heating (not proof of separate steam meter). Pre-registered fallbacks Robin_education_Della and Robin_education_Lashandra, same-site classroom candidates sorted by ID; neither evaluated. Selection precedes reading values. Geometry must be illustrative; no actual room/equipment layout or fault labels established.

## 4. Memory and resource compliance
| Metric | Limit | Reported result |
|---|---|---|
| Owner baseline (65 s apart) | 2 GiB hard; 3 GiB recommended | 5,791 / 5,945 MiB |
| Codex baseline (61 s apart) | Same | 5,365 / 5,404 MiB |
| Minimum sampled available RAM | 2 GiB | 5,234.49 MiB (5.11 GiB) |
| Peak Python working set | 256 MiB | 50.004 MiB |
| Time-series response payload | 25 MiB | 10 MiB |
| Including metadata | 25 MiB | 10,757,784 B (10.259 MiB) |
| Temporary storage | 100 MiB | 15,500 B log; no raw files |
| Sample | One building, 30 days | Compliant |
| Dependencies / spend | Standard library / INR 0 | Compliant |

Owner committed bytes 12,218,691,584 / 12,604,141,568; limit 27,059,904,512; page inputs/sec 0 / 83. Codex page inputs/sec 114 / 87. Snapshots do not establish sustained paging pressure. Windows 11 Home, i5-1135G7, 16 GiB RAM, Python 3.11.9, connected power. 3,234 reported memory checks, approximately 50 ms watcher plus explicit checks. Minimum margin above hard limit 3.11 GiB. Memory constraint resolved for this run only; repeat baseline for future work. Sampled monitoring cannot prove absence of transient breaches. Diagnostic elapsed 2.922 s total (HTTP 2.626 s), not product benchmark.

## 5. Retrieval and reproducibility
Pinned media URL prefix: https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/9b97ccbe90096aff42ed4fd6493bf7ae692d7118/data/

| Object path | Inclusive range | Bytes |
|---|---|---|
| metadata/metadata.csv | 0–272023 | 272,024 |
| meters/raw/electricity.csv | 0–8388607 | 8,388,608 |
| weather/weather.csv | 0–2097151 | 2,097,152 |

All three returned 206 with exact Content-Range, total object length, identity encoding and validated length. No retries. Reads <=65,536 bytes; timeout 18 s. Payload includes discarded records, excludes transport overhead. Complete metadata hash matched LFS; sample hashes cover ranges only.

- Metadata SHA-256: `992d0b29f24f96ad4332bc4dbb534b7bdd7dd2689aad093f94e93068ecddca02`
- Electricity range SHA-256: `01de9cfe08bebc39fae49b973277e73e82e5ffc6a9b3a0ba1dd6a797d7743cff`
- Weather range SHA-256: `f99b63e238b260ad035bd0da5ad43fa2178a8b3f26a628410c2e3f74b8d84287`
- Evidence log SHA-256: `C9B2E0BD646FE2ED450D4A2D1FBC38ED4DA61A1BCBC7947EFC314BBD999DB1A4`

Commands reported: Get-Content for five project documents; Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory (AvailableMBytes, CommittedBytes, CommitLimit, PagesInputPersec), twice about one minute apart; battery/CPU/Docker process checks; python --version; standard-input scripts via `python -I -B -`. Scripts validate range headers before reading, count actual bytes, preserve complete records, abort on resource breach. Full commands and outputs reside in `%TEMP%/TwinOps_F02_v02_20261213_2248_review.txt`. Claude reports hash match. Owner should preserve a verified redacted copy outside Git before temporary cleanup; original log not supplied here. No absolute private paths included.

## 6. Electricity quality
Window: 2016-01-01 00:00 inclusive to 2016-01-31 00:00 exclusive; last included hour January 30 23:00. Raw source, original timestamps, no normalization or imputation. Header 1,579 unique columns (timestamp + 1,578 buildings), Kiera index 128 (zero-based), inspected widths valid.

| Metric | Result |
|---|---|
| Expected / actual / unique hours | 720 / 720 / 720 |
| Finite / completeness | 720 / 100% |
| Missing timestamps / duplicate / reversals | 0 / 0 / 0 |
| Blank / nonnumeric / nonfinite | 0 / 0 / 0 |
| Zero / negative | 0 / 0 |
| Longest unavailable run | 0 hours |
| Distinct values | 346 |
| Min / max | 23.3036 / 152.0 kWh |

Screen passed (90%, 648 finite hours). Distinct-value ratio 48.06%; repetition alone is not evidence of a stuck meter. Longest identical consecutive run not measured; check before F03 fitting. January holiday context may explain low load, not necessarily faults. Duplicate checks limited to inspected window; no full-file claims.

## 7. Weather quality and join
| Feature | Finite | Missing | Missing % | Longest gap |
|---|---:|---:|---:|---:|
| Air temperature | 720 | 0 | 0 | 0 h |
| Cloud coverage | 142 | 578 | 80.28 | 89 h |
| Dew temperature | 720 | 0 | 0 | 0 h |
| Precipitation 1h | 0 | 720 | 100 | 720 h |
| Precipitation 6h | 60 | 660 | 91.67 | 11 h |
| Sea-level pressure | 715 | 5 | 0.69 | 2 h |
| Wind direction | 720 | 0 | 0 | 0 h |
| Wind speed | 720 | 0 | 0 | 0 h |

Robin found by scanning site IDs. 720 unique ordered weather keys; no duplicate or missing hours; exact grid equality with electricity, 100% string-key join. All eight features complete: 0/720; five candidate features (air, dew, wind direction/speed, pressure) complete: 715/720 (99.31%). All missing tokens blank. No combined dataset saved.

Cloud coverage all 142 populated values zero: suspect encoding/source quality, exclude initially. One-hour precipitation entirely missing, not zero rainfall. Six-hour precipitation range -1 to 60, seven negatives: suspect sentinel and scaling. Claude proposes ISD-Lite trace code -1 and tenths-mm scaling; unverified for BDG2, do not convert or assert 60 means 6 mm. Check reporting cadence and source format before use. Wind direction 0–360, three zero direction and three zero speed values: calm-code hypothesis, coincidence untested. Use circular encoding only after semantics established. Air temperature -3.8 to 14.9 C; dew -8.9 to 12.9 C; pressure 978.7–1031.5 hPa; wind speed 0–12.9 m/s.

January London GMT cannot distinguish meter wall clock from standard time. String-key equality does not establish physical interval alignment or forecast-time availability. Preserve original timestamps; investigate DST and interval semantics before weather-dependent operational claims.

## 8. Licensing and scope limitations
Pinned repository LICENSE nonstandard Attribution-ShareAlike 4.0 Unported; historical repository v1.0 MIT; archived dataset DOI CC BY 4.0. Sources: pinned repository LICENSE, https://github.com/buds-lab/building-data-genome-project-2/blob/v1.0/LICENSE and https://api.datacite.org/dois/10.5281/zenodo.3887306. Not interchangeable; no legal determination. Hold redistribution of raw/transformed data and public extracts; review model/metric publication and NOAA/WMO terms (unverified station-specific concern). No assumption that archive equals LFS objects. Preserve attribution. ASHRAE building 105/site 1 overlap prohibits independent-validation claim absent exclusion evidence. Historical, replayed, imputed, predicted, synthetic, simulated, BDG2-cleaned and illustrative geometry remain distinct. BDG2 and BOPTEST separate. No equipment fault ground truth or Indian climate/tariff generalization.

## 9. Corrections and traceability
E1: memory resolved only for run. E2: report both complete-case counts. E3–E5: weather encoding hypotheses explicitly unverified; exclusions retained. E6: FR-04.03, FR-07.05, FR-09.07, FR-08.05 partial feasibility only (deduplication not exercised, clock/issue-time unresolved, no real electricity gaps, stale detection untested). E7: string-key alignment only. E8: final quarter differs from preceding summer fold, not necessarily unseen season. E9: private path redacted. All incorporated here.

FR-04.01/02/05/09 and FR-05.02: bounded source feasibility supported, not implemented. FR-07.01/02/03/04/09, FR-08.01/02 and FR-09.01/08: input evidence or plan only, no model or pipeline acceptance. DOC-12: bounded dataset evidence documented. AT-04/07/08/09 and all NFR performance targets remain NOT RUN. No SRS requirement is marked implemented.

## 10. F03 drafting boundary — execution blocked
Proposed acquisition: full raw electricity object streamed once, 174,239,039 B (166.17 MiB), keep only selected columns; full SHA-256 compare to LFS OID `039d909d8981e2d69eaeb366144e6ab7e84fa5e7e216aee42bddd95384a66418`. F02 cap cannot cover this route. Proposed electricity-only cap 170 MiB (178,257,920 B), including probes/retries; no full retry within cap. Weather full object would bring combined payload to 184.72 MiB before overhead; not authorized under proposed cap. No weather download initially; use calendar/load baselines. Alternative acquisition routes not evaluated. Panel optional, owner approval required; same wide rows cost no extra transfer but more processing. Keep primary building only by default. Storage 100 MiB proposed for extracted data/evidence, not full source file. Separate dependency/install budget and ML peak-memory cap must be approved; 50 MiB F02 parser peak is not a training estimate.

Preconditions: approve separate F03 protocol, transfer/storage/dependency/runtime and memory limits, confirm disk and installed libraries, two fresh readings at least 4 GiB available about one minute apart and immediate precheck; define abort threshold and monitor training/child processes. No Docker, GPU requirement or paid services. Preserve evidence log. If acquisition or quality fails, stop before fitting. No execution authorized by this document.

Proposed chronological design: initial train 2016 (8,784 potential hours); expanding validation Jan–Sep 2017 (6,552); untouched final Oct–Dec 2017 (2,208). Quarterly folds Jan–Mar, Apr–Jun, Jul–Sep; freeze final evaluation and update policy before test. Validate actual coverage, duplicate/order, missing/invalid/zero/negative, flatlines, gap distribution, clock convention and usable history first. Full-file quality audit must not guide model selection using holdout outcomes. Raw-first; fit transformations only on allowed history; causal lags/rolling; no crossing target boundaries; explicit issue-time features or recursive predictions for 24h. Future observed weather only labelled oracle experiment. Compare persistence, daily/weekly seasonal naive, calendar average, XGBoost on common eligible origins; MAE/RMSE/WAPE (valid denominator), coverage, runtime, peak memory. CPU reproducibility is the F03 gate, not XGBoost superiority. No training yet. Controlled masking 10/30/50% and 3/12/24h outages on observed truth only, later empirical gaps; separate authorization.

## 11. Handoff
F01 PASS inventory; F02 PASS bounded feasibility; F03 NOT RUN / execution blocked pending approved protocol and fresh baseline; F04 3D, F05 simulation, F06 infrastructure, F07 AI, F08 BIM NOT RUN. Phase 2.1 remains in progress. No full development or Phase 3.

Owner: preserve redacted evidence and approve F03 draft scope/budgets separately. Codex: draft protocol only, no acquisition or installs. Claude: independently review draft, resource controls and leakage before owner authorization. Ownership exercise: implement longest consecutive identical finite-value run and explain why completeness does not establish sensor health. Review question: why does wide CSV make extra buildings cheap in transfer but extra months expensive?
