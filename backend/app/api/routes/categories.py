from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.rate_limit import PUBLIC_READ_LIMIT, limiter
from app.db.session import get_db
from app.models.category import Category
from app.schemas.problem import CategoryOut
from app.services.problems import list_categories

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
@limiter.limit(PUBLIC_READ_LIMIT)
def read_categories(request: Request, db: Session = Depends(get_db)) -> list[Category]:
    return list_categories(db)
