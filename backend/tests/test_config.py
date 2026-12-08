"""Insecure configuration must fail at startup."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

BASE = {
    "database_url": "postgresql+psycopg://u:p@localhost/db",
    "jwt_secret": "x" * 40,
    "auth_mode": "mock",
    "mock_google_secret": "m" * 40,
    "environment": "development",
}


def _settings(**overrides) -> Settings:
    return Settings(_env_file=None, **{**BASE, **overrides})  # type: ignore[call-arg]


def test_valid_config() -> None:
    assert _settings().auth_mode == "mock"


@pytest.mark.parametrize(
    "overrides",
    [
        {"jwt_secret": "short"},
        {"jwt_secret": "change_me_to_a_long_random_string_abcdefghij"},
        {"environment": "production"},  # mock auth in production
        {"mock_google_secret": ""},
        {"auth_mode": "google", "google_client_id": ""},
        {"jwt_expire_minutes": 0},
    ],
    ids=["short-jwt", "placeholder-jwt", "mock-in-prod", "no-mock-secret", "google-no-id", "exp"],
)
def test_insecure_config_rejected(overrides: dict) -> None:
    with pytest.raises(ValidationError):
        _settings(**overrides)


def test_google_mode_in_production_ok() -> None:
    s = _settings(
        auth_mode="google",
        google_client_id="id.apps.googleusercontent.com",
        environment="production",
    )
    assert s.auth_mode == "google"


def test_staging_allows_mock_login_but_is_hardened() -> None:
    s = _settings(environment="staging")  # mock auth (default in _settings)
    assert s.auth_mode == "mock" and s.is_deployed
    assert not _settings(environment="development").is_deployed
