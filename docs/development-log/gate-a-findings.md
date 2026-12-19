# Gate A findings and what happened to them

Codex reviewed the database three times: `7e53046`, `10a2021` and `6685466`. The owner accepted the conditional closure of Gate A on 19 December 2026. **Closed here means corrected and tested by Claude Code. Codex has not yet re-reviewed the R0.1B.5 corrections.**

Severity: P0 and P1 block acceptance, P2 needs a recorded decision, P3 is optional. No P0 or P1 was confirmed in the last review.

## Review of R0.1B.4

| ID | Severity | Finding | Disposition | Reason | Follow-up |
| --- | --- | --- | --- | --- | --- |
| B4-01 | P2 | `bootstrap.sql` ended sessions and removed settings in other databases | **Closed in R0.1B.5** | It now ends sessions in its own database only. Of the settings stored for every role on the server, it removes only TwinOps's own. It names any others and ends with an error | None |
| B4-02 | P2 | A dropped trigger passed the check before loading | **Closed in R0.1B.5** | The check and readiness compare all seven triggers: when they fire, whether they are on and what their function does | A migration that changes a trigger must update the expected list |
| B4-03 | P2 | Loading succeeded although the API could not connect | **Closed in R0.1B.5** | All three limited roles must be able to connect. Readiness also notices, even while an old connection still works | None |
| B4-04 | P2 | A stray policy stopped the repair of the revision table | **Closed in R0.1B.5** | The seed role loses `INSERT` on that table whatever policies exist. The script then ends with an error until a person removes the policy | None |
| B4-05 | P2 | A large query timed out before PostgreSQL had statistics | **Accepted, with a procedure** | It affects speed, not correctness. The loader may not run `ANALYZE`, and giving it more rights would be worse. The administrator ran it before the R0.1B.5 measurements | R0.1B.6 and R0.1B.7: run `ANALYZE` before measuring |
| B4-06 | P2 | The loader's comparison relied on row-level security alone | **Closed in R0.1B.5, without an exception** | Each read now names its organization. A second query asks for every *other* organization's rows and must get none | None |
| Wording | P3 | "Nothing was changed" ignored the counter for reading numbers | **Closed in R0.1B.5** | Failures now say "No row was added or changed" | None |

## Earlier findings

| ID | Subject | Disposition |
| --- | --- | --- |
| A01 | Interval length and alignment | Closed in R0.1B.3-F1. Half-hour clock changes are [deferred](../decisions/ADR-002-backend-data-decisions.md) until a campus needs them |
| A02, A03, A05 | Provenance, large objects, timestamps | Closed in R0.1B.3-F1 |
| A04 | Plain `NUMERIC` columns | Closed. The owner approved it in [ADR-002](../decisions/ADR-002-backend-data-decisions.md) |
| A06 | Privileges after drift | Closed by F1-01 to F1-03 and B4-01 to B4-04 |
| A07, A08, A10, A11 | Shared settings, safe messages, alert indexes, test controls | Closed |
| A09 | Memory during heavy runs | Stays open as a routine. Every Docker session is measured |
| F1-01 to F1-03 | Old sessions, extra privileges, revision table | Closed in [R0.1B.4](R0.1B.4.md), with the gaps above closed in R0.1B.5 |

## What these checks still cannot see

- A removed `CHECK` or foreign key is not detected before loading. `alembic check` finds some of these.
- The check before loading describes one moment. Do not change the database while a load is running.
- Roles belong to the whole PostgreSQL server. `bootstrap.sql` still changes the three roles themselves, and closes the `postgres` and `template1` databases to everyone except the administrator. Keep TwinOps on its own server.
