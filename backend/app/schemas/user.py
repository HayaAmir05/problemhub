import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole


class GoogleAuthRequest(BaseModel):
    id_token: str = Field(min_length=20, max_length=4096)


class StudentProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    bio: str | None
    university: str | None
    degree: str | None
    skills: list[str]
    github_url: str | None
    portfolio_url: str | None


class MeOut(BaseModel):
    """The signed-in user's own data. Only ever returned to that user (contains email)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    name: str
    avatar_url: str | None
    role: UserRole | None
    email_notifications: bool
    student_profile: StudentProfileOut | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: MeOut
    is_new: bool


class RoleRequest(BaseModel):
    role: UserRole
