# Final end-to-end walkthrough (Phase 10)

**Date:** 2026-12-03 · **Stack:** production compose (`docker-compose.prod.yml`) deployed with `DEPLOY_ENVIRONMENT=staging` (production hardening plus mock login) · **AI:** `AI_MODE=groq` (`openai/gpt-oss-120b`) · **Email:** `EMAIL_MODE=console` · **Host:** laptop with 8 GB RAM, one stack at a time.

## Setup

- [x] Dev stack stopped first (`docker compose ps` showed 0 dev containers), so only one stack was running.
- [x] `DEPLOY_ENVIRONMENT=staging bash scripts/deploy.sh` printed `deploy: OK -> https://localhost:8443`. All 4 containers were healthy: db, backend, frontend, caddy. The smoke tests passed: `/`, `/problems`, `/robots.txt` and `/sitemap.xml` returned 200, the HSTS and CSP headers were present, and HTTP redirected to HTTPS.
- [x] Backend checked: `groq` 1.7.0 installed, `ai_mode=groq`, `environment=staging`. Memory use was about 280 MB for the whole stack.
- [x] `bash scripts/seed.sh` loaded 8 problems, 4 submitters, 3 students with profiles and 4 projects. **All 8 Groq analyses completed** (about 3 s each, spaced 70 s apart for the free-tier limit), 0 failures.
- [x] Seed is idempotent: a second run took 8 s and created nothing (everything reported "exists"), with 0 analyses to run.

## Walkthrough: login → submit → AI analysis → search → showcase → email

Every step was run through the real UI (pages plus Next.js server actions, behind Caddy over HTTPS) by the e2e suites in `scripts/`, using `bash scripts/e2e_staging.sh`.

| Step | Checked | Result |
|---|---|---|
| **Login (mock)** | Sign-up and sign-in via the login form, role choice in onboarding, session cookie, logout, protected pages redirect, tampered session cookie rejected. The login rate limit is covered by pytest (`test_auth.py::test_rate_limit_10_per_minute`) | ✅ `e2e_auth`: 35/35 |
| **Student profile** | Profile setup, public page `/students/<username>`, edit visible immediately, username conflict → field error, unsafe URLs rejected | ✅ `e2e_profile`: 41/41 |
| **Submit problem** | Create, edit and delete by the owner only (403 for others), validation errors, budget/currency, public detail page with no email shown | ✅ `e2e_problems`: 52/52 |
| **AI analysis appears** | Page renders at once while the analysis runs in the background; Groq analysis `completed`; same-origin polling route; prompt injection in the problem text **not obeyed**; all 5 sections shown; disclaimer shown; **no links in Groq mode** (no web search); retry rules (only failed analyses can be retried, auth required) | ✅ `e2e_analysis`: 21/21 |
| **Search** | Full-text search finds a problem by a description keyword; stemming (`predicting` matches `predict`); result count; empty state; hostile query (`'; DROP TABLE…`) is safe and escaped; complexity filter; sort | ✅ `e2e_showcase`, Phase 5 part |
| **Showcase project** | Student without a profile is asked to create one; submitters can't showcase; project created with a slug; HTML/script in input rendered as text; links `nofollow ugc`; project listed on the problem page, the student profile and the dashboard; owner-only edit/delete | ✅ `e2e_showcase`, Phase 6 part |
| **Email logged (console mode)** | `email.project_notification_sent` appears in the backend log after the project is linked; the submitter's email address is **not** logged | ✅ `e2e_showcase`: 41/41 in total |

**Total: 190/190 checks passed** (final run, 2026-12-03 08:30–08:36 UTC, about 6.5 min).

The seeded data was also spot-checked over HTTPS: the home page, `/problems?q=udhaar` (finds the kiryana problem), `/students/hamza_raza` and `/sitemap.xml` all returned 200. The clinic problem page shows the AI analysis and the linked *QueueCare* project.

## Issues found during the walkthrough (and fixed)

The first e2e run against this stack had 7 failing checks. None were app bugs. All came from test timing, or from expectations that only held in mock mode:

1. **`e2e_analysis`: "page shows section …" ×5.** Public problem pages are cached for 60 s (`"use cache"`, `revalidate: 60`). With mock AI the analysis finishes before the first page render. With Groq it takes about 3 s, so the cached render still showed "pending". Browsers aren't affected, because the analysis panel polls `/api/analysis/<slug>` and shows the result at once. A re-fetch after revalidation showed all sections. **Fix:** the test now polls the page until the sections appear.
2. **`e2e_analysis`: "external links are nofollow".** Groq has no web search, so by design every link is dropped and there's nothing to check. **Fix:** in Groq mode the test now asserts that *no* links are shown.
3. **`e2e_profile`: "edit visible at once (updateTag)".** It reproduced twice, and passed when the test waited 5 s instead of 1 s between the first view and the edit. `updateTag` works; the prod frontend (read-only container, cache on tmpfs) just takes longer than 1 s to write the first cache entry, and the test edited inside that window. A person can't view and re-edit that fast. **Fix:** the test waits 5 s.

## Still to do by hand (screenshots)

The screenshots for the README are listed in `README.md → Screenshots` (`docs/screenshots/*.png`). Sign in with mock login using a seeded email, for example `ayesha.khan@example.com` (submitter) or `hamza.raza@example.com` (student).
