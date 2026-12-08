"""POST /api/v1/auth/google — token verification, user upsert, app JWT, rate limit."""

from unittest.mock import patch

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.models.user import User
from tests.helpers import make_mock_google_token

URL = "/api/v1/auth/google"


def test_first_login_creates_user_and_returns_app_jwt(client: TestClient) -> None:
    resp = client.post(URL, json={"id_token": make_mock_google_token()})
    assert resp.status_code == 200
    body = resp.json()
    assert body["is_new"] is True
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.jwt_expire_minutes * 60
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["name"] == "Alice Student"
    assert body["user"]["role"] is None  # -> frontend sends user to /onboarding

    claims = jwt.decode(
        body["access_token"], settings.jwt_secret, algorithms=["HS256"], issuer="problemhub-api"
    )
    assert claims["sub"] == body["user"]["id"]
    assert claims["exp"] - claims["iat"] == settings.jwt_expire_minutes * 60


def test_returning_user_is_not_new_and_name_is_kept(
    client: TestClient, db_session: Session
) -> None:
    first = client.post(URL, json={"id_token": make_mock_google_token()}).json()
    user = db_session.get(User, first["user"]["id"])
    assert user is not None
    user.name = "Edited Name"
    db_session.flush()

    second = client.post(URL, json={"id_token": make_mock_google_token(name="Google Name")})
    assert second.status_code == 200
    assert second.json()["is_new"] is False
    assert second.json()["user"]["id"] == first["user"]["id"]
    assert second.json()["user"]["name"] == "Edited Name"  # user edits are not overwritten
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


def test_email_is_normalised(client: TestClient) -> None:
    token = make_mock_google_token(email="  Alice@Example.COM ")
    assert client.post(URL, json={"id_token": token}).json()["user"]["email"] == (
        "alice@example.com"
    )


@pytest.mark.parametrize(
    "token_kwargs",
    [
        {"secret": "a-different-secret-that-is-long-enough-xxxxxxxx"},  # forged signature
        {"expires_in": -120},  # expired
        {"audience": "some-other-app"},  # token issued for another app
        {"issuer": "https://evil.example.com"},  # wrong issuer
        {"email_verified": False},  # unverified Google email
    ],
    ids=["forged", "expired", "wrong-audience", "wrong-issuer", "unverified-email"],
)
def test_invalid_google_tokens_are_rejected(client: TestClient, token_kwargs: dict) -> None:
    resp = client.post(URL, json={"id_token": make_mock_google_token(**token_kwargs)})
    assert resp.status_code == 401
    assert resp.json() == {"detail": "Invalid Google ID token"}


def test_garbage_token_rejected(client: TestClient) -> None:
    assert client.post(URL, json={"id_token": "x" * 50}).status_code == 401


def test_alg_none_token_rejected(client: TestClient) -> None:
    unsigned = jwt.encode(
        {"sub": "x", "email": "a@b.c", "email_verified": True}, key=None, algorithm="none"
    )
    assert client.post(URL, json={"id_token": unsigned + "padpadpad"}).status_code == 401


@pytest.mark.parametrize("payload", [{}, {"id_token": ""}, {"id_token": "short"}])
def test_body_validation(client: TestClient, payload: dict) -> None:
    assert client.post(URL, json=payload).status_code == 422


def test_failed_login_audit_log_has_no_pii(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO", logger="audit")
    client.post(URL, json={"id_token": make_mock_google_token(expires_in=-120)})
    client.post(URL, json={"id_token": make_mock_google_token(email="bob@example.com")})
    text = caplog.text
    assert "auth.login_failed" in text and "auth.login_success" in text
    assert "@example.com" not in text  # no emails in logs


def test_rate_limit_10_per_minute(client: TestClient) -> None:
    for _ in range(10):
        assert client.post(URL, json={"id_token": "x" * 50}).status_code == 401
    assert client.post(URL, json={"id_token": "x" * 50}).status_code == 429


# ---- real Google mode (verifier mocked, no network) ----


def test_google_mode_uses_google_verifier(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "auth_mode", "google")
    claims = {
        "iss": "https://accounts.google.com",
        "sub": "real-google-sub",
        "email": "real@gmail.com",
        "email_verified": True,
        "name": "Real User",
        "picture": "https://lh3.googleusercontent.com/a/photo",
    }
    with patch.object(
        security.google_id_token, "verify_oauth2_token", return_value=claims
    ) as verify:
        resp = client.post(URL, json={"id_token": "header.payload.signature-from-google"})
    assert resp.status_code == 200
    assert resp.json()["user"]["avatar_url"] == claims["picture"]
    # audience check is delegated to google-auth with OUR client id
    assert verify.call_args.args[2] == settings.google_client_id


def test_google_mode_rejects_bad_token(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "auth_mode", "google")
    with patch.object(
        security.google_id_token, "verify_oauth2_token", side_effect=ValueError("Token expired")
    ):
        resp = client.post(URL, json={"id_token": "header.payload.signature-from-google"})
    assert resp.status_code == 401


def test_google_mode_rejects_wrong_issuer(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "auth_mode", "google")
    claims = {"iss": "https://evil.example.com", "sub": "s", "email": "a@b.c"}
    with patch.object(security.google_id_token, "verify_oauth2_token", return_value=claims):
        resp = client.post(URL, json={"id_token": "header.payload.signature-from-google"})
    assert resp.status_code == 401


def test_mock_token_rejected_in_google_mode(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dev mock token must never be accepted once real Google auth is on."""
    monkeypatch.setattr(settings, "auth_mode", "google")
    resp = client.post(URL, json={"id_token": make_mock_google_token()})
    assert resp.status_code == 401
