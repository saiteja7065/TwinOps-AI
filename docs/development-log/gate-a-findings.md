# Gate A, B and C findings and what happened to them

**Gate A passed independently.** Codex reviewed `7e53046`, `10a2021`, `6685466` and finally `c091b3d`, where it confirmed the corrections to B4-01 to B4-06 with its own tests. The owner accepted that result and closed Gate A for the reviewed scope on 19 December 2026.

**R0.1B.5 is accepted and closed.** Codex reviewed the correction [R0.1B.5-F1](R0.1B.5-F1.md) at `1e51baf`, passed it and closed B5-01 to B5-04. The owner accepted this on 20 December 2026. B5-05 was deferred to R0.1B.7.

**Gate B passed independently.** Codex reviewed `cf87295` on 22 December 2026 and found no P0 or P1. It repeated all 960 tests and compared all 30 dashboard selections with its own calculation from the raw rows. The owner accepted the result and closed Gate B and R0.1B.6 on the same day.

**Gate C passed independently.** Codex failed `97ece7c` because of C-01 and `18380a5` because of C-F1-01, and passed the correction at `fb3a3ef`, all on 22 December 2026. It ran all 1,037 tests in one session. The owner accepted the result and closed Gate C and R0.1B.7 on the same day. The [acceptance record](R0.1B.8.md) sums up all three gates.

Severity: P0 and P1 block acceptance, P2 needs a recorded decision, P3 is optional.

## Gate C: review of R0.1B.7

| ID | Severity | Finding | Disposition |
| --- | --- | --- | --- |
| C-01 | P1 | The recovery check could call a weakened rule equal to the original | **Corrected in [R0.1B.7-F1](R0.1B.7-F1.md).** Closed by Codex at `18380a5` |
| C-F1-01 | P1 | Two test modules each set up the same restored database, so 39 tests stop with an error in a complete run | **Corrected in [R0.1B.7-F2](R0.1B.7-F2.md).** Closed by Codex at `fb3a3ef` |
| C-02 | P2 | The benchmark script can report success although requests are missing or answers are empty | **Deferred by the owner** until the next formal benchmark. Codex checked both itself and met all targets, so the published result stands. See the [backlog](backlog.md#c-02--the-benchmark-script-trusts-its-own-input) |
| Wording | P3 | "Every" rule was compared, in the backend guide and the interview notes | **Corrected in R0.1B.7-F1** |
| Two terminals | P3 | The advice to test in two terminals ignored the memory it needs | **Corrected in [R0.1B.8](R0.1B.8.md)** |
| CI | None | The workflow has not run | Deferred by the owner. Not a reason for the result |

## Gate B: review of R0.1B.6

The owner approved the deferral of the three P2 findings on 22 December 2026. None affects the present dataset.

| ID | Severity | Finding | Disposition |
| --- | --- | --- | --- |
| B6-01 | P2 | A total meter cannot be replaced, although the log suggested it could | **Deferred by the owner**, [backlog](backlog.md#b6-01--a-total-meter-cannot-be-replaced). The log is corrected |
| B6-02 | P2 | Around a clock change, the last hour can be compared with the wrong hour | **Deferred by the owner**, [backlog](backlog.md#b6-02--comparing-an-hour-that-a-clock-change-removed-or-repeated) |
| B6-03 | P2 | The overview's list of buildings has no limit | **Deferred by the owner**, [backlog](backlog.md#b6-03--the-building-list-of-the-overview-has-no-limit) |
| B6-04 | P3 | The accepted years of `start` and `end` were not documented | **Corrected in R0.1B.7** in the API guide |
| B6-05 | P3 | Three phrases in the interview notes and API guide were too strong | **Corrected in R0.1B.7.** The story of the first version stays, because B5-01 below records it |
| B6-06 | P3 | With `building_id`, the overview needs 15 statements and not 14 | **Corrected in R0.1B.7** in the log |

## Review of R0.1B.5-F1

Codex found no P0 or P1. Both remarks below were taken up in [R0.1B.6](R0.1B.6.md), and "corrected" means not yet checked by Codex.

| ID | Severity | Finding | Effect on R0.1B.6 | Disposition |
| --- | --- | --- | --- | --- |
| F1-P2 | P2 | The sample dataset was recognized by its hashes only. A row count of zero, or the two hashes exchanged between batches, went unnoticed | The time, totals and coverage were never affected. The overview names the batches behind its readings, and that label could have been wrong | **Corrected.** The ID, hash and row count of each batch must match. Coverage counts stored readings and does not use this number |
| F1-P3 | P3 | A test looked for an organization ID with quotes around it, so it could not have found a leak | None. Codex checked the responses separately | **Corrected.** It looks for the ID alone |

## Review of R0.1B.5

| ID | Severity | Finding | Disposition | Follow-up |
| --- | --- | --- | --- | --- |
| B5-01 | P1 | The reporting snapshot moved when the last readings were missing or a later one arrived | **Corrected in R0.1B.5-F1.** It comes from the registered dataset, never from a reading | Closed by Codex at `1e51baf` |
| B5-02 | P2 | The outage test erased databases that other tests still used | **Corrected in R0.1B.5-F1.** That test has a server of its own, and order no longer matters | Closed by Codex |
| B5-03 | P2 | Readiness stayed positive on an open connection after the API's role lost the right to log in | **Corrected in R0.1B.5-F1** | Closed by Codex |
| B5-04 | P3 | One pagination assertion could never see the rows it was about | **Corrected in R0.1B.5-F1**, with stronger tests for all three lists | Closed by Codex |
| B5-05 | P2 | A correctly restored database is refused | **Corrected in R0.1B.7.** The one reviewed restored form is accepted. See the [results](R0.1B.7.md#b5-05-a-restored-database-was-refused) | Closed by Codex at `97ece7c` |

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

- Readiness checks whether the API's role may log in. It does not notice an expired or changed password until a new connection is needed.
- A removed `CHECK` or foreign key is not detected before loading. `alembic check` finds some of these.
- The check before loading describes one moment. Do not change the database while a load is running.
- Roles belong to the whole PostgreSQL server. `bootstrap.sql` still changes the three roles themselves, and closes the `postgres` and `template1` databases to everyone except the administrator. Keep TwinOps on its own server.
