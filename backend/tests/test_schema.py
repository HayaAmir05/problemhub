"""Checks the first migration: seed data, constraints and the full-text search triggers."""

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Category, Problem, ProblemAnalysis, StudentProfile, User, UserRole


def _user(db: Session, sub: str = "g-1", role: UserRole = UserRole.submitter) -> User:
    user = User(google_sub=sub, email=f"{sub}@example.com", name="Test User", role=role)
    db.add(user)
    db.flush()
    return user


def _problem(db: Session, submitter: User, title: str, description: str) -> Problem:
    problem = Problem(
        submitter_id=submitter.id,
        category_id=2,
        title=title,
        slug=title.lower().replace(" ", "-") + "-abc123",
        description=description,
    )
    db.add(problem)
    db.flush()
    return problem


def _search(db: Session, query: str) -> list[str]:
    stmt = select(Problem.title).where(
        Problem.search_vector.op("@@")(func.websearch_to_tsquery("english", query))
    )
    return list(db.scalars(stmt))


def test_categories_seeded(db_session: Session) -> None:
    slugs = set(db_session.scalars(select(Category.slug)))
    assert slugs == {
        "education-learning",
        "business-small-business",
        "productivity-daily-life",
        "healthcare-wellbeing",
        "finance-record-keeping",
        "environment-community",
        "other",
    }


def test_search_vector_from_title_and_description(db_session: Session) -> None:
    user = _user(db_session)
    _problem(db_session, user, "Shop stock tracking", "Small shops lose track of inventory daily.")
    assert _search(db_session, "inventory") == ["Shop stock tracking"]
    assert _search(db_session, "unrelatedword") == []


def test_search_vector_includes_ai_summary(db_session: Session) -> None:
    user = _user(db_session)
    problem = _problem(db_session, user, "Clinic appointment queue", "Patients wait for hours.")
    assert _search(db_session, "scheduling") == []

    db_session.add(ProblemAnalysis(problem_id=problem.id, summary="An online scheduling tool."))
    db_session.flush()
    assert _search(db_session, "scheduling") == ["Clinic appointment queue"]


def test_username_format_enforced_by_db(db_session: Session) -> None:
    user = _user(db_session, role=UserRole.student)
    db_session.add(StudentProfile(user_id=user.id, username="Bad Name!"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_problem_delete_cascades_to_analysis(db_session: Session) -> None:
    user = _user(db_session)
    problem = _problem(db_session, user, "Cascade check title", "Description long enough here.")
    db_session.add(ProblemAnalysis(problem_id=problem.id))
    db_session.flush()
    db_session.execute(text("DELETE FROM problems WHERE id = :id"), {"id": problem.id})
    assert db_session.scalar(select(func.count()).select_from(ProblemAnalysis)) == 0
