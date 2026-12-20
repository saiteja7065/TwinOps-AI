# ADR-003 — Alert counts in the energy overview

**Accepted by the owner · 19 December 2026, with the authorization of R0.1B.5. Implemented in [R0.1B.6](../development-log/R0.1B.6.md)**

## Context

The accepted demo counts only open alerts. The frozen [architecture](../architecture/TWINOPS_BACKEND_ARCHITECTURE_v1.0.md) counts every alert that occurred in the selected period. For Main Campus over 24 hours these give 3 and 4. The independent review of R0.1B.4 recommended returning both.

## Decision

| Subject | Decision |
| --- | --- |
| Selected period | Return the **total** that occurred in the period, and how many of those are **still open** at the snapshot |
| Whole organization | Keep the list of outstanding alerts separate. The selected campus, building and period do not change it |
| The alert about an 85 kW lab peak | Show it as synthetic alert text only. **Never present the peak as measured evidence** |

## Consequences

- The total keeps the architecture's definition. The open count keeps the number on the dashboard.
- A resolved alert still counts towards the total, because it did occur.
- The schema also allows `acknowledged`. Such an alert counts towards the total but is not open. No sample alert has this status.
- The demo's fixed "previous" counts have no alerts behind them and are not reproduced.
- No stream measures the lab circuit. The whole building averaged about 53 kW in that hour, which neither confirms nor rules out a short peak.
