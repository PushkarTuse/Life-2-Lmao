# Roadmap

Last updated: 2026-05-04
Current status: MVP v0.12.3 is deployed publicly with multi-domain taxonomy support, selectable freshness windows, simplified and detailed auth-gated PDF exports for `jobs_final`, and fresher-focused scoring/query/prestige updates; the Vercel frontend still uses a same-origin `/api` proxy to reduce mobile third-party cookie failures, and a real signed-in phone PDF confirmation is still pending
Current version: v0.12.3

## Operating rules

- Update this file whenever source strategy, data model, architecture, runtime flow, or hosting assumptions change.
- Update `docs/CODEBASE_SUMMARY.md` whenever a new code-bearing file is added or an existing file changes responsibility.
- Update `PROJECT_CONTEXT.md` whenever the quick handoff context changes.
- Append a dated note to the decision log for every material change.

## Product objective

Build a manual-triggered job discovery engine for Finance, Software Engineering, Graphic Design, and Ad Planning roles that:

- searches one major platform reliably first
- keeps only jobs from the selected `1h`, `6h`, `24h`, or `72h` freshness window
- prefers jobs from the last 2 hours without dropping the selected-window coverage
- targets 50+ jobs per run where LinkedIn actually supplies enough live data
- extracts salary text and numeric ranges when real evidence exists
- boosts reputed companies and higher-paying jobs
- exports ranked results into a truthful multi-sheet Excel workbook
- tracks who uses the product, how often they return, and whether runs/downloads succeed
- keeps internal engineering docs current as the codebase evolves

## Platform decision

Chosen platform for MVP: `linkedin_public`

Why it still wins:

- URL-driven recency filter using `f_TPR`
- recent-sort support on the public guest surface
- satisfied the one-platform MVP constraint
- produced real local and public workbooks without login

## Time-filter strategy

Selectable hard filter:

- 1 hour = `f_TPR=r3600`
- 6 hours = `f_TPR=r21600`
- 24 hours = `f_TPR=r86400`
- 72 hours = `f_TPR=r259200`

Priority pass:

- 2 hours = `f_TPR=r7200`, capped by the selected hard window

Recent sort:

- `sortBy=DD`

## Current architecture

```text
Anonymous page visit
  -> visitor/session bootstrap
  -> optional Google sign-in
  -> local frontend or public Vercel frontend
  -> same-origin /api proxy on Vercel for public browser auth/session traffic
  -> GET /taxonomy/options
  -> FastAPI auth + analytics endpoints
  -> FastAPI /runs endpoint
  -> RunOrchestrator
       -> shared taxonomy service
       -> external role taxonomy CSV
       -> domain-specific role expansion
       -> selected listing-time normalization
  -> LinkedInPublicScraper
       -> search URL builder
       -> listing fetch with HTTP status tracking
       -> detail fetch with retry/backoff
       -> salary extraction with evidence gate
       -> normalize
       -> progress callbacks
  -> Dedupe
  -> Scorer
  -> Excel exporter
  -> on-demand PDF exporter for jobs_final
  -> SQLite metadata + analytics + XLSX artifacts
  -> minimal /admin analytics dashboard
  -> Local Windows launcher scripts
  -> Public Vercel frontend
  -> Public Railway backend with mounted /app/data volume
```

## Runtime behavior

- `requests.Session().trust_env = False` is enforced in the LinkedIn adapter so broken proxy vars do not sink the run.
- The scraper records tested LinkedIn search URLs and status counts such as `200` and `429`.
- Role expansion now loads from `configs/job_role_queries.csv` using the normalized schema `domain,input_role,expanded_query,category,priority,tags`.
- The backend exposes `GET /taxonomy/options` so the frontend can render domains, role presets, and listing-time choices dynamically.
- `RunCreateRequest` now accepts `domain` and `listing_time_limit_hours` while remaining backward-compatible with old Finance-only callers.
- The `role_mapping` sheet now exports `domain`, `input_role`, `expanded_query`, `generated_query`, `category`, `priority`, `tags`, and `variant`.
- `RunRecord` persists phase, progress percent, current role, jobs found, and URLs visited so the frontend can resume honestly after refresh.
- `runs` now also persist `user_id`, `visitor_id`, and `session_id` for attribution.
- FastAPI serves the local frontend shell at `/`, plus `styles.css`, dynamic local `config.js`, `app.js`, `/admin`, and `admin.js`.
- The frontend now renders four domains and a selectable freshness window instead of a hardcoded Finance-only 24h flow.
- The frontend branding uses `LifeÂ²?` in plain text and `Life<sup>2</sup> ?` in the visible mark.
- The frontend reads its API base from `frontend/config.js`; on Vercel it now uses `window.location.origin + "/api"` so browser auth/session traffic is same-origin and rewritten to Railway.
- Production CORS is explicit and currently allows the Vercel frontend plus local development origins.
- Google sign-in uses backend-verified Google ID tokens and a short-lived signed `HttpOnly` auth cookie.
- The frontend now re-validates `GET /auth/me` immediately after Google sign-in and after authenticated `401` responses so the UI does not falsely appear signed in when the backend session is unavailable.
- Auth is considered configured only when a non-default 32+ character cookie secret and a real `GOOGLE_CLIENT_ID` are both present.
- `POST /runs` and workbook download are gated behind Google sign-in when auth env vars are configured.
- `GET /runs/{run_id}/download/pdf?sheet=jobs_final` is gated behind the same auth and ownership rules as workbook download.
- `GET /health/readiness` reports whether auth, analytics, admin token, geo, and origin configuration are actually ready for rollout.
- Anonymous visitor/session analytics use first-party backend ingestion with:
  - `visitor_id` in `localStorage`
  - `session_id` in `sessionStorage`
  - 30-second heartbeats
  - `sendBeacon` session close
- Analytics failures must not block browsing or curation UX.
- Public storage uses a Railway volume mounted at `/app/data` for SQLite and workbook artifacts.
- The scorer now prefers `configs/prestigious_companies.csv` for domain-scoped prestige and only falls back to the legacy TXT list for Finance compatibility.
- The scorer now also applies fresher-first penalties and boosts:
  - strong negative weight for obvious senior titles such as `Vice President`, `Director`, `Manager`, `Lead`, `Principal`, `Head`, and `Senior`
  - strong positive weight for titles such as `Analyst`, `Associate`, `Junior`, `Fresher`, `Trainee`, `Graduate`, and `SDE I`
  - experience-range and description-signal adjustments that favor `0-2 years` and demote `5+ years` / managerial requirements
- The LinkedIn adapter no longer uses a Finance-only relevance fallback, so non-Finance domains are filtered only by their actual selected role/query terms.
- Terminal run status is honest:
  - `failed` for `0 jobs + runtime errors`
  - `degraded` for shortage or heavy error volume
  - `completed` only for healthy runs
- `jobs_raw` is deduped but unscored.
- `jobs_final` is scored and sorted.
- `errors` contains real DB-backed errors or one explicit info row when none occurred.
- Email remains disabled in the validated public deployment.
- Phase 1 PDF export reads the existing workbook on demand, keeps Excel as the primary full export, and intentionally supports only `jobs_final`.
- The public frontend now offers two PDF flavors after terminal runs:
  - `Download PDF` for the compact table view
  - `Download Detailed PDF (Excel Replica)` for the full-field mobile card layout

## MVP scope lock

In scope:

- one platform only
- manual trigger only
- local website shell
- public website shell
- public listings only
- exactly four supported domains:
  - `Finance`
  - `Software Engineering`
  - `Graphic Design`
  - `Ad Planning`
- Google sign-in gate for actual product use
- anonymous visitor/session analytics
- token-protected admin summary page
- selectable `1h`, `6h`, `24h`, or `72h` hard freshness window
- 2-hour priority search pass
- truthful 50+ claim only when live data actually reaches it
- salary extraction with numeric parsing when present
- prestige company boost
- salary magnitude boost
- SQLite persistence
- Railway volume-backed artifacts
- Excel export with `jobs_final`, `jobs_raw`, `run_summary`, `role_mapping`, and `errors`
- auth-gated Phase 1 PDF export for `jobs_final`
- living docs

Out of scope:

- auto-apply
- login-required scraping
- cron or background scheduling
- distributed queues
- embeddings or semantic ranking
- multi-platform aggregation
- enabling email by default
- invasive fingerprinting
- precise geolocation
- claiming production-grade persistence or reliability from the current Vercel + Railway MVP

## Execution status

### Phase 1: planning and scaffold

- [x] FastAPI scaffold
- [x] SQLite schema
- [x] export pipeline scaffold
- [x] living documentation files

### Phase 2: LinkedIn listing fetch

- [x] guest listing URL builder
- [x] retry/backoff for `429` and `5xx`
- [x] HTTP status tracking
- [x] tested URL tracking
- [x] proxy isolation with `trust_env = False`

### Phase 3: detail extraction and normalization

- [x] detail fetch
- [x] relative time parsing
- [x] 24h recency discard
- [x] multiline description preservation
- [x] stricter salary evidence gate
- [x] `/yr` and `/mo` salary range parsing

### Phase 4: ranking and export hardening

- [x] externalized role taxonomy CSV
- [x] CA Finance All preset
- [x] taxonomy-aware scoring for preset roles
- [x] richer role mapping metadata in Excel
- [x] 50+ query/page strategy
- [x] prestige company boost
- [x] tiered salary magnitude scoring
- [x] truthful `jobs_raw`
- [x] truthful `errors`
- [x] richer `run_summary`
- [x] honest run terminal status
- [ ] tighter relevance filtering for generic fresher/accounting roles

### Phase 5: local website and launcher

- [x] persisted run progress fields
- [x] frontend shell at `/`
- [x] polished `LifeÂ²?` branding
- [x] about/footer section with developer attribution
- [x] browser notification fallback logic
- [x] Windows start script with `server.pid`
- [x] Windows stop script with safe port adoption
- [x] `/`, `/docs`, and `/health` launcher validation
- [x] full live browser walkthrough of the website-triggered scrape flow

### Phase 6: public MVP deployment

- [x] static Vercel frontend deployment
- [x] Railway backend deployment
- [x] Railway volume mount for `/app/data`
- [x] explicit production CORS
- [x] frontend API wiring through `frontend/config.js`
- [x] public health/docs verification
- [x] public browser-driven `Direct Tax` run
- [x] public browser-driven `CA Fresher` run
- [x] public workbook download verification

### Phase 7: identity and analytics MVP

- [x] Google sign-in endpoints
- [x] signed auth cookie issuance
- [x] `/runs` auth gate
- [x] workbook download auth gate
- [x] `users`, `visitors`, `sessions`, and `analytics_events` tables
- [x] anonymous visitor/session event ingestion
- [x] server-side run/download event recording
- [x] minimal `/admin` dashboard and JSON APIs
- [x] automated auth/analytics test coverage
- [x] Railway production secret preflight (`AUTH_COOKIE_SECRET`, `ADMIN_TOKEN`, `ANALYTICS_ENABLED`)
- [x] `GOOGLE_CLIENT_ID` configuration and Google Cloud origin verification from the deployment side
- [x] Railway + Vercel public revalidation for readiness, auth config, and anonymous analytics
- [ ] Interactive Google sign-in, signed-in curation, and signed-in workbook download on the public site

### Phase 8: phase-2 sources

- [ ] add Workday tenant adapter
- [ ] evaluate Naukri only if the public filter contract proves stable

### Phase 9: multi-domain taxonomy and freshness controls

- [x] shared taxonomy service
- [x] normalized multi-domain role taxonomy CSV
- [x] selectable `1h` / `6h` / `24h` / `72h` frontend control
- [x] backward-compatible `domain` + `listing_time_limit_hours` request fields
- [x] `GET /taxonomy/options` contract
- [x] domain-aware query building
- [x] domain-aware scoring and prestige CSV
- [x] domain/time-aware Excel export metadata
- [x] domain-aware analytics propagation and admin summary split
- [x] automated coverage for taxonomy, exporter, scorer, and time-window logic
- [x] backend deployment of the new repo version
- [x] frontend deployment of the new repo version
- [ ] live browser validation for Finance and Software Engineering on the public site
- [x] live browser validation for Graphic Design and Ad Planning through deployed UI hydration plus analytics smoke

### Phase 10: Phase 1 PDF export fallback

- [x] add `reportlab` for pure-Python PDF generation
- [x] add `GET /runs/{run_id}/download/pdf?sheet=jobs_final`
- [x] keep Excel export unchanged and primary
- [x] generate PDF on demand from workbook `jobs_final`
- [x] add `Download PDF` beside `Download Excel`
- [x] add backend/frontend automated coverage for PDF export
- [x] deploy backend PDF endpoint publicly
- [x] deploy frontend PDF button publicly
- [ ] real signed-in desktop PDF validation after a completed run
- [ ] real signed-in mobile PDF validation after a completed or degraded run

### Phase 11: detailed PDF and fresher-ranking hardening

- [x] add `GET /runs/{run_id}/download/pdf-detailed?sheet=jobs_final`
- [x] keep the simplified PDF path unchanged
- [x] add `Download Detailed PDF (Excel Replica)` in the terminal frontend state
- [x] generate a full-field detailed PDF card layout from workbook `jobs_final`
- [x] expand Finance and Software fresher-friendly query coverage
- [x] expand Finance prestige-company coverage without turning prestige into a filter
- [x] add strong senior-title penalties and fresher-title boosts in scoring
- [x] add experience and description signal adjustments for `0-2 years` vs senior requirements
- [x] verify on a historical Finance workbook that rescored top 10 contains `0` senior-title leaks
- [ ] complete a fresh low-rate-limit local or public Finance run to measure recall improvement without heavy `429` distortion

## Public validation snapshot

Validated on 2026-05-01:

- frontend URL: `https://frontend-amber-three-62.vercel.app`
- backend URL: `https://life2-job-discovery-tool-production.up.railway.app`
- `Direct Tax`
  - run id: `cc463a4b-53f1-4419-ad10-8b0f730d3bf4`
  - status: `degraded`
  - jobs: `37`
  - LinkedIn status counts: `{"200": 84, "429": 12}`
- `CA Fresher`
  - run id: `295eed73-7fb1-498e-ae0e-c4c169b8eff1`
  - status: `degraded`
  - jobs: `28`
  - LinkedIn status counts: `{"200": 70, "429": 10}`
- public refresh-resume verified during `CA Fresher`
- public download endpoint verified through the Vercel frontend
- v0.12.0 follow-up deployment validation on 2026-05-03 confirmed:
  - public `/taxonomy/options` returns all four domains
  - public frontend hydrates all four domains and the `1h` / `6h` / `24h` / `72h` controls
  - public role dropdown repopulates correctly for Software Engineering, Graphic Design, and Ad Planning
  - public domain/role analytics events for those domains are visible in `/admin`

## Known constraints

- LinkedIn is still the riskiest part of the MVP because public guest markup and rate limits can change.
- Repeated `429` responses are normal and are now surfaced instead of hidden.
- `CA Fresher` relevance quality still needs tighter filtering.
- Salary extraction is best-effort because many Indian postings do not publish compensation.
- Railway volume-backed SQLite is acceptable for the MVP, but not a long-term multi-user architecture.
- Railway free-tier behavior can introduce cold starts or service constraints.
- Google sign-in is now deployed publicly, but a real signed-in browser acceptance run is still required before claiming the full public auth-gated workflow is validated end to end.
- The `/admin` dashboard is intentionally minimal and token-protected; there is no RBAC, richer charting, or audit trail yet.
- Pre-auth runs already stored in SQLite have `user_id = NULL`; once auth rollout goes live, those historical runs are intentionally not resumable by signed-in users.
- The new non-Finance domains are validated publicly at the anonymous UI + analytics level, but authenticated public curation/download validation still needs a real Google session.

## Decision log

- 2026-04-28 `v0.1`: created local-first FastAPI scaffold with SQLite, export pipeline, and source-adapter layout.
- 2026-04-28 `v0.2`: narrowed MVP to LinkedIn public search with 24h recency URLs and living docs.
- 2026-04-30 `v0.3`: added cross-IDE context files and Graphify/Obsidian setup guidance.
- 2026-04-30 `v0.4`: installed Graphify, Codex ACP, and the Obsidian Agent Client vault plugin.
- 2026-04-30 `v0.5`: generated local graph artifacts and status bundles for Obsidian and Onyx readiness.
- 2026-04-30 `v0.6`: implemented the first working LinkedIn public scrape path and successful smoke exports.
- 2026-05-01 `v0.7`: added salary extraction, prestige scoring, 50+ pagination, and mailer support.
- 2026-05-01 `v0.7.1`: fixed proxy inheritance, added honest run statuses, hardened salary parsing for `/yr` and `/mo`, added salary magnitude scoring, exported truthful raw/errors sheets, and completed live LinkedIn validation with real workbooks.
- 2026-05-01 `v0.7.2`: externalized the role taxonomy into CSV, added the `CA Finance All` preset, expanded CA/finance query coverage, made scoring taxonomy-aware, and validated new live exports for `CA Fresher`, `Direct Tax`, and `CA Finance All`.
- 2026-05-01 `v0.8.0`: added persisted run progress, built the local website shell, and implemented deterministic Windows start/stop scripts after diagnosing the duplicate `Path/PATH` environment issue that broke `Start-Process`.
- 2026-05-01 `v0.8.1`: completed the browser-driven local website walkthrough, validated reload-resume and download behavior, and recorded real website-triggered workbooks for `Direct Tax`, `CA Fresher`, and `CA Finance All`.
- 2026-05-01 `v0.9.0`: rebranded the frontend to `LifeÂ²?`, added the about/footer section and LinkedIn attribution, deployed a truthful static Vercel preview from `frontend/`, and documented the missing public backend and demo-recording constraints.
- 2026-05-01 `v0.10.0`: deployed the FastAPI backend to Railway with a mounted `/app/data` volume, wired the Vercel frontend to the public backend through `frontend/config.js`, fixed production CORS parsing, and completed public browser-driven validations for `Direct Tax` and `CA Fresher` including real workbook downloads.
- 2026-05-02 `v0.11.0`: implemented Google sign-in endpoints, a signed auth-cookie gate for run creation and workbook download, anonymous visitor/session analytics, token-protected admin reporting, new auth/analytics database tables, and automated coverage for the new flows.
- 2026-05-03 `v0.12.0`: shipped multi-domain taxonomy support, selectable `1h` / `6h` / `24h` / `72h` freshness windows, domain-aware scoring/export/analytics, and deployed the new backend/frontend build publicly.
- 2026-05-03 `v0.12.1`: hardened public browser auth by moving Vercel traffic behind same-origin `/api/*` rewrites and re-checking `/auth/me` after sign-in and authenticated `401`s so mobile third-party cookie failures no longer leave the UI in a false signed-in state.
- 2026-05-04 `v0.12.2`: added Phase 1 auth-gated PDF export for `jobs_final`, generated PDFs on demand from the existing workbook via ReportLab, exposed a `Download PDF` action in the frontend, and deployed the backend/frontend update publicly.
- 2026-05-04 `v0.12.3`: added the auth-gated `GET /runs/{run_id}/download/pdf-detailed` endpoint, exposed `Download Detailed PDF (Excel Replica)` in the frontend, expanded fresher-friendly Finance/Software query coverage, broadened Finance prestige-company boosts, and hardened the scorer so senior titles are pushed down while fresher-style roles rise to the top.
- 2026-05-02 `v0.11.1`: added a readiness endpoint, tightened auth configuration rules so default cookie secrets do not count as “configured”, fixed stale-run resume behavior for pre-auth runs, completed deterministic localhost verification, and confirmed that public rollout remains blocked only on the real Google web client ID.
