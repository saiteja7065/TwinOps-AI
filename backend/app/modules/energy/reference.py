"""Which time the reports of an organization end at.

Three times are easy to confuse. The reporting snapshot, here, is part of a dataset's definition.
The end of the newest stored reading says how far the measurements reach. `ingested_at` says when
a row was written. Only the first may place a reporting window: a window that followed the
readings would move away from a gap and hide it.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.energy.repository import BatchRecord, batch_records


@dataclass(frozen=True)
class ReferenceDataset:
    """One version of a synthetic dataset. Its snapshot is fixed and follows no clock."""

    generator_version: str
    snapshot_at: datetime  # exclusive: the last interval ends exactly here
    # What each organization must have registered: the seed, and the ID, hash and size of each batch
    batches: Mapping[UUID, tuple[int, frozenset[tuple[UUID, str, int]]]]

    def registration(self, organization_id: UUID) -> Counter[BatchRecord]:
        seed, batches = self.batches[organization_id]
        return Counter(
            BatchRecord(id, self.generator_version, seed, sha256, rows, "completed", "synthetic")
            for id, sha256, rows in batches
        )


# A new version needs a new entry. Never change the snapshot or hashes of an existing one.
SYNTHETIC_1 = ReferenceDataset(
    generator_version="synthetic-1",
    snapshot_at=datetime(2026, 12, 16, 18, 30, tzinfo=UTC),  # 17 December, midnight in India
    batches={
        UUID("16e5528b-7468-5d22-a75c-7973924f38b9"): (  # TwinOps Demo
            20261216,
            frozenset(
                {
                    (  # readings
                        UUID("34fd9662-7369-583c-a83e-2b3fe6c57c68"),
                        "1270c1908b37e0aa571ea97d022d3fbc23e662ac168f48eac0a7cabe3d0afa8b",
                        23040,
                    ),
                    (  # alerts
                        UUID("474caec2-b29f-5353-b080-c94b478bdd1c"),
                        "d77a8cb50fbf2324e07ecea08d31822e08dd68ab150930712433fce3775f74ad",
                        7,
                    ),
                }
            ),
        ),
        UUID("dae1b36c-3e18-5950-8e7d-b9d967aaa02a"): (  # Isolation Test
            4242,
            frozenset(
                {
                    (  # readings
                        UUID("0bf7c533-d3c3-5b1b-ae42-68b1bb4e1aec"),
                        "1ea0c5b631db568a67d069dbc86ae850973170d0324e4b1ce61212def1b5afe7",
                        48,
                    ),
                    (  # alerts
                        UUID("b71f8894-a447-5003-a2b6-788390915ea8"),
                        "322c5fbebbcefd07ece7979e50e64b0d5ff078fdb9aae4ab75bdd284bb5e404d",
                        1,
                    ),
                }
            ),
        ),
    },
)
DATASETS: Sequence[ReferenceDataset] = (SYNTHETIC_1,)


def reporting_snapshot(session: Session, organization_id: UUID) -> datetime | None:
    """The fixed end of the organization's reports, or None if it has no reference dataset.

    It never looks at a reading. A registration that does not match its dataset exactly is an
    error, because any time returned for it would be a guess.
    """
    versions = {dataset.generator_version for dataset in DATASETS}
    found = batch_records(session, organization_id)
    claimed = Counter(record for record in found if record.generator_version in versions)
    possible = [dataset for dataset in DATASETS if organization_id in dataset.batches]
    if not claimed and not possible:
        return None
    for dataset in possible:
        if claimed == dataset.registration(organization_id):
            return dataset.snapshot_at
    raise ApiError(
        503, "DATASET_REFERENCE_INVALID", "The reference dataset is not registered as expected"
    )


def require_snapshot(session: Session, organization_id: UUID) -> datetime:
    """For reports, which cannot exist without an agreed end. The clock is not a substitute."""
    if snapshot := reporting_snapshot(session, organization_id):
        return snapshot
    raise ApiError(
        503, "REPORTING_SNAPSHOT_UNAVAILABLE", "The organization has no reporting snapshot"
    )
