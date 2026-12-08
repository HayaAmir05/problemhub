import logging

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Path,
    Request,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.core.rate_limit import PUBLIC_READ_LIMIT, WRITE_LIMIT, limiter, user_or_ip_key
from app.core.security import get_optional_user, require_role
from app.db.session import get_db
from app.models.project import Project
from app.models.user import User, UserRole
from app.schemas.project import ProjectIn, ProjectOut, ProjectSummaryOut
from app.services import problems as problem_service
from app.services import projects as service
from app.tasks.notifications import ProjectNotifier, get_project_notifier

router = APIRouter(tags=["projects"])
log = logging.getLogger(__name__)

SlugPath = Path(max_length=80, pattern=r"^[a-z0-9-]+$")
_NOT_FOUND = HTTPException(status_code=404, detail="Project not found")
_FORBIDDEN = HTTPException(status_code=403, detail="Only the project's owner can do this")


def _load(db: Session, slug: str, viewer: User | None) -> Project:
    project = service.get_project(db, slug, viewer)
    if project is None:
        raise _NOT_FOUND
    return project


@router.post(
    "/problems/{slug}/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED
)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def create_project(
    request: Request,  # required by the rate limiter
    body: ProjectIn,
    background_tasks: BackgroundTasks,
    slug: str = SlugPath,
    user: User = Depends(require_role(UserRole.student)),
    db: Session = Depends(get_db),
    notifier: ProjectNotifier = Depends(get_project_notifier),
) -> ProjectOut:
    """Showcase a project for a problem. Emails the problem's submitter in the background."""
    problem = problem_service.get_problem(db, slug, user)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    if problem.submitter_id == user.id:
        # Guardrail: no showcasing on your own problem (no self-promotion, notification makes sense)
        raise HTTPException(
            status_code=403, detail="You can't showcase a project on your own problem"
        )
    try:
        project = service.create_project(db, problem, user, body)
    except service.ProfileRequiredError:
        raise HTTPException(
            status_code=409, detail="Create your student profile before showcasing a project"
        ) from None
    log.info("project.created slug=%s problem=%s user_id=%s", project.slug, slug, user.id)
    background_tasks.add_task(notifier.notify_submitter, project.id)
    return service.project_out(project, user)


@router.get("/projects/{slug}", response_model=ProjectOut)
@limiter.limit(PUBLIC_READ_LIMIT)
def read_project(
    request: Request,  # required by the rate limiter
    slug: str = SlugPath,
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    return service.project_out(_load(db, slug, viewer), viewer)


@router.put("/projects/{slug}", response_model=ProjectOut)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def update_project(
    request: Request,  # required by the rate limiter
    body: ProjectIn,
    slug: str = SlugPath,
    user: User = Depends(require_role(UserRole.student)),
    db: Session = Depends(get_db),
) -> ProjectOut:
    project = _load(db, slug, user)
    try:
        project = service.update_project(db, project, user, body)
    except problem_service.NotOwnerError:
        raise _FORBIDDEN from None
    return service.project_out(project, user)


@router.delete("/projects/{slug}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def delete_project(
    request: Request,  # required by the rate limiter
    slug: str = SlugPath,
    user: User = Depends(require_role(UserRole.student)),
    db: Session = Depends(get_db),
) -> Response:
    project = _load(db, slug, user)
    try:
        service.delete_project(db, project, user)
    except problem_service.NotOwnerError:
        raise _FORBIDDEN from None
    log.info("project.deleted slug=%s user_id=%s", slug, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/projects", response_model=list[ProjectSummaryOut])
@limiter.limit(PUBLIC_READ_LIMIT)
def my_projects(
    request: Request,  # required by the rate limiter
    user: User = Depends(require_role(UserRole.student)),
    db: Session = Depends(get_db),
) -> list[ProjectSummaryOut]:
    return service.my_projects(db, user)
