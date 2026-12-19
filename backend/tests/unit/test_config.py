from uuid import UUID

import pytest
from pydantic import ValidationError

from app.__main__ import main
from app.config import Settings

PASSWORD = "do-not-print-this-password"


def test_local_settings_are_accepted(make_settings):
    settings = make_settings()
    assert settings.api_host == settings.db_host == "127.0.0.1"
    assert (settings.db_pool_size, settings.db_max_overflow) == (5, 2)


def test_missing_settings_fail():
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None)
    missing = {item["loc"][0] for item in error.value.errors()}
    assert missing == {"environment", "db_name", "db_user", "db_password"}


@pytest.mark.parametrize(
    "override",
    [
        {"environment": "production"},
        {"environment": "staging"},
        {"api_host": "0.0.0.0"},  # noqa: S104
        {"db_host": "db.example.com"},
        {"db_user": "postgres"},
        {"db_user": "twinops_bootstrap"},
        {"db_user": "twinops_migrator"},
        {"db_user": "twinops_seed"},
        {"db_user": "someone_else"},
        {"local_principal": "   ", "local_organization_id": str(UUID(int=1))},
        {"local_principal": "only-half-an-identity"},
        {"local_principal": "tester", "local_organization_id": "not-a-uuid"},
        {"db_password": "short"},
        {"db_pool_size": 50},
        {"db_statement_timeout_ms": 0},
        {"max_concurrent_requests": 1000},
        {"cors_origins": ["*"]},
        {"cors_origins": ["https://example.com"]},
        {"cors_origins": ["http://127.0.0.1:5173.evil.example"]},
        {"cors_origins": ["http://127.0.0.1:99999"]},
        {"cors_origins": ["http://127.0.0.1:0"]},
        {"local_capabilities": ["campuses:write"]},
        {"unknown_setting": "typo"},
    ],
    ids=lambda override: "-".join(f"{key}={value}" for key, value in override.items()),
)
def test_unsafe_settings_are_rejected(make_settings, override):
    with pytest.raises(ValidationError):
        make_settings(**override)


def test_password_is_never_printed(make_settings):
    settings = make_settings(db_password=PASSWORD)
    with pytest.raises(ValidationError) as error:
        make_settings(db_password=PASSWORD, environment="production")
    assert PASSWORD not in repr(settings) + str(settings) + str(error.value)


def test_startup_refuses_bad_configuration(monkeypatch, capsys):
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("TWINOPS_ENVIRONMENT", "production")
    monkeypatch.setenv("TWINOPS_DB_PASSWORD", "tiny-pw")
    assert main() == 2
    output = capsys.readouterr().err
    assert "environment" in output and "db_name" in output
    assert "tiny-pw" not in output


def test_startup_reports_an_unreadable_setting_without_its_value(monkeypatch, capsys):
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("TWINOPS_CORS_ORIGINS", f"[{PASSWORD}")  # not valid JSON
    assert main() == 2
    output = capsys.readouterr().err
    assert "cors_origins" in output
    assert PASSWORD not in output and "Traceback" not in output


def test_capabilities_can_be_reduced_but_not_invented(make_settings, monkeypatch):
    assert len(make_settings().local_capabilities) == 5
    monkeypatch.setenv("TWINOPS_LOCAL_CAPABILITIES", '["campuses:read"]')
    assert make_settings().local_capabilities == {"campuses:read"}
    monkeypatch.setenv("TWINOPS_LOCAL_CAPABILITIES", "[]")
    assert make_settings().local_capabilities == frozenset()
