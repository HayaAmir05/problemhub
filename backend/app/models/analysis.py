"""AI-generated analysis — stored separately from the user's original problem text."""

import enum
import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Enum, ForeignKey, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.problem import Problem


class AnalysisStatus(enum.StrEnum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class Complexity(enum.StrEnum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


def _values(e: type[enum.Enum]) -> list[str]:
    return [m.value for m in e]


class ProblemAnalysis(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "problem_analyses"

    problem_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("problems.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[AnalysisStatus] = mapped_column(
        Enum(AnalysisStatus, name="analysis_status", values_callable=_values),
        default=AnalysisStatus.pending,
        server_default=AnalysisStatus.pending.value,
    )
    summary: Mapped[str | None] = mapped_column(Text)
    possible_solutions: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    suggested_tech: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    implementation_approach: Mapped[str | None] = mapped_column(Text)
    complexity: Mapped[Complexity | None] = mapped_column(
        Enum(Complexity, name="complexity_level", values_callable=_values)
    )
    complexity_reason: Mapped[str | None] = mapped_column(Text)
    existing_solutions: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    resources: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    model: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))

    problem: Mapped["Problem"] = relationship(back_populates="analysis")
