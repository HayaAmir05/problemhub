# Build Plan (follow in order; tick boxes as you finish)

## Phase 0 — Scaffolding
- [x] Git repo, `.gitignore`, `.env.example`, `docker-compose.yml` (db, backend, frontend)
- [x] Backend skeleton: FastAPI app, config, DB session, `/health`, pytest setup, ruff
- [x] Frontend skeleton: Next.js + TS + Tailwind + shadcn/ui, layout, Navbar, ESLint
- [x] Alembic initialised; first migration (all tables + seed categories + tsvector trigger)

## Phase 1 — Auth
- [x] `POST /auth/google` (token verification, upsert, JWT), `get_current_user`, `require_role`
- [x] Auth.js Google login on frontend, session carries API token (server-side only)
- [x] `/me`, `/me/role`, onboarding page, route protection (`proxy.ts`)
- [x] Tests: invalid token, expired token, role set once
- [x] Mock Google mode for dev/test + `docs/GOOGLE_OAUTH_SETUP.md`

## Phase 2 — Student profiles
- [x] `PUT /me/profile`, `GET /students/{username}` (+ `PATCH /me/settings`)
- [x] Profile form, public profile page, username uniqueness
- [x] Onboarding sends students to profile setup; `/settings` page; e2e `scripts/e2e_profile.sh`

## Phase 3 — Problems
- [x] Categories endpoint
- [x] Problems CRUD, slug generation, owner checks, `/me/problems`
- [x] Problem form, detail page (original problem block), dashboard for submitters
- [x] Tests: create, 403 for non-owner/non-submitter, validation errors
- [x] Basic `/problems` browse page (newest, category filter, pagination); e2e `scripts/e2e_problems.sh`

## Phase 4 — AI analysis
- [x] `problem_analyses` flow, background task, Anthropic client wrapper, JSON validation, retry, status polling endpoint
- [x] `AnalysisPanel` with pending/failed/completed states, retry button
- [x] Tests with mocked AI (valid, invalid JSON, timeout)
- [x] `AI_MODE=mock` for keyless development; web-search link guard; e2e `scripts/e2e_analysis.sh`

## Phase 5 — Search & discovery
- [x] Full-text search + filters + sorting + pagination (`GET /problems`)
- [x] Update `search_vector` when analysis summary arrives (DB trigger, tested)
- [x] `/problems` page, SearchBar, filters, empty states, home page

## Phase 6 — Project showcase
- [x] Projects CRUD, linked to problems, student-only, owner checks
- [x] Showcase form, project cards on problem page, project detail page, student profile project list
- [x] Email service + background send to submitter; notification toggle (EMAIL_MODE=console by default)
- [x] Tests incl. email mocked; e2e `scripts/e2e_showcase.sh`; all suites: `scripts/e2e_all.sh`

## Phase 7 — SEO & public visibility
- [x] `generateMetadata`, OpenGraph, JSON-LD, canonical URLs
- [x] `sitemap.xml`, `robots.txt`, `/sitemap-data`
- [x] Verify pages render without JS (view-source) and hidden items are noindex

## Phase 8 — Hardening
- [x] Rate limiting, security headers/CSP, CORS locked to frontend origin
- [x] Input sanitisation review, no email leakage audit, logging without PII
- [x] Coverage ≥ 70% (96%; gate `fail_under = 70` in `backend/pyproject.toml`)

## Phase 9 — DevSecOps
- [x] Dockerfiles (multi-stage, non-root), compose for prod
- [x] Complete `ci.yml` (see `08-DEVSECOPS.md`)
- [x] `docker-compose.prod.yml` (Caddy + internal-only DB/backend) + `scripts/deploy.sh` for local/VM deploy; Checkov on Dockerfiles passes
- [x] Policy-as-code + `COMPLIANCE_MATRIX.md`
- [x] Deploy job, ZAP baseline, reports as artifacts
- [x] Insecure-vs-fixed demo branches

## Phase 10 — Polish
- [x] README with setup + architecture + screenshots (Mermaid diagrams in `docs/diagrams.md`; screenshot images go in `docs/screenshots/`)
- [x] Seed script with sample problems/projects for the demo (`scripts/seed.sh`)
- [x] Final E2E walkthrough: login → submit problem → AI analysis → search → showcase → email (`docs/WALKTHROUGH.md`)

## Stretch (only if time remains)
Image upload for projects (S3), dark mode, problem upvotes, admin moderation view, i18n (Urdu).
