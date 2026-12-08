import uuid
from datetime import datetime
from typing import Annotated
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, Field, field_validator

from app.schemas.common import GithubUrlStr, HttpUrlStr, clean_tags, validate_http_url


def _https_image(url: str) -> str:
    url = url.strip()
    validate_http_url(url)
    if urlparse(url).scheme != "https":
        raise ValueError("Image URLs must use https")
    return url


class OtherLink(BaseModel):
    label: str = Field(min_length=1, max_length=50)
    url: Annotated[str, AfterValidator(lambda v: validate_http_url(v.strip()) or "")]

    @field_validator("label", mode="before")
    @classmethod
    def _trim(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v


class ProjectIn(BaseModel):
    """Body for POST /problems/{slug}/projects and PUT /projects/{slug}."""

    title: str = Field(min_length=5, max_length=150)
    description: str = Field(min_length=30, max_length=5000)
    technologies: Annotated[list[str], AfterValidator(clean_tags(max_items=20, max_len=40))] = (
        Field(default_factory=list, max_length=50)
    )
    github_url: GithubUrlStr = None
    demo_url: HttpUrlStr = None
    other_links: list[OtherLink] = Field(default_factory=list, max_length=5)
    media_urls: list[Annotated[str, AfterValidator(_https_image)]] = Field(
        default_factory=list, max_length=6
    )

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, v: object) -> object:
        return " ".join(v.split()) if isinstance(v, str) else v

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, v: object) -> object:
        return v.replace("\r\n", "\n").strip() if isinstance(v, str) else v


class StudentSummary(BaseModel):
    username: str
    name: str
    avatar_url: str | None


class ProblemRef(BaseModel):
    slug: str
    title: str


class ProjectSummaryOut(BaseModel):
    slug: str
    title: str
    excerpt: str
    technologies: list[str]
    student: StudentSummary
    problem: ProblemRef
    created_at: datetime


class ProjectOut(BaseModel):
    id: uuid.UUID
    slug: str
    title: str
    description: str
    technologies: list[str]
    github_url: str | None
    demo_url: str | None
    other_links: list[OtherLink]
    media_urls: list[str]
    created_at: datetime
    updated_at: datetime
    student: StudentSummary  # NO email
    problem: ProblemRef
    is_owner: bool = False
