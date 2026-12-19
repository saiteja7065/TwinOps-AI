"""Load the dataset, or confirm that exactly this dataset is already there.

Everything happens in one transaction. Any failure, including a lost connection, leaves every
stored row as it was. Only the counter that numbers the readings keeps moving, so a retry skips
some numbers. Existing rows are never changed or deleted: the role is not allowed to.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import Column, func, insert, select, text
from sqlalchemy.orm import Session

from app.db import Database
from app.models import Base, IngestionBatch, Organization
from seeding.dataset import OrganizationData, Row, canonical, content_columns
from seeding.preflight import enter, find_problems

ROWS_PER_STATEMENT = 256
# Any constant works. It lets one loader run at a time, and ends with the transaction.
LOCK = text("SELECT pg_try_advisory_xact_lock(7265614)")


class SeedRefused(Exception):
    """The load stopped and no row was added or changed. The text is safe to show."""


@dataclass
class Result:
    organization: OrganizationData
    inserted: bool = False
    counts: dict[str, int] = field(default_factory=dict)


def tenant_column(model: type[Base]) -> Column[Any]:
    return model.__table__.c["id" if model is Organization else "organization_id"]


def leaks(session: Session, organization: OrganizationData) -> list[str]:
    """Ask for every other organization's rows. Row-level security has to answer with none."""
    result = []
    for model in organization.rows:
        others = tenant_column(model) != organization.id
        if count := session.scalar(select(func.count()).select_from(model).where(others)):
            result.append(f"{model.__tablename__}: {count} from another organization")
    return result


def stored(session: Session, organization: OrganizationData) -> dict[type[Base], Counter[str]]:
    """Every stored row of this organization."""
    found = {}
    for model in organization.rows:
        columns = [model.__table__.c[name] for name in content_columns(model)]
        own = tenant_column(model) == organization.id
        rows = session.execute(select(*columns).where(own)).mappings()
        found[model] = Counter(canonical(model, dict(row)) for row in rows)
    return found


def differences(organization: OrganizationData, found: dict[type[Base], Counter[str]]) -> list[str]:
    result = []
    for model, rows in organization.rows.items():
        wanted = Counter(canonical(model, row) for row in rows)
        missing, extra = (wanted - found[model]).total(), (found[model] - wanted).total()
        if missing or extra:
            result.append(f"{model.__tablename__}: {missing} missing, {extra} unexpected")
    return result


def insert_rows(session: Session, model: type[Base], rows: Sequence[Row]) -> None:
    for start in range(0, len(rows), ROWS_PER_STATEMENT):
        session.execute(insert(model).values(rows[start : start + ROWS_PER_STATEMENT]))


def load_organization(
    session: Session, organization: OrganizationData, built: tuple[datetime, datetime]
) -> Result:
    enter(session, organization.id)
    result = Result(organization)
    found = stored(session, organization)
    if not any(found.values()):
        started_at, completed_at = built
        for model, rows in organization.rows.items():
            if model is IngestionBatch:
                times = {"started_at": started_at, "completed_at": completed_at}
                rows = [row | times for row in rows]
            insert_rows(session, model, rows)
        result.inserted = True
        found = stored(session, organization)  # trust what PostgreSQL kept, not what was sent
    if problems := leaks(session, organization) + differences(organization, found):
        raise SeedRefused(f"{organization.name} does not match. {'; '.join(problems)}")
    result.counts = {model.__tablename__: rows.total() for model, rows in found.items()}
    return result


def check(database: Database) -> None:
    """The safety checks alone. They leave nothing behind."""
    with database.transaction() as session:
        if problems := find_problems(session):
            raise SeedRefused(f"The database is not safe to load: {'; '.join(problems)}")


def load(
    database: Database,
    organizations: Sequence[OrganizationData],
    built: tuple[datetime, datetime],
) -> list[Result]:
    """`built` is when generation began and ended. Each batch records it as its own times."""
    check(database)
    with database.transaction() as session:
        if not session.scalar(LOCK):
            raise SeedRefused("Another load is running")
        return [load_organization(session, each, built) for each in organizations]
