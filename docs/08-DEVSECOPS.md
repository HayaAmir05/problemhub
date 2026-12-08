# DevSecOps Pipeline with Compliance Checks

This platform is the app we put through the pipeline. Goal: code and infrastructure are verified secure and compliant **before** deployment; failing checks block the release.

## Pipeline (GitHub Actions: `.github/workflows/ci.yml`)
Runs on every push and pull request; deploy runs only on `main`.

| # | Stage | Tool | Fails when |
|---|---|---|---|
| 1 | Lint + format | ruff (backend), ESLint + tsc (frontend) | errors |
| 2 | Unit tests | pytest, (vitest optional) | any test fails / coverage < 70% |
| 3 | Secret scan | **Gitleaks** | any secret in code/history |
| 4 | SAST | **Bandit** (Python), **Semgrep** (Python+TS, optional) | HIGH severity findings |
| 5 | Dependency scan (SCA) | **pip-audit**, **npm audit** (or OWASP Dependency-Check) | HIGH/CRITICAL vulns |
| 6 | Docker build | Docker Buildx | build error |
| 7 | Image scan | **Trivy** | HIGH/CRITICAL vulns |
| 8 | IaC / config scan | **Checkov** (`dockerfile` framework) on Dockerfiles + Hadolint (optional) | failed checks beyond allowed list |
| 9 | Policy / compliance gate | **OPA/Conftest** Rego policies (`infra/policies/`) on Dockerfiles + `docker-compose.yml` | mapped compliance control violated |
| 10 | Deploy to staging | `docker compose up -d` **inside the CI runner** (ephemeral staging), wait for `/health` | only if 1–9 pass |
| 11 | DAST | **OWASP ZAP baseline** against the running compose stack in the runner | medium+ alerts (tunable) |
| 12 | Report | upload SARIF/JSON/HTML reports as artifacts; summary in job output | n/a |

Upload SARIF to GitHub code scanning where tools support it.

## Infrastructure (local Docker Compose — no cloud)
Decision: deploy locally only (laptop or VirtualBox VM). No AWS, no Terraform, no Kubernetes. See `DECISIONS.md`.
- `docker-compose.yml` (dev) and `docker-compose.prod.yml` (deploy) define the whole environment — this is our "infrastructure as code".
- Only the reverse proxy (Caddy) publishes ports (80/443); **Postgres and backend are not published to the host** in prod, only reachable on the internal Docker network.
- Postgres data on a named volume; DB credentials only via `.env` / Docker secrets, never in the compose file or image.
- Caddy `tls internal` for HTTPS on the local deploy (encryption in transit demo).
- No `privileged: true`, no host network, no Docker socket mounts; `read_only` root FS + `no-new-privileges` where possible; resource limits set.
- Conftest policies enforce the above; Checkov scans the Dockerfiles. Document deliberate skips with justification comments.
- Real deployment: `docker compose -f docker-compose.prod.yml up -d` on the laptop/VM (script in `scripts/deploy.sh`). Optional: register the laptop/VM as a GitHub self-hosted runner so `main` deploys automatically.

## Containers
- Multi-stage Dockerfiles; non-root `USER`; pinned versions (no `latest`); `.dockerignore`; `HEALTHCHECK`; no secrets baked into images.

## Application security controls (DAST/SAST should confirm)
Input validation, parameterized queries, authN/authZ on all mutating routes, rate limiting, secure cookies, CSP/security headers, dependency hygiene, no PII in logs, AI prompt-injection defences.

## Compliance mapping (for report/presentation)
The platform stores personal data (name, email, Google ID) and, in future, could take payments. We map pipeline checks to **PCI DSS v4** and **HIPAA Security Rule** controls as the "industry standards" evidence. (We do not claim certification; this shows control-to-check traceability.)

| Pipeline check | Control it evidences | Standard reference |
|---|---|---|
| Gitleaks (no hardcoded secrets) | Protect credentials / no hardcoded auth data | PCI DSS 6.2.4, 8.3; HIPAA §164.312(d) |
| Bandit / Semgrep SAST | Secure coding practices; common vuln prevention | PCI DSS 6.2.4, 6.3.2 |
| pip-audit / npm audit / Trivy | Identify and patch vulnerable components | PCI DSS 6.3.3, 11.3 |
| Checkov + Conftest (non-root, pinned images, DB not exposed, no privileged containers, secrets not in config) | Secure configuration, network restriction, protect stored data | PCI DSS 2.2, 1.3, 3.5; HIPAA §164.312(a)(1), §164.312(a)(2)(iv) |
| TLS / HTTPS config check | Encryption in transit | PCI DSS 4.2.1; HIPAA §164.312(e)(1) |
| Authn/authz tests (403 on non-owner) | Access control | PCI DSS 7.2; HIPAA §164.312(a)(1) |
| Audit logging of auth events | Logging and monitoring | PCI DSS 10.2; HIPAA §164.312(b) |
| ZAP baseline (DAST) | Regular vulnerability testing of web apps | PCI DSS 6.4, 11.3 |
| Gate that blocks deploy on failure | Change control / secure release | PCI DSS 6.5.1 |

Keep this table in the repo as `docs/COMPLIANCE_MATRIX.md` and update it as checks are added. Policy-as-code rules in `infra/policies/` should reference control IDs in comments.

## Demo plan (for the presentation)
1. Branch `demo/insecure`: intentionally add a hardcoded fake secret, an outdated dependency, a Dockerfile running as root with an unpinned `latest` image, Postgres port published to the host with a password in the compose file, and a SQL string concatenation.
2. Push → pipeline **fails** at Gitleaks, Bandit, pip-audit, Checkov, compliance gate. Show reports.
3. Fix each issue on a new commit → pipeline goes green → deploy → run ZAP → open live app.
4. Show the compliance matrix mapping each failure to its control.

## Deliverables checklist
- [ ] `ci.yml` with all stages and gating
- [ ] Checkov (Dockerfiles) passing + local deploy script
- [ ] Policy-as-code rules
- [ ] `docs/COMPLIANCE_MATRIX.md`
- [ ] Sample reports saved as artifacts
- [ ] Insecure-vs-fixed demo branches
- [ ] Architecture + pipeline diagram for the report
