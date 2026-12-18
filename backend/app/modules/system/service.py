"""Readiness: can this process do useful work against the database right now?"""

from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.db import Database
from app.errors import ApiError

REQUIRED_POSTGRES_MAJOR = 17
# The schema this code was written for. A test keeps it equal to the newest migration.
REQUIRED_REVISION = "0001"

BASELINE = text("""
    SELECT current_setting('server_version_num')::int / 10000 AS major,
           rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication AS privileged
    FROM pg_roles
    WHERE rolname = current_user
""")
REVISION = text("SELECT version_num FROM public.alembic_version")


def check_readiness(database: Database) -> None:
    """Raise unless PostgreSQL has the right version, role privileges and schema revision.

    This only looks. Migrations are always run by a person, never by the API.
    """
    with database.transaction() as session:
        baseline = session.execute(BASELINE).one()
        if baseline.major != REQUIRED_POSTGRES_MAJOR or baseline.privileged:
            raise ApiError(
                503,
                "DATABASE_BASELINE_INVALID",
                "The database does not match the expected baseline",
            )
        try:
            current = list(session.scalars(REVISION)) == [REQUIRED_REVISION]
        except ProgrammingError:  # the table does not exist until the first migration
            current = False
        if not current:
            raise ApiError(
                503, "DATABASE_SCHEMA_MISMATCH", "The database schema is not the expected version"
            )
