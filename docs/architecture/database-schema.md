# Database schema

Migration `0001` was introduced in R0.1B.3 and corrected by `0002` after the [Gate A review](../development-log/R0.1B.3-F1.md). Together they implement sections 03 and 04 of the [backend architecture](TWINOPS_BACKEND_ARCHITECTURE_v1.0.md). The [security guide](database-security.md) covers roles and tenant isolation.

The models under [backend/app/modules](../../backend/app/modules/) describe the tables. The [migrations](../../backend/migrations/versions/) create them and add triggers, policies and privileges. A test compares the two.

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
| Amounts | Values and rates are finite, never negative and have at most six decimal places. Anything else is refused, not rounded | Check |
| Times | Every time is one that Python can read. Infinity is refused | Check on every table |
| Quality | `valid` needs a value and `missing` must not have one. `suspect` and `invalid` may keep the raw value | Checks |
| Reading length and alignment | An interval is as long as its meter says and starts on a campus clock hour | Trigger |
| Reading overlap | One meter has no duplicate or overlapping intervals | Unique and exclusion constraints |
| Tariff overlap | One campus has one price at any moment. Tariffs may meet end to start | Exclusion constraint |
| Timezone | It is a real IANA zone | Trigger |
| Batches | The same content cannot be loaded twice. Synthetic data needs a seed and generator version. A version is never blank | Unique constraint, trigger, check |
| Alerts | A resolved alert has a resolution time, which is not before it occurred | Checks |
| Fixed facts | A meter's unit, building and interval, a building's campus, a campus's timezone and a source's type cannot change | Trigger |

**Overlap rules also hold when two writers act at once.** The second waits for the first, then fails. Checking with a query before inserting would let both through.

**The length, alignment and provenance rules run after the statement's rows are stored.** One statement can add a meter and its readings together. A check that runs before each row cannot see the new meter. Running afterwards, it sees everything. If the meter or source still cannot be seen, the row is refused.

**Alignment follows the campus clock, not UTC.** An hour in India starts at half past the hour in UTC. The approved snapshot boundary, 18:30 UTC, is midnight in India.

The rule: convert `interval_start` to the campus's local time. The minutes and seconds must be zero. The length is measured in elapsed time, so a day with a one-hour clock change has 23 or 25 readings.

## Precision and time

Energy and demand follow the approved `NUMERIC(18,6)` and rates follow `NUMERIC(12,6)`. **The columns themselves are declared as plain `NUMERIC`, and a check enforces the limits.** The owner approved this in [ADR-002](../decisions/ADR-002-backend-data-decisions.md). PostgreSQL rounds to a declared scale before any check runs, which turned -0.0000004 into a valid zero.

| | Declared scale | Plain `NUMERIC` with a check |
| --- | --- | --- |
| Values that can be stored | 0 to 999,999,999,999.999999 (rates to 999,999.999999) | The same |
| A seventh decimal place | Rounded silently | Refused |
| Text form of 8.5 | `8.500000` | `8.5`, as it was sent |

Only the text form can differ, so format or hash amounts after fixing them to six places. A client that rounds a number itself, for example with its own `CAST`, still loses the original before the database sees it.

Every time is `TIMESTAMPTZ`, from 2 January of year 1 up to but not including 31 December 9999, in UTC. Python supports the years 1 to 9999, and the spare day at each end allows for timezones. An ongoing tariff has an empty `effective_to`, never infinity. Intervals include their start and exclude their end.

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
| Alerts for a meter, checked before it is deleted | `ix_alerts_meter` |
| Alerts from one load, checked before it is deleted | `ix_alerts_batch` |

**A large load leaves PostgreSQL without statistics until its background analysis runs.** Until then it expects almost no rows and can choose a slow plan. On the sample data, joining every energy reading to its demand reading took 1.6 s before `ANALYZE` and 0.03 s after. Summing 30 days of energy took 0.01 s either way. The loader may not run `ANALYZE`, because it does not own the tables. The [backend guide](../../backend/README.md#load-the-sample-data) shows how the administrator can.

A test checks all of them except `ix_energy_readings_batch` with `EXPLAIN` against 23,040 filler readings. Another confirms that every foreign key has an index. PostgreSQL picks the reading and alert indexes by itself. It rightly scans the small building, meter and tariff tables, so the test discourages scans to see which index comes next.

## Choices beyond the specification

None changes the approved scope. Gate A reviewed all seven. It found six acceptable, and the sixth below was corrected.

1. **Readings use `(organization_id, id)` as their primary key.** This is also the required tenant key, which saves an index.
2. **Negative values are refused at every quality,** including `invalid`. A negative raw reading has to be stored as `invalid` without a value.
3. **`interval_seconds` must be 3600.** Supporting another interval takes a migration.
4. **The single-total rule includes archived meters.** Replacing a total meter therefore needs a later design decision.
5. **Fixed facts cannot be edited.** Correcting one takes a reviewed migration.
6. **Corrected in `0002`.** `alerts.meter_id` and `alerts.ingestion_batch_id` had no index. The architecture asks for one on every foreign key, so both now have one.
7. **`btree_gist` is installed.** This standard PostgreSQL extension lets an overlap rule combine IDs with time ranges.

**Known gap:** a timezone whose daylight saving shift is half an hour, such as Lord Howe Island, leaves half an hour at each clock change that no hourly reading can cover. The owner [deferred](../decisions/ADR-002-backend-data-decisions.md) a rule for this. Keep campuses out of such zones until one is approved.

## When an upgrade is refused

Migration `0002` counts rows that the older rules let in. If it finds any, it changes nothing and reports how many of each kind. It never repairs, rounds or deletes them. A person reviews them as the administrator and records the correction before trying again.

One case cannot be detected. A tiny negative number that was already rounded to zero now looks like a real zero. The migration prints how many zeros are stored, so that their source can be checked.
