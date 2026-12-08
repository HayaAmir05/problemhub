from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import GoogleIdentity
from app.models.user import User, UserRole


class RoleAlreadySetError(Exception):
    pass


def upsert_google_user(db: Session, identity: GoogleIdentity) -> tuple[User, bool]:
    """Find the user by Google `sub` (stable id) or create them. Returns (user, is_new)."""
    user = db.scalar(select(User).where(User.google_sub == identity.sub))
    if user is None:
        user = User(
            google_sub=identity.sub,
            email=identity.email,
            name=identity.name,
            avatar_url=identity.picture,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user, True

    # Keep email/avatar in sync with Google; `name` is user-editable so we don't overwrite it.
    user.email = identity.email
    user.avatar_url = identity.picture
    db.commit()
    return user, False


def set_role_once(db: Session, user: User, role: UserRole) -> User:
    if user.role is not None:
        raise RoleAlreadySetError
    user.role = role
    db.commit()
    db.refresh(user)
    return user
