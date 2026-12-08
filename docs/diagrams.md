# Diagrams

Both diagrams are Mermaid, which GitHub renders. They are also embedded in the README.

## System architecture (production stack, `docker-compose.prod.yml`)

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

Only Caddy publishes ports. The backend and database have no published ports, and the database sits on an internal-only network. This is enforced by the policy-as-code rules PR-01 and PR-02 (`infra/policies/compose_prod.rego`). Dotted arrows are optional or external: in demo mode, AI and email are `mock`/`groq` and `console`, and login is mock.

## CI/CD pipeline (`.github/workflows/ci.yml`)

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

**Gating:** `deploy-and-dast` needs every gate plus `sonarqube`, and runs only on `main` (push or manual run). If any gate fails, nothing is deployed and `summary` marks the run failed. Each job uploads its reports as an artifact even when it fails.
