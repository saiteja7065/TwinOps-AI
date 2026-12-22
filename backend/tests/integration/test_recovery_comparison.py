"""C-01: the recovery check must notice every rule that differs, however similar it looks.

Each case replaces one rule of a restored database and shows with a real record that the database
now behaves differently. The recovery check has to report exactly that kind of object.
"""

import json
import subprocess
from dataclasses import dataclass

import pytest

from seeding.dataset import build
from tests.integration.conftest import V1
from tests.integration.test_restore import damaged, recovery, restored  # noqa: F401

pytestmark = pytest.mark.integration

DEMO, _ = build()
ONE_BUILDING = "WHERE id = '52d86923-45ca-52cc-9221-e1b7ec77f609'"
ONE_ALERT = "WHERE id = '3f14a70c-1cb2-5ee9-996e-d1869c9c526f'"
ONE_READING = "WHERE id = (SELECT min(id) FROM energy_readings)"
ONE_TARIFF = f"WHERE organization_id = '{DEMO.id}'"
OTHER_CAMPUS = f"(SELECT id FROM campuses WHERE organization_id <> '{DEMO.id}')"


def replaced(table, rule, definition):
    return (
        f"ALTER TABLE {table} DROP CONSTRAINT {rule};"
        f"ALTER TABLE {table} ADD CONSTRAINT {rule} {definition}"
    )


@dataclass
class Case:
    """The record is refused by the original rule and accepted by the changed one."""

    change: str
    record: str
    kind: str = "constraints"
    objects: int = 2  # one expected and one found


VALID = "ck_energy_readings_valid_has_value"
NAME, FLOORS = "ck_buildings_name", "ck_buildings_floor_count"
EMPTY_NAME = f"UPDATE buildings SET name = '' {ONE_BUILDING}"
NO_FLOOR = f"UPDATE buildings SET floor_count = 0 {ONE_BUILDING}"
CASES = {
    # The two examples of the independent review.
    "parentheses inside a literal": Case(
        replaced("energy_readings", VALID, "CHECK (quality <> 'valid()' OR value IS NOT NULL)"),
        f"UPDATE energy_readings SET value = NULL {ONE_READING}",
    ),
    "a cast inside a literal": Case(
        replaced("buildings", NAME, "CHECK (btrim(name) <> '::text')"), EMPTY_NAME
    ),
    "brackets inside a literal": Case(
        replaced("buildings", NAME, "CHECK (btrim(name) <> '[]')"), EMPTY_NAME
    ),
    "a space instead of an empty literal": Case(
        replaced("buildings", NAME, "CHECK (btrim(name) <> ' ')"), EMPTY_NAME
    ),
    "a line break instead of an empty literal": Case(
        replaced("buildings", NAME, "CHECK (btrim(name) <> E'\\n')"), EMPTY_NAME
    ),
    "AND became OR": Case(
        replaced(
            "alerts",
            "ck_alerts_chronology",
            "CHECK (resolved_at >= occurred_at OR isfinite(resolved_at))",
        ),
        "UPDATE alerts SET status = 'resolved', resolved_at = occurred_at - interval '1 day'"
        f" {ONE_ALERT}",
    ),
    "another operator": Case(replaced("buildings", FLOORS, "CHECK (floor_count >= 0)"), NO_FLOOR),
    "another boundary": Case(replaced("buildings", FLOORS, "CHECK (floor_count > -5)"), NO_FLOOR),
    "one more allowed value": Case(
        replaced(
            "alerts",
            "ck_alerts_severity",
            "CHECK (severity IN ('low', 'medium', 'high', 'urgent'))",
        ),
        f"UPDATE alerts SET severity = 'urgent' {ONE_ALERT}",
    ),
    "IS NULL became IS NOT NULL": Case(
        replaced(
            "energy_readings",
            "ck_energy_readings_missing_has_no_value",
            "CHECK (quality <> 'missing' OR value IS NOT NULL)",
        ),
        f"UPDATE energy_readings SET quality = 'missing' {ONE_READING}",
    ),
    "a column that may be null": Case(
        "ALTER TABLE buildings ALTER COLUMN name DROP NOT NULL",
        f"UPDATE buildings SET name = NULL {ONE_BUILDING}",
        kind="columns",
    ),
    "a missing rule": Case(f"ALTER TABLE buildings DROP CONSTRAINT {FLOORS}", NO_FLOOR, objects=1),
    "the rule on another table": Case(
        f"ALTER TABLE buildings DROP CONSTRAINT {NAME};"
        f"ALTER TABLE campuses ADD CONSTRAINT {NAME} CHECK (btrim(name) <> '')",
        EMPTY_NAME,
    ),
    "a foreign key without the organization": Case(
        replaced(
            "tariffs",
            "fk_tariffs_campuses",
            "FOREIGN KEY (campus_id) REFERENCES campuses(id) ON DELETE RESTRICT",
        ),
        f"UPDATE tariffs SET campus_id = {OTHER_CAMPUS} {ONE_TARIFF}"
        " AND id = (SELECT id FROM tariffs LIMIT 1)",
    ),
    "a foreign key that is not enforced": Case(
        "ALTER TABLE tariffs DISABLE TRIGGER ALL",
        f"UPDATE tariffs SET campus_id = gen_random_uuid() {ONE_TARIFF}",
    ),
}


@pytest.fixture(scope="session")
def expected(test_database, reference, recovery):  # noqa: F811
    return recovery.catalog(lambda sql: test_database.psql(sql, database=reference))


@pytest.fixture
def psql(test_database, damaged):  # noqa: F811
    return lambda sql: test_database.psql(sql, database=damaged)


def changes(recovery, expected, psql):  # noqa: F811
    found = recovery.catalog(psql)
    assert set(found) == set(expected)
    result = {kind: recovery.differences(kind, expected[kind], found[kind]) for kind in expected}
    return {kind: lines for kind, lines in result.items() if lines}


def accepts(psql, record):
    """Whether the database takes a record. It is always rolled back."""
    try:
        psql(f"BEGIN; {record}; ROLLBACK")
    except subprocess.CalledProcessError as error:
        assert "violates" in error.stderr, error.stderr
        return False
    return True


@pytest.mark.parametrize("case", CASES.values(), ids=CASES)
def test_a_changed_rule_is_reported(recovery, expected, psql, case):  # noqa: F811
    assert not accepts(psql, case.record)
    psql(case.change)
    assert accepts(psql, case.record)
    found = changes(recovery, expected, psql)
    assert set(found) == {case.kind}
    assert len(found[case.kind]) == case.objects


def test_regrouping_and_with_or_is_reported(recovery, psql):  # noqa: F811
    """(a OR b) AND c is not a OR (b AND c), although the words are the same."""
    a, b, c = "status = 'active'", "floor_count > 1000", "code <> 'probe'"
    record = f"UPDATE buildings SET code = 'probe' {ONE_BUILDING}"
    psql(f"ALTER TABLE buildings ADD CONSTRAINT probe CHECK (({a} OR {b}) AND {c})")
    before = recovery.catalog(psql)
    assert not accepts(psql, record)
    psql(replaced("buildings", "probe", f"CHECK ({a} OR ({b} AND {c}))"))
    assert accepts(psql, record)
    assert set(changes(recovery, before, psql)) == {"constraints"}


@pytest.mark.parametrize("schema", ["public", "elsewhere"])
def test_an_unexpected_rule_is_reported(recovery, expected, psql, schema):  # noqa: F811
    if schema == "elsewhere":
        psql("CREATE SCHEMA elsewhere; CREATE TABLE elsewhere.t (floor_count int)")
        table = "elsewhere.t"
    else:
        table = "buildings"
        record = f"UPDATE buildings SET floor_count = 900 {ONE_BUILDING}"
        assert accepts(psql, record)
    psql(f"ALTER TABLE {table} ADD CONSTRAINT extra CHECK (floor_count < 800)")
    if schema == "public":
        assert not accepts(psql, record)
    ((kind, lines),) = changes(recovery, expected, psql).items()
    assert kind == "constraints"
    assert len(lines) == 1 and lines[0].startswith("found ") and '"extra"' in lines[0]


def test_a_rule_that_never_checked_the_old_rows_is_reported(recovery, expected, psql):  # noqa: F811
    """It refuses new bad rows, but one is already there."""
    psql(f"ALTER TABLE buildings DROP CONSTRAINT {FLOORS}; {NO_FLOOR}")
    psql(f"ALTER TABLE buildings ADD CONSTRAINT {FLOORS} CHECK (floor_count > 0) NOT VALID")
    assert psql("SELECT count(*) FROM buildings WHERE floor_count = 0") == "1"
    assert set(changes(recovery, expected, psql)) == {"constraints"}


def test_a_clean_restore_differs_only_in_the_reviewed_forms(
    recovery,  # noqa: F811
    expected,
    psql,
):
    """Every exception is needed, and nothing else in the schema needs one."""
    found = recovery.catalog(psql)
    changed = {
        kind: (
            [item for item in expected[kind] if item not in found[kind]],
            [item for item in found[kind] if item not in expected[kind]],
        )
        for kind in expected
    }
    changed = {kind: pair for kind, pair in changed.items() if any(pair)}
    assert set(changed) == {"constraints", "triggers"}

    def rules(side):
        rows = [(table, name, text) for _, table, name, _, text, _ in changed["constraints"][side]]
        return rows + [(table, name, text) for table, name, _, text, _ in changed["triggers"][side]]

    assert set(rules(1)) == set(recovery.REVIEWED)
    assert set(rules(0)) == {(*key[:2], text) for key, text in recovery.REVIEWED.items()}
    assert len(recovery.REVIEWED) == 11
    assert changes(recovery, expected, psql) == {}


def test_a_reviewed_form_counts_for_its_own_rule_only(recovery):  # noqa: F811
    """The text approved for the status of campuses proves nothing about another rule."""
    (table, name, after), before = next(
        (key, text) for key, text in recovery.REVIEWED.items() if key[0] == "campuses"
    )

    def rule(text, schema="public", table=table, name=name, validated=True):
        return [[schema, table, name, validated, text, None]]

    assert recovery.differences("constraints", rule(before), rule(after)) == []
    assert recovery.differences("constraints", rule(before), rule(after, validated=False))
    for place in ({"schema": "other"}, {"table": "meters"}, {"name": "ck_other"}):
        expected, found = rule(before, **place), rule(after, **place)
        assert recovery.differences("constraints", expected, found)


def test_restored_rules_accept_good_records_and_refuse_bad_ones(psql):
    good = [
        f"UPDATE buildings SET name = '::text', floor_count = 1 {ONE_BUILDING}",
        f"UPDATE energy_readings SET quality = 'missing', value = NULL {ONE_READING}",
        f"UPDATE energy_readings SET quality = 'suspect' {ONE_READING}",
        f"UPDATE alerts SET severity = 'low' {ONE_ALERT}",
        "UPDATE alerts SET status = 'resolved', resolved_at = occurred_at + interval '1 day'"
        f" {ONE_ALERT}",
        "UPDATE organizations SET status = 'archived'",
    ]
    bad = [
        f"UPDATE energy_readings SET quality = 'unknown' {ONE_READING}",
        f"UPDATE alerts SET severity = '' {ONE_ALERT}",
        f"UPDATE alerts SET severity = 'low ' {ONE_ALERT}",
        f"UPDATE buildings SET status = 'Active' {ONE_BUILDING}",
    ]
    assert [record for record in good if not accepts(psql, record)] == []
    assert [record for record in bad if accepts(psql, record)] == []


def test_the_whole_check_refuses_a_backup_with_one_weaker_rule(
    recovery,  # noqa: F811
    expected,
    psql,
    test_database,
    damaged,  # noqa: F811
    live_settings,
    reference,
    tmp_path,
    capsys,
):
    """The complete command, on a server of its own. All rows and all API answers are right."""
    psql(CASES["parentheses inside a literal"].change)
    dump = tmp_path / "weaker.dump"
    login = ["-U", "twinops_bootstrap", "-d", damaged, "-f", "/weaker.dump"]
    test_database.compose("exec", "-T", "postgres", "pg_dump", "-Fc", *login)
    test_database.compose("cp", "postgres:/weaker.dump", str(dump))
    manifest = {
        "format": recovery.MANIFEST_FORMAT,
        "sha256": recovery.sha256(dump),
        "database_bytes": 0,
        "rows": recovery.row_hashes(lambda sql: test_database.psql(sql, database=reference)),
        "catalog": expected,
        "answers": recovery.answers(live_settings.model_copy(update={"db_name": reference})),
    }
    assert any(V1 in path for path in manifest["answers"])
    dump.with_suffix(".json").write_text(json.dumps(manifest), encoding="utf-8")
    capsys.readouterr()
    assert recovery.verify(dump) is False
    output = capsys.readouterr().out
    failed = [line for line in output.splitlines() if line.startswith("FAIL")]
    assert len(failed) == 1 and failed[0].startswith("FAIL  constraints"), output
    assert "valid()" in failed[0]
    assert "NOT proven" in output
