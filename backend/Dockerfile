# syntax=docker/dockerfile:1
# Multi-stage build: builder (wheels) -> base (non-root runtime) -> test | runtime (final, default)
# Base image pinned by tag AND digest (immutable). Update both together (Dependabot does).

# ---------- builder: compile wheels for locked deps ----------
FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS builder
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY requirements.txt .
# Cache mount: finished downloads survive a failed build; retries cope with flaky networks.
# (pip still verifies every download against PyPI's published hash.)
RUN --mount=type=cache,target=/root/.cache/pip \
    pip wheel --retries 10 --timeout 120 --wheel-dir /wheels -r requirements.txt

# ---------- base: runtime deps + app code, non-root ----------
FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
# Apply Debian security updates published after the base image was built (Trivy gate).
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system app && useradd --system --gid app --home-dir /app --no-create-home app
WORKDIR /app
COPY --from=builder /wheels /wheels
RUN pip install --no-index --find-links=/wheels /wheels/* && rm -rf /wheels
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app alembic ./alembic
COPY --chown=app:app app ./app
EXPOSE 8000

# ---------- test: adds dev tooling + tests (used by compose profile "test" and CI) ----------
FROM base AS test
COPY requirements.txt requirements-dev.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    PIP_NO_CACHE_DIR=0 pip install --retries 10 --timeout 120 -r requirements-dev.txt
COPY --chown=app:app pyproject.toml ./
COPY --chown=app:app tests ./tests
RUN chown app:app /app
ENV COVERAGE_FILE=/tmp/.coverage
USER app
CMD ["pytest", "--cov=app", "--cov-report=term-missing"]

# ---------- runtime: final production image (default target) ----------
FROM base AS runtime
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status == 200 else 1)"]
# Apply migrations, then serve. Single process is enough for the MVP.
# X-Forwarded-For is trusted only from FORWARDED_ALLOW_IPS (the frontend/proxy network), so
# per-IP rate limits see the real client IP and clients cannot spoof it.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips \"${FORWARDED_ALLOW_IPS:-127.0.0.1}\""]
