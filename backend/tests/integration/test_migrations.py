"""Each test migrates its own empty database inside the disposable server."""

import subprocess
import uuid

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import insert, text

from app.main import create_app
from app.models import Base, Organization
from app.modules.system.service import REQUIRED_REVISION
from tests.conftest import BACKEND, local_client
from tests.integration.conftest import create_tenant, writing

pytestmark = pytest.mark.integration


@pytest.fixture
def readiness(live_settings, fresh):
    """Asks a real application, which starts anew each time."""

    def ask():
        settings = live_settings.model_copy(update={"db_name": fresh})
        with local_client(create_app(settings)) as client:
            assert client.get("/health/live").status_code == 200
            response = client.get("/health/ready")
            return response.status_code, response.json().get("code")

    return ask


READY = (200, None)
MISMATCH = (503, "DATABASE_SCHEMA_MISMATCH")


def relations(test_database, database):
    """Everything a migration creates: tables, sequences, indexes, functions and extensions."""
    query = """
        SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace
        UNION ALL SELECT proname FROM pg_proc WHERE pronamespace = 'public'::regnamespace
        UNION ALL SELECT extname FROM pg_extension WHERE extname <> 'plpgsql' ORDER BY 1
    """
    return test_database.psql(query, database).split()


def test_code_expects_the_newest_migration():
    scripts = ScriptDirectory.from_config(Config(BACKEND / "alembic.ini"))
    assert scripts.get_heads() == [REQUIRED_REVISION]


def test_upgrade_downgrade_and_upgrade_again(test_database, fresh, readiness):
    assert readiness() == MISMATCH
    assert relations(test_database, fresh) == []  # starting the API migrated nothing

    test_database.migrate("upgrade", "head", database=fresh)
    assert readiness() == READY
    created = relations(test_database, fresh)
    assert set(Base.metadata.tables) < set(created)

    test_database.migrate("upgrade", "head", database=fresh)  # repeating it changes nothing
    assert relations(test_database, fresh) == created

    test_database.migrate("downgrade", "base", database=fresh)
    assert readiness() == MISMATCH
    assert relations(test_database, fresh) == ["alembic_version", "alembic_version_pkc"]

    test_database.migrate("upgrade", "head", database=fresh)
    assert relations(test_database, fresh) == created
    assert readiness() == READY


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE alembic_version SET version_num = '0000'",
        "INSERT INTO alembic_version VALUES ('9999')",
        "DELETE FROM alembic_version",
        "REVOKE SELECT ON alembic_version FROM twinops_runtime",
    ],
)
def test_any_other_revision_is_not_ready(test_database, fresh, readiness, change):
    test_database.migrate("upgrade", "head", database=fresh)
    test_database.psql(change, fresh)
    assert readiness() == MISMATCH


def test_downgrade_refuses_to_delete_data(test_database, fresh, connect_as):
    test_database.migrate("upgrade", "head", database=fresh)
    tenant = create_tenant(connect_as("seed", db_name=fresh))
    with pytest.raises(subprocess.CalledProcessError) as error:
        test_database.migrate("downgrade", "base", database=fresh)
    assert "Downgrade refused" in error.value.stderr

    # The failed attempt left everything as it was, including protection from the owner.
    owner = connect_as("migrator", db_name=fresh)
    with owner.transaction() as session:
        assert session.scalar(text("SELECT count(*) FROM organizations")) == 0
        assert session.scalar(text("SELECT version_num FROM alembic_version")) == REQUIRED_REVISION
    with owner.tenant_transaction(tenant.id) as session:
        assert session.scalar(text("SELECT count(*) FROM energy_readings")) == 1


def test_failed_migration_leaves_nothing_behind(test_database, fresh):
    test_database.psql("CREATE TABLE alerts (id int)", fresh)  # in the way of a later step
    before = relations(test_database, fresh)
    with pytest.raises(subprocess.CalledProcessError):
        test_database.migrate("upgrade", "head", database=fresh)
    assert relations(test_database, fresh) == before


def test_models_and_migrations_describe_the_same_schema(test_database, fresh, connect_as):
    """Alembic's own check ignores CHECK and EXCLUDE rules, so those are compared here."""
    test_database.migrate("check")
    test_database.psql("CREATE EXTENSION btree_gist", fresh)
    with writing(connect_as("migrator", db_name=fresh), None) as session:
        Base.metadata.create_all(session.connection())
    rules = """
        SELECT conrelid::regclass || ' ' || conname || ' ' || pg_get_constraintdef(oid)
        FROM pg_constraint WHERE connamespace = 'public'::regnamespace
            AND conrelid <> coalesce(to_regclass('alembic_version'), 0)
        UNION ALL SELECT indexdef FROM pg_indexes
        WHERE schemaname = 'public' AND tablename <> 'alembic_version' ORDER BY 1
    """
    from_models = test_database.psql(rules, fresh).splitlines()
    assert len(from_models) > 90
    assert test_database.psql(rules).splitlines() == from_models


def test_repeating_bootstrap_repairs_roles_and_keeps_data(test_database, seed, connect_as):
    organization = uuid.uuid4()
    with writing(seed, organization) as session:
        row = {"id": organization, "name": "Kept", "slug": f"kept-{organization.hex}"}
        session.execute(insert(Organization).values(**row))
    test_database.psql("ALTER ROLE twinops_seed CREATEDB BYPASSRLS")
    test_database.bootstrap("twinops_test")
    powers = "SELECT rolcreatedb OR rolbypassrls FROM pg_roles WHERE rolname = 'twinops_seed'"
    assert test_database.psql(powers) == "f"
    with connect_as("runtime").tenant_transaction(organization) as session:
        assert session.scalar(text("SELECT name FROM organizations")) == "Kept"
