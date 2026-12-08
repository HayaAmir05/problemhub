# Architecture

```
Browser ──► Next.js (SSR/ISR, Auth.js) ──► FastAPI (REST /api/v1) ──► PostgreSQL
                                              │
                                              ├──► Anthropic API (analysis + web search)   [background task]
                                              └──► Resend/SMTP (notification emails)       [background task]
```
- Public pages (home, problem list, problem detail, student profile, project detail) are **server components** that fetch from FastAPI on the server → fully indexable.
- Interactive pages (forms, dashboard) use client components calling the API with the user's session.
- Backend is stateless; all state in PostgreSQL. Background work via FastAPI `BackgroundTasks` for MVP (simple, no Redis). Keep job code in `app/tasks/` behind a function interface so it can move to Celery/RQ later.

## Authentication flow (Google)
1. User clicks "Sign in with Google" → Auth.js performs Google OAuth, receives `id_token`.
2. Auth.js `signIn`/`jwt` callback calls `POST /api/v1/auth/google` with the `id_token`.
3. FastAPI verifies the token with `google-auth` (audience = `GOOGLE_CLIENT_ID`), upserts the user by `google_sub`, returns `{access_token, user, is_new}`.
4. Frontend stores the app JWT inside the Auth.js session cookie (httpOnly, Secure on https, SameSite=Lax). The token is **never sent to browser JS**; server components / server actions read it (`lib/session.ts`) and call the API with `Authorization: Bearer <token>`.
5. JWT: HS256, 60 min expiry, claims `sub` (user id), `role` (informational — authorization uses the DB role), `iss`, `iat`, `exp`, `type`. Secret from env, validated (≥ 32 chars) at startup.
6. If `role` is null → redirect to `/onboarding` (Next 16 `proxy.ts`).
7. **Mock mode** (`AUTH_MODE=mock`, dev only): step 1 is replaced by a dev form; the Next server signs a Google-shaped ID token with `MOCK_GOOGLE_SECRET`. Steps 2–6 are identical. See `GOOGLE_OAUTH_SETUP.md`.
8. Audit log (`audit` logger): `auth.login_success user_id=…`, `auth.login_failed reason=…`, `auth.role_set` — never tokens or emails.

## Module boundaries (backend)
- `api/routes/*` — HTTP only: parse, authorize, call service, return schema.
- `services/problems.py` — create/update/search, slug generation.
- `services/ai_analysis.py` — build prompt, call Anthropic, validate, persist.
- `services/email.py` — send "new project on your problem" email.
- `services/search.py` — Postgres full-text query builder.
- `core/security.py` — JWT, Google token verification, `get_current_user`, `require_role(...)`.
- `core/config.py` — Pydantic Settings reading env.

## AI analysis flow
1. `POST /problems` inserts problem + a `problem_analyses` row with `status=pending`.
2. A background task sets `processing`, calls the AI (see `07-AI_INTEGRATION.md`), validates the JSON against a Pydantic model, saves, sets `completed`. On error → `failed` with `error` text.
3. Frontend polls `GET /problems/{slug}/analysis` every 3 s while status is `pending|processing` (max ~2 min), then stops.

## Search
- Column `search_vector` (tsvector) on `problems`, kept up to date by a DB trigger (or generated column) from title (weight A), description (B), and AI summary (C, updated when analysis completes).
- Query uses `websearch_to_tsquery('english', :q)` + `ts_rank`. GIN index on `search_vector`. Optional `pg_trgm` fallback for typos.

## SEO
- Slug URLs: `/problems/[slug]`, `/projects/[slug]`, `/students/[username]`.
- `generateMetadata` per page; canonical URLs; OpenGraph; JSON-LD.
- `app/sitemap.ts` queries the API for all non-hidden problems/projects/students. `app/robots.ts` allows crawl, disallows `/dashboard`, `/onboarding`, `/api`.
- ISR revalidate 60 s on public pages.

## Configuration (env)
See `.env.example`. Backend and frontend read only from env, never hardcoded.

## Deployment topology
**Local only** (no cloud): a laptop or VirtualBox VM running `docker compose` (Caddy reverse proxy + frontend + backend + postgres with a named persistent volume). Caddy serves HTTPS with its internal local CA (`tls internal`) so TLS is still demonstrated; plain HTTP on localhost for development. In CI the same compose stack is started inside the runner as an ephemeral staging environment for DAST. Details in `08-DEVSECOPS.md`.
