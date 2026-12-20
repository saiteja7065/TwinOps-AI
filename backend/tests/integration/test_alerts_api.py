"""The list of alerts and single alerts. The sample data has seven, described in its document."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event, insert, text

from app.models import Alert, Building, Campus
from app.modules.alerts import repository
from app.modules.alerts.schemas import AlertQuery
from seeding import dataset
from tests.integration.conftest import V1, assert_problem, create_tenant, get, writing

pytestmark = pytest.mark.integration

DEMO, ISOLATION = dataset.build()
MAIN, NORTH = (row["id"] for row in DEMO.rows[Campus])
BUILDINGS = {row["code"]: row["id"] for row in DEMO.rows[Building]}
SNAPSHOT = datetime(2026, 12, 16, 18, 30, tzinfo=UTC)
# Newest first. The demo gives ages in hours at 18:29 UTC: 0.2, 0.7, 1, 2, 5, 27 and 33.
EXPECTED = [
    ("a", "high", "open", "2026-12-16T18:17:00Z"),
    ("b", "medium", "open", "2026-12-16T17:47:00Z"),
    ("e", "high", "open", "2026-12-16T17:29:00Z"),
    ("c", "low", "resolved", "2026-12-16T16:29:00Z"),
    ("a", "medium", "open", "2026-12-16T13:29:00Z"),
    ("h", "low", "resolved", "2026-12-15T15:29:00Z"),
    ("d", "low", "resolved", "2026-12-15T09:29:00Z"),
]


@pytest.fixture
def demo(client_for, reference):
    return client_for(DEMO.id)


def found(client, **query):
    return get(client, "alerts", params=query)


def test_all_alerts_newest_first(demo):
    body = found(demo)
    stored = sorted(
        DEMO.rows[Alert], key=lambda row: (row["occurred_at"], row["id"].int), reverse=True
    )
    campus_of = {row["id"]: row["campus_id"] for row in DEMO.rows[Building]}
    for shown, row in zip(body["data"], stored, strict=True):
        assert shown["source_type"] == "synthetic"
        assert shown["campus_id"] == str(campus_of[row["building_id"]])
        for name in ("id", "building_id", "type", "severity", "status", "title", "description"):
            assert shown[name] == str(row[name]), name
        assert datetime.fromisoformat(shown["occurred_at"]) == row["occurred_at"]
        assert (shown["resolved_at"] is None) == (row["status"] != "resolved")
        assert get(demo, f"alerts/{shown['id']}")["data"] == shown
    for shown, (code, severity, status, time) in zip(body["data"], EXPECTED, strict=True):
        assert shown["building_id"] == str(BUILDINGS[code])
        assert (shown["severity"], shown["status"]) == (severity, status)
        assert shown["occurred_at"] == time
    assert body["meta"]["pagination"] == {"limit": 25, "offset": 0, "returned": 7, "total": 7}
    # 30 days before the fixed snapshot, not before today
    assert body["meta"]["start"] == "2026-11-16T18:30:00Z"
    assert body["meta"]["end"] == "2026-12-16T18:30:00Z"
    assert "unread" not in str(body)


def test_filters(demo):
    def total(**query):
        body = found(demo, **query)
        assert len(body["data"]) == body["meta"]["pagination"]["total"]
        return body["meta"]["pagination"]["total"]

    assert (total(campus_id=MAIN), total(campus_id=NORTH)) == (5, 2)
    assert total(building_id=BUILDINGS["a"]) == 2
    assert total(building_id=BUILDINGS["a"], campus_id=MAIN) == 2
    assert total(campus_id=MAIN, status="open") == 3
    assert total(status="acknowledged") == 0
    assert sum(total(severity=level) for level in ("low", "medium", "high")) == 7
    assert total(building_id=BUILDINGS["a"], severity="high", status="open") == 1


def test_a_range_includes_its_start_and_not_its_end(demo):
    first, second = "2026-12-16T17:47:00Z", "2026-12-16T18:17:00Z"
    body = found(demo, start=first, end=second)
    assert [alert["occurred_at"] for alert in body["data"]] == [first]
    # The same instants on the clock in India
    local = found(demo, start="2026-12-16T23:17:00+05:30", end="2026-12-16T23:47:00+05:30")
    assert local["data"] == body["data"]
    assert (local["meta"]["start"], local["meta"]["end"]) == (first, second)
    only_end = found(demo, end=second)["meta"]
    assert only_end["start"] == "2026-11-16T18:17:00Z"
    assert found(demo, start=first)["meta"]["end"] == "2026-12-16T18:30:00Z"
    assert found(demo, start="2026-09-17T18:30:00Z")["meta"]["pagination"]["total"] == 7  # 90 days


@pytest.mark.parametrize(
    ("query", "field", "code"),
    [
        ("status=closed", "status", "literal_error"),
        ("status=open&status=resolved&severity=urgent", "severity", "literal_error"),
        ("campus_id=main", "campus_id", "uuid_parsing"),
        ("building_id=' OR 1=1 --", "building_id", "uuid_parsing"),
        ("start=2026-12-16", "start", "value_error"),
        ("start=2026-12-16T10:00:00", "start", "timezone_aware"),
        ("start=1766000000", "start", "value_error"),
        ("end=NaN", "end", "value_error"),
        ("end=9999-12-31T23:59:59Z", "end", "value_error"),
        ("start=0001-01-01T00:00:00%2B14:00", "start", "value_error"),
        ("start=2026-12-17T00:00:00Z", "start", "range_empty"),
        ("start=2026-12-01T00:00:00Z&end=2026-12-01T00:00:00Z", "start", "range_empty"),
        ("start=2026-09-17T18:29:59Z", "start", "range_too_long"),
        ("limit=101", "limit", "less_than_equal"),
        ("limit=0", "limit", "greater_than_equal"),
        ("offset=10001", "offset", "less_than_equal"),
        ("offset=-1", "offset", "greater_than_equal"),
    ],
)
def test_bad_parameters_are_refused_by_name(demo, query, field, code):
    body = assert_problem(demo, f"alerts?{query}", 422, "VALIDATION_ERROR")
    assert {"field": f"query.{field}", "code": code} in body["errors"]
    assert "1=1" not in str(body)


def test_unknown_parameters_are_refused(demo):
    for query in ("unread=true", "sort=title", "organization_id=x", "period=24h"):
        assert_problem(demo, f"alerts?{query}", 422, "VALIDATION_ERROR")
    assert_problem(demo, f"alerts/{found(demo)['data'][0]['id']}?x=1", 422, "VALIDATION_ERROR")


def test_unknown_foreign_and_mismatched_filters_look_the_same(demo):
    foreign = {
        "campus_id": ISOLATION.rows[Campus][0]["id"],
        "building_id": ISOLATION.rows[Building][0]["id"],
    }
    headers = {"X-Request-ID": "same-request"}
    queries = [{name: value} for name, value in foreign.items()]
    queries += [{"campus_id": uuid.uuid4()}, {"building_id": uuid.uuid4()}]
    queries += [{"campus_id": NORTH, "building_id": BUILDINGS["a"]}]
    bodies = [
        assert_problem(demo, "alerts", 404, "RESOURCE_NOT_FOUND", params=q, headers=headers)
        for q in queries
    ]
    assert all(body == bodies[0] for body in bodies)


def test_each_organization_has_its_own_alerts(demo, client_for):
    other = found(client_for(ISOLATION.id))
    assert [a["id"] for a in other["data"]] == [str(ISOLATION.rows[Alert][0]["id"])]
    assert other["meta"]["pagination"]["total"] == 1
    assert other["data"][0]["id"] not in str(found(demo))


def test_pages_with_equal_times_are_stable(client_for, connect_as, seeded):
    """Sixty alerts at the same instant can only be ordered by ID."""
    ids = [uuid.UUID(int=(n * 0x9E3779B97F4A7C15F39CC0605CEDC834) % 2**128) for n in range(1, 61)]
    row = {"organization_id": DEMO.id, "building_id": BUILDINGS["e"], "type": "t", "title": "Same"}
    row |= {"severity": "low", "description": "D", "occurred_at": SNAPSHOT - timedelta(days=20)}
    with writing(connect_as("seed", db_name=seeded), DEMO.id) as session:
        session.execute(insert(Alert), [row | {"id": i} for i in ids])
    client = client_for(DEMO.id, database=seeded)
    original = [alert["id"] for alert in found(client, limit=7)["data"]]
    for limit in (1, 13, 67, 100):
        seen = []
        for offset in range(0, 67 + limit, limit):
            body = found(client, limit=limit, offset=offset)
            page = body["meta"]["pagination"]
            assert (page["returned"], page["total"]) == (len(body["data"]), 67)
            seen += [alert["id"] for alert in body["data"]]
        assert seen == original + [str(i) for i in sorted(ids, reverse=True)]
    for offset in (67, 10_000):
        body = found(client, offset=offset)
        assert body["data"] == [] and body["meta"]["pagination"]["total"] == 67


def test_equal_times_are_ordered_by_id_without_help_from_an_index(connect_as, seeded):
    ids = [uuid.UUID(int=(n * 0x9E3779B97F4A7C15F39CC0605CEDC834) % 2**128) for n in range(1, 41)]
    at = SNAPSHOT - timedelta(days=20)
    row = {"organization_id": DEMO.id, "building_id": BUILDINGS["e"], "type": "t", "title": "Same"}
    row |= {"severity": "low", "description": "D", "occurred_at": at}
    with writing(connect_as("seed", db_name=seeded), DEMO.id) as session:
        session.execute(insert(Alert), [row | {"id": i} for i in ids])
    window = (at, at + timedelta(minutes=1))
    with connect_as("runtime", db_name=seeded).tenant_transaction(DEMO.id) as session:
        session.execute(text("SET LOCAL enable_indexscan = off"))
        session.execute(text("SET LOCAL enable_bitmapscan = off"))
        rows, _ = repository.list_alerts(session, DEMO.id, AlertQuery(limit=100), *window)
        newest = repository.latest_between(session, DEMO.id, [BUILDINGS["e"]], *window, 7)
    assert [alert.id for alert in rows] == sorted(ids, reverse=True)
    assert [alert.id for alert in newest] == sorted(ids, reverse=True)[:7]


def test_a_page_needs_the_same_queries_however_long_it_is(demo):
    engine, seen = demo.app.state.database.engine, []
    event.listen(engine, "before_cursor_execute", lambda *args: seen.append(args[2]))
    found(demo, limit=1)
    short = len(seen)
    seen.clear()
    found(demo, limit=100)
    assert len(seen) == short


def test_an_alert_without_a_recorded_source(client_for, connect_as):
    """It is returned with its source unknown, and not left out by a join."""
    tenant = create_tenant(connect_as("seed"))
    client = client_for(tenant.id, database="twinops_test")
    body = found(client, start="2026-12-14T00:00:00Z", end="2026-12-16T00:00:00Z")
    (alert,) = body["data"]
    assert (alert["source_type"], alert["meter_id"]) == (None, str(tenant.meter))
    assert client.get(f"{V1}/alerts/{alert['id']}").json()["data"] == alert
