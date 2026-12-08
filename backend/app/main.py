from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.routes import auth, categories, health, problems, projects, seo, students, users
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.rate_limit import limiter
from app.core.security_headers import SecurityHeadersMiddleware

configure_logging()

# Interactive API docs only outside production (smaller attack surface, no CDN scripts).
_docs = not settings.is_deployed
app = FastAPI(
    title="ProblemHub API",
    version="0.1.0",
    docs_url="/docs" if _docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if _docs else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # -> 429

# CORS locked to the frontend origin only.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
# Added last = outermost, so even 429/CORS/error responses get the headers.
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(health.router)

# Prometheus metrics (request count/latency per route + status). Scraped by Prometheus on the
# internal Docker network only: the reverse proxy never routes to the backend (prod compose).
Instrumentator(excluded_handlers=["/health", "/metrics"]).instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=False
)

# All feature routers are mounted under /api/v1.
api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(students.router)
api_router.include_router(categories.router)
api_router.include_router(problems.router)
api_router.include_router(projects.router)
api_router.include_router(seo.router)
app.include_router(api_router)
