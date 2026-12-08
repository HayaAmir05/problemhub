# ProblemHub (working name) — Project Memory for Claude Code

> Read this file first. Detailed specs live in `docs/`. Always check the relevant doc before building a feature.

## What we are building
A web platform that connects **people with real-world problems** to **CS/IT students** who want practical projects (semester projects / FYPs).
- Problem Submitters post problems ("wishlist").
- AI analyzes each problem (summary, possible solutions, tech stack, complexity, existing products via web search).
- Students search/browse problems, pick one on their own, build a solution, and publish it via **"Showcase Your Project"**, linked to the problem.
- Problem and project pages are **public and SEO-friendly** (Google-discoverable).

This is also our **DevOps course project**: the app must be shipped through a **DevSecOps pipeline with compliance checks** (see `docs/08-DEVSECOPS.md`). Both the app AND the pipeline are graded, so treat them as equally important.

## Tech stack (fixed — do not change without asking)
| Layer | Choice |
|---|---|
| Frontend | Next.js (App Router) + TypeScript + Tailwind CSS + shadcn/ui |
| Auth | Google Sign-In (Auth.js on frontend; backend verifies Google ID token and issues its own JWT) |
| Backend | FastAPI (Python 3.12), Pydantic v2, SQLAlchemy 2.x, Alembic |
| Database | PostgreSQL 16 (full-text search via tsvector + GIN) |
| AI | Anthropic Claude API (model name from env `AI_MODEL`) with web search tool |
| Email | Resend (or SMTP fallback) |
| Containers | Docker + docker-compose |
| CI/CD | GitHub Actions |
| Deployment | **Local only**: Docker Compose on a laptop or VirtualBox VM. No AWS / Terraform / Kubernetes (see `docs/DECISIONS.md`) |

## IN scope (implement all of this)
1. Google sign-in, two roles: `submitter` and `student`
2. Student profile (name, username, bio, university, degree, skills, GitHub/portfolio)
3. Problem submission form (title, description, category, wants_to_buy, optional budget)
4. AI problem analysis (async, stored separately from the original problem)
5. Keyword + category search, problem detail pages
6. Showcase Your Project (multiple projects per problem), shown on the problem page
7. Email notification to problem submitter when a project is linked to their problem
8. Public, SEO-friendly pages (SSR, slugs, sitemap.xml, robots.txt, OpenGraph, JSON-LD)
9. DevSecOps pipeline + deployment

## OUT of scope (do NOT build)
Payments, purchasing solutions, commissions, ownership transfer, licensing, bidding, auto-assignment of projects, chat/messaging, admin panel (a simple `is_hidden` flag is enough). If tempted, stop and leave a `// FUTURE:` comment only.

## Repo layout
```
/
├── CLAUDE.md
├── README.md
├── docker-compose.yml
├── .env.example
├── .github/workflows/ci.yml
├── docs/                    # all specs (read these)
├── frontend/                # Next.js app
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/            # config, security, logging
│   │   ├── db/              # session, base
│   │   ├── models/          # SQLAlchemy models
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── api/routes/      # routers: auth, users, problems, projects, categories
│   │   ├── services/        # business logic: ai_analysis, email, search, slugs
│   │   └── tasks/           # background jobs
│   ├── alembic/
│   └── tests/
└── infra/policies/          # OPA/Conftest Rego policies for Dockerfiles + compose
```

## Doc index
- `docs/01-PROJECT_OVERVIEW.md` — original idea, verbatim
- `docs/02-REQUIREMENTS.md` — features, user stories, acceptance criteria
- `docs/03-ARCHITECTURE.md` — system design, auth flow, AI flow, SEO
- `docs/04-DATABASE_SCHEMA.md` — tables, indexes, seed data
- `docs/05-API_SPEC.md` — REST endpoints
- `docs/06-FRONTEND_PAGES.md` — routes, components, UX notes
- `docs/07-AI_INTEGRATION.md` — prompts, JSON schema, web search, safety
- `docs/08-DEVSECOPS.md` — pipeline, tools, compliance mapping, demo plan
- `docs/09-BUILD_PLAN.md` — phased checklist (follow in order)

## Working rules
- Follow `docs/09-BUILD_PLAN.md` phase by phase. Finish and test one phase before the next. Tick checkboxes as you go.
- Keep code simple and readable; this is a student team that must understand and explain every file.
- Backend: type hints everywhere, routers thin, logic in `services/`, DB access via SQLAlchemy sessions injected with `Depends`.
- Frontend: TypeScript strict, server components for public pages (SEO), client components only for interactivity. Validate forms with zod + react-hook-form.
- Every endpoint gets at least one pytest test (happy path + auth failure).
- Never commit secrets. Use `.env` (gitignored); keep `.env.example` updated when adding variables.
- Use Alembic migrations for every schema change. Never edit the DB by hand.
- Conventional commits (`feat:`, `fix:`, `chore:`, `docs:`, `ci:`). Small commits.
- If a requirement is ambiguous, pick the simplest option consistent with the docs, note it in `docs/DECISIONS.md`, and continue.

## Security rules (they double as compliance evidence)
- All input validated by Pydantic; all output escaped (React default); never use `dangerouslySetInnerHTML` with user content.
- Parameterized queries only (SQLAlchemy ORM); no raw string SQL.
- Verify Google ID token server-side; JWT short-lived, `httpOnly` + `Secure` + `SameSite=Lax` cookie.
- Rate limit write endpoints and AI endpoints.
- Authorization checks on every mutating endpoint (owner-only edit/delete).
- User-submitted text sent to the AI is **untrusted** (prompt injection) — see `docs/07-AI_INTEGRATION.md`.
- Do not expose submitter email publicly. Ever.
- Security headers on frontend and backend (CSP, X-Content-Type-Options, etc.).
- Containers run as non-root; pinned base image versions.

## Common commands
Nothing is installed on the host — everything runs in Docker (see `docs/DECISIONS.md`).
```bash
docker compose up -d --build                              # whole stack: web :3000, API :8000 (/docs)
docker compose --profile test build backend-test          # rebuild test image after code changes
docker compose --profile test run --rm backend-test       # backend pytest + coverage
docker compose --profile test run --rm --user root -v "$PWD/backend:/app" backend-test sh -c "pytest && ruff check --no-cache ."   # fast: current code, no rebuild
bash scripts/e2e_all.sh   # all end-to-end suites against the running stack (AUTH_MODE=mock, AI_MODE=mock); ~6 min
docker compose --profile test run --rm backend-test sh -c "ruff check . && bandit -q -r app -ll && pip-audit -r requirements.txt"
# new migration (writes into backend/alembic/versions via bind mount):
docker compose --profile test run --rm -v "$PWD/backend:/app" backend-test sh -c 'DATABASE_URL=$TEST_DATABASE_URL alembic upgrade head && DATABASE_URL=$TEST_DATABASE_URL alembic revision --autogenerate -m "msg"'
# frontend tooling (node_modules lives in the named volume problemhub_fe_nm):
docker run --rm -v "$PWD/frontend:/w" -v problemhub_fe_nm:/w/node_modules -w /w node:24.23.0-alpine sh -c "npm run lint && npm run typecheck && npm run build"
```
Next.js is v16 — read `frontend/AGENTS.md` and the bundled docs before using Next APIs (`proxy.ts` not `middleware.ts`).

## Definition of done (per feature)
Works end to end in the UI, has tests, passes lint, passes the CI pipeline (including security scans), and is documented if it changes the API.
