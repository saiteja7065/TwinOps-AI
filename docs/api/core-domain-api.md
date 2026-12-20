# Core domain API

Seven read-only endpoints for organizations, campuses, buildings, meters and the illustrative site plan, added in R0.1B.5. They implement D01 to D07 of the [backend architecture](../architecture/TWINOPS_BACKEND_ARCHITECTURE_v1.0.md), sections 07 to 09. The [energy and alerts API](energy-and-alerts-api.md) adds three more.

**All data is synthetic, and the API answers this computer only.** Its identity is a development setting, not authentication.

| File | Contents |
| --- | --- |
| [openapi.json](openapi.json) | The complete contract, with an example for every response |
| [twinops-api.ts](twinops-api.ts) | The same contract as TypeScript types. The frontend does not use it yet |

## Endpoints

Every path starts with `/api/v1`.

| Path | Returns | Capability | Paged |
| --- | --- | --- | --- |
| `/context` | The identity, organization, capabilities and snapshot time | `context:read` | No |
| `/campuses` | Campuses by code | `campuses:read` | Yes |
| `/campuses/{campus_id}` | One campus with its timezone | `campuses:read` | No |
| `/campuses/{campus_id}/buildings` | Buildings on one campus, by code | `buildings:read` | Yes |
| `/buildings/{building_id}` | One building | `buildings:read` | No |
| `/buildings/{building_id}/meters` | Measurement streams of one building, by external key. No readings | `meters:read` | Yes |
| `/campuses/{campus_id}/digital-twin` | Illustrative shapes, and the buildings that have none | `digital_twin:read` | No |

Archived assets are included, and `status` says so.

## Try it

Start the API as the [backend guide](../../backend/README.md#start-and-stop) describes, with the sample data loaded and the two `TWINOPS_LOCAL_` lines of `backend/.env` active. Then, in PowerShell:

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$campus = (Invoke-RestMethod "$api/campuses").data[0]
(Invoke-RestMethod "$api/campuses/$($campus.id)/buildings?limit=2").data
curl.exe -i "$api/campuses/not-an-id"
```

For a page where you can click through the requests, add `TWINOPS_API_DOCS=true` to `backend/.env`, restart the API and open <http://127.0.0.1:8000/docs>. It is off by default because **the page loads its scripts from cdn.jsdelivr.net**, so it needs the internet and runs someone else's code next to this API. `/openapi.json` is served by the same setting and loads nothing.

## Success

```http
GET /api/v1/campuses?limit=1
```

```json
{
  "data": [
    {
      "id": "f61370cf-74ab-5f49-bf49-1c4110a62f98",
      "code": "main",
      "name": "Main Campus",
      "timezone": "Asia/Kolkata",
      "status": "active"
    }
  ],
  "meta": {
    "request_id": "43849e85590e4ae3b598f20ae40128bc",
    "schema_version": "1.0",
    "source": ["synthetic"],
    "pagination": { "limit": 1, "offset": 0, "returned": 1, "total": 2 }
  }
}
```

| Field in `meta` | Present | Meaning |
| --- | --- | --- |
| `request_id` | Always | Also in the `X-Request-ID` header and the log. Send your own with 8 to 64 letters, digits, `-` or `_` |
| `schema_version` | Always | Version of this response format |
| `source` | Every domain endpoint | Kinds of data source recorded **for the whole organization**. Campuses, buildings and meters do not store a source of their own. Empty if none is recorded |
| `snapshot_at` | `/context` and the energy overview | Fixed end of the reporting period, in UTC. [It never follows the readings](#the-reporting-snapshot). Null if the organization has no reference dataset |
| `pagination` | Lists | `total` counts all pages. Both numbers and the rows come from one database snapshot |

IDs are UUIDs without a meaning to rely on. A value that is unknown is `null`, never zero. `limit` is 1 to 100 (25 if left out) and `offset` is 0 to 10,000.

### The reporting snapshot

Reports count back from `snapshot_at`, for example over its last 24 hours. For both sample organizations it is 16 December 2026, 18:30 UTC, which is midnight on 17 December in India. The interval that ends then is the last one included.

| Time | Comes from | Changes when |
| --- | --- | --- |
| Reporting snapshot | The definition of the dataset version | A new dataset version is added to the code |
| End of the newest reading | `energy_readings.interval_end` | Readings arrive or disappear |
| Ingestion time | `energy_readings.ingested_at` | A row is written |

Only the first is in the API. If it followed the readings, a missing last hour would move every report back one hour and nobody would see the gap. With a fixed time, the hour stays inside the report and counts as missing.

The server recognizes a dataset by its registration in `ingestion_batches`: organization, version, seed, completed status and synthetic source, and the ID, content hash and row count of every batch.

| Registration | `/context` |
| --- | --- |
| Matches a known dataset exactly | The snapshot of that dataset |
| No known dataset, for example only other data | `snapshot_at` is null |
| Claims a known version but differs, or a sample organization has lost its registration | 503, `DATASET_REFERENCE_INVALID`. Any time would be a guess |

The definition is in [reference.py](../../backend/app/modules/energy/reference.py). Every report calls `reporting_snapshot()` and must not define a time of its own.

## Errors

Every error is `application/problem+json`. Programs should check `code`.

```json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found",
  "code": "RESOURCE_NOT_FOUND",
  "request_id": "dec2894a707b4bb9947895012722056c",
  "instance": "/api/v1/campuses/{campus_id}"
}
```

| Status | Code | Cause |
| --- | --- | --- |
| 400 | `INVALID_HOST`, `BODY_NOT_SUPPORTED` | The request was not addressed to this computer, or had a body |
| 401 | `IDENTITY_REQUIRED` | The server has no identity configured |
| 401 | `IDENTITY_INVALID` | The configured organization does not exist |
| 403 | `CAPABILITY_REQUIRED` | The identity may not read this kind of data |
| 404 | `RESOURCE_NOT_FOUND` | No such ID **in this organization** |
| 422 | `VALIDATION_ERROR` | A malformed ID, a page out of range or an unknown query parameter. `errors` names the field, never the value |
| 429 | `TOO_MANY_REQUESTS` | 16 requests are already running |
| 500 | `INTERNAL_ERROR` | A defect. The log has the details |
| 503 | `DATABASE_UNAVAILABLE`, `DATABASE_BASELINE_INVALID` | The database is down, too slow or not set up as designed. There is no fallback data |
| 503 | `DATASET_REFERENCE_INVALID` | `/context`, the energy overview, and `/alerts` without an `end`. The sample dataset is [not registered as expected](#the-reporting-snapshot) |

**Another organization's ID gives exactly the same 404 as an ID that does not exist.** Otherwise the API would confirm that it exists.

## Site plan

`/digital-twin` joins two things. The database decides which buildings exist. [site_plans.json](../../backend/app/modules/twin/site_plans.json) only knows what they look like.

| Situation | Response |
| --- | --- |
| A building has a drawing | It is in `components` |
| A building has no drawing | Its ID is in `buildings_without_geometry`, so it cannot silently disappear. The list stops at 100, and `buildings_without_geometry_count` gives the full number |
| A drawing has no building on this campus | It is left out, and the log gets a `GEOMETRY_MISMATCH` warning |
| Nobody has drawn the campus | `site` is null and every building is listed as having no geometry |

`x` runs east and `y` runs south from the north-west corner, in metres. Heights count storeys, because no real height was ever measured. These are the rectangles of the accepted hybrid design. The demo's `w`, `d`, `base` and `floors` are called `width`, `depth`, `base_storeys` and `storeys` here.

## How a request is answered

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Limits and request ID
    participant R as Route
    participant S as Service
    participant Q as Repository
    participant P as PostgreSQL
    C->>G: GET /campuses/{id}/buildings
    G->>R: known host, no body, under 16 running
    R->>R: identity (401), then capability (403)
    R->>P: BEGIN, one snapshot, set the organization for this transaction
    R->>P: does the organization exist? (401)
    R->>R: check ID and page (422)
    R->>S: organization, campus, page
    S->>Q: find the campus (404 if absent)
    Q->>P: SELECT ... WHERE organization_id = ... AND id = ...
    S->>Q: count, page of buildings, data sources
    R->>P: COMMIT, connection returns to the pool
    R->>C: JSON checked against the response model
```

| Layer | File in each module | Knows about |
| --- | --- | --- |
| Route | `routes.py` | HTTP: path, capability, parameters |
| Service | `service.py` | Rules: what counts as not found, how parts combine |
| Repository | `repository.py` | SQL. Every query names the organization |
| Schema | `schemas.py` | The JSON shape. A new database column stays private until it is added here |

**Two separate barriers keep organizations apart.** Each query filters by organization, and PostgreSQL's row-level security filters again. Tests check each one with the other out of reach: they read the SQL itself, and they repeat the requests with row-level security switched off.

The identity and the capability are checked before a connection is opened. The ID and page are checked after it, so a malformed ID during an outage gets a 503, not a 422.

## Change the contract

1. Change the code and, if a response changed, the recorded examples in [openapi_examples.json](../../backend/app/openapi_examples.json).
2. From the repository root, run `backend\.venv\Scripts\python.exe scripts\export_api_contract.py`.
3. Run the tests. They fail if the exported files are out of date, if an example differs from the sample database's real answer, or if TypeScript rejects an example.
