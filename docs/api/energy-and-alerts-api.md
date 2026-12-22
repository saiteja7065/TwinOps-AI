# Energy and alerts API

Three read-only endpoints added in R0.1B.6. They implement D08 to D10 of the [backend architecture](../architecture/TWINOPS_BACKEND_ARCHITECTURE_v1.0.md). Identity, errors, paging rules and the response envelope are the same as in the [core domain API](core-domain-api.md).

**All readings and alerts are synthetic.** They are invented for the prototype and measure no real building.

| Path under `/api/v1` | Returns | Capability |
| --- | --- | --- |
| `/campuses/{campus_id}/energy/overview` | Energy, demand, cost and alerts of one period against the period before | `energy:read` |
| `/alerts` | Alerts of the whole organization, newest first, in pages | `alerts:read` |
| `/alerts/{alert_id}` | One alert | `alerts:read` |

[openapi.json](openapi.json) has every field with a real example, and [twinops-api.ts](twinops-api.ts) has the same as TypeScript types. The frontend does not use them yet.

## Try it

Start the API as the [backend guide](../../backend/README.md#start-and-stop) describes, then in PowerShell:

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$main = "$api/campuses/f61370cf-74ab-5f49-bf49-1c4110a62f98/energy/overview"
(Invoke-RestMethod "${main}?period=24h").data.energy.current.value
(Invoke-RestMethod "${main}?period=7d").data.series.current | Format-Table local_start, energy_kwh
(Invoke-RestMethod "$api/alerts?status=open").data | Format-Table occurred_at, severity, title
curl.exe -i "${main}?period=1y"
```

The first prints `4868.001447`. The last is refused with a 422.

## Energy overview

| Parameter | Values | Default |
| --- | --- | --- |
| `period` | `24h`, `7d`, `30d` | `24h` |
| `building_id` | One building of this campus | The whole campus |

A building that is not on this campus gives the same 404 as one that does not exist.

### Which hours are included

Every window ends at or before the [reporting snapshot](core-domain-api.md#the-reporting-snapshot), never at today's time. It includes its start and excludes its end.

| Period | Current window | Chart |
| --- | --- | --- |
| `24h` | The last 24 completed hours, as elapsed time | 24 hours |
| `7d`, `30d` | The last 7 or 30 completed days on the campus clock | 7 or 30 days |

The previous window ends where the current one starts and follows the same rule. A day on which the clocks change has 23 or 25 hours, so `duration_hours` states the real length.

An organization without a reference dataset has no agreed end of the period. The request then gets a 503 `REPORTING_SNAPSHOT_UNAVAILABLE`, because using the clock would be a guess.

### Metrics

Only readings marked `valid` from each building's `total` stream are used. Submeters would count the same electricity twice.

| Field | How it is calculated | Unit |
| --- | --- | --- |
| `energy` | Sum of all hourly readings | kWh |
| `current_demand` | All buildings added up in the last completed hour before the snapshot. The period only changes what it is compared with: the same hour one period earlier | kW |
| `peak_demand` | All buildings added up hour by hour, then the highest hour | kW |
| `cost` | Each hourly reading times the tariff valid in that hour, then added up | `currency` |
| `buildings[].share_percent` | Energy of the building divided by the energy in scope | % |

- **The peak is coincident.** Building X can peak at 50 kW in one hour and Y at 45 kW in another. The campus never used 95 kW at once, so the separate peaks are not added.
- **Money is text**, such as `"41378.0122995"`. It is exact, because a JSON number may be rounded by the program that reads it. Rounding belongs to the display.
- **Archived buildings** are listed, but nothing is expected from them.

### Missing data

**Unknown is `null` and never zero.** A zero in a response was measured.

| Field | Meaning |
| --- | --- |
| `value` | Calculated from valid readings only. Null if there are none |
| `complete` | False if anything is missing |
| `reasons` | Why it is not complete |
| `quality` | `expected`, `observed`, `valid`, `absent`, `missing`, `suspect`, `invalid` and `coverage` |

`expected` is hours times active streams, worked out from the calendar. If it came from the stored rows, a missing row would hide itself. `absent` means there is no row. `missing` means a row says that the value is missing.

| Reason | Meaning |
| --- | --- |
| `no_active_stream` | There is no meter in scope |
| `unmetered_building` | An active building has no meter, so the total is too low |
| `no_valid_readings`, `incomplete_readings` | None, or only some, of the expected readings are valid |
| `no_complete_hour` | No hour has a valid reading from every building, so no peak is known. `lower_bound` says what it was at least |
| `no_tariff`, `tariff_changes_inside_interval` | Some hours have no price, or the price changed within the hour |
| `mixed_currencies` | The window has prices in two currencies, which are never added |

If a building has no valid reading at all, no share is given, because everyone else's would look too large.

### Comparison

`change` compares the two windows only when both are complete and equally long. Otherwise `comparable` is false and `reasons` says why, for example `current_partial`, `previous_unavailable` or `unequal_duration`. If the previous value is zero, the difference is given but the percentage is null (`zero_baseline`).

### Chart

`series.current` and `series.previous` contain every expected interval, also those without readings. Each point has its own `quality`. `interval_id` comes from the start time, such as `hour-20261216T173000Z`. Match alert markers by this ID, not by position.

### Alerts in the overview

[ADR-003](../decisions/ADR-003-alert-counts.md) asks for two numbers.

| Field | Meaning |
| --- | --- |
| `current_total` | Alerts that occurred in the period, whatever happened to them later |
| `current_open` | How many of those are open at the snapshot. `acknowledged` is not open |
| `previous_total` | The same total for the previous window |
| `previous_open` | Always null. How many were open back then is not stored |
| `markers` | Alerts by `interval_id`, also where energy readings are missing. At most the newest 100 are listed, but all are counted |

An alert resolved *after* the snapshot makes `current_open` null, because its status at the snapshot is not stored. No sample alert is like this.

**Without `alerts:read`,** the alerts table is not read and its data is withheld. Counts and markers are null with the reason `capability_required`, `truncated` is false and each building's status is `unknown`.

## Alerts

`/alerts` covers the whole organization, whatever campus or period the dashboard shows.

| Parameter | Values | Default |
| --- | --- | --- |
| `campus_id`, `building_id` | An ID of this organization | All |
| `status` | `open`, `acknowledged`, `resolved` | All |
| `severity` | `low`, `medium`, `high` | All |
| `start` | ISO 8601 with a timezone, included | 30 days before `end` |
| `end` | ISO 8601 with a timezone, excluded | The reporting snapshot |
| `limit`, `offset` | 1 to 100, 0 to 10,000 | 25, 0 |

- `start` and `end` must lie in the years 2000 to 2099. A range may cover at most 90 days. `meta.start` and `meta.end` state the range that was used.
- In a URL, write `Z` or encode the plus sign: `2026-12-16T18:30:00%2B05:30`. A plain `+` means a space.
- The order is newest first, then by ID, so alerts with the same time never change places between pages.
- `source_type` says where an alert came from. There is no "unread" number, because nothing records who has read what.

**One sample alert says the lab circuit passed 85 kW.** This is invented text, not a measurement. No stream measures that circuit, and the whole building averaged about 53 kW in that hour.

## Errors

The [common errors](core-domain-api.md#errors) apply. These are specific to this page:

| Status | Code | Cause |
| --- | --- | --- |
| 404 | `RESOURCE_NOT_FOUND` | Also for an unknown campus or building in a filter, or a building that is not on the given campus |
| 422 | `VALIDATION_ERROR` | `errors[].code` can be `range_empty` or `range_too_long` |
| 503 | `REPORTING_SNAPSHOT_UNAVAILABLE` | The organization has no reference dataset. `/alerts` works if the request names an `end` |
| 503 | `DATASET_REFERENCE_INVALID` | The dataset is not registered as expected |

## Differences from the demo

Tests compare this API with the accepted frontend demo for all 30 combinations of campus, building and period. Energy, cost, demand, comparison, chart points, building shares, open alerts and alert lists agree, within the sixth decimal place of each stored reading.

| Subject | Demo | API | Why |
| --- | --- | --- | --- |
| Alerts | Open ones only, 3 for Main Campus in 24 hours | 4 in total, 3 open | ADR-003 |
| Alerts in the previous window | 5 and 3 for every period | 1 and 1 for `24h`, otherwise 0 | The demo's numbers have no alerts behind them |
| Peak | Marks the highest chart point, which for `7d` and `30d` is a whole day in kWh | Highest hour in kW | Only the `24h` peaks can be compared, and they agree |
| End of the data | 16 December, 23:59 | 17 December, 00:00, excluded | The last hour is included completely |
