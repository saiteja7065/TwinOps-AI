# Database security

How TwinOps AI keeps organizations apart in PostgreSQL, introduced in R0.1B.3 and corrected after both Gate A reviews ([first](../development-log/R0.1B.3-F1.md), [second](../development-log/R0.1B.4.md)). It implements section 09 of the [backend architecture](TWINOPS_BACKEND_ARCHITECTURE_v1.0.md). The [schema guide](database-schema.md) covers the tables.

## Why composite foreign keys and row-level security are both needed

They stop different mistakes.

**Row-level security controls which rows a role can see or add.** If a query forgets its `WHERE organization_id = ...`, PostgreSQL still returns one organization's rows.

**Composite foreign keys control what a row can point to.** PostgreSQL deliberately ignores row-level security when it checks a foreign key. Suppose organization A adds a meter with its own `organization_id` but a building from organization B. The row belongs to A, so row-level security accepts it. A plain foreign key on `building_id` also accepts it, because that building exists. The composite key asks whether building B exists *in organization A*. It does not, so the row is refused.

| Mistake | Row-level security | Composite key |
| --- | --- | --- |
| A query forgets the organization filter | **Stops it** | No effect |
| A row is added under another organization's ID | **Stops it** | No effect |
| A row points to another organization's parent | No effect | **Stops it** |
| An administrator's script bypasses row-level security and links two organizations | No effect | **Stops it** |

The tests cover the last row by repeating each cross-tenant reference as the administrator.

## Roles

| Role | Used by | May | May not |
| --- | --- | --- | --- |
| `twinops_bootstrap` | The container and a person | Everything. It is the administrator | Appear in any backend file |
| `twinops_migrator` | Alembic | Own tables and change the schema | See rows without an organization context, or manage roles |
| `twinops_seed` | The dataset loader | Read and add rows for one organization at a time | Update, delete, truncate or change the schema |
| `twinops_runtime` | The API | Read rows for one organization at a time | Write anything or change the schema |

The last three are not superusers, cannot bypass row-level security and belong to no other role. Each has its own random password.

[bootstrap.sql](../../infrastructure/postgres/bootstrap.sql) creates them. Running it again takes away extra role attributes, memberships, stored settings and privileges, and leaves data alone. The seed role keeps `INSERT` only on tables with a tenant policy, so it cannot write the schema revision.

**The script ends by closing every session of the three limited roles.** A session keeps the settings it started with. Without this, a connection opened while a wrong default was stored would go on using it after the repair. **It never adds a missing table privilege.** Restore one with an explicit `GRANT`. The migration grants table privileges one by one, so a new table stays closed until its migration opens it.

### Privileges outside the tables

PostgreSQL also has *large objects*, files stored inside a database. Every role may create them by default, through a privilege inherited from `PUBLIC`. Table privileges do not cover them, and a read-only transaction is only a default that a role can switch off. The API's role could therefore store data permanently.

`bootstrap.sql` removes these functions from every role except the administrator, in the TwinOps database only. TwinOps uses no large objects.

| When | What to do |
| --- | --- |
| New database | Nothing. The container runs `bootstrap.sql` |
| Existing database | Run `bootstrap.sql` before migration `0002`, which refuses to start without it |
| Restored database | Run `bootstrap.sql` after the restore. In a test, `pg_dump` carried the function restrictions over but not the limits on who may connect or create temporary tables |

### What readiness checks

`/health/ready` returns 503 if the API's role is not `twinops_runtime`, or if it has any privilege, membership, stored setting or owned object beyond this design. It also fails if a table has lost its forced row-level security or the role cannot read it. Privileges on sequences and on the functions that `bootstrap.sql` protects count too, and so do settings stored for every role or for the whole database.

Readiness does not compare the text of the policies, and it checks the API's role only. The check before loading covers both.

### What is checked before data is loaded

`python -m seeding` runs these checks as the seed role, which may read PostgreSQL's catalogs. It needs no administrator password, and the API never sees the seed password. **Any mismatch stops the load before a row is written.**

| Group | Checks |
| --- | --- |
| Login | It is the seed role and arrives without an organization |
| Roles | All three limited roles have no elevated attribute, membership, stored setting or protected function |
| Tables | Exactly the ten expected tables, with the right owner and forced row-level security |
| Policies | One per table, with exactly the designed text |
| Grants | Exactly the designed list, including the revision table and sequences |
| Other | Schema revision, PostgreSQL version, no disabled trigger, no function that runs with its owner's privileges |
| Behaviour | Two temporary organizations cannot see each other or add rows to each other. They are rolled back |

## How a request is limited to one organization

1. The server reads its identity from its own validated settings. No header, query value or cookie can set or change it.
2. `TenantSession` opens a transaction and runs `set_config('app.organization_id', <id>, true)` with the ID as a bound parameter. The same statement reads the value the connection arrived with. If there was one, the connection is discarded and the request gets a 503.
3. Each table's policy compares its rows with that value.
4. The transaction ends before the response is sent. PostgreSQL then forgets the value.

The final `true` makes the value local to the transaction. This matters because connections are reused. A value that lasted for the whole session would pass to the next request.

| Context | Result |
| --- | --- |
| A valid organization | That organization's rows |
| Missing or empty | No rows |
| Not a valid UUID | The query fails |

Without a configured identity, the request gets a 401 and the database is not queried. Row-level security is **forced**, so it also applies to the role that owns the tables.

Repositories must still filter by organization in every query. Row-level security is the second barrier.

## What this does not protect against

- **A fully compromised API process.** It could set another organization's ID itself. The policies protect against faulty queries, not against an attacker running code inside the API.
- **What a role may always do to itself.** PostgreSQL lets a role change its own password and default settings, and give up its own privileges. This cannot be forbidden. It exposes no data, but it could stop the API. Readiness notices stored settings and lost privileges, and `bootstrap.sql` resets the password.
- **The migration role.** As owner it can switch the policies off. Keep its password out of the API and run only reviewed migrations.
- **The administrator.** It bypasses row-level security by design.
- **People and programs on this laptop.** The local identity is a development setting, not authentication.
