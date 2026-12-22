"""Two small organizations, written by the real seed role. This is not the prototype dataset."""

import importlib.util
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import insert, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app import models
from app.config import Settings
from app.db import Database
from app.main import create_app
from seeding.settings import SeedSettings
from tests.conftest import BACKEND, TEST_PORT, TestDatabase, local_client

HOUR = timedelta(hours=1)
START = datetime(2026, 12, 14, 18, 30, tzinfo=UTC)  # midnight in India

V1 = "/api/v1"

ConnectAs = Callable[..., Database]


@pytest.fixture
def connect_as(live_settings: Settings, test_database: TestDatabase) -> Iterator[ConnectAs]:
    """Open the test database as any role. The API's own settings refuse every role but one."""
    opened: list[Database] = []

    def connect(role: str, **overrides: object) -> Database:
        login = {"db_user": f"twinops_{role}", "db_password": test_database.secret(role)}
        database = Database(live_settings.model_copy(update=login | overrides))
        opened.append(database)
        return database

    yield connect
    for database in opened:
        database.dispose()


@pytest.fixture
def runtime(connect_as: ConnectAs) -> Database:
    return connect_as("runtime")


@pytest.fixture
def seed(connect_as: ConnectAs) -> Database:
    return connect_as("seed", db_statement_timeout_ms=5000)


@pytest.fixture
def fresh(test_database):
    """A new database with roles prepared, and no migration run."""
    name = f"twinops_{uuid.uuid4().hex[:12]}"
    test_database.create(name)
    yield name
    test_database.drop(name)


@pytest.fixture(scope="session")
def empty_template(test_database: TestDatabase) -> str:
    """A migrated database without rows. Tests copy it and never open it."""
    test_database.create("twinops_empty")
    test_database.migrate("upgrade", "head", database="twinops_empty")
    return "twinops_empty"


@pytest.fixture
def empty(test_database: TestDatabase, empty_template: str) -> Iterator[str]:
    name = f"twinops_{uuid.uuid4().hex[:12]}"
    test_database.copy(empty_template, name)
    yield name
    test_database.drop(name)


@pytest.fixture(scope="session")
def reference(test_database: TestDatabase, empty_template: str) -> str:
    """The real dataset, loaded by the real command. Tests only read it."""
    test_database.copy(empty_template, "twinops_reference")
    done = test_database.seeding(database="twinops_reference")
    assert done.returncode == 0, done.stderr
    return "twinops_reference"


@pytest.fixture
def seeded(test_database: TestDatabase, reference: str) -> Iterator[str]:
    """A private copy of the loaded dataset, free to be damaged."""
    name = f"twinops_{uuid.uuid4().hex[:12]}"
    test_database.copy(reference, name)
    yield name
    test_database.drop(name)


@pytest.fixture(scope="session")
def restored(test_database: TestDatabase, reference: str) -> str:
    """The dataset after a backup and restore, made once for the whole run. Tests only read it."""
    test_database.restore(reference, "twinops_restored")
    return "twinops_restored"


@pytest.fixture
def damaged(test_database, restored):
    """A private copy of the restored database. A copy keeps the restored form of every rule."""
    name = f"twinops_{uuid.uuid4().hex[:12]}"
    test_database.copy(restored, name)
    yield name
    test_database.drop(name)


@pytest.fixture(scope="session")
def recovery():
    path = BACKEND.parent / "scripts" / "database_recovery.py"
    spec = importlib.util.spec_from_file_location("database_recovery", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def open_as_seed(test_database):
    opened = []

    def connect(name):
        settings = SeedSettings(
            _env_file=None,
            db_port=TEST_PORT,
            db_name=name,
            db_password=test_database.secret("seed"),
        )
        database = Database(settings, program="twinops-seed", read_only=False)
        opened.append(database)
        return database

    yield connect
    for database in opened:
        database.dispose()


@pytest.fixture
def repaired(test_database):
    """Whatever a test breaks, the administrator's script has to be enough to repair it."""
    yield
    test_database.bootstrap("twinops_test")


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


@contextmanager
def writing(database: Database, organization_id: uuid.UUID | None) -> Iterator[Session]:
    """Like tenant_transaction, with the read-only default switched off first.

    That has to be the first statement, so this opens its own session.
    """
    with Session(database.engine, expire_on_commit=False) as session, session.begin():
        session.execute(text("SET TRANSACTION READ WRITE"))
        if organization_id:
            session.execute(
                text("SELECT set_config('app.organization_id', :id, true)"),
                {"id": str(organization_id)},
            )
        yield session


@contextmanager
def rejected_by(constraint: str) -> Iterator[None]:
    """The statement must fail, and for this exact reason."""
    with pytest.raises(DBAPIError) as error:
        yield
    assert error.value.orig.diag.constraint_name == constraint, str(error.value.orig)


@contextmanager
def denied(sqlstate: str = "42501") -> Iterator[None]:
    with pytest.raises(DBAPIError) as error:
        yield
    assert error.value.orig.sqlstate == sqlstate, str(error.value.orig)


@dataclass
class Tenant:
    """One organization with two campuses, and one building and energy meter on each."""

    id: uuid.UUID
    campus: uuid.UUID
    building: uuid.UUID
    meter: uuid.UUID
    other_campus: uuid.UUID
    other_building: uuid.UUID
    other_meter: uuid.UUID
    source: uuid.UUID
    batch: uuid.UUID

    def campus_row(self, **changes: object) -> dict[str, object]:
        row = {"name": "Campus", "code": uuid.uuid4().hex, "timezone": "Asia/Kolkata"}
        return {"organization_id": self.id} | row | changes

    def building_row(self, **changes: object) -> dict[str, object]:
        row = {"name": "Building", "code": uuid.uuid4().hex, "building_type": "library"}
        return {"organization_id": self.id, "campus_id": self.campus} | row | changes

    def meter_row(self, **changes: object) -> dict[str, object]:
        return {
            "organization_id": self.id,
            "building_id": self.building,
            "name": "Meter",
            "external_key": uuid.uuid4().hex,
            "resource": "electricity",
            "measurement_kind": "interval_energy",
            "unit": "kWh",
            "interval_seconds": 3600,
            "aggregation_role": "submeter",
        } | changes

    def batch_row(self, **changes: object) -> dict[str, object]:
        return {
            "organization_id": self.id,
            "data_source_id": self.source,
            "generator_version": "test-1",
            "seed": 7,
            "content_sha256": uuid.uuid4().hex * 2,
            "status": "completed",
            "row_count": 1,
            "started_at": START,
            "completed_at": START + HOUR,
        } | changes

    def reading_row(self, hour: int = 1, **changes: object) -> dict[str, object]:
        return {
            "organization_id": self.id,
            "meter_id": self.meter,
            "interval_start": START + hour * HOUR,
            "interval_end": START + (hour + 1) * HOUR,
            "value": Decimal("12.345678"),
            "quality": "valid",
            "ingestion_batch_id": self.batch,
        } | changes

    def tariff_row(self, **changes: object) -> dict[str, object]:
        return {
            "organization_id": self.id,
            "campus_id": self.campus,
            "resource": "electricity",
            "currency": "INR",
            "rate": Decimal("8.5"),
            "effective_from": START - 365 * 24 * HOUR,
            "effective_to": START,
        } | changes

    def alert_row(self, **changes: object) -> dict[str, object]:
        return {
            "organization_id": self.id,
            "building_id": self.building,
            "meter_id": self.meter,
            "type": "power_spike",
            "severity": "high",
            "title": "Unusual power spike",
            "description": "Test only",
            "occurred_at": START,
        } | changes


def create_tenant(seed: Database) -> Tenant:
    organization_id = uuid.uuid4()
    with writing(seed, organization_id) as session:

        def add(model: type[models.Base], row: dict[str, object]) -> uuid.UUID:
            return session.execute(insert(model).values(**row).returning(model.id)).scalar_one()

        slug = f"test-{organization_id.hex}"
        add(models.Organization, {"id": organization_id, "name": "Test", "slug": slug})
        blank = uuid.UUID(int=0)
        tenant = Tenant(organization_id, *[blank] * 8)
        tenant.campus = add(models.Campus, tenant.campus_row())
        tenant.other_campus = add(models.Campus, tenant.campus_row())
        tenant.building = add(models.Building, tenant.building_row())
        tenant.other_building = add(
            models.Building, tenant.building_row(campus_id=tenant.other_campus)
        )
        total = {"aggregation_role": "total"}
        tenant.meter = add(models.Meter, tenant.meter_row(**total))
        tenant.other_meter = add(
            models.Meter, tenant.meter_row(building_id=tenant.other_building, **total)
        )
        source = {"organization_id": organization_id, "name": "Test", "source_type": "synthetic"}
        tenant.source = add(models.DataSource, source)
        tenant.batch = add(models.IngestionBatch, tenant.batch_row())
        add(models.EnergyReading, tenant.reading_row(hour=0))
        add(models.Tariff, tenant.tariff_row())
        add(models.Alert, tenant.alert_row())
    return tenant


@pytest.fixture
def tenant_a(seed: Database) -> Tenant:
    return create_tenant(seed)


@pytest.fixture
def tenant_b(seed: Database) -> Tenant:
    return create_tenant(seed)


@pytest.fixture
def insert_as_a(seed: Database, tenant_a: Tenant) -> Callable[..., None]:
    """Insert rows as the seed role working for tenant A, in one transaction."""

    def run(model: type[models.Base], *rows: dict[str, object]) -> None:
        with writing(seed, tenant_a.id) as session:
            for row in rows:
                session.execute(insert(model).values(**row))

    return run
