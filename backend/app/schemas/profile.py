from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, field_validator

from app.schemas.common import GithubUrlStr, HttpUrlStr, clean_tags, optional_text
from app.schemas.project import ProjectSummaryOut

USERNAME_PATTERN = r"^[a-z0-9_]{3,30}$"

# Names that could be confused with the site itself or future routes.
RESERVED_USERNAMES = frozenset(
    {
        "admin",
        "administrator",
        "root",
        "support",
        "help",
        "api",
        "problemhub",
        "me",
        "settings",
        "dashboard",
        "login",
        "logout",
        "new",
        "edit",
        "null",
        "undefined",
        "system",
        "moderator",
    }
)


class ProfileUpdate(BaseModel):
    """Body of PUT /me/profile (create or update the student's profile)."""

    name: str = Field(min_length=1, max_length=100)
    username: str = Field(pattern=USERNAME_PATTERN)
    bio: optional_text(280) = None  # type: ignore[valid-type]
    university: optional_text(150) = None  # type: ignore[valid-type]
    degree: optional_text(150) = None  # type: ignore[valid-type]
    skills: Annotated[list[str], AfterValidator(clean_tags(max_items=20, max_len=40))] = Field(
        default_factory=list, max_length=50
    )
    github_url: GithubUrlStr = None
    portfolio_url: HttpUrlStr = None

    @field_validator("name", mode="before")
    @classmethod
    def _trim_name(cls, v: object) -> object:
        return " ".join(v.split()) if isinstance(v, str) else v

    @field_validator("username", mode="before")
    @classmethod
    def _normalise_username(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("username")
    @classmethod
    def _not_reserved(cls, v: str) -> str:
        if v in RESERVED_USERNAMES:
            raise ValueError("This username is reserved")
        return v


class SettingsUpdate(BaseModel):
    email_notifications: bool


class PublicStudentProfile(BaseModel):
    """GET /students/{username} — public data only. NO email, NO internal ids."""

    username: str
    name: str
    avatar_url: str | None
    bio: str | None
    university: str | None
    degree: str | None
    skills: list[str]
    github_url: str | None
    portfolio_url: str | None
    member_since: datetime
    projects: list[ProjectSummaryOut] = []
