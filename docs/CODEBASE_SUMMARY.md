# Codebase Summary

Last updated: 2026-05-04
Purpose: executive summary of each code-bearing file and its main dependencies

## Root and configuration

- `AGENTS.md`: root agent instructions for product constraints, documentation rules, and Graphify usage.
- `PROJECT_CONTEXT.md`: IDE-agnostic handoff file with current scope, architecture, validations, and auth/analytics rollout status.
- `.env.example`: sample runtime variables for local/public execution, including auth, analytics, CORS, and `EMAIL_ENABLED=false`.
- `.graphifyignore`: excludes non-source noise from Graphify.
- `pyproject.toml`: Python package metadata, editable-install configuration, pytest settings, and Ruff line-length config.
- `requirements.txt`: deployment-friendly Python dependency list used by Railway, now including Google auth, signed-cookie support, and ReportLab for PDF export.
- `README.md`: project overview, public URLs, local startup steps, auth/analytics env notes, and living-doc references.
- `vercel.json`: repo-root Vercel routing fallback, including the public `/api/*` proxy to Railway plus static frontend rewrites.
- `railway.json`: Railway deployment contract with the Uvicorn start command and `/health` health check.
- `.railwayignore`: excludes local noise from the Railway upload bundle.
- `start-server.ps1`: deterministic Windows launcher that writes `server.pid`, captures logs, and polls `/health`.
- `stop-server.ps1`: deterministic Windows stopper that reads `server.pid` first and safely adopts a verified local listener only when needed.

## Config data

- `configs/job_role_queries.csv`: source-of-truth multi-domain role taxonomy for LinkedIn-friendly search expansion.
- `configs/prestigious_companies.csv`: domain-scoped prestige-company rules used by the scorer for multi-domain ranking.
- `configs/prestigious_companies.txt`: legacy prestige fallback kept for Finance compatibility.
- `configs/notify_recipients.txt`: future email recipient list; not active in the validated path.
- `configs/source_settings.sample.yml`: sample source enablement and priority settings.
- `configs/role_aliases.sample.yml`: editable sample alias map for future custom expansions.
- `configs/companies.sample.csv`: seed format for a possible future direct-company source phase.

## Application entry and composition

- `app/__init__.py`: package marker.
- `app/config.py`: central settings loader; builds runtime directories, parses CORS origins, and reads auth, analytics, and coarse-geo env vars while keeping email disabled unless explicitly enabled.
- `app/deps.py`: cached dependency wiring for repositories, auth/geo/rate-limit services, orchestrator creation, origin checks, current-user lookup, and admin-token protection.
- `app/main.py`: FastAPI entrypoint; initializes logging and SQLite, mounts the API router, applies optional credentialed CORS with exposed download headers, serves the frontend shell plus `/admin`, and emits a dynamic local `config.js`.
- `app/core/logging.py`: file and console logging configuration.

## API layer

- `app/api/router.py`: top-level router that composes health, auth, analytics, admin, taxonomy, and runs endpoints.
- `app/api/routes/health.py`: liveness plus readiness endpoints used by local and public release checks.
- `app/api/routes/auth.py`: Google sign-in, auth restore, and sign-out endpoints; verifies Google ID tokens, issues the signed auth cookie, and links the current visitor/session to the signed-in user.
- `app/api/routes/analytics.py`: first-party analytics ingestion endpoint for anonymous and signed-in visitor/session events, with origin and JSON enforcement plus rate limiting.
- `app/api/routes/admin.py`: token-protected analytics summary, visitor, and event APIs plus the backend-served `/admin` shell.
- `app/api/routes/taxonomy.py`: read-only taxonomy/options endpoint that supplies supported domains, role presets, defaults, and listing-time options to the frontend.
- `app/api/routes/runs.py`: run creation, run status lookup, workbook download, simplified PDF download, and detailed PDF download endpoints; auth-gated, attribution-aware, and responsible for branded `Life^2-...xlsx` / `Life^2-...-jobs-final.pdf` / `Life^2-...-jobs-final-detailed.pdf` filenames plus authoritative start/download analytics events.

## Database layer

- `app/db/schema.sql`: SQLite schema for runs, canonical jobs, run errors, users, visitors, sessions, and analytics events, including new attribution fields and reporting indexes.
- `app/db/sqlite.py`: SQLite connection factory, schema bootstrap, and safe `runs` column backfills for older databases.
- `app/db/repositories.py`: persistence layer for run lifecycle, stored jobs, progress counters, run errors, users, visitors, sessions, analytics events, and admin summary queries.

## Models

- `app/models/auth.py`: auth request/response schemas for Google sign-in, signed-in user state, and frontend auth config discovery.
- `app/models/analytics.py`: analytics event request schema plus allowlisted event types and metadata-size validation.
- `app/models/jobs.py`: canonical job record shape with salary fields used across scraping, storage, scoring, and export.
- `app/models/runs.py`: request and run-status schemas with backward-compatible `domain` and `listing_time_limit_hours`, derived freshness windows, `max_jobs_per_role`, persisted progress fields, and optional `visitor_id` / `session_id`.

## Scraper framework

- `app/scrapers/base.py`: abstract scraper contract plus result, error, and progress containers with `status_counts` and `tested_urls`.
- `app/scrapers/registry.py`: registry factory that exposes available scraper adapters.
- `app/scrapers/adapters/linkedin_public.py`: live LinkedIn guest adapter with proxy isolation, retry/backoff, tested URL capture, salary evidence filtering, progress callbacks, and status-count tracking.
- `app/scrapers/adapters/greenhouse.py`: placeholder phase-2 adapter for Greenhouse-hosted boards.
- `app/scrapers/adapters/lever.py`: placeholder phase-2 adapter for Lever-hosted boards.
- `app/scrapers/adapters/workday.py`: placeholder phase-2 adapter for Workday-hosted career sites.
- `app/scrapers/adapters/generic_bs4.py`: placeholder static HTML scraper.
- `app/scrapers/adapters/generic_playwright.py`: placeholder browser-backed scraper for harder targets.

## Service layer

- `app/services/auth.py`: Google ID token verification plus short-lived signed auth-cookie issuance and parsing.
- `app/services/deduper.py`: chooses the best record for a duplicate hash using source priority and field completeness.
- `app/services/exporter.py`: writes truthful `jobs_final`, `jobs_raw`, `run_summary`, `role_mapping`, and `errors` sheets to `.xlsx`.
- `app/services/pdf_exporter.py`: reads workbook `jobs_final` data and renders both the compact table PDF and the detailed job-card PDF with run metadata, wrapped links/descriptions, and page numbering.
- `app/services/geoip.py`: optional coarse geo enrichment with caching and IPinfo Lite support while safely ignoring local/private IPs.
- `app/services/mailer.py`: optional SMTP mailer that remains inactive in the validated path unless explicitly enabled.
- `app/services/normalizer.py`: converts extracted fields into the canonical job schema and parses salary through the hardened parser.
- `app/services/orchestrator.py`: coordinates domain-aware query building, scraping, dedupe, scoring, storage, export, honest terminal statuses, optional mailer gating, and authoritative terminal analytics events.
- `app/services/query_builder.py`: delegates taxonomy lookup to the shared taxonomy service and builds domain-aware role/location query variants plus richer role-mapping rows.
- `app/services/rate_limit.py`: in-memory rate limiter used by auth and analytics endpoints for MVP abuse control.
- `app/services/scorer.py`: rule-based scorer with recency, keyword, location, experience, domain-scoped prestige, mild taxonomy tag boosts, tiered salary boosts, strong senior-title penalties, fresher-title boosts, and description-level `0-2 years` vs `5+ years` signals.
- `app/services/search_urls.py`: builds LinkedIn search, guest-listing, and guest-detail URLs using `f_TPR` and `sortBy=DD`.
- `app/services/taxonomy.py`: shared taxonomy loader for supported domains, role presets, tags, defaults, and selectable listing-time normalization.

## Utility layer

- `app/utils/dates.py`: UTC timestamp helpers plus relative posted-time parsing.
- `app/utils/hashing.py`: stable hash generator for dedupe keys.
- `app/utils/salary.py`: hardened salary parser for `/yr`, `/mo`, decimals, `k` shorthand, LPA, CTC, and vague-text rejection.
- `app/utils/text.py`: whitespace cleanup helpers for single-line and multiline text.
- `app/utils/urls.py`: URL canonicalization helpers.

## Frontend

- Current v0.12.3 note: the terminal state now exposes three download actions: `Download Excel`, `Download PDF`, and `Download Detailed PDF (Excel Replica)`.
- Current v0.12.3 note: `frontend/app.js` now launches both the simplified PDF route and the detailed PDF route through native browser open/save behavior.
- Current v0.12.3 note: `frontend/styles.css` now supports a three-button terminal download layout.

- `frontend/index.html`: branded `LifeÂ² ?` website shell with hero note, auth panel, role presets, privacy note, running/completed/failed states, the About section, and terminal Excel/PDF download actions.
- `frontend/styles.css`: black-and-gold glassmorphism theme with responsive behavior for auth, analytics, admin, mobile, desktop, and dual download-button layouts.
- `frontend/config.js`: Vercel-side public API base override that points the deployed browser app at same-origin `/api` instead of direct cross-site Railway calls.
- `frontend/app.js`: browser-side controller for auth discovery, Google sign-in state, anonymous visitor/session tracking, run creation, polling, session re-verification after sign-in/401s, stale-run cleanup after auth rollout, notification fallback, branded Excel download naming, and native PDF open/save launch for mobile-friendly fallback downloads.
- `frontend/vercel.json`: frontend-project Vercel config that rewrites `/api/*` to the Railway backend so auth cookies stay first-party on the Vercel domain.
- `frontend/admin.html`: minimal token-entry admin dashboard shell.
- `frontend/admin.js`: admin dashboard client that renders summary cards, role/country breakdowns, visitor rows, and recent analytics events from the protected JSON APIs.
- `frontend/.gitignore`: Vercel-generated ignore file for local metadata.
- `frontend/.vercel/project.json`: Vercel link metadata for the deployed project.
- `frontend/.vercel/README.txt`: Vercel-generated note about the linked project metadata.

## Tests

- Current v0.12.3 note: PDF coverage now spans both the simplified table PDF and the detailed Excel-replica PDF.
- Current v0.12.3 note: scorer coverage now includes fresher-title boosts, senior-title penalties, and experience/description signal behavior.
- Current v0.12.3 note: query-builder coverage now checks fresher-friendly Finance and Software fallback terms.

- `tests/test_auth_analytics.py`: checks Google sign-in, auth restore, readiness behavior, analytics ingestion, admin auth, signed-in run attribution, and download-event recording.
- `tests/test_dates.py`: checks recency parsing helpers.
- `tests/test_deduper.py`: checks dedupe record preference rules.
- `tests/test_download_filename.py`: checks branded workbook download filenames for both old export names and already-branded names.
- `tests/test_pdf_exporter.py`: checks PDF byte generation, empty-sheet handling, long-text tolerance, and multi-page output for the Phase 1 PDF exporter.
- `tests/test_frontend_routes.py`: checks that FastAPI serves the frontend root, admin shell, static assets, and readiness endpoint.
- `tests/test_linkedin_public.py`: checks listing/detail parsing and salary-line filtering for the LinkedIn adapter.
- `tests/test_mailer.py`: checks recipient loading and email-body generation.
- `tests/test_orchestrator_status.py`: checks honest `failed/degraded/completed` run-status behavior plus terminal analytics wiring assumptions.
- `tests/test_exporter.py`: checks workbook export metadata for domain-aware sheets and listing-time summary values.
- `tests/test_query_builder.py`: checks taxonomy-driven query expansion and preset coverage.
- `tests/test_salary.py`: checks salary parsing edge cases.
- `tests/test_scorer.py`: checks salary, prestige, recency, alias, and exclusion scoring behavior.
- `tests/test_search_urls.py`: checks freshness and recent-sort URL generation.
- `tests/test_taxonomy_api.py`: checks the taxonomy/options API contract for domains, default roles, and selectable listing-time options.

## Documentation and deployment records

- `docs/ROADMAP.md`: current architecture, runtime behavior, auth/analytics rollout status, and decision log.
- `docs/DEPLOYMENT_NOTES.md`: current deployment topology, URLs, storage notes, and host-level limitations.
- `docs/PUBLIC_BACKEND_DEPLOYMENT.md`: Railway backend deployment record, env config, CORS, and persistence notes.
- `docs/PUBLIC_E2E_VALIDATION.md`: public browser-driven validation with run ids, workbook paths, and observed outcomes.
- `docs/WEBSITE_LOCAL_WORKFLOW_VALIDATION.md`: local browser-driven validation record for the website workflow.
- `docs/IMPLEMENTATION_V0_7_DETAILED.md`: earlier implementation audit index.
- `docs/IMPLEMENTATION_V0_7_PART1.md`: earlier salary/jobs/config/scorer/exporter audit notes.
- `docs/IMPLEMENTATION_V0_7_PART2.md`: earlier orchestrator/scraper/env/test audit notes.
- `docs/IMPLEMENTATION_V0_7_PART3.md`: earlier file/test/architecture/risk audit notes.
- `docs/IMPLEMENTATION_V0_7_DETAILED2.md`: v0.7.1 blocker-fix and live-validation record.
- `docs/DEMO_RECORDING_NOTES.md`: demo recording blockers and fallback notes.
- `docs/IDE_SETUP.md`: Graphify, Obsidian Agent Client, Codex, and Cursor interoperability setup.

## IDE, graph, and generated outputs

- `00_START_HERE.md`: vault start note for the cross-IDE workflow.
- `.cursor/rules/project-context.mdc`: Cursor rule that keeps product and architecture constraints in context.
- `.cursor/rules/graphify.mdc`: Graphify-installed Cursor rule that prefers graph context.
- `.codex/hooks.json`: Graphify-installed Codex hook that surfaces graph context before raw searching.
- `graphify-out/GRAPH_REPORT.md`: generated graph report for the current repository state.
- `graphify-out/graph.json`: machine-readable graph data.
- `graphify-out/graph.html`: interactive graph visualization.
- `graphify-out/detect.json`: Graphify detection output.
- `graphify-out/ast_extraction.json`: raw AST extraction payload.
- `graphify-out/build_status.json`: machine-readable graph build status.
- `obsidian-out/OBSIDIAN_STATUS.md`: status summary for the prepared Obsidian vault.
- `obsidian-out/obsidian_inventory.json`: machine-readable inventory of the Obsidian setup.
- `onyx-out/ONYX_STATUS.md`: explanation of why Onyx was not deployed here.
- `onyx-out/onyx_readiness.json`: machine-readable Onyx deployment blockers.

## Documentation maintenance note

- If a file is added, removed, or repurposed, update this document in the same change set.
