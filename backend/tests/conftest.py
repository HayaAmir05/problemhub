"""Test setup: a real PostgreSQL test database, migrated with Alembic, one rolled-back
transaction per test so tests never see each other's data.

Set TEST_DATABASE_URL (compose `backend-test` service and CI do this).
"""

import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://problemhub:change_me@localhost:5432/problemhub_test",
)
# Must be set before app modules are imported. Tests always use mock Google tokens.
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["ENVIRONMENT"] = "test"
os.environ["AUTH_MODE"] = "mock"
os.environ["JWT_SECRET"] = "test-jwt-secret-for-pytest-only-0123456789abcdef"
os.environ["MOCK_GOOGLE_SECRET"] = "test-mock-google-secret-for-pytest-0123456789"
os.environ["GOOGLE_CLIENT_ID"] = "test-client-id.apps.googleusercontent.com"
os.environ["AI_MODE"] = "mock"  # tests never call the real Anthropic API
os.environ["ANTHROPIC_API_KEY"] = ""

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.rate_limit import limiter  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402
from app.services.ai_analysis import MockAnalysisAI  # noqa: E402
from app.tasks.analysis import AnalysisRunner, get_analysis_runner  # noqa: E402
from app.tasks.notifications import ProjectNotifier, get_project_notifier  # noqa: E402

ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"


def _ensure_database_exists(url: str) -> None:
    parsed = make_url(url)
    db_name = parsed.database or ""
    if not re.fullmatch(r"[a-z0-9_]+", db_name):
        raise ValueError(f"unsafe test database name: {db_name!r}")
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": db_name}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    _ensure_database_exists(TEST_DB_URL)
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["configure_logger"] = False
    command.downgrade(cfg, "base")  # clean slate, also exercises the downgrade path
    command.upgrade(cfg, "head")
    eng = create_engine(TEST_DB_URL)
    yield eng
    eng.dispose()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    connection = engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


class AIHolder:
    """Which fake AI the background analysis job uses in this test (default: MockAnalysisAI)."""

    def __init__(self) -> None:
        self.ai: object = MockAnalysisAI()


@pytest.fixture
def ai(db_session: Session) -> AIHolder:
    return AIHolder()


class Outbox:
    """Fake email sender: collects emails instead of sending them."""

    def __init__(self) -> None:
        self.sent: list = []
        self.fail = False

    def send(self, email) -> None:
        if self.fail:
            raise RuntimeError("smtp down")
        self.sent.append(email)


@pytest.fixture
def outbox() -> Outbox:
    return Outbox()


@pytest.fixture
def client(db_session: Session, ai: AIHolder, outbox: Outbox) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db_session

    # Background jobs must use the test transaction and never call the real Anthropic API.
    @contextmanager
    def test_session() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_analysis_runner] = lambda: AnalysisRunner(
        session_factory=test_session, ai_factory=lambda: ai.ai
    )
    app.dependency_overrides[get_project_notifier] = lambda: ProjectNotifier(
        session_factory=test_session, sender_factory=lambda: outbox
    )
    limiter.reset()  # rate-limit counters must not leak between tests
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db_session: Session):
    """Create a user directly in the DB: make_user(role=UserRole.student)."""
    counter = {"n": 0}

    def _make(role: UserRole | None = None, name: str = "Test User") -> User:
        counter["n"] += 1
        n = counter["n"]
        user = User(google_sub=f"sub-{n}", email=f"user{n}@example.com", name=name, role=role)
        db_session.add(user)
        db_session.flush()
        return user

    return _make


def auth_header(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user)}"}
