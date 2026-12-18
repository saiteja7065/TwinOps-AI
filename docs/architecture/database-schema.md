# Database schema

Migration `0001`, introduced in R0.1B.3. It implements sections 03 and 04 of the [backend architecture](TWINOPS_BACKEND_ARCHITECTURE_v1.0.md). The [security guide](database-security.md) covers roles and tenant isolation.

The models under [backend/app/modules](../../backend/app/modules/) describe the tables. The [migration](../../backend/migrations/versions/0001_domain_schema_and_tenant_security.py) creates them and adds triggers, policies and privileges. A test compares the two.

## Tables and relationships

Every arrow below except the two from `organizations` is a composite foreign key. It compares `organization_id` as well as the ID.

```mermaid
erDiagram
    organizations ||--o{ campuses : owns
    organizations ||--o{ data_sources : owns
    campuses ||--o{ buildings : contains
    campuses ||--o{ tariffs : "is priced by"
    buildings ||--o{ meters : contains
    buildings ||--o{ alerts : "is the place of"
    meters |o--o{ alerts : "may have caused"
    meters ||--o{ energy_readings : records
    data_sources ||--o{ ingestion_batches : supplies
    ingestion_batches ||--o{ energy_readings : loaded
    ingestion_batches |o--o{ alerts : "may have loaded"

    organizations {
        uuid id PK
        varchar name
        varchar slug UK
        varchar status
    }
    campuses {
        uuid id PK
        uuid organization_id FK
        varchar name
        varchar code "unique in organization"
        varchar timezone "IANA name"
        varchar status
    }
    buildings {
        uuid id PK
        uuid organization_id FK
        uuid campus_id FK
        varchar name
        varchar code "unique on campus"
        varchar building_type
        numeric area_m2 "optional"
        integer floor_count "optional"
        varchar status
    }
    meters {
        uuid id PK
        uuid organization_id FK
        uuid building_id FK
        varchar name
        varchar external_key "unique in organization"
        varchar resource
        varchar measurement_kind
        varchar unit
        integer interval_seconds
        varchar aggregation_role
        varchar status
    }
    data_sources {
        uuid id PK
        uuid organization_id FK
        varchar name
        varchar source_type
        varchar reference "optional"
        varchar attribution "optional"
        varchar licence "optional"
    }
    ingestion_batches {
        uuid id PK
        uuid organization_id FK
        uuid data_source_id FK
        varchar generator_version "needed for synthetic"
        bigint seed "needed for synthetic"
        char content_sha256
        varchar status
        bigint row_count
        timestamptz started_at
        timestamptz completed_at
    }
    energy_readings {
        uuid organization_id PK, FK
        bigint id PK
        uuid meter_id FK
        timestamptz interval_start
        timestamptz interval_end
        numeric value "optional"
        varchar quality
        uuid ingestion_batch_id FK
        timestamptz ingested_at
    }
    tariffs {
        uuid id PK
        uuid organization_id FK
        uuid campus_id FK
        varchar resource
        char currency
        numeric rate "per kWh"
        timestamptz effective_from
        timestamptz effective_to "empty means ongoing"
    }
    alerts {
        uuid id PK
        uuid organization_id FK
        uuid building_id FK
        uuid meter_id FK "optional"
        varchar type
        varchar severity
        varchar status
        varchar title
        varchar description
        timestamptz occurred_at
        timestamptz resolved_at
        uuid ingestion_batch_id FK "optional"
    }
```

Most tables also have `created_at`. Organizations, campuses, buildings and meters have `updated_at`.

## Rules the database enforces

| Subject | Rule | Enforced by |
| --- | --- | --- |
| Tenant match | A child and its parent belong to one organization | Composite foreign keys |
| Alert and meter | The meter is in the alert's building | Foreign key on organization, building and meter |
| Deletion | A parent that is in use cannot be deleted | `ON DELETE RESTRICT` |
| Units | Energy is kWh and demand is kW, for electricity only | Check |
| Totals | A building has at most one total stream for each kind of measurement | Partial unique index |
| Amounts | Values and rates are finite and never negative | Check. `NUMERIC` also refuses infinity |
| Quality | `valid` needs a value and `missing` must not have one. `suspect` and `invalid` may keep the raw value | Checks |
| Reading length and alignment | An interval is as long as its meter says and starts on a campus clock hour | Trigger |
| Reading overlap | One meter has no duplicate or overlapping intervals | Unique and exclusion constraints |
| Tariff overlap | One campus has one price at any moment. Tariffs may meet end to start | Exclusion constraint |
| Timezone | It is a real IANA zone | Trigger |
| Batches | The same content cannot be loaded twice. Synthetic data needs a seed and generator version | Unique constraint, trigger |
| Alerts | A resolved alert has a resolution time, which is not before it occurred | Checks |
| Fixed facts | A meter's unit, building and interval, a building's campus, a campus's timezone and a source's type cannot change | Trigger |

**Overlap rules also hold when two writers act at once.** The second waits for the first, then fails. Checking with a query before inserting would let both through.

**Alignment follows the campus clock, not UTC.** An hour in India starts at half past the hour in UTC. The approved snapshot boundary, 18:30 UTC, is midnight in India.

## Precision and time

Energy and demand use `NUMERIC(18,6)` and rates use `NUMERIC(12,6)`, so decimals are stored exactly. Every time is `TIMESTAMPTZ`. Intervals include their start and exclude their end.

## Indexes

| Planned query | Index |
| --- | --- |
| Buildings on a campus, by code | `uq_buildings_code` |
| Meters in a building | `uq_meters_building` |
| One meter over a time range | `uq_energy_readings_start` |
| Recent alerts in an organization | `ix_alerts_recent` |
| Recent alerts in a building | `ix_alerts_building_recent` |
| Tariff in force at a time | `ex_tariffs_overlap` |
| Readings from one load | `ix_energy_readings_batch` |

A test checks the first six with `EXPLAIN` against 23,040 filler readings. PostgreSQL picks the reading and alert indexes by itself. It rightly scans the small building, meter and tariff tables, so the test discourages scans to see which index comes next.

## Choices beyond the specification

None changes the approved scope. Gate A should confirm them.

1. **Readings use `(organization_id, id)` as their primary key.** This is also the required tenant key, which saves an index.
2. **Negative values are refused at every quality,** including `invalid`. A negative raw reading has to be stored as `invalid` without a value.
3. **`interval_seconds` must be 3600.** Supporting another interval takes a migration.
4. **The single-total rule includes archived meters.** Replacing a total meter therefore needs a later design decision.
5. **Fixed facts cannot be edited.** Correcting one takes a reviewed migration.
6. **`alerts.meter_id` and `alerts.ingestion_batch_id` have no index.** The table is small and no planned query needs one.
7. **`btree_gist` is installed.** This standard PostgreSQL extension lets an overlap rule combine IDs with time ranges.

**Known gap:** a timezone whose daylight saving shift is half an hour, such as Lord Howe Island, would have hourly readings rejected for part of the year.
