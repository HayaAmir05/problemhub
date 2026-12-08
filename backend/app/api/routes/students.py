from fastapi import APIRouter, Depends, HTTPException, Path, Request, status
from sqlalchemy.orm import Session

from app.core.rate_limit import PUBLIC_READ_LIMIT, limiter
from app.db.session import get_db
from app.schemas.profile import PublicStudentProfile
from app.services.profiles import get_public_profile

router = APIRouter(prefix="/students", tags=["students"])


@router.get("/{username}", response_model=PublicStudentProfile)
@limiter.limit(PUBLIC_READ_LIMIT)
def read_student(
    request: Request,  # required by the rate limiter
    username: str = Path(max_length=30),
    db: Session = Depends(get_db),
) -> PublicStudentProfile:
    """Public student profile + their showcased projects (no email)."""
    profile = get_public_profile(db, username)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    return profile
