# Frontend Pages & Components (Next.js App Router, TS, Tailwind, shadcn/ui)

## Routes
| Route | Rendering | Auth | Content |
|---|---|---|---|
| `/` | SSR | public | Hero ("Turn real problems into real projects"), search box, latest problems, how-it-works, CTA buttons |
| `/problems` | SSR (searchParams) | public | Search bar, category + complexity filters, sort, results grid, pagination |
| `/problems/[slug]` | SSR + ISR 60s | public | Original problem block · "AI-generated analysis" block (polls while pending) · Projects list · "Showcase Your Project" CTA (students) |
| `/problems/new` | client | submitter | Problem form |
| `/problems/[slug]/edit` | client | owner | Edit form |
| `/problems/[slug]/showcase` | client | student | Showcase form (title, description, tech tags, GitHub, demo, other links, image URLs) |
| `/projects/[slug]` | SSR | public | Project detail, links, student card, link back to problem |
| `/students/[username]` | SSR | public | Public profile + their projects |
| `/login` | client | public | "Sign in with Google" button |
| `/onboarding` | client | logged-in, no role | Choose role → student profile form if student |
| `/dashboard` | client | logged-in | Role-based: my problems or my projects |
| `/settings` | client | logged-in | Profile edit (students), email notification toggle |
| `/sitemap.xml`, `/robots.txt` | route handlers | public | SEO |

## Middleware
Protect `/problems/new`, `/problems/*/edit`, `/problems/*/showcase`, `/dashboard`, `/settings`, `/onboarding`. Redirect logged-in users with `role == null` to `/onboarding`.

## Key components
`Navbar` (logo, Browse, Submit a Problem / Showcase, auth menu) · `SearchBar` · `ProblemCard` · `CategoryFilter` · `ComplexityBadge` · `AnalysisPanel` (sections: Summary, Possible solutions, Suggested tech, Implementation approach, Complexity, Existing solutions, Resources; skeleton + status states) · `ProjectCard` · `ProjectForm` · `ProblemForm` · `TagInput` · `EmptyState` · `Pagination` · `Toast`.

## UX notes
- Clearly separate **"Submitted by the community"** (original) from **"AI-generated analysis"** (with a small "AI" badge and disclaimer: may contain mistakes).
- Show "Analysis in progress…" skeleton, "Analysis failed — Retry" button.
- Student CTA on problem page: "Showcase Your Project". Non-logged-in users see "Sign in to showcase".
- Friendly empty states ("No solutions yet — be the first to build one").
- Mobile first; clean, minimal; light theme with one accent colour; dark mode optional.
- API client in `frontend/lib/api.ts` (typed fetch wrapper; server and client variants).
