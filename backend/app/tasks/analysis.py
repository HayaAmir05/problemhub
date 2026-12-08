"""Background job: run the AI analysis for one problem.

Runs AFTER the HTTP response (FastAPI BackgroundTasks), never in the request path, so a slow or
failing AI can never break problem creation. Kept behind a small class so it can move to a real
queue (Celery/RQ) later without touching the routes.
"""

import logging
import uuid
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.analysis import AnalysisStatus, ProblemAnalysis
from app.models.problem import Problem
from app.services.ai_analysis import AIAnalysisError, AnalysisAI, get_analysis_ai

log = logging.getLogger(__name__)

SessionFactory = Callable[[], AbstractContextManager[Session]]


@contextmanager
def _new_session() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class AnalysisRunner:
    def __init__(
        self,
        session_factory: SessionFactory = _new_session,
        ai_factory: Callable[[], AnalysisAI] = get_analysis_ai,
    ) -> None:
        self.session_factory = session_factory
        self.ai_factory = ai_factory

    def run(self, problem_id: uuid.UUID) -> None:
        try:
            self._run(problem_id)
        except Exception:  # a background job must never crash the worker
            log.exception("ai.analysis_job_crashed problem_id=%s", problem_id)
            try:  # don't leave it stuck in "processing": allow a retry
                self._save_failure(problem_id, "Unexpected error while analysing.")
            except Exception:
                log.exception("ai.analysis_mark_failed_crashed problem_id=%s", problem_id)

    def _run(self, problem_id: uuid.UUID) -> None:
        with self.session_factory() as db:
            # Atomically claim the job: only a `pending` analysis under the attempt limit runs.
            claimed = db.execute(
                update(ProblemAnalysis)
                .where(
                    ProblemAnalysis.problem_id == problem_id,
                    ProblemAnalysis.status == AnalysisStatus.pending,
                    ProblemAnalysis.attempts < settings.ai_max_attempts,
                )
                .values(status=AnalysisStatus.processing, attempts=ProblemAnalysis.attempts + 1)
                .execution_options(synchronize_session=False)
            ).rowcount
            db.commit()
            if claimed != 1:
                self._fail_if_exhausted(db, problem_id)
                return

            problem = db.scalar(
                select(Problem)
                .options(joinedload(Problem.category))
                .where(Problem.id == problem_id)
            )
            if problem is None:
                return
            snapshot = (problem.title, problem.description)
            category = problem.category.name

        # The (slow) AI call happens with no DB session held open.
        try:
            outcome = self.ai_factory().analyze(snapshot[0], snapshot[1], category)
        except AIAnalysisError as exc:
            self._save_failure(problem_id, str(exc))
            return

        with self.session_factory() as db:
            analysis = db.scalar(
                select(ProblemAnalysis)
                .options(joinedload(ProblemAnalysis.problem))
                .where(ProblemAnalysis.problem_id == problem_id)
            )
            if analysis is None:  # problem deleted meanwhile
                return
            if (analysis.problem.title, analysis.problem.description) != snapshot:
                log.info(
                    "ai.analysis_stale problem_id=%s (text edited during analysis)", problem_id
                )
                return  # the edit already queued a fresh run
            r = outcome.result
            analysis.summary = r.summary
            analysis.possible_solutions = [s.model_dump() for s in r.possible_solutions]
            analysis.suggested_tech = [t.model_dump() for t in r.suggested_tech]
            analysis.implementation_approach = r.implementation_approach
            analysis.complexity = r.complexity
            analysis.complexity_reason = r.complexity_reason
            analysis.existing_solutions = [s.model_dump() for s in r.existing_solutions]
            analysis.resources = [x.model_dump() for x in r.resources]
            analysis.model = outcome.model
            analysis.error = None
            analysis.status = AnalysisStatus.completed
            db.commit()  # DB trigger adds the summary to the problem's search_vector
            log.info("ai.analysis_completed problem_id=%s model=%s", problem_id, outcome.model)

    def _save_failure(self, problem_id: uuid.UUID, message: str) -> None:
        with self.session_factory() as db:
            db.execute(
                update(ProblemAnalysis)
                .where(
                    ProblemAnalysis.problem_id == problem_id,
                    ProblemAnalysis.status == AnalysisStatus.processing,
                )
                .values(status=AnalysisStatus.failed, error=message[:500])
                .execution_options(synchronize_session=False)
            )
            db.commit()
        log.warning("ai.analysis_failed problem_id=%s reason=%s", problem_id, message)

    def _fail_if_exhausted(self, db: Session, problem_id: uuid.UUID) -> None:
        db.execute(
            update(ProblemAnalysis)
            .where(
                ProblemAnalysis.problem_id == problem_id,
                ProblemAnalysis.status == AnalysisStatus.pending,
                ProblemAnalysis.attempts >= settings.ai_max_attempts,
            )
            .values(status=AnalysisStatus.failed, error="Maximum number of attempts reached.")
            .execution_options(synchronize_session=False)
        )
        db.commit()


def get_analysis_runner() -> AnalysisRunner:
    """FastAPI dependency (overridden in tests)."""
    return AnalysisRunner()
