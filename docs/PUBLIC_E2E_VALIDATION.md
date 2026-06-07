# Public End-to-End Validation

Date: 2026-05-04

Important current note:

- the public deployment is now on `v0.12.3`
- this file now includes the 2026-05-03 multi-domain/time-window rollout checks and the 2026-05-04 detailed-PDF + fresher-ranking rollout checks
- the remaining honest gap is one real Google-authenticated browser run for Finance and one for Software Engineering

## 2026-05-04 detailed PDF + fresher-ranking rollout

What was verified live after the Railway and Vercel redeploys:

- `GET https://life2-job-discovery-tool-production.up.railway.app/health` -> `200`
- `GET https://life2-job-discovery-tool-production.up.railway.app/health/readiness` -> `200`
- `GET https://life2-job-discovery-tool-production.up.railway.app/auth/config` -> `200`
- `GET https://life2-job-discovery-tool-production.up.railway.app/taxonomy/options` -> `200`
- live OpenAPI now includes:
  - `GET /runs/{run_id}/download/pdf`
  - `GET /runs/{run_id}/download/pdf-detailed`
- live frontend HTML now includes:
  - `Download PDF`
  - `Download Detailed PDF (Excel Replica)`
- live frontend JS now includes:
  - `/download/pdf?sheet=jobs_final`
  - `/download/pdf-detailed?sheet=jobs_final`
- unauthenticated public checks through the Vercel same-origin proxy return:
  - `GET /api/runs/test-run/download/pdf` -> `401`
  - `GET /api/runs/test-run/download/pdf-detailed` -> `401`

Local truth gathered during the release:

- `python -m pytest tests -q --basetemp=data\pytest-temp` -> `117 passed`
- a real historical Finance workbook rescored with the new scorer produced a top 10 with `0` senior-title leaks
- one fresh local `CA Finance All -> 24h` validation run on 2026-05-04 was heavily degraded by LinkedIn `429` throttling and produced only `1` final job, so it is not a trustworthy before/after recall benchmark

Truthful limitation:

- I did not complete a signed-in public run from this environment
- I therefore did not exercise a real public `GET /runs/{run_id}/download/pdf-detailed` against a completed live run
- the detailed PDF route and third button are live, but final acceptance still needs one real signed-in desktop run and one real signed-in phone run

## 2026-05-04 Phase 1 PDF export rollout

What was verified live after the Railway and Vercel redeploys:

- `GET https://life2-job-discovery-tool-production.up.railway.app/health` -> `200`
- `GET https://life2-job-discovery-tool-production.up.railway.app/health/readiness` -> `200`
- `GET https://life2-job-discovery-tool-production.up.railway.app/auth/config` -> `200`
- `GET https://life2-job-discovery-tool-production.up.railway.app/taxonomy/options` -> `200`
- live OpenAPI now includes:
  - `GET /runs/{run_id}/download/pdf`
- live frontend HTML now includes:
  - `Download PDF`
  - `btn-download-pdf`
- live frontend JS now includes:
  - `/download/pdf?sheet=jobs_final`
  - `Preparing PDF...`
- live frontend `config.js` still points at same-origin `/api`
- live same-origin frontend proxy still reaches:
  - `GET https://frontend-amber-three-62.vercel.app/api/taxonomy/options` -> `200`

Truthful limitation:

- I did not complete a signed-in public run from this environment
- I therefore did not exercise a real public `GET /runs/{run_id}/download/pdf` against a completed live run
- the Phase 1 PDF route and button are live, but final acceptance still needs one real signed-in desktop run and one real signed-in phone run

## 2026-05-03 mobile auth-session hardening rollout

What was verified live after the Vercel frontend redeploy:

- public `config.js` now returns:
  - `window.LIFE2_API_BASE = window.LIFE2_API_BASE || \`${window.location.origin}/api\`;`
- public `config.js` and `app.js` now return `Cache-Control: no-store, max-age=0`
- `GET https://frontend-amber-three-62.vercel.app/api/auth/config` -> `200`
- `GET https://frontend-amber-three-62.vercel.app/api/health/readiness` -> `200`
- `POST https://frontend-amber-three-62.vercel.app/api/auth/logout` -> `200`
- the public logout response on the Vercel domain now carries `Set-Cookie` with:
  - `Path=/`
  - `SameSite=None`
  - `Secure`
- frontend JS now re-checks `GET /auth/me` after Google sign-in and after authenticated `401`s so it no longer blindly trusts the initial Google sign-in response

Truthful limitation:

- I did not complete a physical-device mobile Google sign-in from this environment
- so the live mobile fix is strongly supported by the new same-origin cookie transport, but still needs one real phone confirmation

## 2026-05-03 multi-domain + time-window rollout validation

What was verified live after the Railway and Vercel redeploys:

- `GET /health` -> `200`
- `GET /health/readiness` -> `200`
- `GET /auth/config` -> `200`
- `GET /taxonomy/options` -> `200`
- `GET /admin` -> `200`
- public `/taxonomy/options` returns:
  - `Finance`
  - `Software Engineering`
  - `Graphic Design`
  - `Ad Planning`
  - `time_limit_options_hours = [1, 6, 24, 72]`
- public frontend `config.js` now points at same-origin `/api`, which Vercel rewrites to the Railway backend
- live rendered DOM confirms:
  - `Life²? - Multi-Domain Job Discovery`
  - domain dropdown contains all four domains
  - listing-time dropdown contains `1 hour`, `6 hours`, `24 hours`, `72 hours`
  - Google sign-in button still renders
- live browser-side domain switching was verified anonymously through Chrome DevTools:
  - `Software Engineering` repopulates Software roles
  - `Graphic Design` repopulates Design roles
  - `Ad Planning` repopulates Ad Planning roles

Public analytics validation after that live anonymous UI exercise:

- `/admin/analytics/summary` now includes `domain_split`
- recent live events showed:
  - `domain_selected` for `Finance`, `Software Engineering`, `Graphic Design`, and `Ad Planning`
  - `role_selected` for `Software Engineering All`, `Graphic Design All`, `Ad Planning All`, and `Performance Marketing`
- event metadata includes `listing_time_limit_hours`

Truthful limitation:

- I did not complete a real Google-authenticated public run from automation because I did not have a safe reusable signed-in browser session
- that means Finance `Direct Tax` and Software Engineering `Backend Engineer` public run creation, polling, and workbook download are still pending one manual authenticated browser check

## 2026-05-02 auth and analytics rollout validation

The Google auth + analytics release is now deployed publicly.

What was verified live after the Railway and Vercel redeploys:

- `GET /health` -> `200`
- `GET /health/readiness` -> `200`
- `GET /auth/config` -> `200`
- `GET /admin` -> `200`
- public frontend `config.js` points at the Railway backend
- deployed frontend HTML contains the new auth and privacy elements:
  - `google-signin-container`
  - `auth-signin`
  - `auth-inline-note`
  - `privacy-note`
- unauthenticated `POST /runs` now fails correctly with `401` and `Google sign-in required`

Public anonymous analytics validation:

- posted live anonymous events:
  - `session_start`
  - `page_view`
  - `role_selected`
- live admin APIs then showed:
  - visitor row created
  - session row created
  - recent events stored
  - `latest_role = Direct Tax`
  - summary counts updated

Truthful limitation:

- no real Google account was used from this environment
- so public interactive sign-in, signed-in curation, and signed-in workbook download still need one browser-based acceptance check by a human account

## Frontend and backend

- frontend: `https://frontend-amber-three-62.vercel.app`
- backend: `https://life2-job-discovery-tool-production.up.railway.app`

## What was tested

1. Open deployed frontend
2. Confirm `Life² ?` brand mark is fixed
3. Confirm updated copy:
   - `A job discovery assistant which is currently configured for finance jobs.`
4. Confirm API is online and the CTA is enabled
5. Trigger `Direct Tax`
6. Wait for terminal state
7. Download workbook
8. Trigger `CA Fresher`
9. Refresh mid-run
10. Confirm resume-from-localStorage
11. Wait for terminal state
12. Download workbook

## Browser-run results

### Direct Tax

- run id: `cc463a4b-53f1-4419-ad10-8b0f730d3bf4`
- status: `degraded`
- jobs found: `37`
- workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\public-validation\downloads\lifelmao-cc463a4b-53f1-4419-ad10-8b0f730d3bf4.xlsx`
- live backend export path: `/app/data/exports/website-direct-tax-2026-05-01t10-10-19-675z.xlsx`
- workbook validation:
  - `jobs_final`: `37`
  - `jobs_raw`: `37`
  - salary non-null count: `1`
  - numeric salary count: `1`
  - errors rows: `1`
  - run_summary rows: `13`
- top companies:
  - `JPMorganChase`
  - `EY`

### CA Fresher

- run id: `295eed73-7fb1-498e-ae0e-c4c169b8eff1`
- status: `degraded`
- jobs found: `28`
- refresh mid-run: verified
- resume after refresh: verified
- workbook: `C:\Users\Pushakar\Desktop\LifeLmao\data\public-validation\downloads\lifelmao-295eed73-7fb1-498e-ae0e-c4c169b8eff1.xlsx`
- live backend export path: `/app/data/exports/website-ca-fresher-2026-05-01t10-12-57-931z.xlsx`
- workbook validation:
  - `jobs_final`: `28`
  - `jobs_raw`: `28`
  - salary non-null count: `1`
  - numeric salary count: `1`
  - errors rows: `1`
  - run_summary rows: `13`
- top companies:
  - `myGwork - LGBTQ+ Business Community`
  - `JPMorganChase`
  - `BNP Paribas`

## LinkedIn evidence from exported summaries

### Direct Tax

- status counts: `{"200": 84, "429": 12}`
- shortage message: `Only 37 jobs found in 24h for roles: Direct Tax`

### CA Fresher

- status counts: `{"200": 70, "429": 10}`
- shortage message: `Only 28 jobs found in 24h for roles: CA Fresher`

## Railway runtime evidence

Observed in runtime logs:

- real LinkedIn listing and detail requests
- real `429` backoff/retry behavior
- real `GET /runs/{run_id}` polling from the public frontend
- real `GET /runs/{run_id}/download` after terminal completion
- `Email not configured ... Skipping.`

## Truthful outcome

The pre-auth public workflow had already been validated end to end on 2026-05-01, and the auth/analytics release is now live publicly on 2026-05-02.

What is now proven live:

- public backend readiness/auth/admin routes are deployed
- public frontend points at the live backend
- anonymous analytics ingestion works publicly
- admin analytics reporting works publicly
- unauthenticated curation is blocked correctly

What is still not claimed yet:

- interactive Google sign-in success with a real user account
- signed-in `Start Curation` from the public frontend
- signed-in workbook download from the public frontend

It is still not a production-grade deployment because:

- job volume can still degrade under LinkedIn rate limiting
- `CA Fresher` precision is still weak
- storage is Railway volume-backed SQLite, not durable object storage
