# Backend backlog

Defects and checks that the owner has deferred, each with the stage that has to resolve it. The [finding record](gate-a-findings.md) lists what is already settled.

| ID | Subject | Resolve in | Blocks |
| --- | --- | --- | --- |
| [B5-05](#b5-05--a-restored-database-is-refused) | A restored database is refused | R0.1B.7 | Acceptance of backup and recovery |

## B5-05 · A restored database is refused

**P2, found by Codex on `c091b3d`. Deferred to R0.1B.7 by the owner on 19 December 2026.** R0.1B.7 cannot pass its backup and recovery acceptance (B-08 and R4-17 in the [architecture](../architecture/TWINOPS_BACKEND_ARCHITECTURE_v1.0.md)) until this is corrected and independently verified.

**What happens.** After `pg_dump -Fc` and `pg_restore` into an empty database, all rows are present. Yet `/health/ready` answers 503 `DATABASE_BASELINE_INVALID`, and `python -m seeding --check` refuses the database. No data is lost and organizations stay apart. `/context` still answered 200 in the review.

**Why.** Readiness compares a hash of each trigger's printed definition. The migration writes the condition of `meters.fixed_columns` as one comparison of two rows, which PostgreSQL stores as nested `OR` terms. A restore reads the printed text back as one flat list of the same seven comparisons. The meaning is the same, but the text and its hash differ: `92ba29ab…` becomes `45b5695b…`. The other six triggers were unchanged. This is Codex's measurement. It has not been repeated here.

**Affected.** Any recovery that rebuilds the schema from a logical dump. The loader shares the check, so it is affected too. Migrations on a new or existing database are not.

**Reproduce it**, on a disposable server only:

1. Create, migrate and load a database. Confirm that readiness is 200.
2. Run `pg_dump -Fc`, then `pg_restore --exit-on-error` into a second, empty database.
3. Run `bootstrap.sql` on the second database.
4. Compare readiness and `seeding --check`, and list the triggers with `TRIGGERS_FOUND` in [service.py](../../backend/app/modules/system/service.py).

**Correction needed.** Choose one, and record the choice:

- **Migrate first, then restore data only.** The triggers then always come from the migration. The procedure must say how the loaded revision row and the order of tables are handled.
- **Accept the reviewed second form** of this one trigger, for PostgreSQL 17 only. A missing, disabled or really different trigger must still be refused.

Do not switch the check off or weaken it for every trigger.

### Acceptance in R0.1B.7

A real round trip on a disposable server has to show all of these on the restored database:

- [ ] **Triggers:** all seven are present, enabled and behave the same. Each rule refuses a bad row
- [ ] **Still strict:** the dropped, disabled and changed trigger tests of B4-02 still refuse
- [ ] **Privileges:** the four roles have exactly the designed rights, including `CONNECT`, `TEMPORARY` and the large object functions
- [ ] **Row-level security:** enabled and forced on all nine tenant tables, with the designed policies. Neither organization sees the other
- [ ] **Data:** row counts and content hashes match the source, and a repeat load reports identical data
- [ ] **Programs:** readiness is 200, `/context` returns the same snapshot, `seeding --check` and `alembic check` pass
- [ ] **Procedure:** a person can follow the written steps without this page, and the time it took is recorded
- [ ] **Independent check** by Codex
