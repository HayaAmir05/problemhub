from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.user import StudentProfile, User
from app.schemas.profile import ProfileUpdate, PublicStudentProfile
from app.services.projects import projects_for_student


class UsernameTakenError(Exception):
    pass


def upsert_student_profile(db: Session, user: User, data: ProfileUpdate) -> User:
    """Create or update the student's profile (and display name). Username must be unique."""
    clash = db.scalar(
        select(StudentProfile.user_id).where(
            StudentProfile.username == data.username, StudentProfile.user_id != user.id
        )
    )
    if clash is not None:
        raise UsernameTakenError

    profile = user.student_profile or StudentProfile(user_id=user.id)
    profile.username = data.username
    profile.bio = data.bio
    profile.university = data.university
    profile.degree = data.degree
    profile.skills = data.skills
    profile.github_url = data.github_url
    profile.portfolio_url = data.portfolio_url
    user.name = data.name
    user.student_profile = profile

    try:
        db.commit()
    except IntegrityError:  # two requests racing for the same username
        db.rollback()
        raise UsernameTakenError from None
    db.refresh(user)
    return user


def get_public_profile(db: Session, username: str) -> PublicStudentProfile | None:
    profile = db.scalar(
        select(StudentProfile)
        .options(joinedload(StudentProfile.user))
        .where(StudentProfile.username == username.lower())
    )
    if profile is None:
        return None
    user = profile.user
    return PublicStudentProfile(
        username=profile.username,
        name=user.name,
        avatar_url=user.avatar_url,
        bio=profile.bio,
        university=profile.university,
        degree=profile.degree,
        skills=profile.skills,
        github_url=profile.github_url,
        portfolio_url=profile.portfolio_url,
        member_since=user.created_at,
        projects=projects_for_student(db, user.id),
    )
