import os
import subprocess
import sys

import pytest
from pydantic import ValidationError

from config.environment import BASE_DIR, DEVELOPMENT_SECRET_KEY, Environment

GOOD_KEY = "k3" * 30


@pytest.fixture(autouse=True)
def _no_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in os.environ:
        if name.startswith("MAINT_"):
            monkeypatch.delenv(name)
    # Nor the developer's own backend/.env.
    monkeypatch.setitem(Environment.model_config, "env_file", None)


def test_without_configuration_it_is_production_and_refuses_to_start() -> None:
    with pytest.raises(ValidationError, match="MAINT_SECRET_KEY"):
        Environment()


@pytest.mark.parametrize("key", [DEVELOPMENT_SECRET_KEY, "short", ""])
def test_production_refuses_the_default_or_a_short_secret_key(
    monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    monkeypatch.setenv("MAINT_SECRET_KEY", key)
    monkeypatch.setenv("MAINT_ALLOWED_HOSTS", '["maintenance.example.com"]')
    with pytest.raises(ValidationError, match="at least 50 characters"):
        Environment()


def test_production_needs_the_host_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAINT_SECRET_KEY", GOOD_KEY)
    with pytest.raises(ValidationError, match="MAINT_ALLOWED_HOSTS"):
        Environment()


def test_production_starts_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAINT_SECRET_KEY", GOOD_KEY)
    monkeypatch.setenv("MAINT_ALLOWED_HOSTS", '["maintenance.example.com"]')
    env = Environment()
    assert env.environment == "production"
    assert env.allowed_hosts == ["maintenance.example.com"]


def test_development_has_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAINT_ENVIRONMENT", "development")
    assert Environment().secret_key.get_secret_value() == DEVELOPMENT_SECRET_KEY


@pytest.mark.parametrize(
    ("name", "value"),
    [("MAINT_ENVIRONMENT", "staging"), ("MAINT_DB_PORT", "0"), ("MAINT_DB_PORT", "abc")],
)
def test_invalid_values_are_refused(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv("MAINT_ENVIRONMENT", "development")
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        Environment()


def test_errors_do_not_show_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAINT_SECRET_KEY", "a-short-secret")
    monkeypatch.setenv("MAINT_DB_PASSWORD", "a-database-password")
    with pytest.raises(ValidationError) as error:
        Environment()
    assert "a-short-secret" not in str(error.value)
    assert "a-database-password" not in str(error.value)


def test_the_application_does_not_start_with_the_default_key_in_production() -> None:
    result = subprocess.run(
        [sys.executable, "-c", "import config.wsgi"],
        cwd=BASE_DIR,
        env={"MAINT_ENVIRONMENT": "production", "MAINT_SECRET_KEY": DEVELOPMENT_SECRET_KEY},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode != 0
    assert "MAINT_SECRET_KEY" in result.stderr
