# TwinOps AI — F03 G1 Canonical Protocol Approval Record v1.0

**Date:** 14 December 2026  
**Phase:** 2.1 — Feasibility validation  
**Gate:** G1 — Canonical protocol freeze  
**Protocol:** F03 v0.4  
**Recommended verdict:** **PASS — pending independent verification and formal owner acceptance**  
**F03 ML experiment:** NOT RUN  
**G2a and subsequent gates:** NOT AUTHORIZED

---

## 1. Executive summary

The F03 v0.4 protocol has been inspected without modification, and its exact SHA-256 candidate checksum has been established.

The observed file size matches the expected 39,611 bytes. The protocol matches the previous v0.4 review snapshot, including its intentionally retained status header.

G0 is formally accepted and closed. Both preserved F02 evidence files remain accessible, retain their accepted checksums and occupy 31,000 bytes of the approved separate evidence allowance.

The owner decisions D-F03-a through D-F03-j, mandatory implementation safeguards I01–I05, resource envelope, private workspace plan and staged authorization boundaries are recorded below.

### G1 verification summary

| Verification | Result |
|---|---|
| G0 formal owner acceptance | PASS — CLOSED |
| G0 independent recommendations | Both PASS |
| Six G0 corrections | Accepted |
| Canonical protocol size | 39,611 bytes — exact match |
| Candidate protocol SHA-256 | Established |
| Protocol unchanged | Verified |
| Owner decision register | Complete |
| Resource envelope | Recorded |
| Private storage boundaries | Verified |
| Existing evidence integrity | Verified |
| Evidence accounting | 31,000 bytes |
| Independent G1 checksum verification | Pending |
| Formal G1 owner acceptance | Pending |
| F03 runtime feasibility | NOT RUN |
| Additional expenditure | ₹0 |

**G1 recommendation:** PASS, subject to independent Claude Code verification and formal owner acceptance.

---

## 2. Owner authorization and scope

### 2.1 Authorization received

| Decision or gate | Current authorization |
|---|---|
| G0 final acceptance | APPROVED — PASS CLOSED |
| D-F03-h | Retain F03 v0.4 unchanged |
| D-F03-i | Accept I01–I05 |
| D-F03-j | Approve separate 10 MiB evidence allowance |
| G1 | AUTHORIZED |
| G2a | NOT AUTHORIZED |
| G2b–G6 | NOT AUTHORIZED |

G1 authorizes document integrity verification, decision recording, budget-policy recording and read-only verification of existing private storage.

It does not authorize technical feasibility execution.

### 2.2 Required reference documents

All seven required Markdown documents were accessed and read.

| Document | Observed size | Availability |
|---|---:|---|
| `AGENTS.md` | 2,507 B | Readable |
| `TWINOPS_SRS.md` | 33,413 B | Readable |
| `TwinOps_Phase_2_Stage_2.1.md` | 6,285 B | Readable |
| `TwinOps_F01_Environment_v1.0.md` | 4,638 B | Readable |
| `TwinOps_F02_Dataset_Validation_v1.0.md` | 14,525 B | Readable |
| `TwinOps_F03_ML_Feasibility_Protocol_v0.4.md` | 39,611 B | Readable |
| `TwinOps_F03_G0_Acceptance_v1.0.md` | 3,541 B | Readable |

The six previously reviewed project and protocol documents matched their earlier read-only review snapshots.

### 2.3 Additional review evidence availability

| Review evidence | Availability |
|---|---|
| Codex final v0.4 targeted verification | Available in conversation |
| Claude Code final v0.4 targeted verification | Standalone report unavailable locally |
| Codex G0 execution report | Available in conversation |
| Claude Code G0 independent report | Standalone report unavailable locally |
| Consolidated G0 acceptance | Available locally |

No standalone copies of the four individual reports were found in the checked project and matching local document locations.

The formal G0 acceptance record and owner-supplied consolidated decisions provide the available approval evidence. Missing standalone reports have not been reconstructed.

---

## 3. G0 closure reference

### 3.1 Formal closure

**Reference:** `TwinOps_F03_G0_Acceptance_v1.0.md`

| Acceptance component | Recorded decision |
|---|---|
| Codex execution verdict | PASS |
| Claude Code independent verdict | PASS |
| Consolidated technical verdict | PASS |
| Formal owner acceptance | APPROVED |
| Remaining material blockers | None |
| Final G0 status | **PASS — CLOSED** |

G0 was explicitly delegated to Codex by the owner. Claude Code subsequently performed independent read-only verification.

### 3.2 Accepted G0 corrections

| ID | Accepted correction |
|---|---|
| G0-C01 | The separate evidence allowance is formally approved through D-F03-j. |
| G0-C02 | No sensitive-content redaction was necessary. The review copy is identical to the preserved original. |
| G0-C03 | G0 execution was explicitly delegated to Codex by the owner. |
| G0-C04 | Require reproducible command transcripts from G2 onward. |
| G0-C05 | Preserve documented verification limitations. |
| G0-C06 | Designate the preserved private original as authoritative F02 execution evidence. |

All six corrections are accepted and carried forward.

### 3.3 Authoritative preserved evidence

**Private directory**

```text
%USERPROFILE%\TwinOps-Private\F03\evidence\F02
```

**Authoritative original**

```text
TwinOps_F02_v02_20261213_2248_review.txt
```

**Separate review copy**

```text
TwinOps_F02_v02_20261213_2248_review_redacted.txt
```

### 3.4 G1 read-only evidence verification

| Artifact | Expected size | Observed size | SHA-256 |
|---|---:|---:|---|
| Preserved original | 15,500 B | 15,500 B | Exact match |
| Review copy | 15,500 B | 15,500 B | Exact match |
| **Total** | **31,000 B** | **31,000 B** | Verified |

Both files returned the accepted SHA-256:

```text
C9B2E0BD646FE2ED450D4A2D1FBC38ED4DA61A1BCBC7947EFC314BBD999DB1A4
```

The preserved private original remains authoritative.

No duplicate evidence was created. No original or preserved evidence was modified.

### 3.5 Evidence allowance

D-F03-j approves the separate evidence allowance, including the existing G0 files.

| Property | Value |
|---|---:|
| Approved evidence allowance | 10,485,760 bytes |
| Existing evidence usage | 31,000 bytes |
| Remaining allowance | **10,454,760 bytes** |
| Current utilization | 0.296% |

G1 created no additional evidence files.

---

## 4. Canonical protocol candidate integrity

### 4.1 Exact protocol identification

| Property | Observed value |
|---|---|
| Filename | `TwinOps_F03_ML_Feasibility_Protocol_v0.4.md` |
| Document version | 0.4 |
| Document date | 13 December 2026 |
| Phase | 2.1 |
| Expected file size | 39,611 bytes |
| Observed file size | **39,611 bytes** |
| Size discrepancy | 0 bytes |
| Hash algorithm | SHA-256 |
| Hashing method | PowerShell `Get-FileHash` |
| Last-write timestamp | `2026-12-14T00:00:21.5172198+05:30` |
| Hashing started | `2026-12-14T00:17:05.1282653+05:30` |
| Hashing completed | `2026-12-14T00:17:05.2011366+05:30` |
| Timezone | IST, UTC+05:30 |
| File size changed during hashing | No |
| Last-write timestamp changed during hashing | No |
| Previous review snapshot match | Yes |

### 4.2 Candidate canonical SHA-256

```text
63C741A28A139E05619A734BC5C696A37539DEFBB86CBF5A8A77D8977EACC71D
```

**Exact byte size:** `39611`

**Checksum status:** CANDIDATE — pending independent verification and formal owner acceptance.

No pre-existing expected protocol SHA-256 was supplied. This value was calculated directly from the existing Markdown file bytes.

It must not be represented as an independently accepted canonical checksum until Claude Code verifies it and the owner records acceptance.

### 4.3 Exact hashing command

```powershell
Get-FileHash `
    -LiteralPath 'TwinOps_F03_ML_Feasibility_Protocol_v0.4.md' `
    -Algorithm SHA256
```

The full verification command, including size and timestamp safeguards, is recorded in Section 11.

### 4.4 Intentionally retained protocol header

The inspected document retains the following header:

```text
Version 0.4 | 13 December 2026 | Phase 2.1 | OWNER-SELECTED REVISION — PENDING TARGETED DIFF REVIEW — NOT AUTHORIZED FOR EXECUTION
```

This wording is intentionally preserved under D-F03-h.

Approval and execution status are recorded separately through this approval record and subsequent owner decisions.

No encoding changes, byte-order-mark changes, line-ending normalization, content edits or status-header modifications were performed.

### 4.5 Proposed integrity binding

Upon independent verification and formal owner acceptance, the following combination should identify the approved protocol baseline:

```text
Document: TwinOps_F03_ML_Feasibility_Protocol_v0.4.md
Version: 0.4
Bytes: 39611
Algorithm: SHA-256
Digest: 63C741A28A139E05619A734BC5C696A37539DEFBB86CBF5A8A77D8977EACC71D
```

Any subsequent discrepancy must be reported before dependent execution proceeds.

---

## 5. Reviewer approvals and consolidated decision

### 5.1 Final v0.4 review status

| Reviewer | Recorded recommendation | Evidence basis |
|---|---|---|
| Codex | APPROVE DRAFT | Previous targeted review available in conversation |
| Claude Code | APPROVE DRAFT | Owner-reported consolidated approval |
| Consolidated protocol decision | Retain v0.4 unchanged | D-F03-h |

The original standalone Claude Code v0.4 review was unavailable during this inspection. Its verdict is recorded from the owner-supplied approval context.

The final Codex review established:

- R1 incorporated.
- Q01–Q11 incorporated.
- B1–B4 retained.
- N1–N10 retained.
- C01–C16 retained.
- No identified material regression.
- I01–I05 carried forward through owner acceptance.

### 5.2 Approval boundary

| Decision | Status |
|---|---|
| Protocol design approval | Accepted through documented owner decisions |
| Retention of v0.4 unchanged | Approved |
| G1 candidate checksum | Established |
| Independent G1 checksum verification | Pending |
| Formal G1 closure | Pending |
| Dependency compatibility | Unverified |
| Resource feasibility | Unverified |
| ML forecasting feasibility | NOT RUN |

Document approval establishes the intended experimental method. Runtime feasibility requires separately authorized execution and measured evidence.

---

## 6. Owner decision register

| Decision ID | Approved decision | G1 disposition |
|---|---|---|
| D-F03-a | Revise the initial protocol | Incorporated |
| D-F03-b | Use a dedicated private Python virtual environment | Mandatory future requirement |
| D-F03-c | Use private storage outside Git, TEMP and detected cloud synchronization | Existing root verified |
| D-F03-d | Incorporate B1–B4 and N1–N10 | Incorporated |
| D-F03-e | Use two contiguous HTTP range requests | Preserved |
| D-F03-f | Protect five minutes for G5 within the existing 30-minute ML budget | Preserved |
| D-F03-g | Incorporate R1 and all consolidated clarifications | Incorporated |
| D-F03-h | Retain F03 v0.4 unchanged | Verified |
| D-F03-i | Accept I01–I05, including complete manifest binding and differential confidentiality testing | Mandatory carry-forward |
| D-F03-j | Approve separate 10 MiB evidence allowance, including existing usage | Approved and reconciled |

Previously settled D01 and D02 remain unchanged.

The frozen SRS, all 16 modules, mandatory interactive 3D, accessible light/dark UI, simulation-only operation and local-first development policy remain preserved.

---

## 7. G1 resource budget ledger

The following resource envelope is transcribed from F03 v0.4 Section 3, incorporating D-F03-j and the accepted implementation safeguards.

These limits are recorded for formal G1 acceptance. No current resource baseline or application workload was measured during G1.

### 7.1 Reference hardware

The accepted F01 inventory establishes the reference environment.

| Component | Reference |
|---|---|
| Operating system | Windows 11 Home |
| Processor | Intel Core i5-1135G7 |
| CPU topology | 4 physical cores / 8 logical processors |
| Installed RAM | 16 GiB |
| Graphics | Intel Iris Xe shared memory |
| Previously identified Python | 3.11.9, 64-bit |

These are historical reference values. The eventual dedicated environment and exact interpreter remain subject to future verification.

### 7.2 Memory, CPU and system prerequisites

| Resource | Required limit or condition |
|---|---|
| Starting available physical RAM | ≥4,096 MiB |
| Baseline readings | Two fresh readings, 60 seconds apart |
| Baseline frequency | Before each active stage |
| Immediate prechecks | Before imports, acquisition and fitting |
| Runtime available RAM floor | 2,048 MiB |
| RAM abort condition | Below 2,048 MiB |
| Starting commit utilization | Below 75% |
| Commit abort condition | At or above 85% of current commit limit |
| Acquisition Job Object aggregate committed memory | ≤256 MiB |
| ML Job Object aggregate committed memory | ≤1,024 MiB |
| Computational parallelism | Maximum two computational threads |
| Active-process limit | Proposed four, pending containment validation |
| Parallel folds | Prohibited |
| Worker execution | Sequential |
| Concurrent coding agents | One |
| Concurrent experiments | One |
| Power | AC required |
| AC loss | Stop |
| Monitoring interval | Target 250 ms |
| Additional expenditure | ₹0 |

Paging counters must be recorded at authorized execution stages. A single paging measurement cannot establish sustained paging behavior.

No pagefile, antivirus, BIOS, WSL or driver configuration changes are authorized.

### 7.3 Network and storage budgets

| Resource | Limit |
|---|---:|
| Electricity acquisition | 170 MiB |
| Exact electricity payload ceiling | 178,257,920 bytes |
| Scratch storage | 100 MiB |
| Exact scratch storage ceiling | 104,857,600 bytes |
| Separate preserved-evidence allowance | 10 MiB |
| Exact preserved-evidence ceiling | 10,485,760 bytes |
| Existing evidence usage | 31,000 bytes |
| Remaining evidence allowance | **10,454,760 bytes** |
| Minimum starting free disk | 2 GiB on system and scratch drives |
| Runtime free-disk abort condition | Below 1 GiB |
| Complete wide CSV retained on disk | Prohibited |

Scratch storage is measured as peak concurrent retained bytes, including scripts, logs, models, extracts, staging artifacts, incomplete outputs and failed artifacts.

Cumulative writes must be recorded separately.

All preserved-evidence copies must be accounted for. The existing 31,000 bytes are included in the approved 10 MiB allowance.

### 7.4 Electricity acquisition policy

| Property | Frozen protocol value |
|---|---|
| Dataset | BDG2 raw electricity |
| Building | `Robin_education_Kiera` |
| Expected object size | 174,239,039 bytes |
| Request count | Two sequential contiguous ranges |
| Range 1 | `0–8388607` |
| Range 1 payload | 8,388,608 bytes |
| Range 2 | `8388608–174239038` |
| Range 2 payload | 165,850,431 bytes |
| Expected combined payload | 174,239,039 bytes |
| Remaining payload headroom | 4,018,881 bytes |
| Maximum read chunk | 64 KiB |
| Maximum logical CSV record | 256 KiB |
| Maximum individual CSV field | 64 KiB |
| Maximum columns | 1,579 |

All acquisition payload, including probes, discarded bytes, failed reads and retries, counts toward the cumulative electricity allowance.

The entire first range must pass its prefix checksum and F02 January continuity checks before the second request.

The two ranges must preserve continuous incremental hashing, decoding and CSV parsing.

No automatic retry, method switching, full-object buffering or complete wide-file retention is authorized.

**Expected full-object SHA-256 from F02**

```text
039d909d8981e2d69eaeb366144e6ab7e84fa5e7e216aee42bddd95384a66418
```

**Expected Range 1 SHA-256 from F02**

```text
01de9cfe08bebc39fae49b973277e73e82e5ffc6a9b3a0ba1dd6a797d7743cff
```

These are recorded expected identifiers. No dataset was accessed during G1.

### 7.5 Runtime budgets

| Operation | Maximum or minimum |
|---|---:|
| Electricity acquisition wall clock | 10 minutes |
| Socket timeout | 18 seconds |
| Individual model fit | 5 minutes |
| Cumulative ML work | 30 minutes |
| Pre-G5 chargeable ML work | Maximum 25 minutes |
| Protected G5 reserve | Minimum 5 minutes |

```text
Total cumulative ML allowance — 1,800 seconds

┌──────────────────────────────────────┬──────────┐
│ G2c + earlier chargeable ML work     │ G5       │
│ + G4 validation                      │ reserve  │
│ Maximum 1,500 seconds                │ ≥300 s   │
└──────────────────────────────────────┴──────────┘
```

The cumulative ML ledger must include:

- Entire G2c import and constructor stage.
- ML preparation.
- Synthetic fits.
- Real validation fits.
- Prediction.
- Scoring.
- Failed attempts.
- Final fitting and holdout evaluation.

G4 and earlier chargeable ML activity may consume no more than 25 minutes combined.

G5 may use the remaining cumulative allowance. Each individual fit remains limited to five minutes.

The supervisor must refuse to start a G4 operation without an enforceable deadline inside its remaining allowance.

If G4 cannot complete within the preceding ceiling, or the G5 reserve is insufficient, the experiment becomes BLOCKED pending review.

No runtime budget resets on process termination, interruption or restart.

### 7.6 Dependency budgets explicitly deferred

The following budgets are **not established by G1**.

| Budget or decision | Future authorization |
|---|---|
| Package-index metadata request count | G2d-plan |
| Package-index metadata byte allowance | G2d-plan |
| Package-index metadata time allowance | G2d-plan |
| Exact wheel manifest | G2d-execute |
| Wheel transfer allowance | G2d-execute |
| Wheelhouse storage | G2d-execute |
| Installed environment footprint | G2d-execute |
| Installation temporary storage | G2d-execute |
| Exact interpreter and compatible package versions | Applicable approved dependency gates |

These allowances must remain separate from the electricity transfer, scratch storage and preserved-evidence budgets.

### 7.7 Supervisor and containment requirements

Future authorized experiment execution must retain:

1. An external supervisor using Windows Job Object aggregate committed-memory limits.
2. Suspended worker creation and assignment before execution.
3. Prohibition of worker breakaway.
4. Fail-closed behavior when containment assignment fails.
5. Supervisor ownership of a non-inherited job handle.
6. Kill-on-close protection.
7. I/O completion-port association and memory-limit notification handling.
8. Termination on allocation failure or confirmed resource breach, regardless of worker exit status.
9. Explicit containment verification using the exact approved virtual-environment interpreter.
10. No polling-only fallback when required containment is unavailable.

The proposed four-process maximum must be tested against actual launcher and descendant topology, including nested-job behavior.

An alternative interpreter or process-limit change requires explicit approval.

### 7.8 Monitoring and fail-closed requirements

The supervisor must monitor:

- Available system physical memory.
- System committed bytes and current commit limit.
- Simultaneous summed worker working set.
- Private bytes.
- Peak Job Object committed memory.
- Free disk space.
- Scratch occupancy.
- Cumulative network payload.
- Elapsed and remaining runtime.
- AC power.
- Supervisor overhead and maximum observed polling interval.

The target polling interval is 250 ms, supplemented by immediate resource checks before imports, fits and each bounded read or write.

Sampled system and working-set measurements must retain their documented limitations.

Before declaring success, the supervisor must verify worker termination, drain pending completion-port notifications, reconcile the resource ledger and confirm that no unresolved breach or monitoring failure remains.

### 7.9 Persistent accounting and cleanup

The supervisor must:

- Own the persistent resource ledger.
- Reserve permitted bytes before reads and writes.
- Persist stage-start markers before launching workers.
- Reconcile reservations against actual usage.
- Charge unresolved reservations conservatively in full.
- Preserve evidence of interrupted stages.
- Block further work when accounting remains unresolved.
- Terminate only the experiment job on breach.
- Verify that all assigned descendants have exited.
- Preserve aggregate failure evidence.
- Quarantine incomplete artifacts under approved cleanup rules.

Unrelated processes must never be terminated.

No supervisor, ledger, monitoring process or cleanup mechanism was implemented during G1.

---

## 8. Private workspace and environment plan

### 8.1 Approved private root

```text
%USERPROFILE%\TwinOps-Private\F03
```

Read-only inspection verified the existing root and evidence hierarchy.

| Location | Current state | Intended purpose |
|---|---|---|
| `F03` | Exists | Private experiment root |
| `F03\environment` | Does not exist | Dedicated private Python environment |
| `F03\scratch` | Does not exist | Future approved experiment artifacts |
| `F03\evidence` | Exists | Preserved evidence |
| `F03\evidence\F02` | Exists | Authoritative F02 evidence and review copy |

### 8.2 Workspace structure

```text
%USERPROFILE%\TwinOps-Private\F03
│
├── environment\                    [Proposed — absent]
│
├── scratch\                        [Proposed — absent]
│
└── evidence\                       [Existing]
    └── F02\
        ├── TwinOps_F02_v02_20261213_2248_review.txt
        └── TwinOps_F02_v02_20261213_2248_review_redacted.txt
```

No new directory or file was created.

### 8.3 Existing security-boundary verification

| Check | Observed result |
|---|---|
| Fixed local filesystem | Verified |
| NTFS | Verified |
| Existing path levels | 7/7 |
| Outside the project directory | Verified |
| Git ancestor marker detected | No |
| Outside detected temporary directories | Verified |
| Outside detected cloud synchronization roots | Verified |
| Distinct excluded roots checked | 5 |
| Unsafe reparse point detected | No |
| F03 root protected ACL | True |
| Evidence directory protected ACL | True |
| F02 evidence directory protected ACL | True |
| Unexpected access grants on protected evidence paths | None detected |

The permitted local security principals remain the current owner, Windows SYSTEM and local Administrators.

The proposed environment and scratch paths do not currently exist. Their existing parent and proposed path boundaries were checked. Their eventual directory permissions must be verified after separately authorized creation.

### 8.4 Environment policy

The approved planning requirements are:

- A dedicated private Python virtual environment.
- No global package modification.
- Exact interpreter identity frozen before relevant execution.
- Identical approved virtual-environment invocation for final metadata inventory, numerical imports and fitting.
- Process-local computational thread controls.
- Pinned, checksum-verified binary dependency artifacts under separate future authority.
- No implicit installation or dependency resolution.
- No application dependency or infrastructure scaffolding.

The exact interpreter, dependency manifest, wheelhouse and installation approach remain pending the applicable future approval gates.

---

## 9. Mandatory I01–I05 carry-forward requirements

D-F03-i establishes all five safeguards as mandatory future implementation requirements.

| ID | Required safeguard | Applicable gates |
|---|---|---|
| I01 | Bind the complete tested source, helper and behavior-affecting configuration manifest before real acquisition. | G2b, G3 |
| I02 | Demonstrate deliberate checksum mismatch rejection before any network access. | G2b |
| I03 | Perform differential holdout confidentiality testing using controlled synthetic sealed-data variations. | G2b |
| I04 | Test HTTP validator combinations using synthetic fixtures. | G2b |
| I05 | Maintain separate cumulative runtime ledger entries for G2c, G4 and G5. | G2c, G4, G5 |

### I01 — Complete manifest binding

The tested auditor, origin counter, parser and their behavior-affecting dependencies and configurations must be bound to the approved manifest.

G3 must verify the tested manifest before real-data access. A material change requires a separately approved retest.

### I02 — Deliberate integrity failure

The future synthetic test must demonstrate that a deliberately mismatched checksum prevents acquisition before the first network request.

### I03 — Differential confidentiality

Synthetic fixtures must retain identical development information while varying sealed holdout values, lengths, locations or continuation characteristics.

Permitted development-facing outputs must remain indistinguishable wherever the protocol requires confidentiality.

Testing must cover reports, diagnostic messages, standard output, standard error and failure paths.

### I04 — HTTP validator combinations

Future synthetic checks must cover:

- Both validators absent.
- Matching validators.
- Conflicting validators.
- Inconsistent validator presence.

The complete source-object SHA-256 remains authoritative.

### I05 — Runtime separation

Separate ledger entries must identify G2c, G4 and G5 consumption while preserving the cumulative 30-minute limit and protected five-minute holdout reserve.

**Implementation status:** All five requirements are recorded. None has been implemented or tested.

---

## 10. Scope exclusions and licensing restrictions

### 10.1 Frozen F03 experimental scope

The eventual separately authorized experiment is restricted to:

- One building, `Robin_education_Kiera`.
- Raw BDG2 electricity.
- CPU-based execution.
- Persistence.
- Daily seasonal naïve.
- Weekly seasonal naïve.
- Historical calendar average.
- Fixed-configuration XGBoost regression.
- Next-hour forecasting.
- Recursive 24-hour forecasting.
- Chronological expanding validation.
- Sealed final-quarter evaluation.
- Common-origin comparisons.
- Reproducible quality, accuracy and resource evidence.

XGBoost superiority is not a feasibility acceptance requirement.

### 10.2 Exclusions

The following remain outside the approved F03 scope:

- Additional buildings or fallback candidates.
- Weather acquisition or weather-dependent forecasting.
- ASHRAE acquisition or independent-validation claims.
- Deep learning.
- GPU execution.
- Hyperparameter search.
- Anomaly model fitting.
- Masking or imputation experiments.
- Paid APIs.
- Docker execution.
- Application implementation.
- Git initialization or project changes.
- Deployment.
- Phase 3 progression.

### 10.3 Licensing hold

The accepted F02 licensing evidence remains unchanged.

| Source | Recorded licensing evidence |
|---|---|
| Pinned repository | Nonstandard Attribution-ShareAlike 4.0 Unported wording |
| Historical GitHub v1.0 | MIT |
| Zenodo dataset DOI metadata | CC BY 4.0 |

The records remain noninterchangeable.

Redistribution remains on hold for raw data, transformed datasets and public extracts. Model and metric publication require separate review. Relevant NOAA/WMO restrictions remain subject to future investigation where applicable.

Private feasibility approval does not grant public redistribution authority.

### 10.4 Attribution

Preserve the accepted dataset references:

- Miller, C., Kathirgamanathan, A., Picchetti, B., et al. *The Building Data Genome Project 2*. Scientific Data 7, 368 (2020). [Publication DOI](https://doi.org/10.1038/s41597-020-00712-x).
- Building Data Genome Project 2. [Dataset DOI](https://doi.org/10.5281/zenodo.3887306).
- [Official pinned repository revision](https://github.com/buds-lab/building-data-genome-project-2/tree/9b97ccbe90096aff42ed4fd6493bf7ae692d7118).

These references are carried forward from accepted project documentation. No external retrieval was performed during G1.

---

## 11. Actual commands executed and observed results

The following records the actual G1 inspection operations. The canonical hashing block is reproduced in full. Repeated private-path validation helpers are consolidated, with personal path components redacted.

### 11.1 Formal acceptance and local document inventory

```powershell
Get-Content -Raw -Encoding UTF8 `
    -LiteralPath TwinOps_F03_G0_Acceptance_v1.0.md

Get-ChildItem -File -Name
```

Observed results:

- G0 acceptance record available.
- Both G0 recommendations recorded as PASS.
- Formal owner acceptance recorded.
- All six G0 corrections accepted.
- G1 authorized.
- G2a and subsequent gates unauthorized.

Additional reference documents were accessed using read-only filesystem operations. Matching local review-document names were checked in the project and standard document locations.

### 11.2 Full canonical hashing operation

```powershell
$ErrorActionPreference = 'Stop'
$file = 'TwinOps_F03_ML_Feasibility_Protocol_v0.4.md'
$item = Get-Item -LiteralPath $file

if ($item.Length -ne 39611) {
    throw "Size mismatch: $($item.Length)"
}

$start = Get-Date -Format o
$hash = Get-FileHash -LiteralPath $file -Algorithm SHA256
$end = Get-Date -Format o

$after = Get-Item -LiteralPath $file

if ($after.Length -ne $item.Length -or
    $after.LastWriteTimeUtc -ne $item.LastWriteTimeUtc) {
    throw 'File changed'
}

$item.Name
$item.Length
$item.LastWriteTime.ToString('o')
$start
$hash.Hash
$end

Get-Content -LiteralPath $file -Encoding UTF8 -TotalCount 2
```

Observed output:

```text
TwinOps_F03_ML_Feasibility_Protocol_v0.4.md
39611
2026-12-14T00:00:21.5172198+05:30
2026-12-14T00:17:05.1282653+05:30
63C741A28A139E05619A734BC5C696A37539DEFBB86CBF5A8A77D8977EACC71D
2026-12-14T00:17:05.2011366+05:30
# TwinOps AI | F03 Machine Learning Feasibility Protocol
Version 0.4 | 13 December 2026 | Phase 2.1 | OWNER-SELECTED REVISION — PENDING TARGETED DIFF REVIEW — NOT AUTHORIZED FOR EXECUTION
```

Exit code: `0`.

### 11.3 Private workspace inspection

The following path definitions were used:

```powershell
$name = 'TwinOps_F02_v02_20261213_2248_review.txt'

$dest = Join-Path $env:USERPROFILE `
    'TwinOps-Private\F03\evidence\F02'

$original = Join-Path $dest $name

$review = Join-Path $dest `
    ($name -replace '\.txt$', '_redacted.txt')

$ev = Split-Path -Parent $dest
$root = Split-Path -Parent $ev
```

Read-only path and permission checks included:

```powershell
[Security.Principal.WindowsIdentity]::GetCurrent().User

[IO.DriveInfo]::new(
    [IO.Path]::GetPathRoot($dest)
)

[Environment]::GetFolderPath('UserProfile')

[IO.DirectoryInfo]::new($dest)

Get-Item -LiteralPath $path -Force

Get-Acl -LiteralPath $path

Test-Path -LiteralPath (Join-Path $p '.git')
```

The existing verification helpers checked direct path resolution, reparse-point attributes, owner identity and permitted access-control entries.

Excluded locations were derived from the current project directory, environment-defined temporary and OneDrive paths, registered synchronization roots, OneDrive account registry entries and applicable Dropbox configuration locations.

The existing root, evidence directories and proposed environment and scratch paths were then inspected.

```powershell
foreach ($p in @(
    $root,
    $ev,
    $dest,
    (Join-Path $root 'environment'),
    (Join-Path $root 'scratch')
)) {
    $exists = Test-Path -LiteralPath $p

    "$(Split-Path -Leaf $p) exists=$exists"

    if ($exists) {
        Assert-G0Path $p
        Assert-G0Private $p

        "ACL protected=$(
            (Get-Acl -LiteralPath $p).AreAccessRulesProtected
        )"
    }
}
```

Observed results:

```text
Existing levels=7/7 fixed NTFS
Checked distinct excluded roots=5
F03 exists=True
ACL protected=True
evidence exists=True
ACL protected=True
F02 exists=True
ACL protected=True
environment exists=False
scratch exists=False
```

### 11.4 Existing evidence verification

```powershell
foreach ($p in @($root,$ev,$dest)) {
    Get-ChildItem -LiteralPath $p -Force |
        Select-Object Name,Length,Attributes |
        Format-Table
}
```

The previously established read-only verification function was used:

```powershell
function Confirm-G0Evidence($path) {
    $f = Get-Item -LiteralPath $path -Force

    if ($f.PSIsContainer -or ($f.Attributes -band 1024)) {
        throw 'unexpected source type'
    }

    $hash = (
        Get-FileHash -LiteralPath $path -Algorithm SHA256
    ).Hash

    "Bytes=$($f.Length) SHA256=$hash"

    if ($hash -ne $expected -or $f.Length -ne 15500) {
        throw 'evidence mismatch'
    }
}
```

```powershell
foreach ($p in @($original,$review)) {
    Assert-G0Path $p
    Assert-G0Private $p
    Confirm-G0Evidence $p
}

(Get-ChildItem -LiteralPath $dest -File -Force |
    Measure-Object -Property Length -Sum).Sum
```

Observed output:

```text
Bytes=15500 SHA256=C9B2E0BD646FE2ED450D4A2D1FBC38ED4DA61A1BCBC7947EFC314BBD999DB1A4
Bytes=15500 SHA256=C9B2E0BD646FE2ED450D4A2D1FBC38ED4DA61A1BCBC7947EFC314BBD999DB1A4
31000
```

Exit code: `0`.

No copy, file creation, write, deletion or permission-modification command was issued.

---

## 12. Discrepancies and limitations

### 12.1 Protocol integrity

No file-size discrepancy was identified.

The candidate SHA-256 was calculated successfully. Its independent verification remains pending.

The retained `PENDING TARGETED DIFF REVIEW` header is an intentional owner-approved exception under D-F03-h.

### 12.2 Missing standalone review reports

Standalone local copies of the final v0.4 reviewer reports and individual G0 reports were unavailable in the checked locations.

Codex reports remain available in the conversation. Claude's G0 recommendation is documented in the formal acceptance record. Claude's v0.4 approval is carried forward from the owner-provided consolidated decision.

No missing review evidence was fabricated.

### 12.3 Storage limitations

The existing private hierarchy passed the applicable read-only security checks.

Unknown third-party backup or synchronization arrangements cannot be conclusively excluded.

The future environment and scratch directories remain absent. Their eventual creation and permissions require separately authorized checks.

### 12.4 G0 limitations retained

- Sensitive-information inspection remains limited to the content and patterns previously reviewed.
- The previous Codex G0 command record was consolidated.
- Reproducible command transcripts are mandatory from G2 onward.
- The authoritative preserved F02 original remains unchanged.

### 12.5 Runtime limitations

G1 establishes no evidence of:

- Current available RAM or commit utilization.
- Current Python installation or package availability.
- Virtual-environment compatibility.
- Native numerical-library behavior.
- Job Object compatibility.
- Watchdog effectiveness.
- HTTP Range 2 accessibility.
- Full-object dataset integrity.
- Annual data quality.
- Forecasting accuracy.
- CPU training runtime.
- ML memory consumption.

These remain future gate responsibilities.

---

## 13. Recommended G1 verdict

# PASS — pending independent verification and owner acceptance

### G1 acceptance ledger

| Requirement | Evidence | Recommendation |
|---|---|---|
| G0 formally closed | Accepted G0 v1.0 record | PASS |
| Both G0 recommendations confirmed | Formal acceptance record | PASS |
| Six G0 corrections retained | Recorded individually | PASS |
| Authoritative evidence intact | Both size and SHA-256 verified | PASS |
| Expected protocol size | 39,611 bytes | PASS |
| Candidate SHA-256 established | Exact PowerShell hash | PASS |
| F03 v0.4 unchanged | Previous snapshot match and stable file metadata | PASS |
| D-F03-a through D-F03-j | Complete decision register | PASS |
| Resource envelope | Recorded from approved protocol | PASS |
| Evidence allowance | D-F03-j and observed usage reconciled | PASS |
| Private workspace boundaries | Existing paths verified | PASS |
| I01–I05 | Mandatory requirements recorded | PASS |
| Scope and licensing restrictions | Preserved | PASS |
| Independent G1 checksum verification | Awaiting Claude Code | PENDING |
| Formal G1 owner acceptance | Awaiting owner | PENDING |

### Candidate canonical identity for independent verification

| Field | Value |
|---|---|
| Protocol | `TwinOps_F03_ML_Feasibility_Protocol_v0.4.md` |
| Version | 0.4 |
| Exact bytes | 39,611 |
| SHA-256 | `63C741A28A139E05619A734BC5C696A37539DEFBB86CBF5A8A77D8977EACC71D` |
| Codex recommendation | PASS |
| Claude Code independent verification | Pending |
| Owner final acceptance | Pending |

No additional protocol revision is recommended based on the G1 inspection.

The checksum remains a candidate until independently verified and formally accepted.

---

## 14. Compliance declaration

| Activity | Performed |
|---|---|
| Read required references | Yes |
| Verified G0 closure | Yes |
| Verified existing private evidence | Yes |
| Established candidate F03 protocol SHA-256 | Yes |
| Verified exact protocol byte size | Yes |
| Recorded protocol timestamps | Yes |
| Recorded owner decisions | Yes |
| Recorded resource envelope | Yes |
| Verified existing private storage metadata | Yes |
| Recorded I01–I05 | Yes |
| Created local approval document | No |
| Modified F03 v0.4 | No |
| Modified frozen SRS | No |
| Modified existing evidence | No |
| Repeated G0 preservation | No |
| Created duplicate evidence | No |
| Created directories | No |
| Collected fresh technical preflight baseline | No |
| Inventoried Python installations or numerical packages | No |
| Imported numerical libraries | No |
| Queried package indexes | No |
| Established dependency download budgets | No |
| Installed dependencies | No |
| Created virtual environment | No |
| Created experimental harnesses | No |
| Downloaded datasets | No |
| Trained or evaluated models | No |
| Started Docker | No |
| Committed or pushed | No |
| Started application development | No |
| Executed or authorized G2a or later gates | No |
| Additional expenditure | ₹0 |

### Final project status

| Gate | Status |
|---|---|
| F01 | PASS — inventory only |
| F02 | PASS — bounded dataset feasibility only |
| F03 G0 | PASS — CLOSED |
| F03 G1 | PASS recommended — independent verification pending |
| F03 G2a | NOT AUTHORIZED |
| F03 G2b–G6 | NOT AUTHORIZED |
| F03 ML experiment | NOT RUN |
| F04–F08 | NOT RUN |

**Record delivery:** Response only, suitable for saving as `TwinOps_F03_G1_Approval_Record_v1.0.md`. No local documentation file was created.

**G1 inspection is complete. Awaiting independent Claude Code verification and formal owner acceptance.**