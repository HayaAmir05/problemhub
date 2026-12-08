"""PUT /me/profile, GET /students/{username}, PATCH /me/settings."""

import pytest
from fastapi.testclient import TestClient

from app.models.user import UserRole
from tests.conftest import auth_header

URL = "/api/v1/me/profile"

VALID = {
    "name": "  Ayesha   Khan ",
    "username": "Ayesha_K",
    "bio": "Final-year CS student who likes building tools for small businesses.",
    "university": "FAST NUCES",
    "degree": "BS Computer Science",
    "skills": ["Python", " React ", "python", "", "PostgreSQL"],
    "github_url": "https://github.com/ayesha-k",
    "portfolio_url": "https://ayesha.dev",
}


def test_student_creates_profile(client: TestClient, make_user) -> None:
    student = make_user(role=UserRole.student)
    resp = client.put(URL, json=VALID, headers=auth_header(student))
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Ayesha Khan"  # trimmed + whitespace collapsed
    profile = body["student_profile"]
    assert profile["username"] == "ayesha_k"  # normalised to lowercase
    assert profile["skills"] == ["Python", "React", "PostgreSQL"]  # trimmed, de-duplicated
    assert profile["github_url"] == "https://github.com/ayesha-k"


def test_student_updates_profile_and_can_keep_username(client: TestClient, make_user) -> None:
    student = make_user(role=UserRole.student)
    client.put(URL, json=VALID, headers=auth_header(student))
    update = {**VALID, "bio": "", "portfolio_url": "", "skills": []}
    resp = client.put(URL, json=update, headers=auth_header(student))
    assert resp.status_code == 200
    profile = resp.json()["student_profile"]
    assert profile["username"] == "ayesha_k"
    assert profile["bio"] is None  # empty optional field -> null
    assert profile["portfolio_url"] is None
    assert profile["skills"] == []


def test_minimal_profile(client: TestClient, make_user) -> None:
    resp = client.put(
        URL,
        json={"name": "Ali", "username": "ali"},
        headers=auth_header(make_user(UserRole.student)),
    )
    assert resp.status_code == 200


def test_duplicate_username_rejected_with_clear_message(client: TestClient, make_user) -> None:
    client.put(URL, json=VALID, headers=auth_header(make_user(role=UserRole.student)))
    other = make_user(role=UserRole.student)
    resp = client.put(URL, json={**VALID, "username": "AYESHA_K"}, headers=auth_header(other))
    assert resp.status_code == 409
    assert resp.json() == {"detail": "This username is already taken"}


def test_submitter_cannot_create_profile(client: TestClient, make_user) -> None:
    resp = client.put(URL, json=VALID, headers=auth_header(make_user(role=UserRole.submitter)))
    assert resp.status_code == 403


def test_user_without_role_cannot_create_profile(client: TestClient, make_user) -> None:
    assert client.put(URL, json=VALID, headers=auth_header(make_user())).status_code == 403


def test_profile_requires_auth(client: TestClient) -> None:
    assert client.put(URL, json=VALID).status_code == 401


@pytest.mark.parametrize(
    "override",
    [
        {"username": "ab"},  # too short
        {"username": "a" * 31},  # too long
        {"username": "has space"},
        {"username": "dash-name"},
        {"username": "admin"},  # reserved
        {"name": ""},
        {"name": "x" * 101},
        {"bio": "x" * 281},
        {"skills": [f"skill{i}" for i in range(21)]},  # > 20 skills
        {"skills": ["x" * 41]},
        {"github_url": "javascript:alert(1)"},
        {"github_url": "https://gitlab.com/someone"},  # not github
        {"portfolio_url": "javascript:alert(document.cookie)"},
        {"portfolio_url": "ftp://files.example.com"},
        {"portfolio_url": "not a url"},
        {"portfolio_url": "https://example.com/" + "a" * 300},
    ],
)
def test_profile_validation(client: TestClient, make_user, override: dict) -> None:
    resp = client.put(
        URL, json={**VALID, **override}, headers=auth_header(make_user(role=UserRole.student))
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------- public profile


def test_public_profile_has_no_email_or_ids(client: TestClient, make_user) -> None:
    student = make_user(role=UserRole.student)
    client.put(URL, json=VALID, headers=auth_header(student))

    resp = client.get("/api/v1/students/ayesha_k")  # no auth needed
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Ayesha Khan"
    assert body["skills"] == ["Python", "React", "PostgreSQL"]
    assert body["projects"] == []
    assert "member_since" in body
    text = resp.text
    assert student.email not in text and "email" not in body
    assert str(student.id) not in text and "google_sub" not in text


def test_public_profile_lookup_is_case_insensitive(client: TestClient, make_user) -> None:
    client.put(URL, json=VALID, headers=auth_header(make_user(role=UserRole.student)))
    assert client.get("/api/v1/students/Ayesha_K").status_code == 200


@pytest.mark.parametrize("username", ["nobody_here", "x" * 31])
def test_public_profile_not_found(client: TestClient, username: str) -> None:
    assert client.get(f"/api/v1/students/{username}").status_code in (404, 422)


def test_me_includes_profile_after_creation(client: TestClient, make_user) -> None:
    student = make_user(role=UserRole.student)
    client.put(URL, json=VALID, headers=auth_header(student))
    me = client.get("/api/v1/me", headers=auth_header(student)).json()
    assert me["student_profile"]["username"] == "ayesha_k"


# ---------------------------------------------------------------- settings


def test_toggle_email_notifications(client: TestClient, make_user) -> None:
    user = make_user(role=UserRole.submitter)
    resp = client.patch(
        "/api/v1/me/settings", json={"email_notifications": False}, headers=auth_header(user)
    )
    assert resp.status_code == 200
    assert resp.json()["email_notifications"] is False


def test_settings_requires_auth_and_valid_body(client: TestClient, make_user) -> None:
    assert (
        client.patch("/api/v1/me/settings", json={"email_notifications": False}).status_code == 401
    )
    resp = client.patch(
        "/api/v1/me/settings",
        json={"email_notifications": "maybe"},
        headers=auth_header(make_user()),
    )
    assert resp.status_code == 422
