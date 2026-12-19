"""The seven domain endpoints, against real PostgreSQL through the API's own role."""

import logging
import uuid

import pytest
from fastapi.routing import APIRoute
from pydantic import TypeAdapter
from sqlalchemy import event, insert, select, text

from app.config import Capability
from app.main import create_app
from app.models import Base, Building, Campus, Meter, Organization
from app.modules.twin import service as twin_service
from app.modules.twin.geometry import SitePlans, load_site_plans
from app.openapi import EXAMPLES
from app.pagination import Page, fetch_page
from seeding import dataset
from tests.conftest import local_client
from tests.integration.conftest import writing

pytestmark = pytest.mark.integration

DEMO, ISOLATION = dataset.build()
V1 = "/api/v1"
MAIN = DEMO.rows[Campus][0]["id"]
FIRST_BUILDING = DEMO.rows[Building][0]["id"]
FOREIGN_CAMPUS = ISOLATION.rows[Campus][0]["id"]
FOREIGN_BUILDING = ISOLATION.rows[Building][0]["id"]
CAMPUS_PATHS = ["campuses/{}", "campuses/{}/buildings", "campuses/{}/digital-twin"]
BUILDING_PATHS = ["buildings/{}", "buildings/{}/meters"]


def all_paths(campus, building):
    paths = [path.format(campus) for path in CAMPUS_PATHS]
    paths += [path.format(building) for path in BUILDING_PATHS]
    return ["context", "campuses", *paths]


@pytest.fixture
def client_for(live_settings):
    """A client whose server acts for the given organization."""
    opened = []

    def connect(organization_id, database="twinops_reference", **overrides):
        identity = {"local_principal": "tester", "local_organization_id": organization_id}
        settings = live_settings.model_copy(update={"db_name": database} | identity | overrides)
        client = local_client(create_app(settings))
        client.__enter__()
        opened.append(client)
        return client

    yield connect
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def demo(client_for, reference):
    return client_for(DEMO.id)


@pytest.fixture
def isolation(client_for, reference):
    return client_for(ISOLATION.id)


def get(client, path, status=200, **kwargs):
    response = client.get(f"{V1}/{path}", **kwargs)
    assert response.status_code == status, response.text
    return response.json()


def assert_problem(client, path, status, code, **kwargs):
    response = client.get(f"{V1}/{path}", **kwargs)
    body = response.json()
    assert (response.status_code, body["code"]) == (status, code), response.text
    assert response.headers["content-type"] == "application/problem+json"
    assert body["request_id"] == response.headers["x-request-id"]
    return body


# Values. The expected rows come from the generator, not from another query.


def test_context(demo):
    body = get(demo, "context", headers={"X-Request-ID": "context-request"})
    assert body == {
        "data": {
            "identity": {"principal": "tester", "kind": "local_development"},
            "organization": {
                "id": str(DEMO.id),
                "name": "TwinOps Demo (synthetic)",
                "slug": "twinops-demo",
                "status": "active",
            },
            "capabilities": sorted(Capability.__args__),
        },
        "meta": {
            "request_id": "context-request",
            "schema_version": "1.0",
            "source": ["synthetic"],
            "snapshot_at": "2026-12-16T18:30:00Z",
        },
    }


@pytest.mark.parametrize("organization", [DEMO, ISOLATION], ids=["demo", "isolation"])
def test_every_asset_is_returned_exactly_as_stored(client_for, reference, organization):
    client = client_for(organization.id)

    def expected(model, **where):
        rows = [r for r in organization.rows[model] if where.items() <= r.items()]
        rows = [{k: v for k, v in r.items() if k != "organization_id"} for r in rows]
        key = "external_key" if model is Meter else "code"
        return [
            {k: str(v) if isinstance(v, uuid.UUID) else v for k, v in r.items()}
            for r in sorted(rows, key=lambda r: r[key])
        ]

    campuses = get(client, "campuses")
    assert campuses["data"] == expected(Campus)
    assert campuses["meta"]["source"] == ["synthetic"]
    for campus in organization.rows[Campus]:
        assert [get(client, f"campuses/{campus['id']}")["data"]] == expected(
            Campus, id=campus["id"]
        )
        buildings = get(client, f"campuses/{campus['id']}/buildings")
        assert buildings["data"] == expected(Building, campus_id=campus["id"])
        total = len(buildings["data"])
        page = {"limit": 25, "offset": 0, "returned": total, "total": total}
        assert buildings["meta"]["pagination"] == page
    for building in organization.rows[Building]:
        path = f"buildings/{building['id']}"
        assert [get(client, path)["data"]] == expected(Building, id=building["id"])
        meters = get(client, f"{path}/meters")["data"]
        assert meters == expected(Meter, building_id=building["id"])
        assert {(m["measurement_kind"], m["unit"]) for m in meters} == {
            ("interval_energy", "kWh"),
            ("average_demand", "kW"),
        }


@pytest.mark.parametrize("operation", EXAMPLES)
def test_documented_examples_are_real(client_for, reference, operation):
    client = client_for(DEMO.id, local_principal="local-developer")
    paths = {
        route.name: route.path
        for included in client.app.routes
        for route in included.original_router.routes
        if isinstance(route, APIRoute)
    }
    example = EXAMPLES[operation]
    parameters = {k: v for k, v in example["parameters"].items() if k in ("limit", "offset")}
    response = client.get(
        paths[operation].format(**example["parameters"]),
        params=parameters,
        headers={"X-Request-ID": "example-request-id"},
    )
    assert response.json() == example["response"]


# Isolation


@pytest.mark.parametrize("path", CAMPUS_PATHS + BUILDING_PATHS)
def test_foreign_and_unknown_ids_look_the_same(demo, isolation, path):
    foreign, own = (
        (FOREIGN_CAMPUS, MAIN) if path in CAMPUS_PATHS else (FOREIGN_BUILDING, FIRST_BUILDING)
    )
    get(isolation, path.format(foreign))  # it exists, for its owner
    get(demo, path.format(own))
    headers = {"X-Request-ID": "same-request"}
    bodies = [
        assert_problem(demo, path.format(i), 404, "RESOURCE_NOT_FOUND", headers=headers)
        for i in (foreign, uuid.uuid4(), uuid.UUID(int=0))
    ]
    assert bodies[0] == bodies[1] == bodies[2]
    assert str(foreign) not in str(bodies[0])


def test_an_id_of_the_wrong_kind_is_not_found(demo):
    for path in CAMPUS_PATHS:
        assert_problem(demo, path.format(FIRST_BUILDING), 404, "RESOURCE_NOT_FOUND")
    for path in BUILDING_PATHS:
        assert_problem(demo, path.format(MAIN), 404, "RESOURCE_NOT_FOUND")


def test_nothing_in_a_request_can_select_an_organization(demo):
    other = str(ISOLATION.id)
    headers = {"X-Organization-ID": other, "X-Tenant-ID": other, "Authorization": f"Bearer {other}"}
    for path in all_paths(MAIN, FIRST_BUILDING):
        plain, spoofed = get(demo, path), get(demo, path, headers=headers)
        assert plain["data"] == spoofed["data"]
        body = assert_problem(
            demo, path, 422, "VALIDATION_ERROR", params={"organization_id": other}
        )
        assert body["errors"] == [{"field": "query", "code": "extra_forbidden"}]
        assert other not in str(body)


def statements_of(client, path):
    """The SQL one request runs on domain tables."""
    database, seen = client.app.state.database, []

    def record(connection, cursor, statement, *_):
        if any(f"FROM {table}" in statement for table in Base.metadata.tables):
            seen.append(statement)

    event.listen(database.engine, "before_cursor_execute", record)
    get(client, path)
    event.remove(database.engine, "before_cursor_execute", record)
    return seen


def test_every_query_names_the_organization(demo):
    """Row-level security would hide a forgotten filter, so look at the SQL itself."""
    for path in all_paths(MAIN, FIRST_BUILDING):
        statements = statements_of(demo, path)
        assert 1 < len(statements) <= 6, path
        for statement in statements:
            tenants = "FROM organizations" in statement
            assert ("organizations.id = " if tenants else "organization_id = ") in statement


def test_isolation_does_not_rely_on_row_level_security(client_for, seeded, test_database):
    """With every policy switched off, the filters in the queries must be enough."""
    for table in Base.metadata.tables:
        test_database.psql(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY", database=seeded)
    client = client_for(DEMO.id, database=seeded)
    assert get(client, "campuses")["meta"]["pagination"]["total"] == 2
    assert get(client, "context")["data"]["organization"]["slug"] == "twinops-demo"
    for path in CAMPUS_PATHS:
        assert_problem(client, path.format(FOREIGN_CAMPUS), 404, "RESOURCE_NOT_FOUND")
    for path in BUILDING_PATHS:
        assert_problem(client, path.format(FOREIGN_BUILDING), 404, "RESOURCE_NOT_FOUND")


def test_one_connection_serves_two_organizations_in_turn(client_for, reference):
    """Includes failed requests, after which nothing of the organization may remain."""
    client = client_for(DEMO.id, db_pool_size=1, db_max_overflow=0)
    app, first = client.app, client.app.state.settings
    second = first.model_copy(update={"local_organization_id": ISOLATION.id})
    engine = app.state.database.engine
    query = text("SELECT pg_backend_pid(), current_setting('app.organization_id', true)")

    def session():
        with engine.connect() as connection:
            isolation = connection.scalar(text("SHOW transaction_isolation"))
            return (*connection.execute(query).one(), isolation)

    get(client, "campuses")
    process = session()
    assert process[1:] == ("", "read committed")  # the snapshot ended with its transaction
    for _ in range(3):
        app.state.settings = first
        assert get(client, "campuses")["meta"]["pagination"]["total"] == 2
        assert_problem(client, f"campuses/{FOREIGN_CAMPUS}", 404, "RESOURCE_NOT_FOUND")
        assert session() == process
        app.state.settings = second
        assert [c["id"] for c in get(client, "campuses")["data"]] == [str(FOREIGN_CAMPUS)]
        assert_problem(client, f"campuses/{MAIN}", 404, "RESOURCE_NOT_FOUND")
        assert_problem(client, "campuses?limit=0", 422, "VALIDATION_ERROR")
        assert session() == process
        assert engine.pool.checkedout() == 0


# Identity and capabilities


def test_without_an_identity_nothing_is_read(client_for, reference):
    client = client_for(None, local_principal=None)
    for path in all_paths(MAIN, FIRST_BUILDING):
        assert_problem(client, path, 401, "IDENTITY_REQUIRED")
    assert client.app.state.database.engine.pool.checkedin() == 0  # it never connected


def test_an_identity_for_an_unknown_organization_is_refused(client_for, reference):
    client = client_for(uuid.uuid4())
    for path in all_paths(MAIN, FIRST_BUILDING):
        assert_problem(client, path, 401, "IDENTITY_INVALID")


CAPABILITY_OF = {
    "context": "context:read",
    "campuses": "campuses:read",
    f"campuses/{MAIN}": "campuses:read",
    f"campuses/{MAIN}/buildings": "buildings:read",
    f"buildings/{FIRST_BUILDING}": "buildings:read",
    f"buildings/{FIRST_BUILDING}/meters": "meters:read",
    f"campuses/{MAIN}/digital-twin": "digital_twin:read",
}


@pytest.mark.parametrize("capability", Capability.__args__)
def test_each_capability_opens_only_its_own_endpoints(client_for, reference, capability):
    only = client_for(DEMO.id, local_capabilities=frozenset({capability}))
    without = client_for(DEMO.id, local_capabilities=frozenset(Capability.__args__) - {capability})
    for path, needed in CAPABILITY_OF.items():
        allowed, refused = (only, without) if needed == capability else (without, only)
        get(allowed, path)
        assert_problem(refused, path, 403, "CAPABILITY_REQUIRED")


def test_a_refusal_comes_before_validation_and_the_database(client_for, reference):
    client = client_for(DEMO.id, local_capabilities=frozenset())
    for path in ("campuses?limit=0", "campuses/not-an-id", f"campuses/{FOREIGN_CAMPUS}"):
        assert_problem(client, path, 403, "CAPABILITY_REQUIRED")
    assert client.app.state.database.engine.pool.checkedin() == 0


# Input


@pytest.mark.parametrize(
    "value", ["not-an-id", "1", "' OR 1=1 --", "%00", "%F0%9F%92%A5", "x" * 5000, f"{MAIN}x"]
)
def test_malformed_ids_are_refused_without_an_echo(demo, value):
    for path in CAMPUS_PATHS + BUILDING_PATHS:
        body = assert_problem(demo, path.format(value), 422, "VALIDATION_ERROR")
        field = "campus_id" if path in CAMPUS_PATHS else "building_id"
        assert body["errors"] == [{"field": f"path.{field}", "code": "uuid_parsing"}]
        assert body["instance"] == f"{V1}/{path.format('{' + field + '}')}"
        assert "OR 1=1" not in str(body) and "xxx" not in str(body)


LISTS = ["campuses", f"campuses/{MAIN}/buildings", f"buildings/{FIRST_BUILDING}/meters"]


@pytest.mark.parametrize("path", LISTS)
@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=-1",
        "limit=101",
        "limit=ten",
        "limit=",
        "limit=1e9",
        "limit=99999999999999999999",
        "offset=-1",
        "offset=10001",
        "sort=name",
        "order_by=name;DROP TABLE campuses",
    ],
)
def test_pages_are_bounded_and_unknown_parameters_refused(demo, path, query):
    assert_problem(demo, f"{path}?{query}", 422, "VALIDATION_ERROR")


def test_many_bad_parameters_do_not_make_a_large_answer(demo):
    query = "&".join(f"p{i}=1" for i in range(500))
    assert len(assert_problem(demo, f"campuses?{query}", 422, "VALIDATION_ERROR")["errors"]) == 20


# Pages and empty collections, in databases of their own


def test_pages_are_stable_and_complete(client_for, connect_as, seeded):
    codes = [f"b{number:03}" for number in range(120)]
    rows = [
        {
            "organization_id": DEMO.id,
            "campus_id": MAIN,
            "name": "Same name",
            "code": code,
            "building_type": "library",
            "area_m2": "1234.56",
            "floor_count": 3,
            "status": "archived",
        }
        for code in reversed(codes)
    ]
    with writing(connect_as("seed", db_name=seeded), DEMO.id) as session:
        session.execute(insert(Building), rows)
    client, path = client_for(DEMO.id, database=seeded), f"campuses/{MAIN}/buildings"
    seen = []
    for offset in range(0, 150, 25):
        body = get(client, path, params={"offset": offset})
        assert body["meta"]["pagination"] == {
            "limit": 25,
            "offset": offset,
            "returned": len(body["data"]),
            "total": 124,
        }
        seen += body["data"]
    assert [building["code"] for building in seen] == sorted(["a", "b", "c", "d", *codes])
    assert len({building["id"] for building in seen}) == 124
    stored = {building["code"]: building for building in seen}
    details = ("name", "area_m2", "floor_count", "status")
    for code in codes:
        assert [stored[code][k] for k in details] == ["Same name", 1234.56, 3, "archived"]
    assert [stored["d"][k] for k in details] == ["Administration", None, None, "active"]
    assert len(get(client, path, params={"limit": 100})["data"]) == 100
    beyond = get(client, path, params={"offset": 10_000})
    assert beyond["data"] == [] and beyond["meta"]["pagination"]["total"] == 124

    twin = get(client, f"campuses/{MAIN}/digital-twin")["data"]
    assert len(twin["components"]) == 4
    assert (twin["building_count"], twin["buildings_without_geometry_count"]) == (124, 120)
    by_code = {building["code"]: building["id"] for building in seen}
    assert twin["buildings_without_geometry"] == [by_code[code] for code in codes[:100]]


@pytest.mark.parametrize("kind", ["campuses", "buildings", "meters"])
def test_every_page_holds_exactly_its_own_rows(client_for, connect_as, seeded, kind):
    """Rows of other parents and of the other organization use the same codes and never count."""
    numbers = [f"p{n:03}" for n in range(60)]
    north, second = DEMO.rows[Campus][1]["id"], DEMO.rows[Building][1]["id"]
    model, path, own, elsewhere, foreign, original, key = {
        "campuses": (Campus, "campuses", {}, None, {}, ["main", "north"], "code"),
        "buildings": (
            Building,
            f"campuses/{MAIN}/buildings",
            {"campus_id": MAIN},
            {"campus_id": north},
            {"campus_id": FOREIGN_CAMPUS},
            ["a", "b", "c", "d"],
            "code",
        ),
        "meters": (
            Meter,
            f"buildings/{FIRST_BUILDING}/meters",
            {"building_id": FIRST_BUILDING},
            {"building_id": second},
            {"building_id": FOREIGN_BUILDING},
            [m["external_key"] for m in DEMO.rows[Meter] if m["building_id"] == FIRST_BUILDING],
            "external_key",
        ),
    }[kind]
    extra = {
        "campuses": {"timezone": "UTC"},
        "buildings": {"building_type": "library"},
        "meters": {
            "resource": "electricity",
            "measurement_kind": "interval_energy",
            "unit": "kWh",
            "interval_seconds": 3600,
            "aggregation_role": "submeter",
        },
    }[kind]

    def add(organization, names, parent):
        rows = [
            {"organization_id": organization.id, "name": "Same", key: name} | parent | extra
            for name in names
        ]
        with writing(connect_as("seed", db_name=seeded), organization.id) as session:
            session.execute(insert(model), rows)

    add(DEMO, numbers[::-1], own)
    if elsewhere:
        # A meter key is unique in its organization, so these need other names.
        add(DEMO, [f"{n}x" if kind == "meters" else n for n in numbers[:7]], elsewhere)
    add(ISOLATION, numbers[:9], foreign)

    expected = sorted(original + numbers)
    total = len(original) + 60
    assert expected[-1] == "p059" and len(expected) == total == 62 + 2 * (kind == "buildings")
    client = client_for(DEMO.id, database=seeded)
    for limit in (1, 7, 31, total // 2, 100):
        seen = []
        for offset in range(0, total + limit, limit):
            body = get(client, path, params={"limit": limit, "offset": offset})
            names = [row[key] for row in body["data"]]
            assert names == expected[offset : offset + limit]
            assert body["meta"]["pagination"] == {
                "limit": limit,
                "offset": offset,
                "returned": len(names),
                "total": total,
            }
            seen += [row["id"] for row in body["data"]]
        assert len(seen) == len(set(seen)) == total  # nothing twice, nothing left out

    for offset, names in {total - 1: ["p059"], total: [], total + 1: [], 10_000: []}.items():
        body = get(client, path, params={"limit": 100, "offset": offset})
        assert [row[key] for row in body["data"]] == names
        assert body["meta"]["pagination"]["total"] == total

    if kind == "campuses":
        theirs = get(client_for(ISOLATION.id, database=seeded), "campuses")
        assert [row["code"] for row in theirs["data"]] == ["isolation", *numbers[:9]]
        assert theirs["meta"]["pagination"]["total"] == 10


def test_equal_sort_keys_are_ordered_by_id(connect_as, seeded):
    """Codes are unique, so only a direct call can show what happens when the first key ties."""
    ids = [uuid.UUID(int=(n * 0x9E3779B97F4A7C15F39CC0605CEDC834) % 2**128) for n in range(1, 61)]
    assert len(set(ids)) == 60 and ids != sorted(ids)
    rows = [
        {"id": i, "organization_id": DEMO.id, "campus_id": MAIN, "name": "Same", "code": str(i)}
        | {"building_type": "library"}
        for i in ids
    ]
    with writing(connect_as("seed", db_name=seeded), DEMO.id) as session:
        session.execute(insert(Building), rows)
    query = select(Building).where(Building.organization_id == DEMO.id, Building.name == "Same")
    seen = []
    with connect_as("runtime", db_name=seeded).tenant_transaction(DEMO.id) as session:
        # An index would return the rows by ID anyway, and hide a missing second key.
        session.execute(text("SET LOCAL enable_indexscan = off"))
        session.execute(text("SET LOCAL enable_bitmapscan = off"))
        for offset in range(0, 60, 7):
            page = Page(limit=7, offset=offset)
            found, pagination = fetch_page(session, query, (Building.name, Building.id), page)
            assert pagination.total == 60
            seen += [building.id for building in found]
    assert seen == sorted(ids)


def test_empty_collections_are_not_errors(client_for, connect_as, empty):
    organization, campus, building = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    seed, client = connect_as("seed", db_name=empty), client_for(organization, database=empty)

    def add(model, **values):
        with writing(seed, organization) as session:
            session.execute(insert(model).values(**values))

    nothing = {"limit": 25, "offset": 0, "returned": 0, "total": 0}
    assert_problem(client, "campuses", 401, "IDENTITY_INVALID")
    add(Organization, id=organization, name="New", slug="new")
    context = get(client, "context")
    assert context["meta"]["source"] == [] and context["meta"]["snapshot_at"] is None
    body = get(client, "campuses")
    assert body["data"] == [] and body["meta"]["pagination"] == nothing

    add(Campus, id=campus, organization_id=organization, name="C", code="c", timezone="UTC")
    body = get(client, f"campuses/{campus}/buildings")
    assert body["data"] == [] and body["meta"]["pagination"] == nothing
    twin = get(client, f"campuses/{campus}/digital-twin")["data"]
    assert (twin["site"], twin["components"], twin["building_count"]) == (None, [], 0)

    keys = {"organization_id": organization, "campus_id": campus}
    add(Building, id=building, name="B", code="b", building_type="library", **keys)
    assert get(client, f"buildings/{building}/meters")["data"] == []
    twin = get(client, f"campuses/{campus}/digital-twin")["data"]
    assert twin["site"] is None and twin["buildings_without_geometry"] == [str(building)]


# Digital twin


def test_geometry_matches_the_approved_file(demo, isolation):
    plans = load_site_plans()
    for organization, client in ((DEMO, demo), (ISOLATION, isolation)):
        for campus in organization.rows[Campus]:
            plan = next(p for p in plans.campuses if p.campus_id == campus["id"])
            stored = plan.model_dump(mode="json")
            twin = get(client, f"campuses/{campus['id']}/digital-twin")["data"]
            assert twin["components"] == stored["components"]
            assert twin["site"] == {k: stored[k] for k in ("width", "depth", "paths")}
            assert twin["geometry_version"] == "synthetic-1"
            assert (twin["provenance"], twin["illustrative"]) == ("synthetic", True)
            assert (twin["unit"], twin["height_unit"]) == ("metre", "storey")
            assert "http" not in str(twin)
            assert twin["buildings_without_geometry"] == []
            ids = {b["id"] for b in get(client, f"campuses/{campus['id']}/buildings")["data"]}
            assert {part["building_id"] for part in twin["components"]} == ids


def test_drawings_of_other_buildings_are_never_returned(demo, monkeypatch, caplog):
    """Damage the file: one shape belongs to another organization and one to another campus."""
    plans = load_site_plans().model_dump(mode="json")
    main = next(p for p in plans["campuses"] if p["campus_id"] == str(MAIN))
    foreign = [str(FOREIGN_BUILDING), str(DEMO.rows[Building][4]["id"])]
    wrong = [main["components"][i] | {"building_id": id} for i, id in enumerate(foreign)]
    hidden = [part["building_id"] for part in main["components"][:2]]
    main["components"][:2] = wrong
    damaged = SitePlans.model_validate(plans | {"campuses": [main]})
    monkeypatch.setattr(twin_service, "load_site_plans", lambda: damaged)

    with caplog.at_level(logging.WARNING, logger="app.twin"):
        body = get(demo, f"campuses/{MAIN}/digital-twin")
    assert not any(identity in str(body) for identity in foreign)
    assert len(body["data"]["components"]) == 2
    assert body["data"]["buildings_without_geometry"] == hidden  # and they are not forgotten
    assert [record.code for record in caplog.records] == ["GEOMETRY_MISMATCH"]


# Failure


def test_a_locked_table_is_a_safe_503_and_recovers(client_for, connect_as, seeded):
    client = client_for(DEMO.id, database=seeded)
    with connect_as("migrator", db_name=seeded).engine.connect() as holder:
        holder.execute(text("LOCK TABLE buildings IN ACCESS EXCLUSIVE MODE"))
        body = assert_problem(client, f"buildings/{FIRST_BUILDING}", 503, "DATABASE_UNAVAILABLE")
        assert not any(word in str(body) for word in ("buildings ", "SELECT", "timeout", "lock"))
        get(client, "campuses")  # other tables still work
        assert client.app.state.database.engine.pool.checkedout() == 0
    get(client, f"buildings/{FIRST_BUILDING}")


def test_an_outage_is_a_503_everywhere_without_a_fallback(client_for, live_settings, reference):
    client = client_for(DEMO.id, db_port=55439)
    for path in all_paths(MAIN, FIRST_BUILDING):
        body = assert_problem(client, path, 503, "DATABASE_UNAVAILABLE")
        assert set(body) == {
            "type", "title", "status", "detail", "code", "request_id", "instance",
        }  # fmt: skip
    assert client.get("/health/live").status_code == 200


def test_an_unexpected_error_hides_its_details(client_for, seeded, test_database, caplog):
    """The API's role loses a privilege, so PostgreSQL's message names the table."""
    test_database.psql("REVOKE SELECT ON meters FROM twinops_runtime", database=seeded)
    client = client_for(DEMO.id, database=seeded)
    path = f"{V1}/buildings/{FIRST_BUILDING}/meters"
    response = client.get(path)
    assert (response.status_code, response.json()["code"]) == (500, "INTERNAL_ERROR")
    for private in ("permission", "twinops", "SELECT", "psycopg", str(DEMO.id)):
        assert private not in response.text
    assert client.app.state.database.engine.pool.checkedout() == 0


def test_a_page_and_its_total_come_from_one_snapshot(client_for, connect_as, seeded):
    """A campus is added between counting and listing. Neither may show it."""
    client, seed = client_for(DEMO.id, database=seeded), connect_as("seed", db_name=seeded)
    added = []

    def add_campus(connection, cursor, statement, *_):
        if "count(*)" in statement and not added:
            added.append(True)
            values = {"name": "New", "code": "aaa", "timezone": "UTC"}
            with writing(seed, DEMO.id) as session:
                session.execute(insert(Campus).values(organization_id=DEMO.id, **values))

    event.listen(client.app.state.database.engine, "after_cursor_execute", add_campus)
    body = get(client, "campuses")
    assert added and body["meta"]["pagination"]["total"] == len(body["data"]) == 2
    assert get(client, "campuses")["meta"]["pagination"]["total"] == 3


def test_responses_match_the_published_schema(demo):
    models = {
        route.path: route.response_model
        for included in demo.app.routes
        for route in included.original_router.routes
    }
    for path in all_paths(MAIN, FIRST_BUILDING):
        template = f"{V1}/{path}".replace(str(MAIN), "{campus_id}")
        template = template.replace(str(FIRST_BUILDING), "{building_id}")
        adapter = TypeAdapter(models[template])
        body = get(demo, path)
        assert adapter.dump_python(adapter.validate_python(body), mode="json") == body
