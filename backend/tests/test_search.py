"""Phase 5: full-text search, complexity filter, sorting on GET /problems."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.analysis import Complexity, ProblemAnalysis
from app.models.problem import Problem
from app.models.project import Project
from app.models.user import UserRole
from tests.conftest import auth_header

URL = "/api/v1/problems"


@pytest.fixture
def seeded(client: TestClient, make_user, db_session: Session) -> dict[str, str]:
    owner = make_user(role=UserRole.submitter)
    data = {
        "inventory": (
            "Inventory tracking for grocery shops",
            "Shops lose track of stock and inventory daily.",
        ),
        "clinic": (
            "Clinic appointment queue system",
            "Patients wait for hours; we need a token queue.",
        ),
        "notes": ("Shared class notes for students", "Students keep notes on paper and lose them."),
    }
    slugs = {}
    for i, (key, (title, desc)) in enumerate(data.items()):
        body = {
            "title": title,
            "description": desc + " " * 5 + "More details here.",
            "category": "other",
        }
        slugs[key] = client.post(URL, json=body, headers=auth_header(owner)).json()["slug"]
        p = db_session.query(Problem).filter_by(slug=slugs[key]).one()
        p.created_at = datetime(2026, 1, 1 + i, tzinfo=UTC)
    # complexity from the (mock) analysis
    complexities = {
        "inventory": Complexity.easy,
        "clinic": Complexity.hard,
        "notes": Complexity.easy,
    }
    for key, c in complexities.items():
        a = db_session.query(ProblemAnalysis).join(Problem).filter(Problem.slug == slugs[key]).one()
        a.complexity = c
    # two projects on "notes"
    student = make_user(role=UserRole.student)
    notes = db_session.query(Problem).filter_by(slug=slugs["notes"]).one()
    for n in range(2):
        db_session.add(
            Project(
                problem_id=notes.id,
                student_id=student.id,
                title=f"P{n}",
                slug=f"p-{n}-abc123",
                description="d" * 40,
            )
        )
    db_session.flush()
    return slugs


def _titles(client: TestClient, **params) -> list[str]:
    resp = client.get(URL, params=params)
    assert resp.status_code == 200
    return [i["title"] for i in resp.json()["items"]]


def test_keyword_search_finds_inventory(client: TestClient, seeded) -> None:
    assert _titles(client, q="inventory") == ["Inventory tracking for grocery shops"]


def test_search_uses_stemming_and_description(client: TestClient, seeded) -> None:
    assert _titles(client, q="waiting patient") == ["Clinic appointment queue system"]


def test_search_includes_ai_summary(client: TestClient, seeded) -> None:
    assert len(_titles(client, q="mock analysis")) == 3  # words only present in the AI summary


def test_websearch_syntax_or_and_exclude(client: TestClient, seeded) -> None:
    assert set(_titles(client, q="inventory OR clinic")) == {
        "Inventory tracking for grocery shops",
        "Clinic appointment queue system",
    }
    assert "Shared class notes for students" not in _titles(client, q="students -notes")


@pytest.mark.parametrize(
    "q", ["'; DROP TABLE problems; --", "<script>", "a & | ! ( )", '"unclosed']
)
def test_hostile_queries_are_safe(client: TestClient, seeded, q: str) -> None:
    assert client.get(URL, params={"q": q}).status_code == 200
    assert client.get(URL).json()["total"] == 3  # table still there


def test_no_results_is_empty_not_error(client: TestClient, seeded) -> None:
    body = client.get(URL, params={"q": "spaceship"}).json()
    assert body == {"items": [], "total": 0, "page": 1, "page_size": 12}


def test_complexity_filter(client: TestClient, seeded) -> None:
    assert set(_titles(client, complexity="easy")) == {
        "Inventory tracking for grocery shops",
        "Shared class notes for students",
    }
    assert client.get(URL, params={"complexity": "extreme"}).status_code == 422


def test_sort_by_projects_and_newest(client: TestClient, seeded) -> None:
    assert _titles(client, sort="projects")[0] == "Shared class notes for students"
    assert _titles(client, sort="newest")[0] == "Shared class notes for students"
    assert _titles(client, sort="newest")[-1] == "Inventory tracking for grocery shops"
    assert client.get(URL, params={"sort": "random"}).status_code == 422


def test_filters_combine(client: TestClient, seeded) -> None:
    assert _titles(client, q="students", complexity="hard") == []
    assert _titles(client, q="students", complexity="easy", category="other") == [
        "Shared class notes for students"
    ]


def test_query_length_limited(client: TestClient) -> None:
    assert client.get(URL, params={"q": "x" * 201}).status_code == 422
