# REST API Spec — base path `/api/v1`

Auth: `Authorization: Bearer <JWT>`. Errors use `{ "detail": "message" }` with proper status codes (400/401/403/404/409/422/429).
Auto docs at `/docs` (FastAPI). Pagination: `?page=1&page_size=12` → `{ items, total, page, page_size }`.

## Auth & users
| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/auth/google` | none | Body `{id_token}` → verify, upsert user → `{access_token, token_type, expires_in, user, is_new}`. 401 invalid/expired/forged/wrong-audience/unverified-email token; 409 account conflict; 429 rate limit |
| GET | `/me` | any user | Current user incl. own email (+ student profile if any). 401 without valid token |
| POST | `/me/role` | user w/o role | Body `{role: "submitter"\|"student"}` → updated user. 409 if a role is already set; 422 invalid role |
| PUT | `/me/profile` | student | Create/update student profile (also updates name) → `MeOut`. 409 username taken; 403 not a student; 422 validation (username `^[a-z0-9_]{3,30}$`, lowercased, not reserved; bio ≤ 280; ≤ 20 skills ≤ 40 chars; http(s) URLs, GitHub must be github.com) |
| PATCH | `/me/settings` | any user | `{email_notifications: bool}` → `MeOut` |
| GET | `/students/{username}` | public | Public profile + their projects (no email, no ids), case-insensitive. 404 unknown |

## Categories
| GET | `/categories` | public | List all categories |

## Problems
| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/problems` | public | Search/list. Query: `q`, `category` (slug), `complexity`, `sort=newest\|projects`, `page`, `page_size` |
| POST | `/problems` | submitter or student | Create; returns problem; starts AI analysis in background |
| GET | `/problems/{slug}` | public | Detail: problem + analysis + projects (summary list) |
| PUT | `/problems/{slug}` | owner | Edit; re-run analysis if title/description changed |
| DELETE | `/problems/{slug}` | owner | Delete (cascades) |
| GET | `/problems/{slug}/analysis` | public | `{status, summary, possible_solutions, suggested_tech, implementation_approach, complexity, complexity_reason, existing_solutions, resources, error, updated_at}` for polling |
| POST | `/problems/{slug}/analysis/retry` | owner or student | Re-run after `failed` → analysis (`pending`). 409 if not failed or 3 attempts used; 403 other submitters; 429 after 3/hour/user |
| GET | `/me/problems` | submitter or student | My problems with analysis status + project counts |

`GET /problems`: `q` (≤ 200 chars, PostgreSQL `websearch_to_tsquery` — supports quotes, `OR`, `-word`; searches title, description and AI summary), `category`, `complexity` (easy|medium|hard), `sort` (newest|projects|relevance; default relevance when `q` is set), `page`, `page_size` (≤ 50). Body for POST/PUT: `{title (10–150), description (30–5000), category (slug), wants_to_buy, estimated_budget (≥0, 2 decimals, kept only if wants_to_buy), budget_currency (3 letters)}`. Unknown category → 422 `"Unknown category"`. `GET /problems/{slug}` with the owner's token adds `is_owner: true` and shows hidden problems to their owner. DELETE → 204.

Problem response fields: `id, slug, title, description, category{slug,name}, wants_to_buy, estimated_budget, budget_currency, created_at, submitter{display_name}` — **never email**.

## Projects
| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/problems/{slug}/projects` | student | Showcase a project for this problem; triggers email to submitter. 409 if the student has no profile yet. Body: `title (5–150), description (30–5000), technologies (≤20), github_url (github.com), demo_url, other_links (≤5 {label,url}), media_urls (≤6 https)` |
| GET | `/projects/{slug}` | public | Project detail (+ student summary + linked problem) |
| PUT | `/projects/{slug}` | owner | Edit |
| DELETE | `/projects/{slug}` | owner | Delete |
| GET | `/me/projects` | student | My projects |

## SEO helpers
| GET | `/sitemap-data` | public | `{problems:[{slug,updated_at}], projects:[...], students:[...]}` for sitemap.xml (non-hidden only) |
| GET | `/health` | public | `{status:"ok"}` for container/CI health checks (outside `/api/v1` is fine too) |

## Rate limits (slowapi)
- `/auth/google`: 10/min/IP
- POST/PUT/PATCH/DELETE endpoints: 30/min/user (each endpoint has its own budget)
- `analysis/retry`: 3/hour/user
- All GETs: 120/min/IP (`/health` unlimited)
- Exceeding a limit returns `429`. Every route has an explicit decorator (see `docs/DECISIONS.md`).

## Security headers
Every API response: `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; ...`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, COOP/CORP. `Cache-Control: no-store` whenever a bearer token is sent; HSTS in production. `/docs` and `/openapi.json` are disabled in production.

## Validation notes
- URLs must be `http(s)`. Reject `javascript:` etc.
- Strip/limit tag arrays; trim all strings.
- Slug generation: slugify(title) + `-` + 6 random chars; ensure unique.
