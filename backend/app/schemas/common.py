"""Reusable validators for user-submitted text, tags and URLs."""

from typing import Annotated
from urllib.parse import urlparse

from pydantic import AfterValidator, BeforeValidator, StringConstraints


def blank_to_none(value: object) -> object:
    """Trim strings; treat "" (e.g. an empty optional form field) as None."""
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def validate_http_url(value: str | None) -> str | None:
    """Only absolute http(s) URLs. Blocks `javascript:`, `data:`, relative URLs, etc."""
    if value is None:
        return None
    if len(value) > 300:
        raise ValueError("URL is too long (max 300 characters)")
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or " " in value:
        raise ValueError("Must be a valid http(s) URL")
    return value


def validate_github_url(value: str | None) -> str | None:
    value = validate_http_url(value)
    if value is not None:
        host = (urlparse(value).hostname or "").lower()
        if host not in ("github.com", "www.github.com"):
            raise ValueError("Must be a github.com URL")
    return value


def clean_tags(max_items: int, max_len: int):
    """Trim, drop empties, de-duplicate case-insensitively (keep first spelling), limit count."""

    def _clean(values: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for raw in values:
            tag = " ".join(raw.split())  # trim + collapse inner whitespace
            if not tag:
                continue
            if len(tag) > max_len:
                raise ValueError(f"Each item must be at most {max_len} characters")
            if tag.lower() not in seen:
                seen.add(tag.lower())
                result.append(tag)
        if len(result) > max_items:
            raise ValueError(f"At most {max_items} items allowed")
        return result

    return _clean


def optional_text(max_length: int):
    """Optional trimmed string; "" -> None; length limit applies only to real strings."""
    return Annotated[
        Annotated[str, StringConstraints(max_length=max_length)] | None,
        BeforeValidator(blank_to_none),
    ]


HttpUrlStr = Annotated[
    str | None, BeforeValidator(blank_to_none), AfterValidator(validate_http_url)
]
GithubUrlStr = Annotated[
    str | None, BeforeValidator(blank_to_none), AfterValidator(validate_github_url)
]
