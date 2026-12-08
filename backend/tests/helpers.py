"""Test helpers: build mock Google ID tokens exactly like the frontend's mock provider does."""

import os
import time
from typing import Any

import jwt

from app.core.config import MOCK_GOOGLE_AUDIENCE, MOCK_GOOGLE_ISSUER


def make_mock_google_token(
    sub: str = "google-sub-123",
    email: str = "alice@example.com",
    name: str | None = "Alice Student",
    *,
    email_verified: bool = True,
    expires_in: int = 300,
    audience: str = MOCK_GOOGLE_AUDIENCE,
    issuer: str = MOCK_GOOGLE_ISSUER,
    secret: str | None = None,
    **extra: Any,
) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": issuer,
        "aud": audience,
        "sub": sub,
        "email": email,
        "email_verified": email_verified,
        "iat": now,
        "exp": now + expires_in,
        **extra,
    }
    if name is not None:
        claims["name"] = name
    return jwt.encode(claims, secret or os.environ["MOCK_GOOGLE_SECRET"], algorithm="HS256")
