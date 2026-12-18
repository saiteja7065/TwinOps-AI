"""Readiness: can this process do useful work against the database right now?"""

from sqlalchemy import text

from app.db import Database
from app.errors import ApiError

REQUIRED_POSTGRES_MAJOR = 17

BASELINE = text("""
    SELECT current_setting('server_version_num')::int / 10000 AS major,
           rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication AS privileged
    FROM pg_roles
    WHERE rolname = current_user
""")


def check_readiness(database: Database) -> None:
    """Raise unless PostgreSQL answers, is the right version and treats us as unprivileged.

    R0.1B.3 adds the expected Alembic revision here. There are no migrations to check yet.
    """
    with database.transaction() as session:
        baseline = session.execute(BASELINE).one()
    if baseline.major != REQUIRED_POSTGRES_MAJOR or baseline.privileged:
        raise ApiError(
            503, "DATABASE_BASELINE_INVALID", "The database does not match the expected baseline"
        )
