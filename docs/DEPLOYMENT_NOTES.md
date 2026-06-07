# Deployment Notes

Date: 2026-05-04

## Current deployment choice

Chosen public stack:

- frontend: Vercel static deployment from `frontend/`
- backend: Railway service running FastAPI + Uvicorn
- storage: Railway volume mounted at `/app/data`

Current truth:

- public deployment is now the `v0.12.3` build
- backend and frontend were both redeployed on 2026-05-03
- backend and frontend were redeployed again on 2026-05-04 for the `v0.12.2` Phase 1 PDF export release
- backend and frontend were redeployed again on 2026-05-04 for the `v0.12.3` detailed-PDF + fresher-ranking release
- the new multi-domain taxonomy and selectable `1h` / `6h` / `24h` / `72h` freshness-window upgrade is live
- the frontend auth/session path was hardened later on 2026-05-03 by moving public browser API traffic behind same-origin Vercel `/api` rewrites

## Public URLs

- Frontend: `https://frontend-amber-three-62.vercel.app`
- Backend: `https://life2-job-discovery-tool-production.up.railway.app`
- Backend health: `https://life2-job-discovery-tool-production.up.railway.app/health`
- Backend docs: `https://life2-job-discovery-tool-production.up.railway.app/docs`
- Frontend proxied API base: `https://frontend-amber-three-62.vercel.app/api`

## What works publicly

- HTTPS frontend loads on desktop and mobile browsers
- `Life² ?` branding and About section render correctly
- frontend health-checks the public backend
- `Start Curation` is enabled when `/health` succeeds
- the Vercel frontend can create runs on Railway through `POST /runs`
- progress polling works through `GET /runs/{run_id}`
- truthful terminal states are shown publicly
- workbook download works through `GET /runs/{run_id}/download`
- PDF download endpoint is now live through `GET /runs/{run_id}/download/pdf?sheet=jobs_final`
- detailed PDF download endpoint is now live through `GET /runs/{run_id}/download/pdf-detailed?sheet=jobs_final`
- email remains disabled
- the public frontend now renders dynamic multi-domain and time-window controls from the live backend taxonomy endpoint
- the public frontend now sends browser auth/session traffic through same-origin `/api/*` rewrites, which avoids mobile third-party cookie dependence on the Railway domain

## Auth and analytics rollout status

Live publicly on 2026-05-02:

- Google sign-in config endpoint via `GET /auth/config`
- Google sign-in endpoints via `POST /auth/google`, `GET /auth/me`, and `POST /auth/logout`
- auth-gated `POST /runs`
- auth-gated workbook download
- anonymous visitor/session analytics via `POST /analytics/events`
- token-protected `/admin` dashboard and JSON analytics APIs
- rollout/readiness probe via `GET /health/readiness`

Required Railway env for the live rollout:

- `GOOGLE_CLIENT_ID`
- `AUTH_COOKIE_SECRET`
- `ADMIN_TOKEN`
- `ANALYTICS_ENABLED=true`
- `ANALYTICS_HEARTBEAT_SECONDS=30`
- optional coarse geo:
  - `GEOIP_PROVIDER=ipinfo_lite`
  - `GEOIP_TOKEN=<token>`

Truth note:

- the backend and frontend were both redeployed again on 2026-05-03 for the v0.12.0 release
- public readiness now reports:
  - `auth_configured=true`
  - `google_client_configured=true`
  - `analytics_enabled=true`
  - `admin_configured=true`
- public anonymous analytics ingestion was verified through the live admin APIs
- public unauthenticated run creation was verified to fail correctly with `401 Google sign-in required`
- public `/taxonomy/options` now returns all four domains plus `1, 6, 24, 72`
- public OpenAPI now includes:
  - `GET /runs/{run_id}/download/pdf`
  - `GET /runs/{run_id}/download/pdf-detailed`
- public `config.js` now points to `window.location.origin + "/api"`
- public `config.js` and `app.js` are now served with `Cache-Control: no-store, max-age=0` so mobile devices do not keep the old direct-Railway auth path cached
- public `POST /api/auth/logout` returns the auth cookie header on the Vercel domain with `Path=/`, `SameSite=None`, and `Secure`
- the public frontend now hydrates:
  - `Finance`
  - `Software Engineering`
  - `Graphic Design`
  - `Ad Planning`
- the public role dropdown repopulates correctly for Software Engineering, Graphic Design, and Ad Planning
- the public frontend HTML now includes:
  - `Download Excel`
  - `Download PDF`
  - `Download Detailed PDF (Excel Replica)`
- the public frontend `app.js` now includes:
  - `/download/pdf?sheet=jobs_final`
  - `Preparing PDF...`
  - `/download/pdf-detailed?sheet=jobs_final`
  - `Preparing Detailed PDF...`
- one important live check is still pending:
  - a physical-device mobile browser sign-in with a real Google account followed by a successful signed-in curation run
  - a real signed-in PDF open/save confirmation from a finished run on desktop and mobile

## Release-readiness endpoint

Implemented in repo:

- `GET /health/readiness`

Purpose:

- confirms whether auth is actually configured, not just coded
- reports whether analytics is enabled
- reports whether the admin token is configured
- reports whether optional geo is enabled
- returns the active allowed origins and `APP_BASE_URL`

Live status on 2026-05-02 after redeploy:

- `GET /health/readiness` returns `200`
- `GET /auth/config` returns `200`
- `/admin` returns the new analytics shell
- that confirms the live Railway service is now on the auth/analytics build

## v0.12.0 deployment verification

Verified after backend deploy:

- `GET /health`
- `GET /health/readiness`
- `GET /auth/config`
- `GET /taxonomy/options`
- `GET /admin`

Verified after frontend deploy:

- domain dropdown shows:
  - `Finance`
  - `Software Engineering`
  - `Graphic Design`
  - `Ad Planning`
- listing-time dropdown shows:
  - `1 hour`
  - `6 hours`
  - `24 hours`
  - `72 hours`
- Google sign-in widget still renders
- Finance remains backward-compatible at the UI and taxonomy level
- authenticated start/download still requires one real-session physical-device mobile check

No new secrets are required for the multi-domain/time-window feature itself.
No new secrets were required for the Phase 1 PDF export feature either.

## Public validation snapshot

- `Direct Tax`
  - run id: `cc463a4b-53f1-4419-ad10-8b0f730d3bf4`
  - status: `degraded`
  - final jobs: `37`
  - workbook downloaded successfully
- `CA Fresher`
  - run id: `295eed73-7fb1-498e-ae0e-c4c169b8eff1`
  - status: `degraded`
  - final jobs: `28`
  - workbook downloaded successfully
  - refresh-resume verified during the live public run

See also:

- `docs/PUBLIC_BACKEND_DEPLOYMENT.md`
- `docs/PUBLIC_E2E_VALIDATION.md`

## CORS

Production CORS is explicit, not wildcard.

Allowed origins:

- `https://frontend-amber-three-62.vercel.app`
- `https://life2-job-discovery-tool-production.up.railway.app`
- `http://127.0.0.1:8000`
- `http://127.0.0.1:5173`
- `http://localhost:5173`

Implementation note:

- Railway env values were observed as space-separated in practice, so `app/config.py` now parses `FRONTEND_ORIGINS` using both commas and whitespace.

## Viewing analytics

Recommended path:

- open `https://life2-job-discovery-tool-production.up.railway.app/admin`
- paste `ADMIN_TOKEN` from the Railway service variables into the page
- the page will then call:
  - `GET /admin/analytics/summary`
  - `GET /admin/analytics/visitors`
  - `GET /admin/analytics/events`

Important note:

- `/admin` does not require Google sign-in
- it uses the bearer `ADMIN_TOKEN`, stored only in `sessionStorage` for the current tab
- direct Google sign-in from the Railway-hosted root page now needs both:
  - the backend origin included in `FRONTEND_ORIGINS`
  - the backend origin added to Google Cloud Authorized JavaScript origins if that Railway-hosted sign-in surface should work

## Mobile auth session note

Root cause for the observed mobile-only failures:

- the public frontend and backend live on different sites:
  - `frontend-amber-three-62.vercel.app`
  - `life2-job-discovery-tool-production.up.railway.app`
- cross-site cookies are treated as third-party cookies in many mobile browsers
- Safari/WebKit and some Chrome mobile cohorts can block or degrade those cookies even when the backend correctly issues `HttpOnly`, `Secure`, and `SameSite=None`

Mitigation now deployed:

- the public Vercel app now calls the backend through same-origin `/api/*` rewrites
- that makes the auth session cookie first-party on the frontend domain from the browser's perspective
- frontend sign-in also re-checks `/auth/me` before treating the user as signed in

## Storage decision

Current public MVP storage:

- SQLite database under `/app/data`
- exported workbooks under `/app/data/exports`
- Railway volume mounted at `/app/data`

What this means:

- storage is better than ephemeral container disk because the Railway volume persists across normal restarts and redeploys
- this is still a single-instance MVP persistence model
- this is not durable object storage
- this is not a multi-instance-safe database architecture

## Why Railway instead of Render in this session

Render was the original preference, but Railway was the practical deployment choice from this environment because:

- the workspace was not already a git repository
- no Render CLI workflow was available here
- Railway CLI could deploy the current directory directly with `railway up`
- Railway also provided an immediate volume mount path for `/app/data`

## Environment

Important production env values:

- `APP_ENV=production`
- `APP_BASE_URL=https://life2-job-discovery-tool-production.up.railway.app`
- `FRONTEND_ORIGINS=https://frontend-amber-three-62.vercel.app ...`
- `GOOGLE_CLIENT_ID=<google-web-client-id>`
- `AUTH_COOKIE_SECRET=<random-secret>`
- `ADMIN_TOKEN=<admin-bearer-token>`
- `ANALYTICS_ENABLED=true`
- `EMAIL_ENABLED=false`

## Remaining deployment limitations

- LinkedIn `429` rate limits remain normal and can degrade job volume
- a fresh local `CA Finance All -> 24h` validation attempt on 2026-05-04 was heavily distorted by `429` throttling and produced only `1` final job, so recall improvement still needs a cleaner low-rate-limit validation pass
- `CA Fresher` precision is still not strong enough to call production-grade
- Railway free-tier behavior can introduce cold starts or service constraints
- volume-backed SQLite is acceptable for the MVP, but not a long-term multi-user architecture
- both PDF exports are intentionally limited to `jobs_final` in Phase 1; richer multi-sheet PDF selection remains future work
