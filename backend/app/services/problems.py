"""Problem business logic: create / read / update / delete / list. Routers stay thin."""

import uuid

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.analysis import AnalysisStatus, Complexity, ProblemAnalysis
from app.models.category import Category
from app.models.problem import Problem
from app.models.project import Project
from app.models.user import User, UserRole
from app.schemas.problem import (
    AnalysisOut,
    CategoryOut,
    MyProblemItem,
    Page,
    ProblemDetailOut,
    ProblemIn,
    ProblemListItem,
    ProblemOut,
    SubmitterOut,
)
from app.services.slugs import unique_slug

EXCERPT_LENGTH = 200


class UnknownCategoryError(Exception):
    pass


class NotOwnerError(Exception):
    pass


# ----------------------------------------------------------------------------- helpers


def list_categories(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.id)))


def _category(db: Session, slug: str) -> Category:
    category = db.scalar(select(Category).where(Category.slug == slug))
    if category is None:
        raise UnknownCategoryError
    return category


def _excerpt(text: str) -> str:
    flat = " ".join(text.split())
    if len(flat) <= EXCERPT_LENGTH:
        return flat
    return flat[:EXCERPT_LENGTH].rsplit(" ", 1)[0] + "…"


def _project_count(db: Session, problem_id: uuid.UUID) -> int:
    stmt = (
        select(func.count())
        .select_from(Project)
        .where(Project.problem_id == problem_id, Project.is_hidden.is_(False))
    )
    return db.scalar(stmt) or 0


def _to_out(problem: Problem, viewer: User | None) -> dict:
    return {
        "id": problem.id,
        "slug": problem.slug,
        "title": problem.title,
        "description": problem.description,
        "category": CategoryOut.model_validate(problem.category),
        "wants_to_buy": problem.wants_to_buy,
        "estimated_budget": problem.estimated_budget,
        "budget_currency": problem.budget_currency,
        "created_at": problem.created_at,
        "updated_at": problem.updated_at,
        "submitter": SubmitterOut(display_name=problem.submitter.name),
        "is_hidden": problem.is_hidden,
        "is_owner": viewer is not None and viewer.id == problem.submitter_id,
    }


def _apply(problem: Problem, data: ProblemIn, category: Category) -> None:
    problem.title = data.title
    problem.description = data.description
    problem.category_id = category.id
    problem.wants_to_buy = data.wants_to_buy
    # A budget only makes sense if the submitter would buy a solution.
    problem.estimated_budget = data.estimated_budget if data.wants_to_buy else None
    problem.budget_currency = data.budget_currency


# ----------------------------------------------------------------------------- commands


def create_problem(db: Session, submitter: User, data: ProblemIn) -> Problem:
    category = _category(db, data.category)
    problem = Problem(
        submitter_id=submitter.id,
        slug=unique_slug(
            data.title,
            exists=lambda s: db.scalar(select(Problem.id).where(Problem.slug == s)) is not None,
            fallback="problem",
        ),
    )
    _apply(problem, data, category)
    # AI analysis row starts as `pending`; the background job (Phase 4) fills it in.
    problem.analysis = ProblemAnalysis(status=AnalysisStatus.pending)
    db.add(problem)
    db.commit()
    db.refresh(problem)
    return problem


def update_problem(db: Session, problem: Problem, user: User, data: ProblemIn) -> bool:
    """Returns True if the AI analysis must be re-run (title or description changed)."""
    if problem.submitter_id != user.id:
        raise NotOwnerError
    category = _category(db, data.category)
    text_changed = problem.title != data.title or problem.description != data.description
    _apply(problem, data, category)
    if text_changed:
        # New problem version -> new analysis budget (spec: one analysis per problem version).
        analysis = problem.analysis or ProblemAnalysis(problem_id=problem.id)
        analysis.status = AnalysisStatus.pending
        analysis.error = None
        analysis.attempts = 0
        problem.analysis = analysis
    db.commit()
    db.refresh(problem)
    return text_changed


class RetryNotAllowedError(Exception):
    pass


def retry_analysis(db: Session, problem: Problem, user: User, max_attempts: int) -> None:
    """Owner or any student may retry a *failed* analysis, within the attempt limit."""
    is_owner = problem.submitter_id == user.id
    if not is_owner and user.role != UserRole.student:
        raise NotOwnerError
    analysis = problem.analysis
    if analysis is None or analysis.status != AnalysisStatus.failed:
        raise RetryNotAllowedError("Only a failed analysis can be retried.")
    if analysis.attempts >= max_attempts:
        raise RetryNotAllowedError("The retry limit for this problem has been reached.")
    analysis.status = AnalysisStatus.pending
    analysis.error = None
    db.commit()


def delete_problem(db: Session, problem: Problem, user: User) -> None:
    if problem.submitter_id != user.id:
        raise NotOwnerError
    db.delete(problem)  # analysis + projects cascade (FK ON DELETE CASCADE)
    db.commit()


# ----------------------------------------------------------------------------- queries


def get_problem(db: Session, slug: str, viewer: User | None = None) -> Problem | None:
    """Hidden problems are only visible to their owner."""
    problem = db.scalar(
        select(Problem)
        .options(
            joinedload(Problem.category),
            joinedload(Problem.submitter),
            joinedload(Problem.analysis),
        )
        .where(Problem.slug == slug)
    )
    if problem is None:
        return None
    if problem.is_hidden and (viewer is None or viewer.id != problem.submitter_id):
        return None
    return problem


def problem_out(problem: Problem, viewer: User | None) -> ProblemOut:
    return ProblemOut(**_to_out(problem, viewer))


def _projects_for(db: Session, problem_id: uuid.UUID):
    from app.services.projects import projects_for_problem  # local import avoids a cycle

    return projects_for_problem(db, problem_id)


def problem_detail(db: Session, problem: Problem, viewer: User | None) -> ProblemDetailOut:
    return ProblemDetailOut(
        **_to_out(problem, viewer),
        analysis=AnalysisOut.model_validate(problem.analysis) if problem.analysis else None,
        projects=_projects_for(db, problem.id),
        project_count=_project_count(db, problem.id),
    )


def _project_count_expr():
    return (
        select(func.count())
        .select_from(Project)
        .where(Project.problem_id == Problem.id, Project.is_hidden.is_(False))
        .correlate(Problem)
        .scalar_subquery()
    )


def _list_query() -> Select:
    return select(Problem, _project_count_expr().label("project_count")).options(
        joinedload(Problem.category), joinedload(Problem.analysis)
    )


def list_problems(
    db: Session,
    *,
    page: int,
    page_size: int,
    category: str | None = None,
    q: str | None = None,
    complexity: Complexity | None = None,
    sort: str | None = None,
) -> Page[ProblemListItem]:
    """Public search/list.

    `q` uses PostgreSQL full-text search (`websearch_to_tsquery`, so quotes, OR and -minus work)
    over title (A), description (B) and AI summary (C), ranked with `ts_rank`. The query is a
    bound parameter - never string-built SQL.
    """
    filters = [Problem.is_hidden.is_(False)]
    if category:
        filters.append(Problem.category.has(Category.slug == category))
    if complexity:
        filters.append(Problem.analysis.has(ProblemAnalysis.complexity == complexity))
    tsquery = None
    if q and q.strip():
        tsquery = func.websearch_to_tsquery("english", q.strip())
        filters.append(Problem.search_vector.op("@@")(tsquery))

    sort = sort or ("relevance" if tsquery is not None else "newest")
    if sort == "projects":
        order = [_project_count_expr().desc(), Problem.created_at.desc()]
    elif sort == "relevance" and tsquery is not None:
        order = [func.ts_rank(Problem.search_vector, tsquery).desc(), Problem.created_at.desc()]
    else:
        order = [Problem.created_at.desc()]

    total = db.scalar(select(func.count()).select_from(Problem).where(*filters)) or 0
    rows = db.execute(
        _list_query()
        .where(*filters)
        .order_by(*order, Problem.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        ProblemListItem(
            slug=p.slug,
            title=p.title,
            excerpt=_excerpt(p.description),
            category=CategoryOut.model_validate(p.category),
            complexity=p.analysis.complexity if p.analysis else None,
            project_count=count,
            wants_to_buy=p.wants_to_buy,
            created_at=p.created_at,
        )
        for p, count in rows
    ]
    return Page[ProblemListItem](items=items, total=total, page=page, page_size=page_size)


def list_my_problems(db: Session, user: User) -> list[MyProblemItem]:
    rows = db.execute(
        _list_query().where(Problem.submitter_id == user.id).order_by(Problem.created_at.desc())
    ).all()
    return [
        MyProblemItem(
            slug=p.slug,
            title=p.title,
            excerpt=_excerpt(p.description),
            category=CategoryOut.model_validate(p.category),
            complexity=p.analysis.complexity if p.analysis else None,
            project_count=count,
            wants_to_buy=p.wants_to_buy,
            created_at=p.created_at,
            analysis_status=p.analysis.status if p.analysis else None,
            is_hidden=p.is_hidden,
        )
        for p, count in rows
    ]


def count_problems_with_title(db: Session, title: str) -> int:
    """How many problems already use this title (duplicate warning in the form)."""
    query = select(func.count()).select_from(Problem).where(Problem.title == title)
    return db.execute(query).scalar_one()  # bound parameter, never string-built SQL
