"""URL slugs: `slugify(title)-xxxxxx` (6 random chars): readable, unique, not sequential."""

import re
import secrets
import string
import unicodedata
from collections.abc import Callable

_ALPHABET = string.ascii_lowercase + string.digits


def slugify(text: str, max_length: int = 60) -> str:
    """'Inventory app for small shops!' -> 'inventory-app-for-small-shops'."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    if len(slug) > max_length:
        slug = slug[:max_length].rsplit("-", 1)[0] or slug[:max_length]
    return slug.strip("-")


def random_suffix(length: int = 6) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def unique_slug(text: str, exists: Callable[[str], bool], fallback: str = "item") -> str:
    base = slugify(text) or fallback
    for _ in range(10):
        candidate = f"{base}-{random_suffix()}"
        if not exists(candidate):
            return candidate
    raise RuntimeError("could not generate a unique slug")  # practically impossible (36^6 space)
