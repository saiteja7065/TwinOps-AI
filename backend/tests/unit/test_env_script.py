"""The setup script handles passwords, so its promise not to overwrite them is tested."""

import importlib.util
import shutil

import pytest

from tests.conftest import BACKEND

REPOSITORY = BACKEND.parent
TEMPLATES = [
    "infrastructure/.env.example",
    "backend/.env.example",
    "backend/.env.migration.example",
    "backend/.env.seed.example",
]


@pytest.fixture
def script():
    path = REPOSITORY / "scripts" / "create_backend_env.py"
    spec = importlib.util.spec_from_file_location("create_backend_env", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def root(tmp_path):
    for name in TEMPLATES:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        shutil.copy(REPOSITORY / name, tmp_path / name)
    return tmp_path


def values(path):
    lines = path.read_text().splitlines()
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


def test_first_run_creates_distinct_matching_passwords(script, root, capsys):
    assert script.main(root) == 0
    server = values(root / "infrastructure/.env")
    assert len(set(server.values())) == 4 and all(len(value) >= 32 for value in server.values())
    api = values(root / "backend/.env")
    assert api["TWINOPS_DB_PASSWORD"] == server["TWINOPS_RUNTIME_DB_PASSWORD"]
    migration = values(root / "backend/.env.migration")
    assert migration == {"TWINOPS_MIGRATION_DB_PASSWORD": server["TWINOPS_MIGRATOR_DB_PASSWORD"]}
    loader = values(root / "backend/.env.seed")
    assert loader == {"TWINOPS_SEED_DB_PASSWORD": server["TWINOPS_SEED_DB_PASSWORD"]}
    assert loader["TWINOPS_SEED_DB_PASSWORD"] not in (root / "backend/.env").read_text()
    output = capsys.readouterr().out
    assert not any(value in output for value in server.values())


def test_upgrade_from_the_previous_stage_keeps_existing_passwords(script, root):
    old = {"TWINOPS_BOOTSTRAP_DB_PASSWORD": "old-admin", "TWINOPS_RUNTIME_DB_PASSWORD": "old-api"}
    text = "".join(f"{key}={value}\n" for key, value in old.items())
    (root / "infrastructure/.env").write_text(text)
    (root / "backend/.env").write_text("TWINOPS_DB_PASSWORD=old-api\n")
    assert script.main(root) == 0
    assert values(root / "infrastructure/.env").items() >= old.items()
    assert (root / "backend/.env").read_text() == "TWINOPS_DB_PASSWORD=old-api\n"

    before = [(root / name.removesuffix(".example")).read_bytes() for name in TEMPLATES]
    assert script.main(root) == 0
    assert before == [(root / name.removesuffix(".example")).read_bytes() for name in TEMPLATES]


def test_conflicting_passwords_change_nothing(script, root):
    (root / "backend/.env").write_text("TWINOPS_DB_PASSWORD=unrelated\n")
    assert script.main(root) == 1
    assert not (root / "infrastructure/.env").exists()
