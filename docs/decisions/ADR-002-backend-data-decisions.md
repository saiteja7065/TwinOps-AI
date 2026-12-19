# ADR-002 — Backend data decisions before seeding

**Accepted by the owner · 18 December 2026, with the authorization of R0.1B.4**

## Context

Gate A re-reviewed the database at `10a2021` and returned CONDITIONAL PASS. It left three configuration-drift findings (P2), one storage deviation that needed the owner's approval and one known gap in time handling. The [architecture](../architecture/TWINOPS_BACKEND_ARCHITECTURE_v1.0.md) stays frozen, so this record holds the decisions.

## Decisions

| Subject | Decision |
| --- | --- |
| Amounts | Store them as plain `NUMERIC`. Checks enforce the approved limits: `NUMERIC(18,6)` for readings and `NUMERIC(12,6)` for rates. Amounts are fixed to six decimal places before hashing |
| Open sessions after a privilege repair (F1-01) | Correct before loading data |
| Sequence and transaction-log privileges missed by readiness (F1-02) | Correct before loading data |
| Seed role able to write the schema revision (F1-03) | Correct before loading data |
| Timezones whose clocks shift by half an hour | Deferred. The prototype uses `Asia/Kolkata`, which has no clock changes. Decide on a rule before adding such a campus |

## Consequences

- PostgreSQL refuses a seventh decimal place instead of rounding it. The [schema guide](../architecture/database-schema.md#precision-and-time) explains why a declared scale hid bad values.
- The three findings needed no migration. They are corrected in `bootstrap.sql`, the readiness check and the database session. The [security guide](../architecture/database-security.md) describes the result, and the [stage record](../development-log/R0.1B.4.md) holds the evidence.
- Running `bootstrap.sql` now ends every open session of the three limited roles. Since R0.1B.5 this is limited to its own database.
