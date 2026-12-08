import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.rate_limit import PUBLIC_READ_LIMIT, WRITE_LIMIT, limiter, user_or_ip_key
from app.core.security import get_current_user, require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.profile import ProfileUpdate, SettingsUpdate
from app.schemas.user import MeOut, RoleRequest
from app.services.profiles import UsernameTakenError, upsert_student_profile
from app.services.users import RoleAlreadySetError, set_role_once

router = APIRouter(tags=["users"])
audit_log = logging.getLogger("audit")


@router.get("/me", response_model=MeOut)
@limiter.limit(PUBLIC_READ_LIMIT)
def read_me(request: Request, user: User = Depends(get_current_user)) -> User:
    return user


@router.post("/me/role", response_model=MeOut)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def choose_role(
    request: Request,  # required by the rate limiter
    body: RoleRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Pick `submitter` or `student`. Allowed exactly once (at onboarding)."""
    try:
        updated = set_role_once(db, user, body.role)
    except RoleAlreadySetError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Role has already been chosen"
        ) from None
    audit_log.info("auth.role_set user_id=%s role=%s", user.id, body.role.value)
    return updated


@router.put("/me/profile", response_model=MeOut)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def update_profile(
    request: Request,  # required by the rate limiter
    body: ProfileUpdate,
    user: User = Depends(require_role(UserRole.student)),
    db: Session = Depends(get_db),
) -> User:
    """Create or update the current student's profile (also updates display name)."""
    try:
        return upsert_student_profile(db, user, body)
    except UsernameTakenError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="This username is already taken"
        ) from None


@router.patch("/me/settings", response_model=MeOut)
@limiter.limit(WRITE_LIMIT, key_func=user_or_ip_key)
def update_settings(
    request: Request,  # required by the rate limiter
    body: SettingsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    user.email_notifications = body.email_notifications
    db.commit()
    db.refresh(user)
    return user
