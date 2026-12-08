import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.analysis import AnalysisStatus, Complexity
from app.schemas.project import ProjectSummaryOut


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str


def _clean_text(value: object) -> object:
    """Trim; normalise Windows newlines; collapse 3+ blank lines."""
    if isinstance(value, str):
        value = value.replace("\r\n", "\n").strip()
        while "\n\n\n" in value:
            value = value.replace("\n\n\n", "\n\n")
    return value


class ProblemIn(BaseModel):
    """Body for POST /problems and PUT /problems/{slug} (full replacement)."""

    title: str = Field(min_length=10, max_length=150)
    description: str = Field(min_length=30, max_length=5000)
    category: str = Field(max_length=50, description="Category slug, see GET /categories")
    wants_to_buy: bool = False
    estimated_budget: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    budget_currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, v: object) -> object:
        return " ".join(v.split()) if isinstance(v, str) else v

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, v: object) -> object:
        return _clean_text(v)

    @field_validator("budget_currency", mode="before")
    @classmethod
    def _currency(cls, v: object) -> object:
        return v.strip().upper() if isinstance(v, str) else v


class SubmitterOut(BaseModel):
    display_name: str  # NEVER the email


class AnalysisOut(BaseModel):
    """AI-generated analysis (filled in Phase 4). Kept separate from the original problem."""

    model_config = ConfigDict(from_attributes=True)

    status: AnalysisStatus
    summary: str | None = None
    possible_solutions: list[dict[str, Any]] | None = None
    suggested_tech: list[dict[str, Any]] | None = None
    implementation_approach: str | None = None
    complexity: Complexity | None = None
    complexity_reason: str | None = None
    existing_solutions: list[dict[str, Any]] | None = None
    resources: list[dict[str, Any]] | None = None
    error: str | None = None  # our own friendly message (never raw provider output)
    updated_at: datetime


class ProblemOut(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    description: str
    category: CategoryOut
    wants_to_buy: bool
    estimated_budget: Decimal | None
    budget_currency: str
    created_at: datetime
    updated_at: datetime
    submitter: SubmitterOut
    is_hidden: bool
    is_owner: bool = False  # true only when the request carries the owner's token


class ProblemDetailOut(ProblemOut):
    analysis: AnalysisOut | None
    projects: list[ProjectSummaryOut]
    project_count: int


class ProblemListItem(BaseModel):
    slug: str
    title: str
    excerpt: str
    category: CategoryOut
    complexity: Complexity | None
    project_count: int
    wants_to_buy: bool
    created_at: datetime


class MyProblemItem(ProblemListItem):
    analysis_status: AnalysisStatus | None
    is_hidden: bool


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
