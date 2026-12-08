# Compliance Matrix

Maps every security check we built to the **PCI DSS v4.0** and **HIPAA Security Rule (45 CFR §164.312)** controls it gives evidence for.

> **This is control-to-check traceability, not a certification.** ProblemHub is not PCI DSS or HIPAA certified or audited, and it stores no card or health data. The table shows which automated check would give evidence for each control if the platform had to comply.

**Latest green run on `main`:** [DevSecOps CI #47045153385](https://github.com/Ghina-Durrani/problemhub/actions/runs/47045153385), after PR #5. Every job passed, including deploy-and-dast. Reports are in its `reports-*` artifacts.

> **Fixed 2026-12-03 (PR #5):** before this date, steps that piped a scanner into `tee` (Conftest, `opa test`, hadolint/pre-commit, pip-audit, ruff, Trivy) could not fail their job, because there was no `pipefail`. The "Blocks deploy: yes" claims for those checks hold only from PR #5 onward. Earlier runs, such as 46921528704, do not prove them. The flaw was found by the insecure-vs-fixed demo (`docs/DEMO.md`).

**"Blocks deploy?" means:** the check runs in a CI job that `deploy-and-dast` depends on (`.github/workflows/ci.yml`), so a failure stops the staging deploy and the DAST scan. The `summary` job also fails the run. A *no* means the control is enforced at runtime or only reported.

CI job names: `pre-commit`, `secrets`, `backend`, `frontend`, `iac`, `compliance-gate`, `images`, `sonarqube`, `deploy-and-dast`.

## 1. Pipeline security checks

| Control | Standard ref | How we enforce it | Evidence (file + CI job) | Blocks deploy? |
|---|---|---|---|---|
| No hardcoded secrets in code or git history | PCI DSS 6.2.4, 8.3.1, 8.3.2; HIPAA §164.312(d) | Gitleaks scans the **full git history** (fetch-depth 0). Reviewed false positives are listed by exact fingerprint. | `.gitleaksignore`; `reports/gitleaks.sarif` (also in code scanning) — job **secrets** | yes |
| Secrets stopped before they are committed | PCI DSS 6.2.4, 8.3.2; HIPAA §164.312(d) | pre-commit hooks `gitleaks` and `detect-private-key` run on each commit, and again in CI on all files | `.pre-commit-config.yaml` — job **pre-commit** | yes |
| Secure coding: Python SAST | PCI DSS 6.2.4, 6.3.2 (bespoke software inventory/review) | Bandit; fails on medium or high severity | `reports/bandit.json` — job **backend** | yes |
| Code quality and lint (Python, TS, Dockerfiles) | PCI DSS 6.2.3 (code reviewed before release), 6.2.4 | ruff check + `ruff format --check`, ESLint, `tsc`, hadolint | `backend/pyproject.toml`, `frontend/eslint.config.mjs`, `.hadolint.yaml`; `reports/ruff.txt` — jobs **backend**, **frontend**, **pre-commit** | yes |
| Static analysis quality gate | PCI DSS 6.2.3, 6.2.4, 6.3.2 | SonarQube gate "ProblemHub": coverage ≥ 70%, 0 bugs, 0 vulnerabilities, security, reliability and maintainability ratings all A | `scripts/sonar_scan.sh`, `sonar-project.properties`; `reports/sonar-gate.json`, `reports/sonar-measures.json` — job **sonarqube** | yes |
| Vulnerable dependencies (SCA) | PCI DSS 6.3.1, 6.3.3, 11.3.1 | pip-audit (Python, all known vulns) and `npm audit --audit-level=high` | `backend/requirements.txt`, `frontend/package-lock.json`; `reports/pip-audit.txt`, `reports/npm-audit.json` — jobs **backend**, **frontend** | yes |
| Vulnerable OS packages and libraries in images | PCI DSS 6.3.3, 11.3.1 | Trivy on both built images; fails on HIGH/CRITICAL CVEs that have a fix (`--ignore-unfixed`, see `docs/DECISIONS.md`). Full list goes to code scanning. | `reports/trivy-{backend,frontend}.{txt,sarif}` — job **images** | yes |
| Secure container image configuration | PCI DSS 2.2.1, 2.2.5, 2.2.6 | Checkov `dockerfile` framework on both Dockerfiles (195 checks), plus Checkov `secrets` on the Dockerfiles and `docker-compose*.yml` | `backend/Dockerfile`, `frontend/Dockerfile`; `reports/checkov/` — job **iac** | yes |
| Policy rules are themselves tested | PCI DSS 6.2.4, 12.4 (governance) | `opa test infra/policies`: unit tests prove that each rule denies a bad config and allows a good one | `infra/policies/*_test.rego`; `reports/opa-test.txt` — job **compliance-gate** | yes |
| Database schema changes are controlled | PCI DSS 6.5.1 (change management) | `alembic check` fails if the models and migrations differ. The DB is only changed by reviewed migrations. | `backend/alembic/versions/` — job **backend** | yes |
| Web app vulnerability testing (DAST) | PCI DSS 6.4.1, 11.3.1; HIPAA §164.308(a)(8) (evaluation) | OWASP ZAP baseline against the deployed staging stack, through Caddy over HTTPS. Fails on any Medium/High alert unless it is listed with a reason. | `scripts/zap_scan.sh`, `scripts/zap_gate.py`, `infra/zap/accepted-risks.tsv`, `infra/zap/rules.tsv`; `reports/zap/` — job **deploy-and-dast** | yes (fails the release run) |
| Release is gated on all checks | PCI DSS 6.5.1, 6.5.2 | `deploy-and-dast` runs only on `main` and `needs` every gate. Failed checks stop the deploy. | `.github/workflows/ci.yml` — all jobs + **summary** | yes |
| Supply-chain integrity of the pipeline | PCI DSS 6.3.2, 6.4.3 | Every GitHub Action and pre-commit hook is pinned to a commit SHA. Tool images and base images are pinned (base images also by `@sha256` digest). Jobs get minimal `permissions`. | `.github/workflows/ci.yml`, `.pre-commit-config.yaml` — job **compliance-gate** (DF-01) | yes |

## 2. Policy-as-code rules (OPA / Conftest)

These run in job **compliance-gate** against `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` and `docker-compose.prod.yml`. Output: `reports/conftest-*.txt`. **All of them block the deploy.**

| Rule | Control | Standard ref | How we enforce it | Evidence (file) |
|---|---|---|---|---|
| DF-01 | Immutable, pinned base images | PCI DSS 6.3.3, 2.2.1 | Each external `FROM` needs `@sha256:` and no `latest` tag | `infra/policies/image_build.rego` |
| DF-02 | Containers run as non-root | PCI DSS 2.2.5; HIPAA §164.312(a)(1) | The final stage must set a non-root `USER` | `infra/policies/image_build.rego` |
| DF-03 | Detect failure of critical services | PCI DSS 10.7.2 | The final stage must define a `HEALTHCHECK` | `infra/policies/image_build.rego` |
| DF-04 | No secrets baked into images | PCI DSS 8.3.2, 6.2.4; HIPAA §164.312(d) | `ENV`/`ARG` names that look like secrets are denied | `infra/policies/image_build.rego` |
| DF-05 | No unverified remote code at build time | PCI DSS 6.2.4, 6.3.2 | No `ADD <url>`, no `curl \| sh` | `infra/policies/image_build.rego` |
| DF-06 | Least privilege inside images | PCI DSS 2.2.4, 7.2.1 | No `sudo` | `infra/policies/image_build.rego` |
| CO-01 | No container escape to the host | PCI DSS 2.2.5, 1.3.1; HIPAA §164.312(a)(1) | No `privileged`, host network/pid/ipc, or Docker socket mount | `infra/policies/compose.rego` |
| CO-02 | Database and API not exposed to the network | PCI DSS 1.3.1, 1.4.2; HIPAA §164.312(a)(1) | `db` publishes no port; the backend port binds to `127.0.0.1` only | `infra/policies/compose.rego` |
| CO-03 | No plaintext credentials in config | PCI DSS 3.5.1, 8.3.2; HIPAA §164.312(a)(2)(iv) | No literal passwords or secrets in `environment`, no passwords inside URLs | `infra/policies/compose.rego` |
| CO-04 | Pinned third-party images | PCI DSS 6.3.3 | Every `image:` has a version tag and is not `latest` | `infra/policies/compose.rego` |
| CO-05 | No privilege escalation | PCI DSS 2.2.5 | `security_opt: no-new-privileges:true` on every service | `infra/policies/compose.rego` |
| PR-01 | Single entry point | PCI DSS 1.3.1, 1.4.1 | Only `caddy` (HTTPS) publishes ports; admin UIs only on `127.0.0.1` | `infra/policies/compose_prod.rego` |
| PR-02 | Network segmentation for stored data | PCI DSS 1.3.1, 1.4.4; HIPAA §164.312(a)(1) | `db` sits only on `internal: true` networks (no route out) | `infra/policies/compose_prod.rego` |
| PR-03 | Hardened containers | PCI DSS 2.2.5, 2.2.6 | `read_only` root FS, `cap_drop: [ALL]` (only justified `cap_add`), third-party services run non-root | `infra/policies/compose_prod.rego` |
| PR-04 | Availability / resource exhaustion | PCI DSS 6.4 (availability); HIPAA §164.308(a)(7) | A memory limit on every service | `infra/policies/compose_prod.rego` |
| PR-05 | Logs retained and rotated | PCI DSS 10.2, 10.5.1; HIPAA §164.312(b) | `logging.options.max-size` on every service | `infra/policies/compose_prod.rego` |
| PR-06 | Secrets loaded from a protected file | PCI DSS 8.3.2, 3.5.1 | Services load secrets through `env_file` (gitignored, created by `scripts/gen-env.sh`) | `infra/policies/compose_prod.rego` |

## 3. Application and runtime controls

| Control | Standard ref | How we enforce it | Evidence (file + CI job) | Blocks deploy? |
|---|---|---|---|---|
| Encryption in transit | PCI DSS 4.2.1; HIPAA §164.312(e)(1), §164.312(e)(2)(ii) | Caddy terminates TLS (`tls internal`), redirects HTTP to HTTPS, and sends HSTS. The deploy smoke test fails if HSTS or the redirect is missing. | `infra/caddy/Caddyfile`, `scripts/deploy.sh` — job **deploy-and-dast** | yes |
| Security headers (CSP, nosniff, framing, HSTS) | PCI DSS 6.4.1, 6.2.4 | Middleware on API responses; `proxy.ts` on pages. Tested in pytest, and also checked by ZAP. | `backend/tests/test_hardening.py::test_security_headers`, `::test_hsts_in_production`, `frontend/proxy.ts` — jobs **backend**, **deploy-and-dast** | yes |
| Access control: owner-only edit/delete (403 for non-owners) | PCI DSS 7.2.1, 7.2.2; HIPAA §164.312(a)(1) | Authorization check on every mutating endpoint | `backend/tests/test_problems.py::test_non_owner_cannot_update`, `::test_non_owner_cannot_delete`, `backend/tests/test_projects.py::test_owner_updates_and_deletes`, `backend/tests/test_profiles.py::test_submitter_cannot_create_profile` — job **backend** | yes |
| Strong authentication | PCI DSS 8.3.1, 8.6.3; HIPAA §164.312(d) | Google ID token verified server-side. The short-lived app JWT is kept inside the encrypted, `httpOnly` Auth.js session cookie (`frontend/auth.ts`). Forged or expired tokens are rejected. Mock login is refused when `ENVIRONMENT=production`. | `backend/tests/test_me.py::test_me_rejects_invalid_tokens`, `backend/tests/test_config.py`, `backend/app/core/config.py` — job **backend** | yes |
| Rate limiting (brute force, abuse) | PCI DSS 8.3.4, 6.4.1 | slowapi limits on auth, write and AI-retry endpoints (per user or per IP). Caddy replaces client-sent `X-Forwarded-For`, so clients cannot spoof their IP. | `backend/app/core/rate_limit.py`; `backend/tests/test_auth.py::test_rate_limit_10_per_minute`, `backend/tests/test_hardening.py::test_write_endpoints_limited_per_user`, `backend/tests/test_ai_analysis.py::test_retry_rate_limited_per_user` — job **backend** | yes |
| Audit logging of auth events, without PII | PCI DSS 10.2.1, 10.2.1.4, 10.2.2; HIPAA §164.312(b) | `audit` logger records login success/failure and role changes, with user id only (no email) | `backend/app/api/routes/auth.py`, `backend/app/api/routes/users.py`; `backend/tests/test_auth.py::test_failed_login_audit_log_has_no_pii` — job **backend** | yes |
| Personal data never exposed publicly | PCI DSS 3.3, 7.2; HIPAA §164.312(a)(1), §164.502(b) (minimum necessary) | Public responses never include the submitter's email | `backend/tests/test_hardening.py::test_public_endpoints_never_expose_emails`, `backend/tests/test_problems.py::test_detail_is_public_and_never_leaks_email` — job **backend** | yes |
| Input validation / injection prevention | PCI DSS 6.2.4 | Pydantic validation on every request, SQLAlchemy ORM only (Bandit flags raw SQL), zod on frontend forms. AI input is treated as untrusted (`docs/07-AI_INTEGRATION.md`). | `frontend/tests/validation.test.ts`, `backend/tests/test_ai_analysis.py::test_output_limits_enforced` — jobs **backend**, **frontend** | yes |
| Monitoring and alerting | PCI DSS 10.4.1, 10.7.2, 11.5; HIPAA §164.308(a)(1)(ii)(D), §164.312(b) | Prometheus alerts `BackendDown`, `HighErrorRate`, `SuspiciousClientErrors` (4xx spike = probing or brute force) and `SlowApi`; Grafana dashboard | `infra/monitoring/alerts.yml`, `infra/monitoring/prometheus.yml` — runtime (`MONITORING=1 bash scripts/deploy.sh`), not a CI job | no |
| Data at rest isolated | PCI DSS 3.5.1, 1.4.4; HIPAA §164.312(a)(2)(iv) | Postgres data lives on a named volume, on an internal-only network, and credentials come only from the env file (PR-02, PR-06, CO-03). Disk encryption is left to the host (local deployment). | `docker-compose.prod.yml` — job **compliance-gate** | yes |

## Not covered (honest gaps)

- No encryption at rest inside Postgres itself; it depends on host disk encryption (local laptop/VM deployment, see `docs/DECISIONS.md`).
- Caddy uses a local CA (`tls internal`), so certificates aren't publicly trusted. That is fine for the local demo but not for a public deployment.
- Prometheus alerts are not routed to a pager or Alertmanager receiver; they are visible in Prometheus and Grafana only.
