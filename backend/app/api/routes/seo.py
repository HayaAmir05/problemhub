from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.rate_limit import PUBLIC_READ_LIMIT, limiter
from app.db.session import get_db
from app.schemas.seo import SitemapData
from app.services.seo import sitemap_data

router = APIRouter(tags=["seo"])


@router.get("/sitemap-data", response_model=SitemapData)
@limiter.limit(PUBLIC_READ_LIMIT)
def read_sitemap_data(request: Request, db: Session = Depends(get_db)) -> SitemapData:
    """Public URLs (non-hidden problems/projects, student profiles) for sitemap.xml."""
    return sitemap_data(db)
