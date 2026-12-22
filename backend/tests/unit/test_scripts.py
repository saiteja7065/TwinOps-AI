"""The recovery and benchmark scripts: the parts that work without a server."""

import importlib.util

import pytest

from tests.conftest import BACKEND

REPOSITORY = BACKEND.parent


def load(name):
    path = REPOSITORY / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_backup_is_never_written_into_the_repository(monkeypatch):
    recovery = load("database_recovery")
    monkeypatch.setattr(recovery.subprocess, "run", lambda *_, **__: pytest.fail("it started"))
    for folder in (REPOSITORY, REPOSITORY / "backend" / "new", BACKEND / ".." / "docs"):
        with pytest.raises(SystemExit, match="outside the repository"):
            recovery.backup(folder)
    assert not (REPOSITORY / "backend" / "new").exists()


def test_percentiles_are_nearest_rank():
    percentile = load("benchmark_api").percentile
    times = [float(value) for value in range(1, 201)]
    assert [percentile(times, percent) for percent in (50, 95, 99, 100)] == [100, 190, 198, 200]
    assert percentile([10.0, 20.0, 30.0, 40.0], 95) == 40
    assert percentile([7.0], 50) == 7
