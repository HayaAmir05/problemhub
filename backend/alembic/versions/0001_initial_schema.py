"""initial schema: all tables, seed categories, search_vector triggers

Revision ID: 0001
Revises:
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = pg.UUID(as_uuid=True)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def _uuid_pk() -> sa.Column:
    return sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False)


CATEGORIES = [
    (1, "education-learning", "Education and Learning"),
    (2, "business-small-business", "Business and Small Businesses"),
    (3, "productivity-daily-life", "Productivity and Daily Life"),
    (4, "healthcare-wellbeing", "Healthcare and Wellbeing"),
    (5, "finance-record-keeping", "Finance and Record Keeping"),
    (6, "environment-community", "Environment and Community"),
    (7, "other", "Other"),
]


def upgrade() -> None:
    # ---------- users ----------
    op.create_table(
        "users",
        _uuid_pk(),
        sa.Column("google_sub", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("avatar_url", sa.Text(), nullable=True),
        sa.Column("role", sa.Enum("submitter", "student", name="user_role"), nullable=True),
        sa.Column(
            "email_notifications", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("google_sub", name="uq_users_google_sub"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    # ---------- student_profiles ----------
    op.create_table(
        "student_profiles",
        sa.Column("user_id", UUID, nullable=False),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("university", sa.Text(), nullable=True),
        sa.Column("degree", sa.Text(), nullable=True),
        sa.Column("skills", pg.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("github_url", sa.Text(), nullable=True),
        sa.Column("portfolio_url", sa.Text(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "username ~ '^[a-z0-9_]{3,30}$'", name="ck_student_profiles_username_format"
        ),
        sa.CheckConstraint("char_length(bio) <= 280", name="ck_student_profiles_bio_length"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE", name="fk_student_profiles_user_id_users"
        ),
        sa.PrimaryKeyConstraint("user_id", name="pk_student_profiles"),
        sa.UniqueConstraint("username", name="uq_student_profiles_username"),
    )

    # ---------- categories (+ seed) ----------
    categories = op.create_table(
        "categories",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_categories"),
        sa.UniqueConstraint("slug", name="uq_categories_slug"),
    )
    op.bulk_insert(categories, [{"id": i, "slug": s, "name": n} for i, s, n in CATEGORIES])

    # ---------- problems ----------
    op.create_table(
        "problems",
        _uuid_pk(),
        sa.Column("submitter_id", UUID, nullable=False),
        sa.Column("category_id", sa.SmallInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("wants_to_buy", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("estimated_budget", sa.Numeric(12, 2), nullable=True),
        sa.Column("budget_currency", sa.Text(), server_default="USD", nullable=False),
        sa.Column("is_hidden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("search_vector", pg.TSVECTOR(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["submitter_id"], ["users.id"], name="fk_problems_submitter_id_users"
        ),
        sa.ForeignKeyConstraint(
            ["category_id"], ["categories.id"], name="fk_problems_category_id_categories"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_problems"),
        sa.UniqueConstraint("slug", name="uq_problems_slug"),
    )
    op.create_index(
        "ix_problems_search_vector", "problems", ["search_vector"], postgresql_using="gin"
    )
    op.create_index("ix_problems_category_id", "problems", ["category_id"])
    op.create_index("ix_problems_created_at", "problems", [sa.text("created_at DESC")])
    op.create_index("ix_problems_submitter_id", "problems", ["submitter_id"])

    # ---------- problem_analyses ----------
    op.create_table(
        "problem_analyses",
        _uuid_pk(),
        sa.Column("problem_id", UUID, nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "processing", "completed", "failed", name="analysis_status"),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("possible_solutions", pg.JSONB(), nullable=True),
        sa.Column("suggested_tech", pg.JSONB(), nullable=True),
        sa.Column("implementation_approach", sa.Text(), nullable=True),
        sa.Column(
            "complexity", sa.Enum("easy", "medium", "hard", name="complexity_level"), nullable=True
        ),
        sa.Column("complexity_reason", sa.Text(), nullable=True),
        sa.Column("existing_solutions", pg.JSONB(), nullable=True),
        sa.Column("resources", pg.JSONB(), nullable=True),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["problem_id"],
            ["problems.id"],
            ondelete="CASCADE",
            name="fk_problem_analyses_problem_id_problems",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_problem_analyses"),
        sa.UniqueConstraint("problem_id", name="uq_problem_analyses_problem_id"),
    )

    # ---------- projects ----------
    op.create_table(
        "projects",
        _uuid_pk(),
        sa.Column("problem_id", UUID, nullable=False),
        sa.Column("student_id", UUID, nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "technologies", pg.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False
        ),
        sa.Column("github_url", sa.Text(), nullable=True),
        sa.Column("demo_url", sa.Text(), nullable=True),
        sa.Column("other_links", pg.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column(
            "media_urls", pg.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False
        ),
        sa.Column("is_hidden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["problem_id"],
            ["problems.id"],
            ondelete="CASCADE",
            name="fk_projects_problem_id_problems",
        ),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], name="fk_projects_student_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_projects"),
        sa.UniqueConstraint("slug", name="uq_projects_slug"),
    )
    op.create_index("ix_projects_problem_id", "projects", ["problem_id"])
    op.create_index("ix_projects_student_id", "projects", ["student_id"])

    # ---------- full-text search triggers ----------
    # problems.search_vector = title (A) + description (B) + AI summary (C).
    op.execute(
        """
        CREATE FUNCTION problems_search_vector_update() RETURNS trigger AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('english', coalesce(NEW.title, '')), 'A') ||
                setweight(to_tsvector('english', coalesce(NEW.description, '')), 'B') ||
                setweight(to_tsvector('english', coalesce(
                    (SELECT summary FROM problem_analyses WHERE problem_id = NEW.id), '')), 'C');
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER problems_search_vector_trg
        BEFORE INSERT OR UPDATE OF title, description ON problems
        FOR EACH ROW EXECUTE FUNCTION problems_search_vector_update();
        """
    )
    # When the AI summary arrives/changes, touch the problem so its trigger recomputes.
    op.execute(
        """
        CREATE FUNCTION analysis_summary_refresh_search() RETURNS trigger AS $$
        BEGIN
            UPDATE problems SET title = title WHERE id = NEW.problem_id;
            RETURN NULL;
        END
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER analysis_summary_refresh_search_trg
        AFTER INSERT OR UPDATE OF summary ON problem_analyses
        FOR EACH ROW EXECUTE FUNCTION analysis_summary_refresh_search();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS analysis_summary_refresh_search_trg ON problem_analyses")
    op.execute("DROP FUNCTION IF EXISTS analysis_summary_refresh_search()")
    op.execute("DROP TRIGGER IF EXISTS problems_search_vector_trg ON problems")
    op.execute("DROP FUNCTION IF EXISTS problems_search_vector_update()")
    op.drop_table("projects")
    op.drop_table("problem_analyses")
    op.drop_table("problems")
    op.drop_table("categories")
    op.drop_table("student_profiles")
    op.drop_table("users")
    for enum_name in ("complexity_level", "analysis_status", "user_role"):
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
