"""Security headers on every API response (OWASP Secure Headers recommendations).

The API only returns JSON, so the CSP forbids everything. Swagger UI (/docs, dev only) loads
scripts from a CDN, so it gets no CSP; the docs are disabled entirely in production.
"""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

_DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")

BASE_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-site",
}
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
HSTS = "max-age=31536000; includeSubDomains"


class SecurityHeadersMiddleware:
    """Pure ASGI middleware (no BaseHTTPMiddleware overhead, works with background tasks)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path: str = scope.get("path", "")
        has_auth = any(name == b"authorization" for name, _ in scope.get("headers", []))

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                extra = dict(BASE_HEADERS)
                if not path.startswith(_DOCS_PATHS):
                    extra["Content-Security-Policy"] = API_CSP
                if settings.is_deployed:
                    extra["Strict-Transport-Security"] = HSTS
                if has_auth:
                    # Per-user data must never be stored by shared caches or the browser.
                    extra["Cache-Control"] = "no-store"
                existing = {name.lower() for name, _ in headers}
                for key, value in extra.items():
                    if key.lower().encode() not in existing:
                        headers.append((key.lower().encode(), value.encode()))
            await send(message)

        await self.app(scope, receive, send_with_headers)
