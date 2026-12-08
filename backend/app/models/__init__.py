"""Import every model here so Alembic and relationships can see them."""

from app.models.analysis import AnalysisStatus, Complexity, ProblemAnalysis
from app.models.category import Category
from app.models.problem import Problem
from app.models.project import Project
from app.models.user import StudentProfile, User, UserRole

__all__ = [
    "AnalysisStatus",
    "Category",
    "Complexity",
    "Problem",
    "ProblemAnalysis",
    "Project",
    "StudentProfile",
    "User",
    "UserRole",
]
