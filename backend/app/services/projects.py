"""Project showcase business logic."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.problem import Problem
from app.models.project import Project
from app.models.user import User
from app.schemas.project import (
    ProblemRef,
    ProjectIn,
    ProjectOut,
    ProjectSummaryOut,
    StudentSummary,
)
from app.services.problems import NotOwnerError, _excerpt
from app.services.slugs import unique_slug


class ProfileRequiredError(Exception):
    """Students need a public profile (username) before showcasing."""


def _apply(project: Project, data: ProjectIn) -> None:
    project.title = data.title
    project.description = data.description
    project.technologies = data.technologies
    project.github_url = data.github_url
    project.demo_url = data.demo_url
    project.other_links = [link.model_dump() for link in data.other_links]
    project.media_urls = data.media_urls


def create_project(db: Session, problem: Problem, student: User, data: ProjectIn) -> Project:
    if student.student_profile is None:
        raise ProfileRequiredError
    project = Project(
        problem_id=problem.id,
        student_id=student.id,
        slug=unique_slug(
            data.title,
            exists=lambda s: db.scalar(select(Project.id).where(Project.slug == s)) is not None,
            fallback="project",
        ),
    )
    _apply(project, data)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(db: Session, project: Project, user: User, data: ProjectIn) -> Project:
    if project.student_id != user.id:
        raise NotOwnerError
    _apply(project, data)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project, user: User) -> None:
    if project.student_id != user.id:
        raise NotOwnerError
    db.delete(project)
    db.commit()


def _visible_query():
    """Projects whose project AND parent problem are visible."""
    return (
        select(Project)
        .join(Project.problem)
        .options(
            joinedload(Project.problem),
            joinedload(Project.student).joinedload(User.student_profile),
        )
        .where(Project.is_hidden.is_(False), Problem.is_hidden.is_(False))
    )


def get_project(db: Session, slug: str, viewer: User | None = None) -> Project | None:
    project = db.scalar(
        select(Project)
        .options(
            joinedload(Project.problem),
            joinedload(Project.student).joinedload(User.student_profile),
        )
        .where(Project.slug == slug)
    )
    if project is None:
        return None
    hidden = project.is_hidden or project.problem.is_hidden
    if hidden and (viewer is None or viewer.id != project.student_id):
        return None
    return project


def _student(project: Project) -> StudentSummary:
    user = project.student
    profile = user.student_profile
    return StudentSummary(
        username=profile.username if profile else "",
        name=user.name,
        avatar_url=user.avatar_url,
    )


def project_out(project: Project, viewer: User | None) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        slug=project.slug,
        title=project.title,
        description=project.description,
        technologies=project.technologies,
        github_url=project.github_url,
        demo_url=project.demo_url,
        other_links=project.other_links,
        media_urls=project.media_urls,
        created_at=project.created_at,
        updated_at=project.updated_at,
        student=_student(project),
        problem=ProblemRef(slug=project.problem.slug, title=project.problem.title),
        is_owner=viewer is not None and viewer.id == project.student_id,
    )


def project_summary(project: Project) -> ProjectSummaryOut:
    return ProjectSummaryOut(
        slug=project.slug,
        title=project.title,
        excerpt=_excerpt(project.description),
        technologies=project.technologies[:6],
        student=_student(project),
        problem=ProblemRef(slug=project.problem.slug, title=project.problem.title),
        created_at=project.created_at,
    )


def projects_for_problem(db: Session, problem_id: uuid.UUID) -> list[ProjectSummaryOut]:
    rows = db.scalars(
        _visible_query().where(Project.problem_id == problem_id).order_by(Project.created_at.desc())
    ).unique()
    return [project_summary(p) for p in rows]


def projects_for_student(db: Session, student_id: uuid.UUID) -> list[ProjectSummaryOut]:
    rows = db.scalars(
        _visible_query().where(Project.student_id == student_id).order_by(Project.created_at.desc())
    ).unique()
    return [project_summary(p) for p in rows]


def my_projects(db: Session, user: User) -> list[ProjectSummaryOut]:
    """Owner view: includes their hidden projects."""
    rows = db.scalars(
        select(Project)
        .options(
            joinedload(Project.problem),
            joinedload(Project.student).joinedload(User.student_profile),
        )
        .where(Project.student_id == user.id)
        .order_by(Project.created_at.desc())
    ).unique()
    return [project_summary(p) for p in rows]
