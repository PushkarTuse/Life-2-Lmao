# Life²? / CA Job Discovery Tool

Local-first MVP for scraping, normalizing, ranking, and exporting Finance, Software Engineering, Graphic Design, and Ad Planning jobs into Excel.

## Current status

Current version in repo: `v0.12.3`

The v0.12.0 multi-domain taxonomy upgrade and selectable listing window (`1h`, `6h`, `24h`, `72h`) are now deployed publicly. The v0.12.2 Phase 1 PDF export for `jobs_final` was deployed publicly on 2026-05-04, and the v0.12.3 follow-up release adds a third `Download Detailed PDF (Excel Replica)` action plus fresher-focused scoring/query/prestige updates. Public backend and anonymous frontend validation passed on 2026-05-03. The public Vercel frontend still uses same-origin `/api` rewrites to Railway to reduce mobile third-party cookie failures. The remaining honest gaps are one physical-device Google-authenticated browser run for Finance, one for Software Engineering, and one signed-in phone confirmation that the PDF fallbacks work better than Excel on mobile.

Validated locally on 2026-05-04:

- automated verification:
  - `python -m pytest tests -q --basetemp=data\pytest-temp` -> `117 passed`
  - `python -m ruff check app tests` -> passed
  - `python -m compileall app tests frontend` -> passed
- local validation evidence:
  - both the simplified PDF and the new detailed PDF generated successfully from a real Finance workbook
  - rescoring a historical `CA Finance All` workbook produced a top 10 with `0` senior-title leaks
  - one fresh local `CA Finance All -> 24h` run was attempted, but LinkedIn `429` pressure degraded it to `1` final job, so it is not a trustworthy recall benchmark
- new domains supported in repo:
  - `Finance`
  - `Software Engineering`
  - `Graphic Design`
  - `Ad Planning`
- new selectable freshness windows supported in repo:
  - `1 hour`
  - `6 hours`
  - `24 hours`
  - `72 hours`

Previously validated on 2026-05-01 / 2026-05-02 against real LinkedIn guest listings and the public website:

- `Direct Tax`: `55` final jobs in local taxonomy validation
- `CA Fresher`: `58` final jobs in local taxonomy validation
- `CA Finance All`: `73` final jobs in local taxonomy validation
- broken proxy regression passed with `HTTP_PROXY=http://127.0.0.1:9`
- public frontend deployed at [frontend-amber-three-62.vercel.app](https://frontend-amber-three-62.vercel.app)
- public backend deployed at [life2-job-discovery-tool-production.up.railway.app](https://life2-job-discovery-tool-production.up.railway.app)
- public browser-triggered `Direct Tax` run: `37` jobs, status `degraded`
- public browser-triggered `CA Fresher` run: `28` jobs, status `degraded`

Important caveats:

- `CA Fresher` relevance is still not production-grade because some generic finance/accounting roles can still slip through
- LinkedIn `429` rate limits are normal even in healthy runs
- the public deployment is now end to end, but it is still an MVP: Railway free-tier behavior can introduce cold starts, and workbook storage is single-instance volume-backed rather than durable object storage
- Google sign-in and analytics are deployed publicly, but a real browser-based signed-in curation/download run still needs one final acceptance test

## What this build does

- uses `linkedin_public` as the single live source
- loads multi-domain role expansion from `configs/job_role_queries.csv`
- supports four domains:
  - `Finance`
  - `Software Engineering`
  - `Graphic Design`
  - `Ad Planning`
- keeps a selectable `1h` / `6h` / `24h` / `72h` filter using LinkedIn `f_TPR`
- adds a 2-hour priority pass using `f_TPR=r7200`
- targets 50+ jobs where LinkedIn actually supplies enough live data
- extracts salary text and numeric ranges when evidence exists
- boosts reputed companies and higher-paying roles
- exports truthful `jobs_final`, `jobs_raw`, `run_summary`, `role_mapping`, and `errors` sheets
- records LinkedIn status counts and tested URLs in the workbook summary
- serves a local fullscreen frontend at `/` with run trigger, progress tracking, resume, Excel download, and two PDF download options
- adds an auth-gated Phase 1 PDF export at `GET /runs/{run_id}/download/pdf?sheet=jobs_final`
- adds an auth-gated detailed PDF export at `GET /runs/{run_id}/download/pdf-detailed?sheet=jobs_final`
- renders `Download Excel`, `Download PDF`, and `Download Detailed PDF (Excel Replica)` after completed or degraded runs
- prioritizes fresher-friendly titles such as `Analyst`, `Associate`, `Junior`, and `Trainee`, while pushing senior titles such as `Vice President`, `Director`, `Manager`, and `Lead` downward in ranking
- expands Finance and Software fresher-friendly taxonomy coverage and broadens the Finance prestige-company map without filtering non-prestige jobs
- supports deterministic Windows local start/stop scripts with `server.pid` and `logs/server.log`
- exposes a branded public frontend at `https://frontend-amber-three-62.vercel.app`
- exposes a public Railway backend at `https://life2-job-discovery-tool-production.up.railway.app`
- supports public Vercel-to-Railway scraping, polling, and workbook download with email disabled
- supports Google sign-in gating for `Start Curation` and workbook download when auth env vars are configured
- routes public browser API traffic through Vercel same-origin `/api/*` rewrites so auth cookies stay first-party on the frontend domain
- records anonymous visitor/session analytics plus server-side run/download events
- exposes a minimal `/admin` analytics dashboard backed by token-protected JSON endpoints
- exposes `GET /taxonomy/options` so the frontend can load domains, role presets, and freshness-window choices dynamically

## What this build does not do

- auto-apply
- multi-platform aggregation
- login-required scraping
- cron scheduling
- durable multi-instance storage
- email by default in the validated flow

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-server.ps1
```

Local URLs after start:

- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/health/readiness`
- `http://127.0.0.1:8000/admin`

Stop the managed local server:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\stop-server.ps1
```

Foreground debug launch if startup breaks:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --log-level debug
```

## Run tests

```powershell
python -m pytest tests -q
python -m ruff check app tests
python -m compileall app tests frontend
```

Current repo verification result:

- `117 passed`
- `ruff check app tests` passed
- `compileall` passed

## Auth and analytics env

Set these for public Google sign-in and analytics:

- `GOOGLE_CLIENT_ID`
- `AUTH_COOKIE_SECRET`
- `ADMIN_TOKEN`
- `ANALYTICS_ENABLED=true`
- `ANALYTICS_HEARTBEAT_SECONDS=30`
- optional coarse geo:
  - `GEOIP_PROVIDER=ipinfo_lite`
  - `GEOIP_TOKEN=<token>`

Behavior with no auth env configured:

- browsing stays public
- the frontend shows the Google sign-in requirement
- `Start Curation` stays disabled
- `/admin` still renders, but its JSON data endpoints require `Authorization: Bearer <ADMIN_TOKEN>`

Deployment-readiness probe:

- `GET /health/readiness`
- returns whether auth, analytics, admin token, geo, and origin configuration are actually ready

## Public URLs

- Frontend: [https://frontend-amber-three-62.vercel.app](https://frontend-amber-three-62.vercel.app)
- Backend: [https://life2-job-discovery-tool-production.up.railway.app](https://life2-job-discovery-tool-production.up.railway.app)
- Backend health: [https://life2-job-discovery-tool-production.up.railway.app/health](https://life2-job-discovery-tool-production.up.railway.app/health)
- Backend docs: [https://life2-job-discovery-tool-production.up.railway.app/docs](https://life2-job-discovery-tool-production.up.railway.app/docs)

## Living docs

- `docs/ROADMAP.md`: architecture, runtime behavior, deployment state, and decision log
- `docs/CODEBASE_SUMMARY.md`: executive summary of each code-bearing file
- `docs/IMPLEMENTATION_V0_7_DETAILED2.md`: v0.7.1 implementation and live-validation record
- `docs/WEBSITE_LOCAL_WORKFLOW_VALIDATION.md`: local website workflow validation with commands, run ids, logs, and workbook evidence
- `docs/DEPLOYMENT_NOTES.md`: current deployment topology, URLs, storage notes, and host-level limitations
- `docs/PUBLIC_BACKEND_DEPLOYMENT.md`: Railway backend deployment record, env config, CORS, and persistence notes
- `docs/PUBLIC_E2E_VALIDATION.md`: public browser-driven validation with run ids, workbook paths, and observed outcomes
- `docs/DEMO_RECORDING_NOTES.md`: recording blocker notes and manual demo fallback
- `PROJECT_CONTEXT.md`: IDE-agnostic handoff context
- `docs/IDE_SETUP.md`: Graphify, Obsidian Agent Client, Codex, and Cursor setup

## License

This project is released under the MIT License. See `LICENSE` for details.
