"""Background job: email the problem submitter when a project is linked to their problem.

Runs after the response; any failure is logged and never affects the request.
"""

import logging
import uuid
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core.config import settings
from app.models.problem import Problem
from app.models.project import Project
from app.services.email import EmailSender, get_email_sender, new_project_email
from app.tasks.analysis import SessionFactory, _new_session

log = logging.getLogger(__name__)


class ProjectNotifier:
    def __init__(
        self,
        session_factory: SessionFactory = _new_session,
        sender_factory: Callable[[], EmailSender] = get_email_sender,
    ) -> None:
        self.session_factory = session_factory
        self.sender_factory = sender_factory

    def notify_submitter(self, project_id: uuid.UUID) -> None:
        try:
            with self.session_factory() as db:
                project = db.scalar(
                    select(Project)
                    .options(
                        joinedload(Project.student),
                        joinedload(Project.problem).joinedload(Problem.submitter),
                    )
                    .where(Project.id == project_id)
                )
                if project is None:
                    return
                submitter = project.problem.submitter
                if not submitter.email_notifications:
                    log.info("email.skipped_opt_out user_id=%s", submitter.id)
                    return
                site = settings.frontend_origin.rstrip("/")
                email = new_project_email(
                    to=submitter.email,
                    submitter_name=submitter.name,
                    problem_title=project.problem.title,
                    problem_url=f"{site}/problems/{project.problem.slug}",
                    project_title=project.title,
                    project_url=f"{site}/projects/{project.slug}",
                    student_name=project.student.name,
                )
                recipient_id = submitter.id
            self.sender_factory().send(email)
            log.info("email.project_notification_sent user_id=%s", recipient_id)
        except Exception:
            log.exception("email.project_notification_failed project_id=%s", project_id)


def get_project_notifier() -> ProjectNotifier:
    """FastAPI dependency (overridden in tests)."""
    return ProjectNotifier()
