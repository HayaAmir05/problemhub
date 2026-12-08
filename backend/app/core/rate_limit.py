"""Rate limiting (slowapi). Limits per docs/05-API_SPEC.md.

- Read endpoints: PUBLIC_READ_LIMIT per IP (explicit decorator on every GET route).
- Write endpoints: WRITE_LIMIT per signed-in user (decorator).
- Login and AI retry have their own stricter limits.
"""

import jwt
from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

from app.core.config import settings

AUTH_LIMIT = "10/minute"  # per IP
WRITE_LIMIT = "30/minute"  # per user, each POST/PUT/PATCH/DELETE endpoint
ANALYSIS_RETRY_LIMIT = "3/hour"  # per user
PUBLIC_READ_LIMIT = "120/minute"  # per IP, everything else

# key_style="endpoint": count per endpoint (function), not per URL. With the default ("url"),
# /problems/a/analysis/retry and /problems/b/analysis/retry would get separate budgets, letting
# one user bypass "3 retries/hour" by spreading requests over many problems.
limiter = Limiter(
    key_func=get_remote_address,
    key_style="endpoint",
    enabled=settings.rate_limit_enabled,
)


def user_or_ip_key(request: Request) -> str:
    """Rate-limit per signed-in user (from a valid app JWT), otherwise per IP address."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        try:
            claims = jwt.decode(
                header[7:], settings.jwt_secret, algorithms=["HS256"], issuer="problemhub-api"
            )
            return f"user:{claims['sub']}"
        except (jwt.PyJWTError, KeyError):
            pass
    return f"ip:{get_remote_address(request)}"


# Note: we deliberately do NOT use slowapi's SlowAPIMiddleware/default_limits. In slowapi 0.1.x
# the middleware marks each request as "already checked", which silently skips the stricter
# per-route decorator limits (caught by tests). Every route is decorated explicitly instead.
