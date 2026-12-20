# Synthetic reference dataset

**Version `synthetic-1`.** Nothing in it was measured. A formula invented for the frontend demo produces every reading, and the buildings do not exist. It contains no BDG2, BOPTEST or other external data.

Load it with the steps in the [backend guide](../../backend/README.md#load-the-sample-data). The code is in [backend/seeding/dataset.py](../../backend/seeding/dataset.py).

## Contents

| Table | TwinOps Demo | Isolation Test |
| --- | --- | --- |
| `organizations` | 1 | 1 |
| `campuses` | 2 | 1 |
| `buildings` | 8, four per campus | 1 |
| `meters` | 16, two per building | 2 |
| `data_sources` | 1 | 1 |
| `ingestion_batches` | 2, for readings and alerts | 2 |
| `tariffs` | 2, one per campus | 1 |
| `energy_readings` | 23,040 | 48 |
| `alerts` | 7 | 1 |

**TwinOps Demo** (`16e5528b-7468-5d22-a75c-7973924f38b9`) is the organization for the dashboard. Campus and building codes are the frontend's own IDs: `main`, `north` and `a` to `h`.

**Isolation Test** (`dae1b36c-3e18-5950-8e7d-b9d967aaa02a`) exists only to prove that organizations stay apart. Its readings are near 1,000 kWh and the demo's are below 150, so a leak would be obvious. It covers one day and never counts towards the demo.

## Time

- The data covers 60 whole days in India, from 18 October to 16 December 2026.
- The snapshot is **17 December 2026, 00:00 IST** (16 December, 18:30 UTC). It is the end of the last hour and is not itself included. It is fixed and follows neither the clock nor the readings. [reference.py](../../backend/app/modules/energy/reference.py) defines it once, for the loader and the API.
- Times are stored in UTC. Each interval includes its start and excludes its end.
- Sixty days are enough to compare one 30-day window with the one before it.

## Values

Each building has two streams: energy per hour in kWh, and average demand in kW. **Both hold the same number, because an average of x kW for one hour is x kWh.**

The formula is the frontend demo's own:

`typical load for the hour × building share × day factor × (1 + 0.08 × sin(...))`

Values are rounded to six decimal places. The formula uses no random numbers, so the demo's seed (20261216) only identifies the batch. The isolation organization does use random numbers, from its own seed (4242).

| Item | Value |
| --- | --- |
| Demo tariff | 8.50 INR per kWh, from 18 October 2026, open-ended |
| Isolation tariff | 99 INR per kWh, from 16 December 2026, open-ended |
| Floor area and floor count | Empty, because they are unknown |
| Missing, invalid or suspect readings | None. Tests build them in separate throwaway databases |

## Site plans

[site_plans.json](../../backend/app/modules/twin/site_plans.json) holds the illustrative geometry, version `synthetic-1`. It covers all nine buildings, uses building and campus IDs and gives heights in storeys. It is a file that the backend owns, not a table. The shapes equal the frontend's and are not surveyed.

## Identity

- Every ID except a reading's is calculated from a fixed namespace, so it is the same on every computer.
- **SHA-256 `ba9d8513570342a00f27e8b9f86ff693a342811d5a7af7d9e6b06d5f90c204f3`** covers every row and the site plans. Rows are written as text with UTC times and six decimal places, then sorted. The loader refuses to run if it generates anything else.
- Each batch stores the hash of its own rows.
- Load times are left out of the hash because they differ on every load. They are `created_at`, `updated_at`, `ingested_at`, and a batch's `started_at` and `completed_at`, which record when the content was generated. Reading IDs are also left out.

Change `GENERATOR_VERSION` and the hash whenever a generated value changes. The loader never replaces an older version. It reports a conflict instead.

## Comparison with the frontend

[export_frontend_fixtures.mjs](../../scripts/export_frontend_fixtures.mjs) runs the frontend's demo code unmodified and records its results. Tests then calculate the same numbers from the database, with SQL and through the API's role. They cover all 30 combinations of campus, building and period.

**These match in all 30:** energy, cost, demand at the snapshot, the same three for the previous window, every chart point and label, energy per building, which buildings need attention, the number of open alerts and the list of alerts. Each stored reading can differ by half of its sixth decimal place, so a 30-day campus total can differ by at most 0.0015 kWh.

### Deliberate differences

| Subject | Frontend demo | Database | Why |
| --- | --- | --- | --- |
| Alerts in the previous window | Main Campus 5 and North Campus 3, for every period | 24 hours: 1 and 1. 7 and 30 days: 0 | **The frontend's numbers have no alerts behind them.** Inventing alerts to match would be false data. The change shown on the dashboard will differ once it uses the API |
| Alerts in the current window | Counts open alerts only | Stores open and resolved | The architecture counts every alert in the window. Main Campus then has 4 in 24 hours, not 3. The [API](../api/energy-and-alerts-api.md#alerts-in-the-overview) returns [both](../decisions/ADR-003-alert-counts.md) |
| End of the data | "16 Dec 2026 · 23:59 IST" | 17 December, 00:00 IST, not included | The whole last hour is included. Alert times still count back from 23:59, so each one stays in the hour where the frontend draws it |
| Resolved alerts | No resolution time | Resolved at the moment they occurred | These three alerts announce a return to normal. The demo gives no other time |
| Alert text | Names circuits such as "the lab circuit" | The same text, without a meter | Those circuits have no stream. Only "Load returned to normal" is about a whole building, so it links to that building's demand stream |

**One alert cannot be checked against the readings.** It says the lab circuit passed 85 kW, while the whole Engineering Block averaged about 53 kW in that hour. A short peak could explain both, but the data cannot show it. It is synthetic alert text, not a measurement.
