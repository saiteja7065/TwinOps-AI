# ADR-001 — Prototype-first development

**Accepted by the owner · 17 December 2026**

## Context

The [Stage 2.1 plan](../feasibility/TwinOps_Phase_2_Stage_2.1.md) put feasibility validation ahead of application development. F03 exposed a Windows containment issue. The Job Object tracked the virtual environment launcher and console host while the Python worker ran outside the controlled job. The recorded memory limit therefore cannot establish worker containment.

## Decision

Proceed with small, independently testable prototype milestones that do not depend on F03. This lets the team validate the application foundation and user experience while the Windows issue remains unresolved. Each milestone still requires owner authorization. The [frozen SRS](../requirements/TWINOPS_SRS.md), all 16 modules, release scope and acceptance criteria remain unchanged.

## Consequences

- F03 remains **BLOCKED**. Preserve the verified installation, failed runs, ledgers and historical evidence in the separate private workspace. The installation alone does not demonstrate runtime containment.
- Retain the [frozen protocol](../feasibility/F03-ml/protocols/TwinOps_F03_ML_Feasibility_Protocol_v0.4.md) and [G1 approval record](../feasibility/F03-ml/approvals/TwinOps_F03_G1_Approval_Record_v1.0.md). Real-data ML requires the applicable gates, verified containment, resource accounting, licensing safeguards and holdout isolation.
- Independent application work may use clearly labeled synthetic fixtures within its approved scope. Keep operational execution simulation-only. Report measured results and open limitations separately.
