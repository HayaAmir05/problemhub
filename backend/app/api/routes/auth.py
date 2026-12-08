import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import AUTH_LIMIT, limiter
from app.core.security import (
    InvalidGoogleTokenError,
    create_access_token,
    verify_google_id_token,
)
from app.db.session import get_db
from app.schemas.user import AuthResponse, GoogleAuthRequest, MeOut
from app.services.users import upsert_google_user

router = APIRouter(prefix="/auth", tags=["auth"])
audit_log = logging.getLogger("audit")


@router.post("/google", response_model=AuthResponse)
@limiter.limit(AUTH_LIMIT)
def google_login(
    request: Request,  # required by the rate limiter
    body: GoogleAuthRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Exchange a Google ID token for an app access token (creates the user on first login)."""
    try:
        identity = verify_google_id_token(body.id_token)
    except InvalidGoogleTokenError as exc:
        # Audit log: reason only — never the token or email (no PII in logs).
        audit_log.warning("auth.login_failed reason=%s", str(exc)[:120])
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Google ID token"
        ) from None

    try:
        user, is_new = upsert_google_user(db, identity)
    except IntegrityError:
        # e.g. the same email already linked to a different Google account
        db.rollback()
        audit_log.warning("auth.login_failed reason=account_conflict")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Account conflict, contact support"
        ) from None

    audit_log.info("auth.login_success user_id=%s is_new=%s", user.id, is_new)
    return AuthResponse(
        access_token=create_access_token(user),
        expires_in=settings.jwt_expire_minutes * 60,
        user=MeOut.model_validate(user),
        is_new=is_new,
    )
