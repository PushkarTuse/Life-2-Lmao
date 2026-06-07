# Agent Instructions

Read these files before making architectural or implementation changes:

1. `PROJECT_CONTEXT.md`
2. `docs/ROADMAP.md`
3. `docs/CODEBASE_SUMMARY.md`

## Project identity

- Name: `CA Job Discovery Tool`
- Goal: scrape CA and finance jobs, normalize and rank them, then export structured Excel workbooks.
- Current MVP constraint: one platform only, manual trigger only, public data only.
- Current chosen platform: `linkedin_public`

## Current product rules

- Keep only jobs from the last 24 hours.
- Strongly prefer jobs within the last 2 hours.
- Use URL-based freshness filters where possible.
- Avoid heavy infrastructure and paid services.
- Preserve the living documentation workflow.

## Documentation rules

- If code changes affect scope, architecture, source strategy, or runtime flow, update `docs/ROADMAP.md`.
- If code files are added, removed, or repurposed, update `docs/CODEBASE_SUMMARY.md`.
- Keep `PROJECT_CONTEXT.md` current enough that another IDE or agent can resume work quickly.

## Current technical direction

- FastAPI for API and orchestration
- SQLite for run metadata
- Pandas + OpenPyXL for exports
- LinkedIn public search URL builders are implemented
- LinkedIn listing/detail extraction is not implemented yet

## Immediate priorities

1. Implement listing fetch for `linkedin_public`
2. Parse detail pages and normalize timestamps
3. Enforce strict 24-hour filtering
4. Populate error tracking and workbook sheets more fully

## Constraints

- Do not introduce queues, Redis, Postgres, or cron in MVP unless explicitly requested.
- Do not expand to multiple platforms until LinkedIn extraction is stable enough to judge.
- Prefer maintainable, local-first workflows over cloud deployment.

## graphify

This project has a graphify knowledge graph at graphify-out/.

Rules:
- Before answering architecture or codebase questions, read graphify-out/GRAPH_REPORT.md for god nodes and community structure
- If graphify-out/wiki/index.md exists, navigate it instead of reading raw files
- For cross-module "how does X relate to Y" questions, prefer `graphify query "<question>"`, `graphify path "<A>" "<B>"`, or `graphify explain "<concept>"` over grep — these traverse the graph's EXTRACTED + INFERRED edges instead of scanning files
- After modifying code files in this session, run `graphify update .` to keep the graph current (AST-only, no API cost)
