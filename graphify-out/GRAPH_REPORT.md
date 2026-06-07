# Graph Report - C:\Users\Pushakar\Desktop\LifeLmao  (2026-06-08)

## Corpus Check
- 97 files · ~50,119 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 117 nodes · 178 edges · 9 communities detected
- Extraction: 54% EXTRACTED · 46% INFERRED · 0% AMBIGUOUS · INFERRED: 81 edges (avg confidence: 0.68)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_ABC|ABC]]
- [[_COMMUNITY_BaseModel|BaseModel]]
- [[_COMMUNITY_get_settings()|get_settings()]]
- [[_COMMUNITY_CanonicalJob|CanonicalJob]]
- [[_COMMUNITY__job_to_row()|_job_to_row()]]
- [[_COMMUNITY_normalize_job()|normalize_job()]]
- [[_COMMUNITY_build_linkedin_guest_listing_url()|build_linkedin_guest_listing_url()]]
- [[_COMMUNITY__is_recent()|_is_recent()]]
- [[_COMMUNITY_Concrete scraper adapters.|Concrete scraper adapters.]]

## God Nodes (most connected - your core abstractions)
1. `ScrapeResult` - 15 edges
2. `RunCreateRequest` - 13 edges
3. `RunOrchestrator` - 13 edges
4. `RunRepository` - 12 edges
5. `BaseScraper` - 10 edges
6. `CanonicalJob` - 9 edges
7. `build_scraper_registry()` - 8 edges
8. `LinkedInPublicScraper` - 8 edges
9. `get_orchestrator()` - 7 edges
10. `connect()` - 7 edges

## Surprising Connections (you probably didn't know these)
- `RunOrchestrator` --uses--> `Settings`  [INFERRED]
  app\services\orchestrator.py → app\config.py
- `get_run_repository()` --calls--> `RunRepository`  [INFERRED]
  app\deps.py → app\db\repositories.py
- `get_orchestrator()` --calls--> `RunOrchestrator`  [INFERRED]
  app\deps.py → app\services\orchestrator.py
- `create_run()` --calls--> `get_orchestrator()`  [INFERRED]
  app\api\routes\runs.py → app\deps.py
- `lifespan()` --calls--> `init_db()`  [INFERRED]
  app\main.py → app\db\sqlite.py

## Communities

### Community 0 - "ABC"
Cohesion: 0.13
Nodes (12): ABC, GenericBs4Scraper, GenericPlaywrightScraper, GreenhouseScraper, LeverScraper, LinkedInPublicScraper, WorkdayScraper, BaseScraper (+4 more)

### Community 1 - "BaseModel"
Cohesion: 0.17
Nodes (7): BaseModel, RunRepository, connect(), init_db(), RunCreateRequest, RunRecord, utc_now_iso()

### Community 2 - "get_settings()"
Cohesion: 0.21
Nodes (9): get_settings(), Settings, get_orchestrator(), get_run_repository(), lifespan(), setup_logging(), create_run(), download_run() (+1 more)

### Community 3 - "CanonicalJob"
Cohesion: 0.19
Nodes (5): CanonicalJob, dedupe_jobs(), _rank_job(), RunOrchestrator, test_deduper_prefers_higher_priority_source()

### Community 4 - "_job_to_row()"
Cohesion: 0.31
Nodes (6): _job_to_row(), write_workbook(), build_queries(), _expand_role(), _unique_preserving_order(), test_query_builder_expands_role_aliases_and_locations()

### Community 5 - "normalize_job()"
Cohesion: 0.25
Nodes (4): normalize_job(), stable_job_hash(), parse_salary_text(), normalize_whitespace()

### Community 6 - "build_linkedin_guest_listing_url()"
Cohesion: 0.4
Nodes (4): build_linkedin_guest_listing_url(), build_linkedin_search_url(), test_linkedin_guest_listing_url_supports_two_hour_boost_window(), test_linkedin_search_url_uses_time_window_and_recent_sort()

### Community 7 - "_is_recent()"
Cohesion: 0.8
Nodes (4): _is_recent(), _is_within_seconds(), _parse_datetime(), score_job()

### Community 9 - "Concrete scraper adapters."
Cohesion: 1.0
Nodes (1): Concrete scraper adapters.

## Knowledge Gaps
- **1 isolated node(s):** `Concrete scraper adapters.`
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Concrete scraper adapters.`** (2 nodes): `Concrete scraper adapters.`, `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `RunOrchestrator` connect `CanonicalJob` to `BaseModel`, `get_settings()`?**
  _High betweenness centrality (0.259) - this node is a cross-community bridge._
- **Why does `RunCreateRequest` connect `BaseModel` to `ABC`, `CanonicalJob`?**
  _High betweenness centrality (0.170) - this node is a cross-community bridge._
- **Why does `CanonicalJob` connect `CanonicalJob` to `ABC`, `BaseModel`, `normalize_job()`?**
  _High betweenness centrality (0.158) - this node is a cross-community bridge._
- **Are the 14 inferred relationships involving `ScrapeResult` (e.g. with `CanonicalJob` and `RunCreateRequest`) actually correct?**
  _`ScrapeResult` has 14 INFERRED edges - model-reasoned connections that need verification._
- **Are the 11 inferred relationships involving `RunCreateRequest` (e.g. with `RunRepository` and `ScrapeError`) actually correct?**
  _`RunCreateRequest` has 11 INFERRED edges - model-reasoned connections that need verification._
- **Are the 6 inferred relationships involving `RunOrchestrator` (e.g. with `Settings` and `RunRepository`) actually correct?**
  _`RunOrchestrator` has 6 INFERRED edges - model-reasoned connections that need verification._
- **Are the 5 inferred relationships involving `RunRepository` (e.g. with `CanonicalJob` and `RunCreateRequest`) actually correct?**
  _`RunRepository` has 5 INFERRED edges - model-reasoned connections that need verification._