"""gate A corrections

Closes the gaps found by the Gate A review: rules that a single statement could avoid, numbers
that were rounded before being checked, and timestamps that Python cannot read. It also adds the
two missing foreign key indexes on alerts. It changes no stored value.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TIMESTAMPS = {
    "organizations": ("created_at", "updated_at"),
    "campuses": ("created_at", "updated_at"),
    "buildings": ("created_at", "updated_at"),
    "meters": ("created_at", "updated_at"),
    "data_sources": ("created_at",),
    "ingestion_batches": ("started_at", "completed_at"),
    "energy_readings": ("interval_start", "interval_end", "ingested_at"),
    "tariffs": ("effective_from", "effective_to", "created_at"),
    "alerts": ("occurred_at", "resolved_at", "created_at"),
}
SUPPORTED = {
    table: " AND ".join(
        f"{column} >= '0001-01-02 00:00:00+00'::timestamptz"
        f" AND {column} < '9999-12-31 00:00:00+00'::timestamptz"
        for column in columns
    )
    for table, columns in TIMESTAMPS.items()
}
VERSION_RULE = "generator_version ~ '[A-Za-z0-9]'"

# These run AFTER the row is stored. By then everything the statement added is visible, and the
# foreign keys have been checked, because PostgreSQL runs their triggers first (by name). If the
# parent still cannot be seen, the row is refused instead of trusted.
FUNCTIONS = """
CREATE OR REPLACE FUNCTION public.check_batch_origin() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    origin text;
BEGIN
    SELECT source_type INTO origin FROM public.data_sources
    WHERE organization_id = NEW.organization_id AND id = NEW.data_source_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'the data source of this batch cannot be checked'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_ingestion_batches_source';
    END IF;
    IF origin = 'synthetic' AND (NEW.seed IS NULL OR NEW.generator_version IS NULL) THEN
        RAISE EXCEPTION 'synthetic data needs a seed and a generator version'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_ingestion_batches_origin';
    END IF;
    RETURN NULL;
END $$;

CREATE OR REPLACE FUNCTION public.check_reading_interval() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    expected_seconds integer;
    zone text;
BEGIN
    SELECT m.interval_seconds, c.timezone INTO expected_seconds, zone
    FROM public.meters m
    JOIN public.buildings b ON b.organization_id = m.organization_id AND b.id = m.building_id
    JOIN public.campuses c ON c.organization_id = b.organization_id AND c.id = b.campus_id
    WHERE m.organization_id = NEW.organization_id AND m.id = NEW.meter_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'the meter of this reading cannot be checked'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_energy_readings_meter';
    END IF;
    IF extract(epoch FROM NEW.interval_end - NEW.interval_start) <> expected_seconds THEN
        RAISE EXCEPTION 'interval length does not match the meter'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_energy_readings_length';
    END IF;
    -- Aligned to the campus clock. An hour in India starts at half past the hour in UTC.
    IF extract(epoch FROM NEW.interval_start AT TIME ZONE zone) % expected_seconds <> 0 THEN
        RAISE EXCEPTION 'interval is not aligned to the campus clock'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_energy_readings_alignment';
    END IF;
    RETURN NULL;
END $$;
"""

# Exactly as migration 0001 created them.
PREVIOUS_FUNCTIONS = """
CREATE OR REPLACE FUNCTION public.check_batch_origin() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    IF (NEW.seed IS NULL OR NEW.generator_version IS NULL) AND EXISTS (
        SELECT FROM public.data_sources
        WHERE organization_id = NEW.organization_id
          AND id = NEW.data_source_id
          AND source_type = 'synthetic'
    ) THEN
        RAISE EXCEPTION 'synthetic data needs a seed and a generator version'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_ingestion_batches_origin';
    END IF;
    RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION public.check_reading_interval() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    expected_seconds integer;
    zone text;
BEGIN
    SELECT m.interval_seconds, c.timezone INTO expected_seconds, zone
    FROM public.meters m
    JOIN public.buildings b ON b.organization_id = m.organization_id AND b.id = m.building_id
    JOIN public.campuses c ON c.organization_id = b.organization_id AND c.id = b.campus_id
    WHERE m.organization_id = NEW.organization_id AND m.id = NEW.meter_id;

    IF NOT FOUND THEN
        RETURN NEW;  -- no such meter in this tenant, so the foreign key will reject the row
    END IF;
    IF extract(epoch FROM NEW.interval_end - NEW.interval_start) <> expected_seconds THEN
        RAISE EXCEPTION 'interval length does not match the meter'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_energy_readings_length';
    END IF;
    -- Aligned to the campus clock. An hour in India starts at half past the hour in UTC.
    IF extract(epoch FROM NEW.interval_start AT TIME ZONE zone) % expected_seconds <> 0 THEN
        RAISE EXCEPTION 'interval is not aligned to the campus clock'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_energy_readings_alignment';
    END IF;
    RETURN NEW;
END $$;
"""

TRIGGERS = (
    ("check_origin", "ingestion_batches", "check_batch_origin"),
    ("check_interval", "energy_readings", "check_reading_interval"),
)

# Rows that migration 0001 could let in. Each query counts them and reveals nothing else.
INVALID = {
    "readings with a wrong length or alignment": """
        SELECT count(*) FROM public.energy_readings r
        JOIN public.meters m ON m.organization_id = r.organization_id AND m.id = r.meter_id
        JOIN public.buildings b ON b.organization_id = m.organization_id AND b.id = m.building_id
        JOIN public.campuses c ON c.organization_id = b.organization_id AND c.id = b.campus_id
        WHERE extract(epoch FROM r.interval_end - r.interval_start) <> m.interval_seconds
           OR extract(epoch FROM r.interval_start AT TIME ZONE c.timezone)
              % m.interval_seconds <> 0""",
    "synthetic batches without a seed or generator version": """
        SELECT count(*) FROM public.ingestion_batches b
        JOIN public.data_sources s ON s.organization_id = b.organization_id
            AND s.id = b.data_source_id
        WHERE s.source_type = 'synthetic' AND (b.seed IS NULL OR b.generator_version IS NULL)""",
    "batches with a blank generator version": "SELECT count(*) FROM public.ingestion_batches"
    f" WHERE NOT ({VERSION_RULE})",
    "large objects": "SELECT count(*) FROM pg_catalog.pg_largeobject_metadata",
} | {
    f"{table} with an unsupported timestamp": f"SELECT count(*) FROM public.{table}"
    f" WHERE NOT ({rule})"
    for table, rule in SUPPORTED.items()
}
ROUNDED = """
    SELECT (SELECT count(*) FROM public.energy_readings WHERE value = 0)
         + (SELECT count(*) FROM public.tariffs WHERE rate = 0)"""

# The administrator removes these in bootstrap.sql, because a migration is not allowed to.
EXCESS_PRIVILEGES = """
    SELECT count(*) FROM pg_catalog.pg_proc p, pg_catalog.pg_roles r
    WHERE p.pronamespace = 'pg_catalog'::regnamespace AND p.proname ~ '^(lo_|loread|lowrite)'
      AND r.rolname IN ('twinops_migrator', 'twinops_seed', 'twinops_runtime')
      AND has_function_privilege(r.oid, p.oid, 'EXECUTE')"""


def hide_rows_from_owner(hide: bool) -> None:
    """The owner normally sees no rows. If this migration fails, this is undone with the rest."""
    for table in TIMESTAMPS:
        force = "FORCE" if hide else "NO FORCE"
        op.execute(f"ALTER TABLE public.{table} {force} ROW LEVEL SECURITY")


def refuse_invalid_records() -> None:
    connection = op.get_bind()
    counts = {name: connection.scalar(sa.text(query)) for name, query in INVALID.items()}
    found = [f"{count} {name}" for name, count in counts.items() if count]
    if found:
        raise RuntimeError(
            f"Upgrade refused and nothing was changed. The database holds {', '.join(found)}."
            " A person has to review them. See database-schema.md."
        )
    if zeros := connection.scalar(sa.text(ROUNDED)):
        print(
            f"Note: {zeros} stored amounts are zero. Before this migration a tiny negative"
            " number was rounded to zero, and the two cannot be told apart now."
        )


def upgrade() -> None:
    if op.get_bind().scalar(sa.text(EXCESS_PRIVILEGES)):
        raise RuntimeError("Upgrade refused: run bootstrap.sql first. See backend/README.md.")
    hide_rows_from_owner(False)
    refuse_invalid_records()

    op.execute(FUNCTIONS)
    for trigger, table, function in TRIGGERS:
        op.execute(f"DROP TRIGGER {trigger} ON public.{table}")
        op.execute(
            f"CREATE TRIGGER {trigger} AFTER INSERT OR UPDATE ON public.{table}"
            f" FOR EACH ROW EXECUTE FUNCTION public.{function}()"
        )
    op.create_check_constraint(
        op.f("ck_ingestion_batches_generator_version"), "ingestion_batches", VERSION_RULE
    )
    # Plain NUMERIC keeps what was sent, so the rule can refuse it instead of rounding it.
    for table, column, limit in (
        ("energy_readings", "value", 10**12),
        ("tariffs", "rate", 10**6),
    ):
        name = op.f(f"ck_{table}_{column}")
        op.drop_constraint(name, table)
        op.alter_column(table, column, type_=sa.Numeric())
        op.create_check_constraint(
            name, table, f"{column} >= 0 AND {column} < {limit} AND {column} = round({column}, 6)"
        )
    for table, rule in SUPPORTED.items():
        op.create_check_constraint(op.f(f"ck_{table}_supported_times"), table, rule)
    op.create_index("ix_alerts_meter", "alerts", ["organization_id", "building_id", "meter_id"])
    op.create_index("ix_alerts_batch", "alerts", ["organization_id", "ingestion_batch_id"])

    hide_rows_from_owner(True)


def downgrade() -> None:
    """Goes back to rules with known gaps, so it is allowed on an empty database only."""
    op.execute("ALTER TABLE public.organizations NO FORCE ROW LEVEL SECURITY")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT FROM public.organizations)")):
        raise RuntimeError("Downgrade refused: it would weaken the rules on stored data.")
    op.execute("ALTER TABLE public.organizations FORCE ROW LEVEL SECURITY")

    op.drop_index("ix_alerts_batch", "alerts")
    op.drop_index("ix_alerts_meter", "alerts")
    for table in SUPPORTED:
        op.drop_constraint(op.f(f"ck_{table}_supported_times"), table)
    for table, column, precision in (("energy_readings", "value", 18), ("tariffs", "rate", 12)):
        name = op.f(f"ck_{table}_{column}")
        op.drop_constraint(name, table)
        op.alter_column(table, column, type_=sa.Numeric(precision, 6))
        op.create_check_constraint(name, table, f"{column} >= 0 AND {column} < 'Infinity'::numeric")
    op.drop_constraint(op.f("ck_ingestion_batches_generator_version"), "ingestion_batches")
    op.execute(PREVIOUS_FUNCTIONS)
    for trigger, table, function in TRIGGERS:
        op.execute(f"DROP TRIGGER {trigger} ON public.{table}")
        op.execute(
            f"CREATE TRIGGER {trigger} BEFORE INSERT OR UPDATE ON public.{table}"
            f" FOR EACH ROW EXECUTE FUNCTION public.{function}()"
        )
