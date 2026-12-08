# Pipeline demo: insecure vs fixed

Shows the DevSecOps pipeline (`.github/workflows/ci.yml`) blocking five deliberate security mistakes, then passing once each one is fixed. Controls are taken from `docs/COMPLIANCE_MATRIX.md`.

| Branch | Content | Expected pipeline |
|---|---|---|
| `demo/insecure` | `main` + **one** commit with all five issues | ❌ red: several gates fail, deploy never runs |
| `demo/fixed` | `demo/insecure` + one commit per fix + a test | ✅ green (deploy-and-dast is skipped: it only runs on `main`) |

> **Never merge either demo branch into `main`.** They exist only for the demo. `demo/**` pushes run the full pipeline (`on.push.branches`), but the deploy job runs only on `main`.

## The five planted issues and what catches them

| # | Planted issue (in `demo/insecure`) | CI job → step that fails | Finding | Control (standard ref) |
|---|---|---|---|---|
| 1 | Fake hardcoded API key `MAIL_API_KEY = "dmo_…"` in `backend/app/services/email.py` (made-up format, so GitHub push protection does not block it) | **secrets** → Gitleaks (full history) | `generic-api-key` | No hardcoded secrets — PCI DSS 6.2.4, 8.3.1, 8.3.2; HIPAA §164.312(d) |
| 2 | Outdated, vulnerable `jinja2==2.11.3` in `backend/requirements.txt` | **backend** → SCA (pip-audit) | several PYSEC advisories (fixed in 3.1.3–3.1.6) | Vulnerable dependencies — PCI DSS 6.3.1, 6.3.3, 11.3.1 |
| 3 | `backend/Dockerfile` on unpinned `python:latest`, final stage runs as **root** (`USER app` removed) | **compliance-gate** → Dockerfiles; **iac** → Checkov; **pre-commit** → hadolint; **images (backend)** → Trivy | `DF-01` (not pinned by digest / `latest`), `DF-02` (no non-root USER); `CKV_DOCKER_7`; `DL3007`; Trivy: 5 HIGH in the Python runtime of `python:latest` | Pinned images — PCI DSS 6.3.3, 2.2.1; non-root — PCI DSS 2.2.5, HIPAA §164.312(a)(1) |
| 4 | `docker-compose.yml`: Postgres publishes `5432:5432` and `POSTGRES_PASSWORD: problemhub123` is written inline | **compliance-gate** → Compose files; **iac** → Checkov secrets | `CO-02` (db must not publish a port), `CO-03` (plaintext password); `CKV_SECRET_6` | DB not exposed — PCI DSS 1.3.1, 1.4.2, HIPAA §164.312(a)(1); no plaintext credentials — PCI DSS 3.5.1, 8.3.2, HIPAA §164.312(a)(2)(iv) |
| 5 | Raw SQL built by string concatenation in `count_problems_with_title()` (`backend/app/services/problems.py`) | **backend** → SAST (Bandit) | `B608` hardcoded_sql_expressions (CWE-89) | Secure coding / injection — PCI DSS 6.2.4 |

Other effects on `demo/insecure`:
- **sonarqube** is *skipped* because it needs `backend` to pass.
- **summary** fails, so the whole run is red.
- **deploy-and-dast** never runs. That is the release gate (PCI DSS 6.5.1).

All the issues above were checked locally with the same tool versions, and confirmed in CI:
- `demo/insecure`, [run 47046093909](https://github.com/Ghina-Durrani/problemhub/actions/runs/47046093909): ❌ secrets, backend (Bandit + pip-audit), iac, compliance-gate (DF-01, DF-02, CO-02, CO-03), pre-commit (hadolint), images (backend). sonarqube and deploy-and-dast were skipped.
- `demo/fixed`, [run 47046450252](https://github.com/Ghina-Durrani/problemhub/actions/runs/47046450252): ✅ every gate passed (deploy-and-dast skipped: not `main`).

## Pipeline weaknesses the demo uncovered

The first `demo/insecure` run ([47042598701](https://github.com/Ghina-Durrani/problemhub/actions/runs/47042598701), 2026-12-03) was red, but for fewer reasons than expected. Two flaws in the pipeline itself were found and fixed in PR #5:

1. **No `pipefail`: piped scanners could not fail.** Without an explicit `shell:`, GitHub runs steps with `bash -e`, so `conftest … | tee report.txt` took `tee`'s exit code (always 0). compliance-gate, pre-commit (hadolint) and pip-audit went green despite their findings. Before the fix this was also true on `main`, though `main` had no hidden findings (PR #5's own run stayed green). **Fix:** `defaults.run.shell: bash` makes GitHub use `bash -eo pipefail`.
2. **Gitleaks scanned every branch.** Its default is `git log --all`, and `fetch-depth: 0` fetches all branches. Once `demo/insecure` existed, its deliberate fake key failed the secrets job on `main` and every other branch. **Fix:** scan the full history of the commit under test (`--log-opts="--full-history HEAD"`). Each branch's own run scans that branch.

Lesson: a security gate has to be tested with a known-bad input, or a gate that "passes" might not be checking anything.

## Fixes in `demo/fixed` (one commit each)

| Commit | Fixes |
|---|---|
| `fix(security): remove hardcoded email API key, read it from the environment` | #1. The key stays in git history, so treat it as leaked: **rotate it first**. Then the reviewed finding is recorded by exact fingerprint in `.gitleaksignore`. A new leak anywhere still fails the scan. |
| `fix(deps): drop unused jinja2 2.11.3 (known CVEs)` | #2 |
| `fix(docker): pin base image by digest and run as non-root user` | #3 |
| `fix(compose): do not publish Postgres; password only from .env` | #4 |
| `fix(security): parameterized query for title duplicate check (SQL injection)` | #5: ORM `select(...).where(Problem.title == title)` with a bound parameter |
| `test: title duplicate check treats injection payloads as plain text` | Proves #5: `x' OR '1'='1` is treated as a title, not as SQL |

## Presentation steps (about 10 minutes)

1. **Shift-left first (local).** With hooks installed (`pre-commit install`), check out `demo/insecure` and run `pre-commit run --all-files`. Hadolint fails on `python:latest` before anything reaches GitHub. (With hooks installed, the demo commit itself needs `git commit --no-verify`: the hooks would block it.)
2. **Open the `demo/insecure` run** in GitHub Actions. Show the summary table: secrets, backend, iac, compliance-gate and pre-commit are ❌, sonarqube is skipped, and deploy is not reached.
3. **Drill into the failures.** Open each failed step log, or download the `reports-*` artifacts (`gitleaks.sarif`, `bandit.json`, `pip-audit.txt`, `checkov/`, `conftest-*.txt`). Show the **Security → Code scanning** tab (Gitleaks/Trivy SARIF).
4. **Map each failure to a control** using the table above and `docs/COMPLIANCE_MATRIX.md`. The rule IDs DF-01, DF-02, CO-02 and CO-03 appear in the Conftest messages, each with its PCI DSS reference.
5. **Walk through `demo/fixed` commit by commit** (`git log --oneline main..demo/fixed`). Explain each fix, especially that a leaked secret must be rotated, not just deleted.
6. **Open the `demo/fixed` run**: every gate is green, including the SonarQube quality gate.
7. **Show a green `main` run** with **deploy-and-dast**: the staging stack runs in the runner, `/health` answers, and the ZAP baseline gate passes. Open `reports-dast/zap/zap-report.html`.
8. Close with `docs/COMPLIANCE_MATRIX.md`: traceability, not certification.

## Re-running the demo

- Re-run a branch's pipeline from the Actions tab ("Re-run all jobs"). Or run `gh workflow run ci.yml --ref demo/insecure` (the `workflow_dispatch` trigger).
- To pick up new `main` changes, **merge** `main` into `demo/insecure` (no rebase, no force-push). The planted commit keeps its SHA, so its fingerprint in `.gitleaksignore` stays valid. Then rebuild `demo/fixed` on top of it. If the planted commit is ever re-created, put its new fingerprint in `.gitleaksignore` on `demo/fixed` (`gitleaks git` prints it).
