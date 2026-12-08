# Requirements

## Roles
- **Submitter**: posts problems, sees AI analysis and showcased projects on their problems, gets email when a project is linked.
- **Student**: has a profile, browses/searches problems, showcases projects, and may also post problems (but cannot showcase on their own problem).
- **Visitor (not logged in)**: can read all public problem and project pages and search. Cannot submit anything.
- Role is chosen once at onboarding after first Google login. (Updated decision 2026-12-02: students can also submit problems — see `DECISIONS.md`.)

## Functional requirements

### FR1 Authentication
- Sign in with Google only. No passwords stored.
- First login → onboarding page: choose role; students continue to profile setup.
- Logout. Session persists across refreshes.
- *Acceptance:* new Google user lands on onboarding; returning user lands on dashboard; invalid/expired token returns 401.

### FR2 Student profile
- Fields: `name` (from Google, editable), `username` (unique, 3–30 chars, `[a-z0-9_]`), `bio` (≤ 280), `university`, `degree`, `skills` (tag list, ≤ 20), `github_url` (optional), `portfolio_url` (optional).
- Public profile page `/students/[username]` lists their profile and showcased projects.
- *Acceptance:* duplicate username rejected with a clear message; URLs validated.

### FR3 Problem submission
- Fields: `title` (10–150), `description` (30–5000), `category` (one of seeded), `wants_to_buy` (bool), `estimated_budget` (optional, ≥ 0), `budget_currency`.
- Stored linked to submitter. Gets a unique SEO slug (`title-slug-xxxx`).
- Submitter can edit and delete their own problem; editing re-triggers AI analysis only if title/description changed.
- After submit, user is redirected to the problem page, which shows "Analysis in progress…" until ready.
- *Acceptance:* any user with a role (submitter or student) can create; non-owner edit/delete → 403.

### FR4 AI analysis
- Runs asynchronously after create (never blocks the request).
- Produces: summary, possible solutions, suggested tech/tools, implementation approach, complexity (easy/medium/hard + reason), existing solutions (with URLs from web search), useful resources.
- Stored in its own table; UI visually labels it "AI-generated analysis" and keeps it separate from the original text.
- Status: `pending → processing → completed | failed`. Failed analyses can be retried (owner or student button, rate limited).
- *Acceptance:* failure of AI never breaks problem creation; invalid AI output is validated and retried once.

### FR5 Discovery and search
- Search bar: keyword query over title + description (+ AI summary); filter by category; filter by complexity; sort by newest / most projects.
- Pagination (12 per page). Result card: title, short description, category, complexity badge, project count.
- Problem detail page: original problem, AI analysis, showcased projects, "Showcase Your Project" button (students only).
- *Acceptance:* search "inventory" finds problems mentioning inventory; empty state is friendly.

### FR6 Project showcase
- Fields: `title`, `description`, `technologies` (tags), `github_url`, `demo_url`, `other_links` (list of {label,url}), `media_urls` (image URLs; file upload is a stretch goal).
- Linked to exactly one problem; many projects per problem; a student can submit several.
- Owner can edit/delete. Shown on problem page and student profile.
- On create → email to problem submitter (if they have an account and notifications on).
- *Acceptance:* only students can create; email is sent asynchronously; failure to email never fails the request.

### FR7 Public visibility / SEO
- Problem pages, project pages, student profiles are server-rendered and indexable.
- `sitemap.xml`, `robots.txt`, per-page `<title>`/meta description/OpenGraph, JSON-LD (`CreativeWork` or `Article`).
- Hidden problems (`is_hidden`) are noindex and excluded from lists.
- Submitter email is never shown.

### FR8 Dashboard
- Submitter: my problems with status, analysis state, project counts.
- Student: my projects, quick link to browse problems.

## Non-functional requirements
- Responsive UI (mobile first).
- API p95 < 500 ms excluding AI.
- All endpoints validated, rate limited, and tested.
- Accessible basics (labels, alt text, keyboard nav).
- Entire stack runs with `docker compose up`.
- Deployable via the CI/CD pipeline with security gates.

## Out of scope
See `CLAUDE.md` → "OUT of scope".
