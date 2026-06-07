# Project Context

Last updated: 2026-05-04
Status: MVP v0.12.3 is now deployed publicly with multi-domain taxonomy support, selectable 1h/6h/24h/72h freshness windows, simplified and detailed auth-gated PDF exports for `jobs_final`, and fresher-focused scoring/query/prestige updates; the public Vercel frontend still uses a same-origin `/api` proxy to avoid mobile third-party cookie failures, and the remaining honest gap is a real signed-in phone confirmation that the PDF fallbacks work better than Excel on mobile

## What this project is

A manual-triggered job discovery tool for finance, software engineering, graphic design, and ad planning roles in India.

Flow:

`public or local frontend -> auth gate -> same-origin /api proxy on Vercel or direct local backend -> /runs -> taxonomy-aware query expansion -> LinkedIn guest search URLs -> listing fetch -> detail fetch -> salary extraction -> normalize -> dedupe -> fresher-aware score -> Excel export -> optional simplified or detailed PDF export from jobs_final`

Email code still exists, but it remains intentionally disabled in the validated build path.

## Scope lock

- Single platform: `linkedin_public`
- Public LinkedIn guest surface only
- Selectable 1h / 6h / 24h / 72h hard freshness window
- 2h priority window capped by the selected freshness window
- 50+ target where LinkedIn actually provides enough live data
- Salary extraction with numeric parsing when evidence exists
- Prestige company scoring
- Salary magnitude scoring
- Externalized role taxonomy CSV
- Four supported domains:
  - `Finance`
  - `Software Engineering`
  - `Graphic Design`
  - `Ad Planning`
- FastAPI + SQLite + Pandas/OpenPyXL
- Manual trigger only
- Local fullscreen website served by FastAPI for development
- Public Vercel frontend + public Railway backend for MVP browser usage
- Windows `start-server.ps1` / `stop-server.ps1` process management
- Google sign-in required for `Start Curation` and workbook download when auth is configured
- auth-gated Phase 1 PDF download for `jobs_final`
- Anonymous visitor/session analytics with server-side run/download events
- Minimal `/admin` analytics dashboard protected by `ADMIN_TOKEN`

## Current validated state

Repo implementation status on 2026-05-04:

- new taxonomy endpoint added:
  - `GET /taxonomy/options`
- `RunCreateRequest` now supports:
  - `domain`
  - `listing_time_limit_hours`
- frontend domain and role selection now loads dynamically from backend taxonomy options
- frontend now supports selectable listing windows:
  - `1 hour`
  - `6 hours`
  - `24 hours`
  - `72 hours`
- query building is now domain-aware and does not mix Finance queries into other domains
- scorer now supports:
  - domain-scoped prestige via `configs/prestigious_companies.csv`
  - mild tag-based domain boosts
  - Finance-only fallback to the legacy TXT prestige file
- exporter now includes:
  - domain in `jobs_final` / `jobs_raw`
  - domain and tags in `role_mapping`
  - selected domain and time-window metrics in `run_summary`
- new Phase 1 PDF export path now exists:
  - `GET /runs/{run_id}/download/pdf?sheet=jobs_final`
- new detailed PDF export path now exists:
  - `GET /runs/{run_id}/download/pdf-detailed?sheet=jobs_final`
- PDF generation now reads the workbook `jobs_final` sheet on demand and renders a mobile-friendly landscape table via ReportLab
- frontend completed/degraded state now renders:
  - `Download Excel`
  - `Download PDF`
  - `Download Detailed PDF (Excel Replica)`
  - `Run Again`
- scorer now applies:
  - strong senior-title penalties
  - strong fresher-title boosts
  - experience-range boosts/penalties
  - fresher vs senior description signals
- Finance and Software fresher-friendly taxonomy rows were expanded to improve recall without letting senior roles dominate
- Finance prestige coverage was expanded substantially in `configs/prestigious_companies.csv` while remaining boost-only
- admin summary now includes `domain_split`
- local automated verification:
  - `python -m ruff check app tests`
  - `python -m pytest tests -q --basetemp=data\pytest-temp`
  - `python -m compileall app tests frontend`
  - result: `117 passed`

Public rollout status on 2026-05-03:

- Google Identity Services sign-in flow added:
  - `POST /auth/google`
  - `GET /auth/me`
  - `POST /auth/logout`
- anonymous visitor/session tracking added:
  - `POST /analytics/events`
  - heartbeat and `sendBeacon` session handling in the frontend
- admin analytics added:
  - `GET /admin`
  - `GET /admin/analytics/summary`
  - `GET /admin/analytics/visitors`
  - `GET /admin/analytics/events`
- readiness probe added:
  - `GET /health/readiness`
- runs now persist `user_id`, `visitor_id`, and `session_id`
- `POST /runs` and `/runs/{run_id}/download` are now auth-gated
- Railway and Vercel were redeployed with the auth/analytics release
- Railway was redeployed with the v0.12.0 backend upgrade
- Vercel was redeployed with the v0.12.0 frontend upgrade
- the public Vercel frontend now calls the backend through same-origin `/api/*` rewrites instead of direct cross-site browser requests to Railway
- the frontend now re-checks `GET /auth/me` immediately after Google sign-in and after authenticated `401` responses before trusting the UI sign-in state
- Railway was redeployed with the v0.12.2 backend PDF export release
- Vercel was redeployed with the v0.12.2 frontend PDF button release
- live backend OpenAPI now includes:
  - `GET /runs/{run_id}/download/pdf`
- live frontend now includes:
  - `Download PDF`
  - `Download Detailed PDF (Excel Replica)`
  - same-origin `/api` PDF route wiring
  - same-origin `/api` detailed PDF route wiring
- live backend checks now show:
  - `GET /health` -> `200`
  - `GET /health/readiness` -> `200`
  - `GET /auth/config` -> `200`
  - `GET /admin` -> `200`
- Railway production env now includes:
  - `GOOGLE_CLIENT_ID`
  - `AUTH_COOKIE_SECRET`
  - `ADMIN_TOKEN`
  - `ANALYTICS_ENABLED=true`
- public anonymous analytics was validated through the live admin APIs
- unauthenticated `POST /runs` now returns `401 Google sign-in required`
- remaining public acceptance gap:
  - a physical-device mobile browser sign-in with Google followed by a successful signed-in curation run
  - a real browser-triggered Finance run and Software Engineering run under the deployed auth gate after the Vercel `/api` proxy fix
  - a real signed-in PDF open/save confirmation from a mobile browser after a completed or degraded run

Local LinkedIn validation completed on 2026-05-01:

- `Direct Tax`: `55` final jobs
  - workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\taxonomy_direct_tax_live_20260501.xlsx`
  - LinkedIn status counts: `{"200": 76, "429": 7}`
- `CA Fresher`: `58` final jobs
  - workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\taxonomy_ca_fresher_live_20260501.xlsx`
  - LinkedIn status counts: `{"200": 90, "429": 10}`
- `CA Finance All`: `73` final jobs
  - workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\taxonomy_ca_finance_all_live_20260501.xlsx`
  - LinkedIn status counts: `{"200": 91, "429": 9}`
- Broken proxy regression passed with `HTTP_PROXY`, `HTTPS_PROXY`, and `ALL_PROXY` set to `http://127.0.0.1:9`

Local website validation completed on 2026-05-01:

- backend URL: `http://127.0.0.1:8000`
- frontend URL: `http://127.0.0.1:8000/`
- `Direct Tax` run: `207188ee-9efc-4380-8195-60eae56aa73e`
  - status: `degraded`
  - workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\website-direct-tax-2026-05-01t04-10-52-627z.xlsx`
  - final jobs: `46`
- `CA Fresher` run: `a98596b4-35d1-417c-8d81-ce85c8c3333c`
  - status: `degraded`
  - workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\website-ca-fresher-2026-05-01t04-15-09-841z.xlsx`
  - final jobs: `34`
- `CA Finance All` run: `e6902d7a-493a-4c28-8ef4-343faf7f40db`
  - status: `completed`
  - workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\website-ca-finance-all-2026-05-01t04-17-23-415z.xlsx`
  - final jobs: `50`
- reload-resume verified for both in-flight and terminal runs
- download button path verified against the real backend download endpoint

Public deployment validation completed on 2026-05-01:

- frontend URL: `https://frontend-amber-three-62.vercel.app`
- backend URL: `https://life2-job-discovery-tool-production.up.railway.app`
- backend health: `200`
- backend docs: `200`
- CORS allows:
  - `https://frontend-amber-three-62.vercel.app`
  - `http://127.0.0.1:8000`
  - `http://127.0.0.1:5173`
  - `http://localhost:5173`
- public browser-triggered `Direct Tax` run: `cc463a4b-53f1-4419-ad10-8b0f730d3bf4`
  - status: `degraded`
  - workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\public-validation\downloads\lifelmao-cc463a4b-53f1-4419-ad10-8b0f730d3bf4.xlsx`
  - final jobs: `37`
  - LinkedIn status counts: `{"200": 84, "429": 12}`
- public browser-triggered `CA Fresher` run: `295eed73-7fb1-498e-ae0e-c4c169b8eff1`
  - status: `degraded`
  - workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\public-validation\downloads\lifelmao-295eed73-7fb1-498e-ae0e-c4c169b8eff1.xlsx`
  - final jobs: `28`
  - LinkedIn status counts: `{"200": 70, "429": 10}`
- public refresh-resume was verified on the `CA Fresher` run
- public download endpoint was verified through the real Vercel frontend
- Railway volume is mounted at `/app/data` for SQLite and workbook persistence

## Key files

- `frontend/index.html`: premium fullscreen UI for local and public use, with role selection, auth panel, privacy note, state screens, the About section, and dual Excel/PDF download actions on terminal runs.
- `frontend/styles.css`: black-and-gold glassmorphism presentation layer for the Life²? website, including auth, admin, and dual download-button layouts.
- `frontend/config.js`: frontend API base override used by the Vercel deployment to point at the Railway backend.
- `frontend/app.js`: frontend controller for auth state, anonymous tracking, run creation, polling, resume, notification fallback, Excel download, native PDF open/save launch, and truthful API offline messaging.
- `frontend/admin.html`: minimal admin dashboard shell for analytics review.
- `frontend/admin.js`: token-based admin dashboard client for summary cards, visitors, and recent events.
- `railway.json`: Railway deployment contract with the Uvicorn start command and `/health` healthcheck.
- `requirements.txt`: deployment-friendly dependency list used by Railway.
- `.railwayignore`: excludes local noise from the Railway upload bundle.
- `app/main.py`: FastAPI entrypoint; mounts the API router, applies CORS, serves the frontend shell, and emits dynamic local `config.js`.
- `app/config.py`: central settings loader; parses auth, analytics, and coarse-geo env vars, plus robust `FRONTEND_ORIGINS` handling.
- `app/services/auth.py`: Google ID token verification plus short-lived signed auth cookie issuance.
- `app/services/geoip.py`: optional coarse geo enrichment layer with IPinfo Lite support.
- `app/services/rate_limit.py`: lightweight in-memory rate limiting for auth and analytics ingress.
- `app/services/taxonomy.py`: shared taxonomy service for supported domains, role presets, tags, and listing-time normalization.
- `app/scrapers/adapters/linkedin_public.py`: live LinkedIn guest scraper with proxy isolation, URL/status tracking, retry logic, salary evidence filtering, and progress callbacks.
- `app/services/orchestrator.py`: central run flow, persisted progress updates, domain-aware query orchestration, truthful terminal statuses, export wiring, optional mailer gating, and authoritative terminal analytics events.
- `app/services/exporter.py`: workbook writer for `jobs_final`, `jobs_raw`, `run_summary`, `role_mapping`, and `errors`.
- `app/services/pdf_exporter.py`: Phase 1 PDF generator that reads workbook `jobs_final` and renders a mobile-friendly PDF on demand.
- `app/api/routes/runs.py`: auth-gated run creation, status lookup, Excel download, and Phase 1 PDF download endpoints.
- `app/api/routes/auth.py`: Google sign-in, auth restore, and sign-out endpoints.
- `app/api/routes/analytics.py`: anonymous visitor/session analytics ingestion endpoint.
- `app/api/routes/admin.py`: token-protected summary, visitors, and recent-events APIs plus the `/admin` shell.
- `app/api/routes/health.py`: liveness plus readiness endpoint for local and public rollout checks.
- `app/api/routes/taxonomy.py`: read-only taxonomy/options API consumed by the frontend.
- `start-server.ps1`: deterministic Windows launcher that sanitizes the environment, starts the backend, writes `server.pid`, and polls health.
- `stop-server.ps1`: deterministic Windows stopper that uses `server.pid` first and a health-checked port fallback second.

## What is working

- Real LinkedIn guest listing/detail requests
- selectable 1h / 6h / 24h / 72h recency filtering with a derived 2h priority URL pass
- Proxy inheritance fix via `session.trust_env = False`
- HTTP status count capture and tested URL capture
- Persisted phase/progress/job/url tracking in `RunRecord`
- Honest `failed/degraded/completed` run statuses
- Truthful raw/final/errors workbook sheets
- Salary range parsing for live `/yr` and `/mo` formats
- Salary magnitude scoring
- Expanded role mapping metadata in the Excel `role_mapping` sheet
- Dynamic multi-domain role presets in the frontend
- Domain-aware analytics propagation and admin `domain_split` summary
- Auth-gated Phase 1 `jobs_final` PDF export from the live workbook
- Auth-gated detailed `jobs_final` PDF export using a mobile-readable job-card layout
- Fresher-first scoring that demotes `Vice President`, `Director`, `Manager`, `Lead`, `Principal`, and similar senior titles
- Local `/`, `/docs`, `/health`, and `/admin` routes through the managed launcher scripts
- Public frontend-to-backend wiring across Vercel and Railway
- Public browser-triggered runs and workbook downloads with email disabled
- Google sign-in, analytics persistence, and admin reporting pass the automated test suite locally
- Readiness endpoint truthfully reports when auth is not actually deploy-ready

## What is still weak

- `CA Fresher` relevance quality is still not production-grade. Some generic finance/accounting roles can still slip through.
- A fresh local `CA Finance All -> 24h` validation run on 2026-05-04 was heavily degraded by LinkedIn `429` pressure and produced only `1` final job, so it is not a trustworthy benchmark for recall improvement.
- `CA Finance All` is intentionally broader and will surface more mixed finance/advisory results.
- The new non-Finance domains are locally validated through tests, but they have not yet been public-browser validated on the deployed site.
- LinkedIn public endpoints remain rate-limit sensitive; `429` responses still happen in healthy runs.
- Many jobs have no salary published, so salary coverage is naturally sparse.
- Railway volume-backed storage is better than ephemeral disk, but it is still a single-instance MVP persistence model rather than durable object storage.
- Railway free-tier behavior can add cold starts or operational limits.
- A real laptop screen recording could not be produced in this environment because `ffmpeg` is unavailable and `psr.exe` failed to initialize.
- Google sign-in is active on the public deployment, but interactive acceptance testing with a real Google account is still pending.
- The analytics admin is intentionally minimal and token-protected; there is no richer charting or RBAC yet.
- The Phase 1 PDF export is intentionally limited to `jobs_final`; multi-sheet PDF selection remains future scope.

## Resume instructions for another IDE

Read these first:

- `C:\Users\Pushakar\Desktop\LifeLmao\docs\ROADMAP.md`
- `C:\Users\Pushakar\Desktop\LifeLmao\docs\CODEBASE_SUMMARY.md`
- `C:\Users\Pushakar\Desktop\LifeLmao\docs\DEPLOYMENT_NOTES.md`
- `C:\Users\Pushakar\Desktop\LifeLmao\docs\PUBLIC_BACKEND_DEPLOYMENT.md`
- `C:\Users\Pushakar\Desktop\LifeLmao\docs\PUBLIC_E2E_VALIDATION.md`
- `C:\Users\Pushakar\Desktop\LifeLmao\docs\WEBSITE_LOCAL_WORKFLOW_VALIDATION.md`
- `C:\Users\Pushakar\Desktop\LifeLmao\graphify-out\GRAPH_REPORT.md`

Then continue from this assumption:

- Do not widen scope beyond LinkedIn unless explicitly requested.
- Do not re-enable email automatically.
- Preserve honest run status rules and truthful workbook outputs.
- The repo now expects taxonomy-driven domains and listing windows, but public deployment still needs to be advanced to this version.
- Use `powershell -NoProfile -ExecutionPolicy Bypass -File .\start-server.ps1` instead of ad-hoc background launch commands on Windows.
- Treat Vercel + Railway as the current public MVP, not a production-grade deployment.
- Before claiming full public signed-in workflow validation for the new repo version, deploy backend first, frontend second, then complete one interactive Google sign-in Finance run and one Software Engineering run from the public frontend.
- Focus next on ranking precision per domain, especially `CA Fresher`, then broaden live validation for Graphic Design and Ad Planning before further infra work.
