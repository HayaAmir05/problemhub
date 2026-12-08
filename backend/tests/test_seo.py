"""Phase 7: GET /api/v1/sitemap-data lists only public URLs and never personal data."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.problem import Problem
from app.models.project import Project
from tests.test_projects import _create, world  # noqa: F401 - pytest fixture

URL = "/api/v1/sitemap-data"


def test_sitemap_lists_public_items(client: TestClient, world) -> None:  # noqa: F811
    project = _create(client, world)
    data = client.get(URL).json()
    assert [p["slug"] for p in data["problems"]] == [world["slug"]]
    assert [p["slug"] for p in data["projects"]] == [project["slug"]]
    assert [s["username"] for s in data["students"]] == ["sami"]
    assert all("updated_at" in p for p in data["problems"] + data["projects"] + data["students"])


def test_sitemap_excludes_hidden(client: TestClient, world, db_session: Session) -> None:  # noqa: F811
    _create(client, world)
    # Hiding the problem must also drop its projects (their pages 404 publicly).
    db_session.query(Problem).filter_by(slug=world["slug"]).update({Problem.is_hidden: True})
    db_session.flush()
    data = client.get(URL).json()
    assert data["problems"] == [] and data["projects"] == []

    db_session.query(Problem).update({Problem.is_hidden: False})
    db_session.query(Project).update({Project.is_hidden: True})
    db_session.flush()
    data = client.get(URL).json()
    assert len(data["problems"]) == 1 and data["projects"] == []


def test_sitemap_has_no_personal_data(client: TestClient, world) -> None:  # noqa: F811
    _create(client, world)
    body = client.get(URL).text
    assert "@" not in body
    assert "Nadia" not in body  # names are not needed for a sitemap
