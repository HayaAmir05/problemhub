# ProblemHub

[![DevSecOps CI](https://github.com/HayaAmir05/problemhub/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HayaAmir05/problemhub/actions/workflows/ci.yml)

**ProblemHub connects people who have real-world problems with CS/IT students who need real projects.**

Shop owners, teachers, clinics, freelancers or community groups describe a problem they face. An AI analysis turns each problem into a starting point for students: a summary, possible solutions, a suggested tech stack, an implementation plan, and a complexity rating. Students browse and search the problems, pick one for their semester project or final-year project, build it, and **showcase** the result on the problem page. The person who posted the problem gets an email when someone builds something for it.

It is also our **DevSecOps course project**: the app ships through a pipeline of security and compliance gates. Each gate is mapped to PCI DSS v4 and HIPAA §164.312 controls, and nothing is deployed unless every gate passes.

## Features

- **Google Sign-In** with two roles, *submitter* and *student*. A mock login is available for development and demos.
- **Problem submission:** title, description, category, "wants to buy", and an optional budget in any currency.
- **AI problem analysis**, run in the background and stored separately from the problem: summary, solutions, tech stack, steps and complexity. Providers: mock, Groq (free), or Anthropic Claude with web search.
- **Search and browse** with PostgreSQL full-text search (stemming, ranking), category and complexity filters, and sorting.
- **Student profiles** (university, degree, skills, GitHub/portfolio) and **Showcase Your Project**: several projects per problem, listed on the problem page.
- **Email notification** to the submitter when a project is linked to their problem. The submitter's email is never shown publicly.
- **SEO:** server-rendered public pages, readable slugs, `sitemap.xml`, `robots.txt`, OpenGraph, JSON-LD.
- **Production deployment** on a laptop or VM: Caddy HTTPS reverse proxy, hardened containers, internal-only database, and Prometheus + Grafana monitoring.

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind CSS, shadcn/ui, Auth.js, zod + react-hook-form |
| Backend | FastAPI (Python 3.12), Pydantic v2, SQLAlchemy 2, Alembic, slowapi |
| Database | PostgreSQL 16 (tsvector + GIN full-text search) |
| AI | `AI_MODE`: mock · Groq (`openai/gpt-oss-120b`) · Anthropic Claude + web search |
| Email | console log (default) or Resend |
| Deploy | Docker Compose (local only), Caddy 2 (HTTPS), Prometheus + Grafana |
| CI/CD | GitHub Actions: Gitleaks, ruff, Bandit, pip-audit, npm audit, Checkov, OPA/Conftest, Trivy, SonarQube, OWASP ZAP, pre-commit |

## Architecture

```mermaid
flowchart LR
    user(["Browser<br/>(visitor, submitter, student)"])

    subgraph host["Laptop / VM: Docker Compose (problemhub-prod)"]
        subgraph edge["network: edge"]
            caddy["Caddy 2<br/>HTTPS :8443, HTTP :8080 → redirect<br/>tls internal, HSTS"]
        end
        subgraph app["network: app"]
            next["Next.js 16 (frontend)<br/>SSR pages, Auth.js session,<br/>server actions, CSP via proxy.ts"]
            api["FastAPI (backend)<br/>REST /api/v1, JWT auth,<br/>rate limits, background jobs"]
            prom["Prometheus<br/>(profile: monitoring)"]
            graf["Grafana<br/>127.0.0.1:3001 only"]
        end
        subgraph data["network: data (internal: no internet)"]
            db[("PostgreSQL 16<br/>full-text search (tsvector + GIN)<br/>named volume pgdata")]
        end
    end

    subgraph ext["External services (chosen by .env)"]
        ai{{"AI provider: AI_MODE<br/>mock · groq · anthropic (+ web search)"}}
        mail{{"Email: EMAIL_MODE<br/>console (log) · resend"}}
        google{{"Google Sign-In<br/>(AUTH_MODE=google)"}}
    end

    user -- "HTTPS" --> caddy
    caddy -- "reverse_proxy :3000" --> next
    next -- "HTTP /api/v1 (JWT)" --> api
    api -- "SQLAlchemy (bound params)" --> db
    api -. "problem analysis (async)" .-> ai
    api -. "project-linked notification" .-> mail
    next -. "OAuth (production only)" .-> google
    prom -- "scrape /metrics" --> api
    graf -- "queries" --> prom
```

Only Caddy publishes ports, and the database sits on an internal network with no route out. Details: [`docs/03-ARCHITECTURE.md`](docs/03-ARCHITECTURE.md). The diagram sources are in [`docs/diagrams.md`](docs/diagrams.md).

## CI/CD pipeline

```mermaid
flowchart TD
    trig(["push to main · push to demo/** · pull request · manual run"])

    subgraph gates["Security gates (run in parallel; every one must pass)"]
        pc["pre-commit<br/>gitleaks · ruff · hadolint · hygiene"]
        sec["secrets<br/>Gitleaks, full history"]
        be["backend<br/>ruff · bandit · pip-audit ·<br/>alembic check · pytest ≥ 70%"]
        fe["frontend<br/>eslint · tsc · npm audit ·<br/>vitest · next build"]
        iac["iac<br/>Checkov (Dockerfiles + secrets)"]
        cg["compliance-gate<br/>Conftest DF/CO/PR rules · opa test"]
        img["images<br/>docker build · Trivy HIGH/CRITICAL"]
    end

    sq["sonarqube<br/>quality gate (blocking)"]
    dast["deploy-and-dast (main only)<br/>prod compose in runner → /health →<br/>OWASP ZAP baseline + gate → down"]
    sum["summary<br/>pass/fail table, fails if any gate failed"]

    art[("Artifacts reports-*<br/>gitleaks · bandit · pip-audit · npm audit ·<br/>checkov · conftest · trivy · sonar · zap · coverage")]
    cs[("GitHub code scanning<br/>Gitleaks + Trivy SARIF")]

    trig --> gates
    be --> sq
    fe --> sq
    pc & sec & iac & cg & img --> dast
    sq --> dast
    dast --> sum
    gates -. "every run, pass or fail" .-> art
    sec -. SARIF .-> cs
    img -. SARIF .-> cs

    subgraph demo["Demo branches (docs/DEMO.md): never merged into main"]
        bad["demo/insecure<br/>1 commit: fake secret, vulnerable jinja2,<br/>root + python:latest, exposed DB, SQL concat"]
        good["demo/fixed<br/>1 fix commit per issue + test"]
        red["❌ secrets · backend · iac · compliance-gate ·<br/>pre-commit · images fail; deploy never runs"]
        green["✅ all gates pass<br/>(deploy-and-dast only on main)"]
        bad --> red
        bad --> good --> green
    end
```

## Security controls

- **Every check is mapped to a control:** [`docs/COMPLIANCE_MATRIX.md`](docs/COMPLIANCE_MATRIX.md) traces every pipeline check and policy rule (DF-01…06, CO-01…05, PR-01…06) to PCI DSS v4 and HIPAA §164.312, with the file and CI job that provide the evidence. It is traceability, not a certification.
- **Live demo of the gates:** [`docs/DEMO.md`](docs/DEMO.md). `demo/insecure` plants five mistakes and the pipeline blocks all of them. `demo/fixed` fixes them one commit at a time. The demo also exposed two flaws in the pipeline itself, and both have been fixed.
- **In the app:**
  - Pydantic validation on every request, SQLAlchemy bound parameters only.
  - Owner-only edit/delete (403 for anyone else) and rate limits on auth, write and AI endpoints.
  - The Google ID token is verified on the server; the short-lived JWT sits in an encrypted httpOnly session cookie.
  - CSP and other security headers on every response.
  - The submitter's email is never public, and audit logs record user IDs only.
  - Text sent to the AI is treated as untrusted (prompt injection), and links in the analysis are kept only if web search found them.
- **In the infrastructure:**
  - Non-root, read-only, digest-pinned containers with `cap_drop: ALL` and `no-new-privileges`.
  - HTTPS with HSTS.
  - The database is only reachable on an internal network.
  - Secrets live only in gitignored `.env*` files.

## Local development (dev stack)

Requirements: Docker Desktop (or Docker Engine with Compose v2). Nothing else is installed on the host; everything runs in containers. With 8 GB of RAM, run **one stack at a time** (dev *or* prod).

```bash
cp .env.example .env          # then fill the secrets: openssl rand -hex 32 (JWT_SECRET, AUTH_SECRET,
                              # MOCK_GOOGLE_SECRET, POSTGRES_PASSWORD + the same password in DATABASE_URL)
docker compose up -d --build  # web http://localhost:3000 · API http://localhost:8000 (docs at /docs)
bash scripts/seed.sh          # demo data (safe to run again)
```

Login works out of the box with **mock login** (`AUTH_MODE=mock`): type any email and name. To sign in as a seeded user, use their email, for example `ayesha.khan@example.com` (submitter) or `hamza.raza@example.com` (student). For real Google Sign-In see [`docs/GOOGLE_OAUTH_SETUP.md`](docs/GOOGLE_OAUTH_SETUP.md).

Stop the stack with `docker compose down` (data is kept in the `pgdata` volume).

### Demo data (`scripts/seed.sh`)

It loads 8 problems (written like real people would, including two from Pakistan and some with "wants to buy" and a budget), 4 submitters, 3 students with complete profiles, and 4 showcased projects. It also runs the AI analyses with the stack's `AI_MODE`.

- The script works on whichever stack is running: prod if it's up, otherwise dev.
- It is idempotent: nothing is duplicated, and analyses that are still pending or failed are retried.
- With `AI_MODE=groq`, analyses are spaced **70 s apart** to stay under Groq's free-tier limit of 8K tokens per minute, so the first run takes about 10 minutes. Progress is printed as it goes.
- `bash scripts/seed.sh --no-wait` skips the gaps. There are no gaps anyway in mock mode.

## Production deployment (local / VM)

```bash
docker compose down                                   # stop the dev stack first (one stack at a time)
bash scripts/gen-env.sh                               # once: creates .env.prod with random secrets
DEPLOY_ENVIRONMENT=staging bash scripts/deploy.sh     # build, start, health checks, smoke tests
bash scripts/seed.sh                                  # optional demo data
```

- Open **https://localhost:8443**. The browser warns about the certificate because Caddy issues its own (`tls internal`). Choose *Advanced → Proceed*. HTTP on port 8080 redirects to HTTPS.
- **staging vs production:** the setup is identical, but `staging` allows mock login. True production (`bash scripts/deploy.sh`) refuses `AUTH_MODE=mock`, so it needs Google OAuth values in `.env.prod`.
- **Monitoring:** `MONITORING=1 bash scripts/deploy.sh` also starts Prometheus + Grafana. Grafana is at http://127.0.0.1:3001, user `admin`, password `GRAFANA_ADMIN_PASSWORD` from `.env.prod`.
- **Stop:** `bash scripts/deploy.sh down` (the data volume is kept).

## AI modes

Set in `.env` (dev) or `.env.prod` (prod), then rebuild or restart the backend. **API keys go only in these gitignored `.env` files, never in code or in git.**

| `AI_MODE` | What it does | Needs |
|---|---|---|
| `mock` (default, CI) | Clearly labelled placeholder analysis. No network, no cost. | nothing |
| `groq` | Real analysis on Groq's free tier, **no web search**, so no links are shown | `GROQ_API_KEY`, `GROQ_MODEL` (default `openai/gpt-oss-120b`) |
| `anthropic` | Claude with server-side web search; links are kept only if web search found them | `ANTHROPIC_API_KEY`, `AI_MODEL` |

Prompts, schema, safety rules and the Groq details are in [`docs/07-AI_INTEGRATION.md`](docs/07-AI_INTEGRATION.md).

## Running the tests

```bash
docker compose --profile test build backend-test && docker compose --profile test run --rm backend-test   # pytest + coverage
docker run --rm -v "$PWD/frontend:/w" -v problemhub_fe_nm:/w/node_modules -w /w node:24.23.0-alpine \
  sh -c "npm ci && npm run lint && npm run typecheck && npm test && npm run build"                     # frontend
bash scripts/e2e_all.sh        # end-to-end suites against the running dev stack (~6 min)
bash scripts/e2e_staging.sh    # the same suites against the deployed prod stack
```

SonarQube and OWASP ZAP run **only in CI** (GitHub Actions), because they need more memory than a laptop with 8 GB has.

## Pre-commit hooks (once per clone)

```bash
pip install pre-commit && pre-commit install
```

On every commit, these hooks run:
- gitleaks and detect-private-key
- ruff (lint + format) on `backend/`
- hadolint on the Dockerfiles (needs Docker running)
- check-yaml, end-of-file-fixer and trailing-whitespace

The config is in `.pre-commit-config.yaml`. Run `pre-commit run --all-files` to check everything. CI runs the same command, so commits that skip the hooks still fail the pipeline.

## Screenshots

| View | Screenshot |
|---|---|
| Home page | ![Home page](docs/screenshots/home.png) |
| Problem search | ![Problem search](docs/screenshots/problems-search.png) |
| Problem with AI analysis | ![Problem with AI analysis](docs/screenshots/problem-analysis.png) |
| Project showcase | ![Project showcase](docs/screenshots/showcase.png) |
| Student profile | ![Student profile](docs/screenshots/student-profile.png) |
| CI: green run on main | ![CI green on main](docs/screenshots/ci-main-green.png) |
| CI: demo/insecure blocked | ![CI red on demo/insecure](docs/screenshots/ci-demo-insecure-red.png) |
| GitHub code scanning | ![Code scanning alerts](docs/screenshots/code-scanning.png) |
| Grafana dashboard | ![Grafana](docs/screenshots/grafana.png) |

## Documentation

| Doc | Content |
|---|---|
| [`docs/01-PROJECT_OVERVIEW.md`](docs/01-PROJECT_OVERVIEW.md) … [`docs/06-FRONTEND_PAGES.md`](docs/06-FRONTEND_PAGES.md) | Idea, requirements, architecture, database, API, pages |
| [`docs/07-AI_INTEGRATION.md`](docs/07-AI_INTEGRATION.md) | AI prompts, schema, providers, safety |
| [`docs/08-DEVSECOPS.md`](docs/08-DEVSECOPS.md) | Pipeline design |
| [`docs/COMPLIANCE_MATRIX.md`](docs/COMPLIANCE_MATRIX.md) · [`docs/DEMO.md`](docs/DEMO.md) | Control mapping · insecure-vs-fixed demo |
| [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md) | Final end-to-end walkthrough on the prod stack |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Decisions and trade-offs |
| [`CLAUDE.md`](CLAUDE.md) · [`docs/09-BUILD_PLAN.md`](docs/09-BUILD_PLAN.md) | Working rules for contributors (and Claude Code) · phased build plan |

## Team

DevSecOps course project, built by a team of six:

- Haya Amir
- Ghina Durrani
- Maira Qazi
- Waniya Meerab
- Alisha Najeeb
- Zunaisha Javaid

## Out of scope (future work)

Payments, purchasing solutions, commissions, licensing, ownership transfer, bidding, chat. An admin panel is also out of scope: there's only an `is_hidden` flag.
