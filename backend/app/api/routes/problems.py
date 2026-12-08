import logging
from typing import Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import (
    ANALYSIS_RETRY_LIMIT,
    PUBLIC_READ_LIMIT,
    WRITE_LIMIT,
    limiter,
    user_or_ip_key,
)
from app.core.security import get_current_user, get_optional_user, require_role
from app.db.session import get_db
from app.models.analysis import Complexity
from app.models.problem import Problem
from app.models.user import User, UserRole
from app.schemas.problem import (
    AnalysisOut,
    MyProblemItem,
    Page,
    ProblemDetailOut,
    ProblemIn,
    ProblemListItem,
)
from app.services import problems as service
from app.tasks.analysis import AnalysisRunner, get_analysis_runner

router = APIRouter(tags=["problems"])
log = logging.getLogger(__name__)

SlugPath = Path(max_length=80, pattern=r"^[a-z0-9-]+$")

_NOT_FOUND = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")
_FORBIDDEN = HTTPException(
    status_code=status.HTTP_403_FORBIDDEN, detail="Only the problem's owner can do this"
)
_BAD_CATEGORY = HTTPException(status_code=422, detail="Unknown category")

# Any user with a role may post problems (students face real problems too).
# Ownership checks still apply to edit/delete. See docs/DECISIONS.md.
PROBLEM_POSTERS = (UserRole.submitter, UserRole.student)


def _load(db: Session, slug: str, viewer: User | None) -> Problem:
    problem = service.get_problem(db, slug, viewer)
    if problem is None:
        raise _NOT_FOUND
    return problem


@router.get("/problems", response_model=Page[ProblemListItem])
@limiter.limit(PUBLIC_READ_LIMIT)
def list_problems(
    request: Request,  # required by the rate limiter
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(12, ge=1, le=50),
    category: str | None = Query(None, max_length=50),
    q: str | None = Query(None, max_length=200, description="Keywords (full-text search)"),
    complexity: Complexity | None = Query(None),
    sort: Literal["newest", "projects", "relevance"] | None = Query(
        None, description="Default: relevance when q is given, else newest"
    ),
    db: Session = Depends(get_db),
) -> Page[ProblemListItem]:
    return service.list_problems(
        db,
        page=page,
        page_size=page_size,
        category=category,
        q=q,
        complexity=complexity,
        sort=sort,
    )


@router.post("/problems", response_model=ProblemDetailOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def create_problem(
    request: Request,  # required by the rate limiter
    body: ProblemIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(require_role(*PROBLEM_POSTERS)),
    db: Session = Depends(get_db),
    runner: AnalysisRunner = Depends(get_analysis_runner),
) -> ProblemDetailOut:
    """Create a problem. The AI analysis runs in the background after the response is sent."""
    try:
        problem = service.create_problem(db, user, body)
    except service.UnknownCategoryError:
        raise _BAD_CATEGORY from None
    log.info("problem.created slug=%s user_id=%s", problem.slug, user.id)
    background_tasks.add_task(runner.run, problem.id)
    return service.problem_detail(db, problem, user)


@router.get("/problems/{slug}", response_model=ProblemDetailOut)
@limiter.limit(PUBLIC_READ_LIMIT)
def read_problem(
    request: Request,  # required by the rate limiter
    slug: str = SlugPath,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ProblemDetailOut:
    """Public detail: original problem + AI analysis + projects. `is_owner` needs a token."""
    return service.problem_detail(db, _load(db, slug, viewer), viewer)


@router.put("/problems/{slug}", response_model=ProblemDetailOut)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def update_problem(
    request: Request,  # required by the rate limiter
    body: ProblemIn,
    background_tasks: BackgroundTasks,
    slug: str = SlugPath,
    user: User = Depends(require_role(*PROBLEM_POSTERS)),
    db: Session = Depends(get_db),
    runner: AnalysisRunner = Depends(get_analysis_runner),
) -> ProblemDetailOut:
    problem = _load(db, slug, user)
    try:
        rerun_analysis = service.update_problem(db, problem, user, body)
    except service.NotOwnerError:
        raise _FORBIDDEN from None
    except service.UnknownCategoryError:
        raise _BAD_CATEGORY from None
    if rerun_analysis:
        log.info("problem.text_changed slug=%s -> analysis re-queued", problem.slug)
        background_tasks.add_task(runner.run, problem.id)
    return service.problem_detail(db, problem, user)


@router.get("/problems/{slug}/analysis", response_model=AnalysisOut)
@limiter.limit(PUBLIC_READ_LIMIT)
def read_analysis(
    request: Request,  # required by the rate limiter
    slug: str = SlugPath,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> AnalysisOut:
    """Status + content of the AI analysis. The frontend polls this while it is pending."""
    problem = _load(db, slug, viewer)
    if problem.analysis is None:
        raise HTTPException(status_code=404, detail="No analysis for this problem")
    return AnalysisOut.model_validate(problem.analysis)


@router.post("/problems/{slug}/analysis/retry", response_model=AnalysisOut)
@limiter.limit(ANALYSIS_RETRY_LIMIT, key_func=user_or_ip_key)
def retry_analysis(
    request: Request,  # required by the rate limiter
    background_tasks: BackgroundTasks,
    slug: str = SlugPath,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    runner: AnalysisRunner = Depends(get_analysis_runner),
) -> AnalysisOut:
    """Re-run a failed analysis. Owner or any student; 3 per hour per user."""
    problem = _load(db, slug, user)
    try:
        service.retry_analysis(db, problem, user, settings.ai_max_attempts)
    except service.NotOwnerError:
        raise HTTPException(
            status_code=403, detail="Only the owner or a student can retry the analysis"
        ) from None
    except service.RetryNotAllowedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    log.info("ai.analysis_retry slug=%s user_id=%s", slug, user.id)
    background_tasks.add_task(runner.run, problem.id)
    db.refresh(problem.analysis)
    return AnalysisOut.model_validate(problem.analysis)


@router.delete("/problems/{slug}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def delete_problem(
    request: Request,  # required by the rate limiter
    slug: str = SlugPath,
    user: User = Depends(require_role(*PROBLEM_POSTERS)),
    db: Session = Depends(get_db),
) -> Response:
    problem = _load(db, slug, user)
    try:
        service.delete_problem(db, problem, user)
    except service.NotOwnerError:
        raise _FORBIDDEN from None
    log.info("problem.deleted slug=%s user_id=%s", slug, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/problems", response_model=list[MyProblemItem])
@limiter.limit(PUBLIC_READ_LIMIT)
def my_problems(
    request: Request,  # required by the rate limiter
    user: User = Depends(require_role(*PROBLEM_POSTERS)),
    db: Session = Depends(get_db),
) -> list[MyProblemItem]:
    """The submitter's own problems (incl. hidden) with analysis status and project counts."""
    return service.list_my_problems(db, user)
