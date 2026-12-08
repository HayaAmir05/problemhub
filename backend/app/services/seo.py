"""Data for the frontend's sitemap.xml: public (non-hidden) URLs only."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.problem import Problem
from app.models.project import Project
from app.models.user import StudentProfile
from app.schemas.seo import SitemapData, SitemapEntry, SitemapStudent

# A single sitemap file may hold at most 50,000 URLs (sitemaps.org). Newest first.
MAX_PER_TYPE = 15_000


def sitemap_data(db: Session) -> SitemapData:
    problems = db.execute(
        select(Problem.slug, Problem.updated_at)
        .where(Problem.is_hidden.is_(False))
        .order_by(Problem.updated_at.desc())
        .limit(MAX_PER_TYPE)
    ).all()
    projects = db.execute(
        select(Project.slug, Project.updated_at)
        .join(Problem, Project.problem_id == Problem.id)
        .where(Project.is_hidden.is_(False), Problem.is_hidden.is_(False))
        .order_by(Project.updated_at.desc())
        .limit(MAX_PER_TYPE)
    ).all()
    students = db.execute(
        select(StudentProfile.username, StudentProfile.updated_at)
        .order_by(StudentProfile.updated_at.desc())
        .limit(MAX_PER_TYPE)
    ).all()
    return SitemapData(
        problems=[SitemapEntry(slug=s, updated_at=u) for s, u in problems],
        projects=[SitemapEntry(slug=s, updated_at=u) for s, u in projects],
        students=[SitemapStudent(username=n, updated_at=u) for n, u in students],
    )
