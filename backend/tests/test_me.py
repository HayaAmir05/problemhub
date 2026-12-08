"""GET /me, POST /me/role, and the get_current_user / require_role dependencies."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from tests.conftest import auth_header


def _token(**overrides) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(uuid.uuid4()),
        "iss": "problemhub-api",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "access",
    }
    claims.update(overrides)
    secret = claims.pop("_secret", settings.jwt_secret)
    return jwt.encode(claims, secret, algorithm="HS256")


# ---------------------------------------------------------------- GET /me


def test_me_returns_current_user(client: TestClient, make_user) -> None:
    user = make_user()
    resp = client.get("/api/v1/me", headers=auth_header(user))
    assert resp.status_code == 200
    assert resp.json()["id"] == str(user.id)
    assert resp.json()["role"] is None
    assert resp.json()["student_profile"] is None


def test_me_requires_token(client: TestClient) -> None:
    resp = client.get("/api/v1/me")
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "header",
    [
        "Bearer not-a-jwt",
        "Basic dXNlcjpwYXNz",
        f"Bearer {_token(_secret='wrong-secret-wrong-secret-wrong-secret-1234')}",  # gitleaks:allow
        f"Bearer {_token(exp=datetime.now(UTC) - timedelta(minutes=1))}",  # expired
        f"Bearer {_token(iss='someone-else')}",
        f"Bearer {_token(type='refresh')}",
        f"Bearer {_token(sub='not-a-uuid')}",
    ],
    ids=["garbage", "basic-auth", "bad-signature", "expired", "wrong-iss", "wrong-type", "bad-sub"],
)
def test_me_rejects_invalid_tokens(client: TestClient, header: str) -> None:
    assert client.get("/api/v1/me", headers={"Authorization": header}).status_code == 401


def test_me_rejects_token_of_deleted_user(client: TestClient) -> None:
    resp = client.get("/api/v1/me", headers={"Authorization": f"Bearer {_token()}"})
    assert resp.status_code == 401


# ---------------------------------------------------------------- POST /me/role


def test_role_can_be_set_once(client: TestClient, make_user) -> None:
    user = make_user()
    first = client.post("/api/v1/me/role", json={"role": "student"}, headers=auth_header(user))
    assert first.status_code == 200
    assert first.json()["role"] == "student"

    second = client.post("/api/v1/me/role", json={"role": "submitter"}, headers=auth_header(user))
    assert second.status_code == 409
    assert client.get("/api/v1/me", headers=auth_header(user)).json()["role"] == "student"


def test_role_requires_auth(client: TestClient) -> None:
    assert client.post("/api/v1/me/role", json={"role": "student"}).status_code == 401


@pytest.mark.parametrize("payload", [{"role": "admin"}, {"role": None}, {}])
def test_role_validation(client: TestClient, make_user, payload: dict) -> None:
    resp = client.post("/api/v1/me/role", json=payload, headers=auth_header(make_user()))
    assert resp.status_code == 422


# ---------------------------------------------------------------- require_role


@pytest.fixture
def role_app(db_session: Session) -> TestClient:
    """A tiny app with a student-only route, to test the dependency in isolation."""
    test_app = FastAPI()

    @test_app.get("/student-only")
    def student_only(user: User = Depends(require_role(UserRole.student))) -> dict:
        return {"ok": True}

    test_app.dependency_overrides[get_db] = lambda: db_session
    return TestClient(test_app)


def test_require_role_allows_matching_role(role_app: TestClient, make_user) -> None:
    user = make_user(role=UserRole.student)
    assert role_app.get("/student-only", headers=auth_header(user)).status_code == 200


@pytest.mark.parametrize("role", [UserRole.submitter, None])
def test_require_role_forbids_other_roles(role_app: TestClient, make_user, role) -> None:
    resp = role_app.get("/student-only", headers=auth_header(make_user(role=role)))
    assert resp.status_code == 403


def test_require_role_uses_db_role_not_token_claim(
    role_app: TestClient, make_user, db_session: Session
) -> None:
    """A token minted while the user was a student must not keep student powers forever."""
    user = make_user(role=UserRole.student)
    header = auth_header(user)
    user.role = UserRole.submitter
    db_session.flush()
    assert role_app.get("/student-only", headers=header).status_code == 403
