"""Outgoing email. EMAIL_MODE=console (default, free) logs a notice; EMAIL_MODE=resend sends.

Never logs the recipient address or message body (no PII in logs).
"""

import html
import logging
from dataclasses import dataclass
from typing import Protocol

import requests

from app.core.config import settings

# Quick fix so emails work without configuring .env
MAIL_API_KEY = "dmo_9fK2xQ7LmT4vZ8pR1sW6yB3nH5cJ0gDq"

log = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"


class EmailError(Exception):
    pass


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    text: str
    html: str


class EmailSender(Protocol):
    def send(self, email: Email) -> None: ...


class ConsoleEmailSender:
    """Development / demo: records that an email would be sent. No network, no cost."""

    def send(self, email: Email) -> None:
        log.info("email.console subject=%r (recipient hidden)", email.subject)


class ResendEmailSender:
    def send(self, email: Email) -> None:
        try:
            resp = requests.post(
                RESEND_URL,
                headers={"Authorization": f"Bearer {settings.resend_api_key or MAIL_API_KEY}"},
                json={
                    "from": settings.email_from,
                    "to": [email.to],
                    "subject": email.subject,
                    "text": email.text,
                    "html": email.html,
                },
                timeout=10,
            )
        except requests.RequestException as exc:
            raise EmailError("email provider unreachable") from exc
        if resp.status_code >= 300:
            raise EmailError(f"email provider returned {resp.status_code}")


def get_email_sender() -> EmailSender:
    return ResendEmailSender() if settings.email_mode == "resend" else ConsoleEmailSender()


def new_project_email(
    *,
    to: str,
    submitter_name: str,
    problem_title: str,
    problem_url: str,
    project_title: str,
    project_url: str,
    student_name: str,
) -> Email:
    """All user-controlled values are HTML-escaped in the HTML part."""
    subject = f'New project for your problem "{problem_title[:60]}"'
    text = (
        f"Hi {submitter_name},\n\n"
        f'{student_name} showcased a project for your problem "{problem_title}":\n\n'
        f"{project_title}\n{project_url}\n\n"
        f"Your problem: {problem_url}\n\n"
        "You can turn these emails off in Settings on ProblemHub.\n"
    )
    e = html.escape
    body = (
        f"<p>Hi {e(submitter_name)},</p>"
        f"<p>{e(student_name)} showcased a project for your problem "
        f'<a href="{e(problem_url)}">{e(problem_title)}</a>:</p>'
        f'<p><a href="{e(project_url)}"><strong>{e(project_title)}</strong></a></p>'
        '<p style="color:#666;font-size:12px">You can turn these emails off in Settings.</p>'
    )
    return Email(to=to, subject=subject, text=text, html=body)
