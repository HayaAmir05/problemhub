# Database Schema (PostgreSQL 16, SQLAlchemy 2 + Alembic)

All PKs are `UUID` (default `gen_random_uuid()`); all tables have `created_at`, `updated_at` (timestamptz, UTC).

## users
| col | type | notes |
|---|---|---|
| id | uuid PK | |
| google_sub | text unique not null | Google account id |
| email | text unique not null | never exposed publicly |
| name | text not null | |
| avatar_url | text null | |
| role | enum(`submitter`,`student`) null | null until onboarding |
| email_notifications | bool default true | |

## student_profiles
| col | type | notes |
|---|---|---|
| user_id | uuid PK FK users(id) on delete cascade | 1:1 |
| username | text unique not null | `^[a-z0-9_]{3,30}$` |
| bio | text null | ≤ 280 |
| university | text null | |
| degree | text null | |
| skills | text[] default '{}' | ≤ 20 |
| github_url | text null | |
| portfolio_url | text null | |

## categories (seeded)
| col | type |
|---|---|
| id | smallint PK |
| slug | text unique |
| name | text |

Seed: `education-learning` Education and Learning · `business-small-business` Business and Small Businesses · `productivity-daily-life` Productivity and Daily Life · `healthcare-wellbeing` Healthcare and Wellbeing · `finance-record-keeping` Finance and Record Keeping · `environment-community` Environment and Community · `other` Other.

## problems
| col | type | notes |
|---|---|---|
| id | uuid PK | |
| submitter_id | uuid FK users(id) | |
| category_id | smallint FK categories(id) | |
| title | text not null | 10–150 |
| slug | text unique not null | |
| description | text not null | 30–5000 |
| wants_to_buy | bool default false | |
| estimated_budget | numeric(12,2) null | |
| budget_currency | text default 'USD' | |
| is_hidden | bool default false | soft moderation |
| search_vector | tsvector | GIN index |

Indexes: `GIN(search_vector)`, `(category_id)`, `(created_at desc)`, `(submitter_id)`.

## problem_analyses (AI output, separate from the problem)
| col | type | notes |
|---|---|---|
| id | uuid PK | |
| problem_id | uuid unique FK problems(id) on delete cascade | 1:1 |
| status | enum(`pending`,`processing`,`completed`,`failed`) | |
| summary | text null | |
| possible_solutions | jsonb null | `[{title, description}]` |
| suggested_tech | jsonb null | `[{name, purpose}]` |
| implementation_approach | text null | markdown steps |
| complexity | enum(`easy`,`medium`,`hard`) null | |
| complexity_reason | text null | |
| existing_solutions | jsonb null | `[{name, url, description}]` |
| resources | jsonb null | `[{title, url}]` |
| model | text null | model used |
| error | text null | |
| attempts | int default 0 | |

## projects (showcase)
| col | type | notes |
|---|---|---|
| id | uuid PK | |
| problem_id | uuid FK problems(id) on delete cascade | |
| student_id | uuid FK users(id) | must have role student |
| title | text not null | |
| slug | text unique not null | |
| description | text not null | |
| technologies | text[] default '{}' | |
| github_url | text null | |
| demo_url | text null | |
| other_links | jsonb default '[]' | `[{label, url}]` |
| media_urls | text[] default '{}' | image URLs |
| is_hidden | bool default false | |

Indexes: `(problem_id)`, `(student_id)`.

## Relationships
users 1—1 student_profiles · users 1—N problems · problems 1—1 problem_analyses · problems 1—N projects · users(student) 1—N projects · categories 1—N problems.

## Migrations
First migration creates everything + seeds categories + creates the tsvector trigger/function. Never edit the DB manually.
