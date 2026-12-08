"""Phase 8: rate limits on every endpoint, security headers, docs, no email leakage."""

import re

import pytest
from fastapi.testclient import TestClient

from app.models.user import UserRole
from tests.conftest import auth_header
from tests.test_projects import _create, world  # noqa: F401 - pytest fixture

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


# ----------------------------------------------------------------- rate limits


def test_write_endpoints_limited_per_user(client: TestClient, make_user) -> None:
    alice = make_user(role=UserRole.submitter)
    bob = make_user(role=UserRole.submitter)
    body = {"email_notifications": True}
    codes = [
        client.patch("/api/v1/me/settings", json=body, headers=auth_header(alice)).status_code
        for _ in range(31)
    ]
    assert codes[:30] == [200] * 30 and codes[30] == 429
    # The budget is per user, not shared by everyone behind the same IP.
    assert (
        client.patch("/api/v1/me/settings", json=body, headers=auth_header(bob)).status_code == 200
    )


_PROBLEM = {"title": "A valid problem title", "description": "x" * 40, "category": "nope"}
_PROJECT = {"title": "A valid project", "description": "y" * 40, "technologies": []}


@pytest.mark.parametrize(
    ("method", "path", "role", "body"),
    [
        ("post", "/api/v1/problems", UserRole.submitter, _PROBLEM),  # 422 unknown category
        ("put", "/api/v1/problems/x", UserRole.submitter, _PROBLEM),  # 404
        ("delete", "/api/v1/problems/x", UserRole.submitter, None),  # 404
        ("post", "/api/v1/problems/x/projects", UserRole.student, _PROJECT),  # 404
        ("put", "/api/v1/projects/x", UserRole.student, _PROJECT),  # 404
        ("delete", "/api/v1/projects/x", UserRole.student, None),  # 404
        ("post", "/api/v1/me/role", UserRole.student, {"role": "student"}),  # 409 already set
        ("put", "/api/v1/me/profile", UserRole.student, {"name": "Sam", "username": "sam_1"}),
    ],
)
def test_every_write_endpoint_is_limited(
    client: TestClient, make_user, method: str, path: str, role: UserRole, body: dict | None
) -> None:
    """slowapi counts requests that pass auth + validation (rejected ones do no work)."""
    headers = auth_header(make_user(role=role))
    kwargs = {"headers": headers} | ({"json": body} if body is not None else {})
    codes = [client.request(method.upper(), path, **kwargs).status_code for _ in range(31)]
    assert 429 not in codes[:30], codes
    assert codes[30] == 429


def test_public_reads_limited_per_ip(client: TestClient) -> None:
    codes = [client.get("/api/v1/categories").status_code for _ in range(121)]
    assert codes[:120] == [200] * 120 and codes[120] == 429


def test_health_is_not_rate_limited(client: TestClient) -> None:
    assert all(client.get("/health").status_code == 200 for _ in range(130))


# ----------------------------------------------------------------- headers


@pytest.mark.parametrize("path", ["/health", "/api/v1/categories", "/api/v1/problems/nope"])
def test_security_headers(client: TestClient, path: str) -> None:
    h = client.get(path).headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert h["referrer-policy"] == "no-referrer"
    assert "default-src 'none'" in h["content-security-policy"]
    assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert "strict-transport-security" not in h  # only in production (HTTPS via reverse proxy)


def test_authenticated_responses_not_cached(client: TestClient, make_user) -> None:
    user = make_user(role=UserRole.student)
    assert client.get("/api/v1/me", headers=auth_header(user)).headers["cache-control"] == (
        "no-store"
    )
    assert "cache-control" not in client.get("/api/v1/categories").headers


def test_cors_only_frontend_origin(client: TestClient) -> None:
    ok = client.options(
        "/api/v1/categories",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert ok.headers["access-control-allow-origin"] == "http://localhost:3000"
    evil = client.get("/api/v1/categories", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in evil.headers


def test_hsts_in_production(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    from app.core import security_headers

    monkeypatch.setattr(security_headers.settings, "environment", "production")
    assert "max-age=" in client.get("/health").headers["strict-transport-security"]


# ----------------------------------------------------------------- no email leakage


def test_public_endpoints_never_expose_emails(client: TestClient, world) -> None:  # noqa: F811
    project = _create(client, world)
    public = [
        "/api/v1/problems",
        f"/api/v1/problems/{world['slug']}",
        f"/api/v1/problems/{world['slug']}/analysis",
        f"/api/v1/projects/{project['slug']}",
        "/api/v1/students/sami",
        "/api/v1/sitemap-data",
        "/api/v1/categories",
    ]
    for path in public:
        resp = client.get(path)
        assert resp.status_code == 200, path
        assert not EMAIL_RE.search(resp.text), f"email leaked by {path}"
