"""Categories + problems CRUD, ownership, visibility, slugs, listing."""

import re
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.analysis import AnalysisStatus, Complexity, ProblemAnalysis
from app.models.problem import Problem
from app.models.user import UserRole
from app.services.problems import count_problems_with_title
from app.services.slugs import slugify
from tests.conftest import auth_header

URL = "/api/v1/problems"

VALID = {
    "title": "Inventory tracking for small grocery shops",
    "description": "Small shops in my area track stock in notebooks and often run out of items.",
    "category": "business-small-business",
    "wants_to_buy": True,
    "estimated_budget": "150.50",
    "budget_currency": "usd",
}


@pytest.fixture
def submitter(make_user):
    return make_user(role=UserRole.submitter, name="Bilal Shopkeeper")


def _create(client: TestClient, user, **overrides) -> dict:
    resp = client.post(URL, json={**VALID, **overrides}, headers=auth_header(user))
    assert resp.status_code == 201, resp.text
    return resp.json()


# ----------------------------------------------------------------------------- categories


def test_categories_public(client: TestClient) -> None:
    resp = client.get("/api/v1/categories")
    assert resp.status_code == 200
    assert len(resp.json()) == 7
    assert resp.json()[0] == {"slug": "education-learning", "name": "Education and Learning"}


# ----------------------------------------------------------------------------- create


def test_submitter_creates_problem(client: TestClient, submitter) -> None:
    body = _create(client, submitter)
    assert body["title"] == VALID["title"]
    assert body["category"] == {
        "slug": "business-small-business",
        "name": "Business and Small Businesses",
    }
    assert body["budget_currency"] == "USD"
    assert body["estimated_budget"] == "150.50"
    assert body["submitter"] == {"display_name": "Bilal Shopkeeper"}
    assert body["analysis"]["status"] == "pending"  # AI runs later, never blocks creation
    assert body["project_count"] == 0 and body["projects"] == []
    assert body["is_owner"] is True
    assert re.fullmatch(r"inventory-tracking-for-small-grocery-shops-[a-z0-9]{6}", body["slug"])


def test_same_title_gets_unique_slugs(client: TestClient, submitter) -> None:
    first = _create(client, submitter)["slug"]
    second = _create(client, submitter)["slug"]
    assert first != second


def test_budget_dropped_when_not_buying(client: TestClient, submitter) -> None:
    body = _create(client, submitter, wants_to_buy=False, estimated_budget="99")
    assert body["estimated_budget"] is None


def test_student_can_post_problem(client: TestClient, make_user) -> None:
    student = make_user(role=UserRole.student, name="Sara Student")
    body = _create(client, student)
    assert body["is_owner"] is True and body["submitter"] == {"display_name": "Sara Student"}
    mine = client.get("/api/v1/me/problems", headers=auth_header(student)).json()
    assert [p["slug"] for p in mine] == [body["slug"]]


def test_user_without_role_cannot_create(client: TestClient, make_user) -> None:
    resp = client.post(URL, json=VALID, headers=auth_header(make_user(role=None)))
    assert resp.status_code == 403


def test_create_requires_auth(client: TestClient) -> None:
    assert client.post(URL, json=VALID).status_code == 401


@pytest.mark.parametrize(
    "override",
    [
        {"title": "Too short"},  # < 10
        {"title": "x" * 151},
        {"description": "Not long enough."},  # < 30
        {"description": "x" * 5001},
        {"category": "not-a-category"},
        {"category": ""},
        {"estimated_budget": "-1"},
        {"estimated_budget": "10.123"},  # > 2 decimals
        {"estimated_budget": "99999999999"},  # > numeric(12,2)
        {"budget_currency": "dollars"},
        {"wants_to_buy": "maybe"},
    ],
)
def test_create_validation(client: TestClient, submitter, override: dict) -> None:
    resp = client.post(URL, json={**VALID, **override}, headers=auth_header(submitter))
    assert resp.status_code == 422


def test_whitespace_is_normalised(client: TestClient, submitter) -> None:
    body = _create(
        client,
        submitter,
        title="   Inventory    tracking   for shops  ",
        description="  Line one is long enough here.\r\n\r\n\r\n\r\nLine two.  ",
    )
    assert body["title"] == "Inventory tracking for shops"
    assert body["description"] == "Line one is long enough here.\n\nLine two."


# ----------------------------------------------------------------------------- read


def test_detail_is_public_and_never_leaks_email(client: TestClient, submitter) -> None:
    slug = _create(client, submitter)["slug"]
    resp = client.get(f"{URL}/{slug}")
    assert resp.status_code == 200
    assert resp.json()["is_owner"] is False
    assert submitter.email not in resp.text
    assert "email" not in resp.text
    assert str(submitter.id) not in resp.text


def test_is_owner_only_for_owner(client: TestClient, submitter, make_user) -> None:
    slug = _create(client, submitter)["slug"]
    other = make_user(role=UserRole.submitter)
    assert client.get(f"{URL}/{slug}", headers=auth_header(submitter)).json()["is_owner"] is True
    assert client.get(f"{URL}/{slug}", headers=auth_header(other)).json()["is_owner"] is False
    # garbage token on a public endpoint = anonymous, not an error
    bad = {"Authorization": "Bearer garbage"}
    assert client.get(f"{URL}/{slug}", headers=bad).json()["is_owner"] is False


@pytest.mark.parametrize("slug", ["does-not-exist-abc123", "UPPER", "a" * 81, "bad_slug!"])
def test_unknown_or_invalid_slug(client: TestClient, slug: str) -> None:
    assert client.get(f"{URL}/{slug}").status_code in (404, 422)


def test_hidden_problem_only_visible_to_owner(
    client: TestClient, submitter, make_user, db_session: Session
) -> None:
    slug = _create(client, submitter)["slug"]
    problem = db_session.query(Problem).filter_by(slug=slug).one()
    problem.is_hidden = True
    db_session.flush()

    assert client.get(f"{URL}/{slug}").status_code == 404
    other = make_user(role=UserRole.submitter)
    assert client.get(f"{URL}/{slug}", headers=auth_header(other)).status_code == 404
    assert client.get(f"{URL}/{slug}", headers=auth_header(submitter)).status_code == 200
    assert client.get(URL).json()["total"] == 0  # excluded from public list


# ----------------------------------------------------------------------------- update


def test_owner_updates_problem_slug_stays(client: TestClient, submitter) -> None:
    slug = _create(client, submitter)["slug"]
    resp = client.put(
        f"{URL}/{slug}",
        json={**VALID, "title": "A brand new title for this problem", "category": "other"},
        headers=auth_header(submitter),
    )
    assert resp.status_code == 200
    assert resp.json()["slug"] == slug  # URLs stay stable
    assert resp.json()["category"]["slug"] == "other"


def test_text_change_resets_analysis(client: TestClient, submitter, db_session: Session) -> None:
    slug = _create(client, submitter)["slug"]
    analysis = db_session.query(ProblemAnalysis).join(Problem).filter(Problem.slug == slug).one()
    analysis.status = AnalysisStatus.completed
    analysis.complexity = Complexity.easy
    db_session.flush()

    # Only the budget changes -> analysis kept
    resp = client.put(
        f"{URL}/{slug}", json={**VALID, "estimated_budget": "200"}, headers=auth_header(submitter)
    )
    assert resp.json()["analysis"]["status"] == "completed"

    # Description changes -> analysis must be re-run
    resp = client.put(
        f"{URL}/{slug}",
        json={**VALID, "description": VALID["description"] + " Also need SMS alerts."},
        headers=auth_header(submitter),
    )
    assert resp.json()["analysis"]["status"] == "pending"


def test_non_owner_cannot_update(client: TestClient, submitter, make_user) -> None:
    slug = _create(client, submitter)["slug"]
    other = make_user(role=UserRole.submitter)
    resp = client.put(f"{URL}/{slug}", json=VALID, headers=auth_header(other))
    assert resp.status_code == 403


def test_student_cannot_update(client: TestClient, submitter, make_user) -> None:
    slug = _create(client, submitter)["slug"]
    resp = client.put(f"{URL}/{slug}", json=VALID, headers=auth_header(make_user(UserRole.student)))
    assert resp.status_code == 403


def test_update_validation_and_auth(client: TestClient, submitter) -> None:
    slug = _create(client, submitter)["slug"]
    assert client.put(f"{URL}/{slug}", json=VALID).status_code == 401
    resp = client.put(
        f"{URL}/{slug}", json={**VALID, "title": "short"}, headers=auth_header(submitter)
    )
    assert resp.status_code == 422


# ----------------------------------------------------------------------------- delete


def test_owner_deletes_problem(client: TestClient, submitter) -> None:
    slug = _create(client, submitter)["slug"]
    assert client.delete(f"{URL}/{slug}", headers=auth_header(submitter)).status_code == 204
    assert client.get(f"{URL}/{slug}").status_code == 404


def test_non_owner_cannot_delete(client: TestClient, submitter, make_user) -> None:
    slug = _create(client, submitter)["slug"]
    other = make_user(role=UserRole.submitter)
    assert client.delete(f"{URL}/{slug}", headers=auth_header(other)).status_code == 403
    assert client.delete(f"{URL}/{slug}").status_code == 401
    assert client.get(f"{URL}/{slug}").status_code == 200


# ----------------------------------------------------------------------------- lists


def test_public_list_newest_first_with_pagination(
    client: TestClient, submitter, db_session: Session
) -> None:
    for i in range(3):
        slug = _create(client, submitter, title=f"Problem number {i} for listing")["slug"]
        # All rows share one test transaction, where now() is constant -> spread them out.
        db_session.query(Problem).filter_by(slug=slug).update(
            {Problem.created_at: datetime(2026, 1, 1 + i, tzinfo=UTC)}
        )
    db_session.flush()
    page1 = client.get(URL, params={"page_size": 2}).json()
    assert page1["total"] == 3 and page1["page"] == 1 and len(page1["items"]) == 2
    assert page1["items"][0]["title"] == "Problem number 2 for listing"
    page2 = client.get(URL, params={"page_size": 2, "page": 2}).json()
    assert [i["title"] for i in page2["items"]] == ["Problem number 0 for listing"]
    item = page1["items"][0]
    assert set(item) == {
        "slug",
        "title",
        "excerpt",
        "category",
        "complexity",
        "project_count",
        "wants_to_buy",
        "created_at",
    }


def test_list_category_filter_and_excerpt(client: TestClient, submitter) -> None:
    _create(client, submitter, category="healthcare-wellbeing", description="word " * 100)
    _create(client, submitter)
    items = client.get(URL, params={"category": "healthcare-wellbeing"}).json()["items"]
    assert len(items) == 1
    assert len(items[0]["excerpt"]) <= 201 and items[0]["excerpt"].endswith("…")


@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": 51}, {"page_size": 0}])
def test_list_query_validation(client: TestClient, params: dict) -> None:
    assert client.get(URL, params=params).status_code == 422


def test_my_problems(client: TestClient, submitter, make_user) -> None:
    _create(client, submitter)
    other = make_user(role=UserRole.submitter)
    _create(client, other, title="Someone else's problem title")

    mine = client.get("/api/v1/me/problems", headers=auth_header(submitter))
    assert mine.status_code == 200
    assert [p["title"] for p in mine.json()] == [VALID["title"]]
    assert mine.json()[0]["analysis_status"] == "completed"  # mock AI ran in background
    assert mine.json()[0]["project_count"] == 0


def test_my_problems_requires_role(client: TestClient, make_user) -> None:
    assert client.get("/api/v1/me/problems").status_code == 401
    no_role = make_user(role=None)
    assert client.get("/api/v1/me/problems", headers=auth_header(no_role)).status_code == 403
    student = make_user(role=UserRole.student)
    assert client.get("/api/v1/me/problems", headers=auth_header(student)).json() == []


# ----------------------------------------------------------------------------- slugs


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Inventory app for small shops!", "inventory-app-for-small-shops"),
        ("  Café — déjà vu  ", "cafe-deja-vu"),
        ("مسئلہ", ""),  # non-latin -> empty, caller falls back to "problem"
        ("a" * 100, "a" * 60),
    ],
)
def test_slugify(text: str, expected: str) -> None:
    assert slugify(text) == expected


def test_non_latin_title_gets_fallback_slug(client: TestClient, submitter) -> None:
    body = _create(client, submitter, title="دکان کے لیے انوینٹری کا نظام")
    assert re.fullmatch(r"problem-[a-z0-9]{6}", body["slug"])


def test_title_count_is_injection_safe(client: TestClient, submitter, db_session: Session) -> None:
    client.post(URL, json=VALID, headers=auth_header(submitter))
    assert count_problems_with_title(db_session, VALID["title"]) == 1
    # Classic injection payload is just a (non-matching) title, not SQL.
    assert count_problems_with_title(db_session, "x' OR '1'='1") == 0
