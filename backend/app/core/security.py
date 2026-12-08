"""Authentication & authorization.

Flow: frontend (Auth.js) gets a Google ID token -> POST /auth/google -> we verify it here ->
we issue our own short-lived app JWT -> frontend sends it as `Authorization: Bearer <jwt>`.

Switching mock -> real Google is only an env change (AUTH_MODE=google + GOOGLE_CLIENT_ID);
the rest of the app only ever sees a `GoogleIdentity`.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy.orm import Session

from app.core.config import MOCK_GOOGLE_AUDIENCE, MOCK_GOOGLE_ISSUER, settings
from app.db.session import get_db
from app.models.user import User, UserRole

APP_JWT_ALGORITHM = "HS256"
APP_JWT_ISSUER = "problemhub-api"
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}

# Reused HTTP session for fetching Google's public certs.
_google_request = google_requests.Request()


class InvalidGoogleTokenError(Exception):
    """The ID token is missing, forged, expired, for another app, or the email is unverified."""


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    name: str
    picture: str | None


# --------------------------------------------------------------------------- Google ID token


def _verify_real_google_token(token: str) -> dict[str, Any]:
    try:
        # Checks signature (Google certs), exp/iat and audience == our client id.
        claims: dict[str, Any] = google_id_token.verify_oauth2_token(
            token, _google_request, settings.google_client_id, clock_skew_in_seconds=10
        )
    except ValueError as exc:
        raise InvalidGoogleTokenError(str(exc)) from exc
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise InvalidGoogleTokenError("wrong issuer")
    return claims


def _verify_mock_google_token(token: str) -> dict[str, Any]:
    """Same checks as Google (signature, exp, aud, iss), but HS256 with a local dev secret."""
    try:
        return jwt.decode(
            token,
            settings.mock_google_secret,
            algorithms=["HS256"],
            audience=MOCK_GOOGLE_AUDIENCE,
            issuer=MOCK_GOOGLE_ISSUER,
            options={"require": ["exp", "iat", "sub", "email", "aud", "iss"]},
            leeway=10,
        )
    except jwt.PyJWTError as exc:
        raise InvalidGoogleTokenError(str(exc)) from exc


def verify_google_id_token(token: str) -> GoogleIdentity:
    if settings.auth_mode == "mock":
        claims = _verify_mock_google_token(token)
    else:
        claims = _verify_real_google_token(token)

    if claims.get("email_verified") is not True:
        raise InvalidGoogleTokenError("email not verified")
    sub, email = claims.get("sub"), claims.get("email")
    if not isinstance(sub, str) or not sub or not isinstance(email, str) or "@" not in email:
        raise InvalidGoogleTokenError("missing sub/email")

    name = claims.get("name") if isinstance(claims.get("name"), str) else None
    picture = claims.get("picture") if isinstance(claims.get("picture"), str) else None
    return GoogleIdentity(
        sub=sub,
        email=email.strip().lower(),
        name=(name or email.split("@")[0]).strip()[:100],
        picture=picture if picture and picture.startswith("https://") else None,
    )


# --------------------------------------------------------------------------- App JWT


def create_access_token(user: User) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "role": user.role.value if user.role else None,  # informational; DB role is authoritative
        "iss": APP_JWT_ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=APP_JWT_ALGORITHM)


def decode_access_token(token: str) -> uuid.UUID:
    """Return the user id from a valid app JWT, or raise jwt.PyJWTError / ValueError."""
    claims = jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[APP_JWT_ALGORITHM],  # explicit list blocks `alg=none` / alg confusion
        issuer=APP_JWT_ISSUER,
        options={"require": ["exp", "iat", "sub", "iss"]},
    )
    if claims.get("type") != "access":
        raise jwt.InvalidTokenError("wrong token type")
    return uuid.UUID(claims["sub"])


# --------------------------------------------------------------------------- Dependencies

_bearer = HTTPBearer(auto_error=False)

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _UNAUTHORIZED
    try:
        user_id = decode_access_token(credentials.credentials)
    except (jwt.PyJWTError, ValueError):
        raise _UNAUTHORIZED from None
    user = db.get(User, user_id)
    if user is None:
        raise _UNAUTHORIZED
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User | None:
    """For public endpoints that show extra info to the owner. Bad/expired token = anonymous."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        return db.get(User, decode_access_token(credentials.credentials))
    except (jwt.PyJWTError, ValueError):
        return None


def require_role(*roles: UserRole) -> Callable[..., User]:
    """Dependency factory: `user: User = Depends(require_role(UserRole.student))`."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action requires role: {', '.join(r.value for r in roles)}",
            )
        return user

    return checker
