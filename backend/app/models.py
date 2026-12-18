"""Every domain table in one place, so that Alembic and the tests see the whole schema."""

from app.modules.alerts.models import Alert
from app.modules.assets.models import Building, Campus, Meter
from app.modules.energy.models import DataSource, EnergyReading, IngestionBatch, Tariff
from app.modules.organizations.models import Organization
from app.orm import Base

__all__ = [
    "Alert",
    "Base",
    "Building",
    "Campus",
    "DataSource",
    "EnergyReading",
    "IngestionBatch",
    "Meter",
    "Organization",
    "Tariff",
]
