"""Phase 6: project showcase CRUD, visibility, profile/problem listing, email notification."""

import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.user import UserRole
from app.services.email import new_project_email
from tests.conftest import auth_header

PROJECT = {
    "title": "QueueEasy token system",
    "description": "A web app that issues tokens and sends SMS when a patient's turn is near.",
    "technologies": ["Next.js", "FastAPI", "next.js", " Twilio "],
    "github_url": "https://github.com/sami/queueeasy",
    "demo_url": "https://queueeasy.example.com",
    "other_links": [{"label": "Slides", "url": "https://slides.example.com/deck"}],
    "media_urls": ["https://images.example.com/shot.png"],
}


@pytest.fixture
def world(client: TestClient, make_user):
    owner = make_user(role=UserRole.submitter, name="Nadia Owner")
    problem = client.post(
        "/api/v1/problems",
        json={
            "title": "Clinic queue management",
            "description": "Patients wait for hours at small clinics without any queue.",
            "category": "healthcare-wellbeing",
        },
        headers=auth_header(owner),
    ).json()
    student = make_user(role=UserRole.student, name="Sami Student")
    client.put(
        "/api/v1/me/profile",
        json={"name": "Sami Student", "username": "sami"},
        headers=auth_header(student),
    )
    return {"owner": owner, "student": student, "slug": problem["slug"]}


def _create(client: TestClient, world, **overrides) -> dict:
    resp = client.post(
        f"/api/v1/problems/{world['slug']}/projects",
        json={**PROJECT, **overrides},
        headers=auth_header(world["student"]),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_student_showcases_project(client: TestClient, world, outbox) -> None:
    body = _create(client, world)
    assert re.fullmatch(r"queueeasy-token-system-[a-z0-9]{6}", body["slug"])
    assert body["technologies"] == ["Next.js", "FastAPI", "Twilio"]
    assert body["student"] == {"username": "sami", "name": "Sami Student", "avatar_url": None}
    assert body["problem"]["slug"] == world["slug"]
    assert body["is_owner"] is True

    # email to the submitter, sent in the background
    assert len(outbox.sent) == 1
    email = outbox.sent[0]
    assert email.to == world["owner"].email
    assert "QueueEasy token system" in email.text and f"/projects/{body['slug']}" in email.text


def test_shown_on_problem_and_profile(client: TestClient, world) -> None:
    slug = _create(client, world)["slug"]
    problem = client.get(f"/api/v1/problems/{world['slug']}").json()
    assert problem["project_count"] == 1
    assert problem["projects"][0]["slug"] == slug
    assert problem["projects"][0]["student"]["username"] == "sami"
    profile = client.get("/api/v1/students/sami").json()
    assert [p["slug"] for p in profile["projects"]] == [slug]


def test_many_projects_per_problem(client: TestClient, world) -> None:
    _create(client, world)
    _create(client, world, title="Another approach entirely")
    assert client.get(f"/api/v1/problems/{world['slug']}").json()["project_count"] == 2


def test_public_detail_has_no_email(client: TestClient, world) -> None:
    slug = _create(client, world)["slug"]
    resp = client.get(f"/api/v1/projects/{slug}")
    assert resp.status_code == 200 and resp.json()["is_owner"] is False
    assert "@example.com" not in resp.text


@pytest.mark.parametrize("role", [UserRole.submitter, None])
def test_only_students_can_showcase(client: TestClient, world, make_user, role) -> None:
    resp = client.post(
        f"/api/v1/problems/{world['slug']}/projects",
        json=PROJECT,
        headers=auth_header(make_user(role=role)),
    )
    assert resp.status_code == 403


def test_showcase_requires_profile_and_auth(client: TestClient, world, make_user) -> None:
    no_profile = make_user(role=UserRole.student)
    resp = client.post(
        f"/api/v1/problems/{world['slug']}/projects", json=PROJECT, headers=auth_header(no_profile)
    )
    assert resp.status_code == 409 and "profile" in resp.json()["detail"]
    assert (
        client.post(f"/api/v1/problems/{world['slug']}/projects", json=PROJECT).status_code == 401
    )


def test_unknown_problem(client: TestClient, world) -> None:
    resp = client.post(
        "/api/v1/problems/no-such-problem/projects",
        json=PROJECT,
        headers=auth_header(world["student"]),
    )
    assert resp.status_code == 404


@pytest.mark.parametrize(
    "override",
    [
        {"title": "abc"},
        {"description": "too short"},
        {"github_url": "https://gitlab.com/x"},
        {"demo_url": "javascript:alert(1)"},
        {"other_links": [{"label": "x", "url": "data:text/html,hi"}]},
        {"other_links": [{"label": "", "url": "https://ok.example.com"}]},
        {"other_links": [{"label": f"l{i}", "url": "https://a.example.com"} for i in range(6)]},
        {"media_urls": ["http://insecure.example.com/a.png"]},
        {"media_urls": ["javascript:alert(1)"]},
        {"media_urls": [f"https://img.example.com/{i}.png" for i in range(7)]},
        {"technologies": [f"t{i}" for i in range(21)]},
    ],
)
def test_validation(client: TestClient, world, override: dict) -> None:
    resp = client.post(
        f"/api/v1/problems/{world['slug']}/projects",
        json={**PROJECT, **override},
        headers=auth_header(world["student"]),
    )
    assert resp.status_code == 422


def test_owner_updates_and_deletes(client: TestClient, world, make_user) -> None:
    slug = _create(client, world)["slug"]
    other = make_user(role=UserRole.student)
    assert (
        client.put(f"/api/v1/projects/{slug}", json=PROJECT, headers=auth_header(other)).status_code
        == 403
    )
    assert client.delete(f"/api/v1/projects/{slug}", headers=auth_header(other)).status_code == 403
    assert client.delete(f"/api/v1/projects/{slug}").status_code == 401

    resp = client.put(
        f"/api/v1/projects/{slug}",
        json={**PROJECT, "title": "QueueEasy v2 system"},
        headers=auth_header(world["student"]),
    )
    assert resp.status_code == 200 and resp.json()["title"] == "QueueEasy v2 system"
    assert resp.json()["slug"] == slug

    assert (
        client.delete(f"/api/v1/projects/{slug}", headers=auth_header(world["student"])).status_code
        == 204
    )
    assert client.get(f"/api/v1/projects/{slug}").status_code == 404


def test_my_projects(client: TestClient, world, make_user) -> None:
    _create(client, world)
    mine = client.get("/api/v1/me/projects", headers=auth_header(world["student"]))
    assert mine.status_code == 200 and len(mine.json()) == 1
    assert client.get("/api/v1/me/projects", headers=auth_header(world["owner"])).status_code == 403


def test_hidden_project_and_problem(client: TestClient, world, db_session: Session) -> None:
    slug = _create(client, world)["slug"]
    db_session.query(Project).filter_by(slug=slug).update({Project.is_hidden: True})
    db_session.flush()
    assert client.get(f"/api/v1/projects/{slug}").status_code == 404
    assert (
        client.get(f"/api/v1/projects/{slug}", headers=auth_header(world["student"])).status_code
        == 200
    )
    assert client.get(f"/api/v1/problems/{world['slug']}").json()["project_count"] == 0
    assert client.get("/api/v1/students/sami").json()["projects"] == []


def test_problem_delete_cascades_projects(client: TestClient, world) -> None:
    slug = _create(client, world)["slug"]
    client.delete(f"/api/v1/problems/{world['slug']}", headers=auth_header(world["owner"]))
    assert client.get(f"/api/v1/projects/{slug}").status_code == 404


# ----------------------------------------------------------------------------- email


def test_no_email_when_submitter_opted_out(client: TestClient, world, outbox) -> None:
    client.patch(
        "/api/v1/me/settings",
        json={"email_notifications": False},
        headers=auth_header(world["owner"]),
    )
    _create(client, world)
    assert outbox.sent == []


def test_email_failure_never_fails_request(client: TestClient, world, outbox) -> None:
    outbox.fail = True
    _create(client, world)  # still 201


def test_email_html_is_escaped() -> None:
    email = new_project_email(
        to="a@b.c",
        submitter_name="<b>Eve</b>",
        problem_title="<script>x</script>",
        problem_url="https://site/p",
        project_title='"><img src=x onerror=alert(1)>',
        project_url="https://site/q",
        student_name="S",
    )
    assert "<script>" not in email.html and "<img" not in email.html
    assert "&lt;script&gt;" in email.html


def test_student_cannot_showcase_on_own_problem(client: TestClient, world, outbox) -> None:
    student = world["student"]
    own = client.post(
        "/api/v1/problems",
        json={
            "title": "Hostel mess queue is too long",
            "description": "Students wait 40 minutes for lunch at the hostel mess every day.",
            "category": "productivity-daily-life",
        },
        headers=auth_header(student),
    )
    assert own.status_code == 201
    resp = client.post(
        f"/api/v1/problems/{own.json()['slug']}/projects",
        json=PROJECT,
        headers=auth_header(student),
    )
    assert resp.status_code == 403 and "own problem" in resp.json()["detail"]
    assert outbox.sent == []


def test_other_student_can_showcase_on_student_problem(
    client: TestClient, world, make_user, outbox
) -> None:
    poster = world["student"]
    slug = client.post(
        "/api/v1/problems",
        json={
            "title": "Hostel mess queue is too long",
            "description": "Students wait 40 minutes for lunch at the hostel mess every day.",
            "category": "productivity-daily-life",
        },
        headers=auth_header(poster),
    ).json()["slug"]
    builder = make_user(role=UserRole.student, name="Builder")
    client.put(
        "/api/v1/me/profile",
        json={"name": "Builder", "username": "builder"},
        headers=auth_header(builder),
    )
    resp = client.post(
        f"/api/v1/problems/{slug}/projects", json=PROJECT, headers=auth_header(builder)
    )
    assert resp.status_code == 201
    assert [e.to for e in outbox.sent] == [poster.email]  # the student poster gets the email
