"""domain schema and tenant security

Creates the nine domain tables, the rules that plain constraints cannot express, row-level
security, and the exact privileges of the seed and runtime roles.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Every tenant table, with the column that names its tenant.
TENANT_COLUMNS = {
    "organizations": "id",
    "campuses": "organization_id",
    "buildings": "organization_id",
    "meters": "organization_id",
    "data_sources": "organization_id",
    "ingestion_batches": "organization_id",
    "energy_readings": "organization_id",
    "tariffs": "organization_id",
    "alerts": "organization_id",
}

# Facts that stored readings were checked against. Changing one later would silently make
# those readings wrong, so it has to be a reviewed migration instead.
FIXED_COLUMNS = {
    "campuses": ("organization_id", "timezone"),
    "buildings": ("organization_id", "campus_id"),
    "meters": (
        "organization_id",
        "building_id",
        "resource",
        "measurement_kind",
        "unit",
        "interval_seconds",
        "aggregation_role",
    ),
    "data_sources": ("organization_id", "source_type"),
}

# An empty search_path stops anyone from substituting their own table or function.
# All four run with the caller's own privileges, so row-level security still applies.
FUNCTIONS = """
CREATE FUNCTION public.check_campus_timezone() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    -- PostgreSQL also lists a few names that are not real places.
    IF NEW.timezone IN ('Factory', 'localtime') OR NEW.timezone LIKE 'posix%' OR NOT EXISTS (
        SELECT FROM pg_catalog.pg_timezone_names WHERE name = NEW.timezone
    ) THEN
        RAISE EXCEPTION 'timezone is not a known IANA zone'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'tr_campuses_timezone';
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION public.check_batch_origin() RETURNS trigger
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

CREATE FUNCTION public.check_reading_interval() RETURNS trigger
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

CREATE FUNCTION public.reject_fixed_column_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    RAISE EXCEPTION 'this column cannot be changed after the row is created'
        USING ERRCODE = 'restrict_violation';
END $$;

REVOKE ALL ON FUNCTION public.check_campus_timezone(), public.check_batch_origin(),
    public.check_reading_interval(), public.reject_fixed_column_change() FROM PUBLIC;

CREATE TRIGGER check_timezone BEFORE INSERT OR UPDATE OF timezone ON public.campuses
    FOR EACH ROW EXECUTE FUNCTION public.check_campus_timezone();
CREATE TRIGGER check_origin BEFORE INSERT OR UPDATE ON public.ingestion_batches
    FOR EACH ROW EXECUTE FUNCTION public.check_batch_origin();
CREATE TRIGGER check_interval BEFORE INSERT OR UPDATE ON public.energy_readings
    FOR EACH ROW EXECUTE FUNCTION public.check_reading_interval();
"""


def protect_fixed_columns() -> None:
    for table, columns in FIXED_COLUMNS.items():
        old, new = (", ".join(f"{row}.{column}" for column in columns) for row in ("OLD", "NEW"))
        op.execute(
            f"CREATE TRIGGER fixed_columns BEFORE UPDATE ON public.{table} FOR EACH ROW"
            f" WHEN (({old}) IS DISTINCT FROM ({new}))"
            " EXECUTE FUNCTION public.reject_fixed_column_change()"
        )


def secure_tables() -> None:
    for table, column in TENANT_COLUMNS.items():
        # No context gives NULL, and NULL matches no row. FORCE includes the table's owner.
        tenant = "NULLIF(current_setting('app.organization_id', true), '')::uuid"
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON public.{table}"
            f" USING ({column} = {tenant}) WITH CHECK ({column} = {tenant})"
        )
        op.execute(f"REVOKE ALL ON public.{table} FROM PUBLIC")
        op.execute(f"GRANT SELECT ON public.{table} TO twinops_runtime")
        op.execute(f"GRANT SELECT, INSERT ON public.{table} TO twinops_seed")
    # Lets readiness, and later the seeder, confirm the schema revision.
    op.execute("GRANT SELECT ON public.alembic_version TO twinops_runtime, twinops_seed")


def refuse_to_delete_data() -> None:
    """Every row belongs to an organization, so checking that one table is enough."""
    # The owner is normally filtered too. Undone with everything else if this raises.
    op.execute("ALTER TABLE public.organizations NO FORCE ROW LEVEL SECURITY")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT FROM public.organizations)")):
        raise RuntimeError("Downgrade refused: it would delete stored data. Restore a backup.")


def upgrade() -> None:
    # Lets the two overlap constraints compare plain columns alongside time ranges.
    op.execute("CREATE EXTENSION btree_gist WITH SCHEMA public")

    op.create_table(
        "organizations",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=63), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f("ck_organizations_name")),
        sa.CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name=op.f("ck_organizations_slug")),
        sa.CheckConstraint(
            "status IN ('active', 'archived')", name=op.f("ck_organizations_status")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organizations")),
        sa.UniqueConstraint("slug", name="uq_organizations_slug"),
    )
    op.create_table(
        "campuses",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(code) <> ''", name=op.f("ck_campuses_code")),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f("ck_campuses_name")),
        sa.CheckConstraint("status IN ('active', 'archived')", name=op.f("ck_campuses_status")),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_campuses_organizations"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campuses")),
        sa.UniqueConstraint("organization_id", "code", name="uq_campuses_code"),
        sa.UniqueConstraint("organization_id", "id", name="uq_campuses_tenant"),
    )
    op.create_table(
        "data_sources",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("reference", sa.String(length=500), nullable=True),
        sa.Column("attribution", sa.String(length=500), nullable=True),
        sa.Column("licence", sa.String(length=200), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f("ck_data_sources_name")),
        sa.CheckConstraint(
            "source_type IN ('historical_observed', 'replayed', 'synthetic', 'simulated',"
            " 'imputed', 'predicted', 'physical_live')",
            name=op.f("ck_data_sources_source_type"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_data_sources_organizations"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_sources")),
        sa.UniqueConstraint("organization_id", "id", name="uq_data_sources_tenant"),
    )
    op.create_table(
        "buildings",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campus_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("building_type", sa.String(length=50), nullable=False),
        sa.Column("area_m2", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("floor_count", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "area_m2 > 0 AND area_m2 < 'Infinity'::numeric", name=op.f("ck_buildings_area_m2")
        ),
        sa.CheckConstraint("btrim(building_type) <> ''", name=op.f("ck_buildings_building_type")),
        sa.CheckConstraint("btrim(code) <> ''", name=op.f("ck_buildings_code")),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f("ck_buildings_name")),
        sa.CheckConstraint("status IN ('active', 'archived')", name=op.f("ck_buildings_status")),
        sa.CheckConstraint("floor_count > 0", name=op.f("ck_buildings_floor_count")),
        sa.ForeignKeyConstraint(
            ["organization_id", "campus_id"],
            ["campuses.organization_id", "campuses.id"],
            name=op.f("fk_buildings_campuses"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_buildings")),
        sa.UniqueConstraint("organization_id", "campus_id", "code", name="uq_buildings_code"),
        sa.UniqueConstraint("organization_id", "id", name="uq_buildings_tenant"),
    )
    op.create_table(
        "ingestion_batches",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("data_source_id", sa.Uuid(), nullable=False),
        sa.Column("generator_version", sa.String(length=50), nullable=True),
        sa.Column("seed", sa.BigInteger(), nullable=True),
        sa.Column("content_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("row_count", sa.BigInteger(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(status = 'running') = (completed_at IS NULL)",
            name=op.f("ck_ingestion_batches_completion"),
        ),
        sa.CheckConstraint(
            "content_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_ingestion_batches_content_sha256")
        ),
        sa.CheckConstraint(
            "status IN ('running', 'completed', 'failed')", name=op.f("ck_ingestion_batches_status")
        ),
        sa.CheckConstraint(
            "completed_at >= started_at AND isfinite(completed_at)",
            name=op.f("ck_ingestion_batches_chronology"),
        ),
        sa.CheckConstraint("isfinite(started_at)", name=op.f("ck_ingestion_batches_started_at")),
        sa.CheckConstraint("row_count >= 0", name=op.f("ck_ingestion_batches_row_count")),
        sa.ForeignKeyConstraint(
            ["organization_id", "data_source_id"],
            ["data_sources.organization_id", "data_sources.id"],
            name=op.f("fk_ingestion_batches_data_sources"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingestion_batches")),
        sa.UniqueConstraint(
            "organization_id",
            "data_source_id",
            "generator_version",
            "seed",
            "content_sha256",
            name="uq_ingestion_batches_identity",
            postgresql_nulls_not_distinct=True,
        ),
        sa.UniqueConstraint("organization_id", "id", name="uq_ingestion_batches_tenant"),
    )
    op.create_table(
        "tariffs",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("campus_id", sa.Uuid(), nullable=False),
        sa.Column("resource", sa.String(length=20), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), nullable=False),
        sa.Column("rate", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        postgresql.ExcludeConstraint(
            (sa.column("organization_id"), "="),
            (sa.column("campus_id"), "="),
            (sa.column("resource"), "="),
            (sa.text("tstzrange(effective_from, effective_to)"), "&&"),
            using="gist",
            name="ex_tariffs_overlap",
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name=op.f("ck_tariffs_currency")),
        sa.CheckConstraint(
            "rate >= 0 AND rate < 'Infinity'::numeric", name=op.f("ck_tariffs_rate")
        ),
        sa.CheckConstraint("resource IN ('electricity')", name=op.f("ck_tariffs_resource")),
        sa.CheckConstraint(
            "effective_to > effective_from AND isfinite(effective_to)",
            name=op.f("ck_tariffs_effective_range"),
        ),
        sa.CheckConstraint("isfinite(effective_from)", name=op.f("ck_tariffs_effective_from")),
        sa.ForeignKeyConstraint(
            ["organization_id", "campus_id"],
            ["campuses.organization_id", "campuses.id"],
            name=op.f("fk_tariffs_campuses"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tariffs")),
        sa.UniqueConstraint("organization_id", "id", name="uq_tariffs_tenant"),
    )
    op.create_table(
        "meters",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("building_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("external_key", sa.String(length=100), nullable=False),
        sa.Column("resource", sa.String(length=20), nullable=False),
        sa.Column("measurement_kind", sa.String(length=20), nullable=False),
        sa.Column("unit", sa.String(length=10), nullable=False),
        sa.Column("interval_seconds", sa.Integer(), nullable=False),
        sa.Column("aggregation_role", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(measurement_kind = 'interval_energy' AND unit = 'kWh')"
            " OR (measurement_kind = 'average_demand' AND unit = 'kW')",
            name=op.f("ck_meters_kind_unit"),
        ),
        sa.CheckConstraint(
            "aggregation_role IN ('total', 'submeter')", name=op.f("ck_meters_aggregation_role")
        ),
        sa.CheckConstraint("btrim(external_key) <> ''", name=op.f("ck_meters_external_key")),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f("ck_meters_name")),
        sa.CheckConstraint("resource IN ('electricity')", name=op.f("ck_meters_resource")),
        sa.CheckConstraint("status IN ('active', 'archived')", name=op.f("ck_meters_status")),
        sa.CheckConstraint("interval_seconds = 3600", name=op.f("ck_meters_interval_seconds")),
        sa.ForeignKeyConstraint(
            ["organization_id", "building_id"],
            ["buildings.organization_id", "buildings.id"],
            name=op.f("fk_meters_buildings"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_meters")),
        sa.UniqueConstraint("organization_id", "building_id", "id", name="uq_meters_building"),
        sa.UniqueConstraint("organization_id", "external_key", name="uq_meters_external_key"),
        sa.UniqueConstraint("organization_id", "id", name="uq_meters_tenant"),
    )
    op.create_index(
        "uq_meters_one_total",
        "meters",
        ["organization_id", "building_id", "resource", "measurement_kind"],
        unique=True,
        postgresql_where=sa.text("aggregation_role = 'total'"),
    )
    op.create_table(
        "alerts",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("building_id", sa.Uuid(), nullable=False),
        sa.Column("meter_id", sa.Uuid(), nullable=True),
        sa.Column("type", sa.String(length=50), nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="open", nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.String(length=4000), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ingestion_batch_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'resolved') = (resolved_at IS NOT NULL)", name=op.f("ck_alerts_resolution")
        ),
        sa.CheckConstraint("btrim(title) <> ''", name=op.f("ck_alerts_title")),
        sa.CheckConstraint("btrim(type) <> ''", name=op.f("ck_alerts_type")),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high')", name=op.f("ck_alerts_severity")
        ),
        sa.CheckConstraint(
            "status IN ('open', 'acknowledged', 'resolved')", name=op.f("ck_alerts_status")
        ),
        sa.CheckConstraint("isfinite(occurred_at)", name=op.f("ck_alerts_occurred_at")),
        sa.CheckConstraint(
            "resolved_at >= occurred_at AND isfinite(resolved_at)",
            name=op.f("ck_alerts_chronology"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "building_id", "meter_id"],
            ["meters.organization_id", "meters.building_id", "meters.id"],
            name=op.f("fk_alerts_meters"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "building_id"],
            ["buildings.organization_id", "buildings.id"],
            name=op.f("fk_alerts_buildings"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "ingestion_batch_id"],
            ["ingestion_batches.organization_id", "ingestion_batches.id"],
            name=op.f("fk_alerts_ingestion_batches"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alerts")),
        sa.UniqueConstraint("organization_id", "id", name="uq_alerts_tenant"),
    )
    op.create_index(
        "ix_alerts_building_recent",
        "alerts",
        [
            "organization_id",
            "building_id",
            sa.literal_column("occurred_at DESC"),
            sa.literal_column("id DESC"),
        ],
        unique=False,
    )
    op.create_index(
        "ix_alerts_recent",
        "alerts",
        ["organization_id", sa.literal_column("occurred_at DESC"), sa.literal_column("id DESC")],
        unique=False,
    )
    op.create_table(
        "energy_readings",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("meter_id", sa.Uuid(), nullable=False),
        sa.Column("interval_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("interval_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("quality", sa.String(length=10), nullable=False),
        sa.Column("ingestion_batch_id", sa.Uuid(), nullable=False),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        postgresql.ExcludeConstraint(
            (sa.column("organization_id"), "="),
            (sa.column("meter_id"), "="),
            (sa.text("tstzrange(interval_start, interval_end)"), "&&"),
            using="gist",
            name="ex_energy_readings_overlap",
        ),
        sa.CheckConstraint(
            "quality <> 'missing' OR value IS NULL",
            name=op.f("ck_energy_readings_missing_has_no_value"),
        ),
        sa.CheckConstraint(
            "quality <> 'valid' OR value IS NOT NULL",
            name=op.f("ck_energy_readings_valid_has_value"),
        ),
        sa.CheckConstraint(
            "quality IN ('valid', 'missing', 'suspect', 'invalid')",
            name=op.f("ck_energy_readings_quality"),
        ),
        sa.CheckConstraint(
            "value >= 0 AND value < 'Infinity'::numeric", name=op.f("ck_energy_readings_value")
        ),
        sa.CheckConstraint(
            "interval_end > interval_start AND isfinite(interval_start) AND isfinite(interval_end)",
            name=op.f("ck_energy_readings_interval"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "ingestion_batch_id"],
            ["ingestion_batches.organization_id", "ingestion_batches.id"],
            name=op.f("fk_energy_readings_ingestion_batches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "meter_id"],
            ["meters.organization_id", "meters.id"],
            name=op.f("fk_energy_readings_meters"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("organization_id", "id", name=op.f("pk_energy_readings")),
        sa.UniqueConstraint(
            "organization_id", "meter_id", "interval_start", name="uq_energy_readings_start"
        ),
    )
    op.create_index(
        "ix_energy_readings_batch",
        "energy_readings",
        ["organization_id", "ingestion_batch_id"],
        unique=False,
    )

    op.execute(FUNCTIONS)
    protect_fixed_columns()
    secure_tables()


def downgrade() -> None:
    refuse_to_delete_data()
    op.execute("REVOKE ALL ON public.alembic_version FROM twinops_runtime, twinops_seed")

    op.drop_table("energy_readings")
    op.drop_table("alerts")
    op.drop_table("meters")
    op.drop_table("tariffs")
    op.drop_table("ingestion_batches")
    op.drop_table("buildings")
    op.drop_table("data_sources")
    op.drop_table("campuses")
    op.drop_table("organizations")

    op.execute(
        "DROP FUNCTION public.check_campus_timezone(), public.check_batch_origin(),"
        " public.check_reading_interval(), public.reject_fixed_column_change()"
    )
    op.execute("DROP EXTENSION btree_gist")
