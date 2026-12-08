import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, Numeric, SmallInteger, Text, text
from sqlalchemy.dialects.postgresql import TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.analysis import ProblemAnalysis
    from app.models.category import Category
    from app.models.project import Project
    from app.models.user import User


class Problem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "problems"
    __table_args__ = (
        Index("ix_problems_search_vector", "search_vector", postgresql_using="gin"),
        Index("ix_problems_category_id", "category_id"),
        Index("ix_problems_created_at", text("created_at DESC")),
        Index("ix_problems_submitter_id", "submitter_id"),
    )

    submitter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    category_id: Mapped[int] = mapped_column(SmallInteger, ForeignKey("categories.id"))
    title: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str] = mapped_column(Text)
    wants_to_buy: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    estimated_budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    budget_currency: Mapped[str] = mapped_column(Text, default="USD", server_default="USD")
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    # Maintained by DB trigger (see first migration): title A, description B, AI summary C.
    search_vector: Mapped[str | None] = mapped_column(TSVECTOR)

    submitter: Mapped["User"] = relationship(back_populates="problems")
    category: Mapped["Category"] = relationship(back_populates="problems")
    analysis: Mapped["ProblemAnalysis | None"] = relationship(
        back_populates="problem", cascade="all, delete-orphan", uselist=False
    )
    projects: Mapped[list["Project"]] = relationship(
        back_populates="problem", cascade="all, delete-orphan"
    )
