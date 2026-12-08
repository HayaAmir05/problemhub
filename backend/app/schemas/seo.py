from datetime import datetime

from pydantic import BaseModel


class SitemapEntry(BaseModel):
    slug: str
    updated_at: datetime


class SitemapStudent(BaseModel):
    username: str
    updated_at: datetime


class SitemapData(BaseModel):
    """Only public identifiers + timestamps. Never emails or other personal data."""

    problems: list[SitemapEntry]
    projects: list[SitemapEntry]
    students: list[SitemapStudent]
