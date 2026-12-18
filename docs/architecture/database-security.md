# Database security

How TwinOps AI keeps organizations apart in PostgreSQL, introduced in R0.1B.3. It implements section 09 of the [backend architecture](TWINOPS_BACKEND_ARCHITECTURE_v1.0.md). The [schema guide](database-schema.md) covers the tables.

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
| `twinops_seed` | The R0.1B.4 loader | Read and add rows for one organization at a time | Update, delete, truncate or change the schema |
| `twinops_runtime` | The API | Read rows for one organization at a time | Write anything or change the schema |

The last three are not superusers, cannot bypass row-level security and belong to no other role. Each has its own random password.

[bootstrap.sql](../../infrastructure/postgres/bootstrap.sql) creates them. Running it again resets them to this design and leaves data alone. The migration grants table privileges one by one, so a new table stays closed until its migration opens it.

## How a request is limited to one organization

1. The server reads its identity from its own validated settings. No header, query value or cookie can set or change it.
2. `TenantSession` opens a transaction and runs `set_config('app.organization_id', <id>, true)` with the ID as a bound parameter.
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
- **The migration role.** As owner it can switch the policies off. Keep its password out of the API and run only reviewed migrations.
- **The administrator.** It bypasses row-level security by design.
- **People and programs on this laptop.** The local identity is a development setting, not authentication.
