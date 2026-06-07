# LifeLmao v0.7.1 — Live LinkedIn Reliability + Salary + Scoring Hardening Plan

**Scope lock:** one platform (`linkedin_public`), manual trigger, last-24h hard filter, 50+ target where LinkedIn actually supplies enough live data, email DISABLED for this iteration.

**Important correction to previous plan:**  
This plan must not be satisfied by fake fixtures, mocked jobs, or unit tests alone. Unit tests are required, but final validation must include **real live LinkedIn guest endpoint runs** and Excel inspection.

**Rule for Code mode:** implement only the changes below unless a directly required dependency between files is discovered. Do not refactor unrelated code. Do not add new dependencies. Do not re-enable email automatically.

---

## 0. Claude / IDE Command Header

Use this when pasting into Code mode:

```text
/maxeffort
/reset
/analyze
/verify
/review
/debug
/refactor
/optimize
/lint
/test
/doc
/summarize
```

---

## 1. Project Understanding

- FastAPI orchestrator (`app/services/orchestrator.py`) fans roles → `build_queries` → `LinkedInPublicScraper.search` → `dedupe_jobs` → `score_job` → `write_workbook` → optional `send_workbook_email`, then persists to SQLite.
- LinkedIn adapter (`app/scrapers/adapters/linkedin_public.py`) uses public/guest LinkedIn listing + detail endpoints.
- Salary parser (`app/utils/salary.py`) currently handles several formats but needs live LinkedIn `/yr` and `/mo` hardening.
- Scorer (`app/services/scorer.py`) already gives prestige and salary-presence boosts, but needs salary magnitude scoring.
- Exporter (`app/services/exporter.py`) must output truthful `jobs_raw`, `jobs_final`, `run_summary`, and `errors`.
- Mailer exists but should remain disabled for this iteration.

---

## 2. Primary Blockers to Fix

| # | Blocker | Required outcome |
|---|---|---|
| B1 | LinkedIn scraper fails because `requests.Session()` inherits broken proxy env vars | `session.trust_env = False` and live LinkedIn request works even when `HTTP_PROXY=http://127.0.0.1:9` is set |
| B2 | Run is marked `completed` even with 0 jobs and many errors | `failed` for 0 jobs + errors, `degraded` for partial/shortage, `completed` only when healthy |
| B3 | Salary extraction gives false positives | Reject vague text like `Compensation Structure`, `Salary as per industry standards`, `competitive compensation` |
| B4 | LinkedIn `/yr` and `/mo` salary ranges are misparsed | Parse `₹8,900,000.00/yr - ₹15,200,000.00/yr` correctly |
| B5 | Salary scoring only checks presence, not higher pay | Tiered numeric salary boost using `salary_max` |
| B6 | 50+ jobs target not reliably reached | Paginate enough, expand queries, and honestly mark shortage if LinkedIn live data has <50 |
| B7 | Excel `jobs_raw` and `errors` sheets are not truthful | `jobs_raw` must not blindly duplicate `jobs_final`; `errors` must show real failures/shortage |
| B8 | Validation can pass fake tests while live scraper remains weak | Mandatory live LinkedIn validation and workbook inspection required |

---

## 3. Exact Fix Plan

### F1 — Kill inherited proxies

Modify `app/scrapers/adapters/linkedin_public.py`.

In `_build_session()`:

```python
session = requests.Session()
session.trust_env = False
```

Requirements:
- Preserve real LinkedIn guest endpoint usage.
- Do not use fake jobs as validation.
- Do not bypass login, captcha, or anti-abuse systems.
- Add/retain realistic headers.

---

### F2 — Add live LinkedIn URL and status-count logging

Modify `app/scrapers/adapters/linkedin_public.py` and/or orchestrator logging.

Track:
- Every LinkedIn search URL used.
- HTTP status counts, at least:
  - `200`
  - `403`
  - `429`
  - `500`
  - timeout/error buckets

This should appear in:
- logs
- `run_summary`
- `IMPLEMENTATION_V0_7_DETAILED2.md`

Do not hide 429/403 responses.

---

### F3 — Honest run status

Modify `app/services/orchestrator.py` and `app/db/repositories.py`.

Add repository methods:
```python
count_errors(run_id: str) -> int
list_errors(run_id: str) -> list[dict]
```

Terminal status rules:
- `job_count == 0 and error_count > 0` → `failed`
- `0 < job_count < 50` → `degraded` with shortage reason
- `job_count >= 50` → `completed`
- `job_count > 0 and error_count >= max(10, job_count)` → `degraded`

Also record shortage as an auditable row:
```text
stage = "volume"
error_type = "Shortage"
message = "Only X jobs found in 24h for roles: [...]"
```

---

### F4 — 50+ live listing strategy

Modify:
- `app/scrapers/adapters/linkedin_public.py`
- `app/services/query_builder.py`

Requirements:
- Always paginate enough to target 50+ before filtering.
- Use `self.max_pages_per_query` rather than collapsing to 2 pages for `max_jobs_per_role=50`.
- Keep last-24h LinkedIn filter: `f_TPR=r86400`.
- Prefer last-2h search/query attempts where supported, but do not remove 24h coverage.
- Do not widen beyond 24h in this iteration.

For CA Fresher, expand query aliases to include:

```text
CA Fresher
Chartered Accountant Fresher
CA Inter
Semi Qualified CA
Audit Associate
Statutory Audit Fresher
Taxation Fresher
Finance Associate
```

Important:
- If CA Fresher still returns <50 live jobs within 24h, that is not a code success. It must be marked `degraded` with real evidence.
- Direct Tax should be used as a higher-volume validation role and should produce ≥50 if LinkedIn returns enough data.

---

### F5 — Stricter salary evidence gate

Modify `app/scrapers/adapters/linkedin_public.py`.

Replace loose `SALARY_PATTERN` with two requirements:

1. Context pattern:
```text
salary, ctc, lpa, lakh, crore, stipend, compensation, pay, per annum, p.a., per month, p.m., /yr, /mo
```

2. Numeric/currency/unit evidence:
```text
₹ / Rs / INR + number
or number + lpa/lakh/cr/crore/k//yr//mo
```

Rules:
- `_extract_salary_text()` must require both context and numeric/unit evidence.
- Skip purely header/vague lines:
  - `Compensation Structure`
  - `Salary as per industry standards`
  - `competitive compensation`
- Cap captured line length, for example 240 characters.
- Prefer criteria-section salary if present, but only if it contains a digit.

---

### F6 — Fix `/yr` and `/mo` salary parsing

Modify `app/utils/salary.py`.

Add support for:
- `/yr`
- `/year`
- `/yearly`
- `/mo`
- decimal groups like `8,900,000.00`

Mandatory test cases:

```text
₹8,900,000.00/yr - ₹15,200,000.00/yr → 8900000, 15200000, INR
₹550,000.00/yr - ₹800,000.00/yr → 550000, 800000, INR
₹40,000/mo - ₹60,000/mo → 40000, 60000, INR
Compensation Structure → None, None, INR
Salary as per industry standards → None, None, INR
```

Do not break existing LPA/CTC/stipend cases.

---

### F7 — Tiered salary magnitude scoring

Modify `app/services/scorer.py`.

Replace flat salary boost with:

```text
+5  if salary_text exists but no numeric salary_max
+10 if salary_max < 600,000
+15 if 600,000 <= salary_max < 1,500,000
+20 if 1,500,000 <= salary_max < 3,000,000
+25 if salary_max >= 3,000,000
```

Keep:
- prestige boost
- role relevance
- keyword boosts
- recency boosts
- score cap at 100

Modify sorting in orchestrator:
- Primary: `relevance_score`
- Secondary: `salary_max or 0`
- Then: `date_posted`

At similar relevance, higher-paying jobs should rank higher.

---

### F8 — Truthful Excel workbook

Modify `app/services/exporter.py` and `app/services/orchestrator.py`.

Workbook requirements:
- `jobs_final`: sorted final scored jobs.
- `jobs_raw`: deduped but unscored jobs, not blind duplicate of `jobs_final`.
- `errors`: real errors from DB or shortage messages.
- If no errors, write one info row saying no errors.
- `run_summary` must include:
  - `jobs_raw_count`
  - `jobs_final_count`
  - `error_count`
  - `shortage_flag`
  - `linkedin_status_counts`
  - `live_linkedin_urls_tested`

Add columns:
- `Salary Raw`
- `Salary / Expected Pay`
- `Salary Min`
- `Salary Max`
- `Currency`

---

### F9 — Keep email disabled

Do not remove mailer.
Do not enable email.
Do not add SMTP requirements to this run.

Expected:
- Email leg does not execute when SMTP is not configured.
- Email does not crash the run.

---

## 4. File-by-File Implementation Checklist

### `app/scrapers/adapters/linkedin_public.py`
- [ ] Add `session.trust_env = False`.
- [ ] Log every LinkedIn URL used.
- [ ] Track HTTP status counts.
- [ ] Keep `f_TPR=r86400`.
- [ ] Use enough pagination to target 50+ listings before filtering.
- [ ] Replace loose salary extraction with context + numeric evidence logic.
- [ ] Reject vague salary false positives.

### `app/utils/salary.py`
- [ ] Add `/yr`, `/year`, `/yearly`, `/mo` support.
- [ ] Add decimal amount support.
- [ ] Add loose `/yr` and `/mo` range regex before generic single fallback.
- [ ] Preserve LPA/CTC/stipend behavior.

### `app/services/scorer.py`
- [ ] Replace salary-presence-only boost with tiered salary magnitude boost.
- [ ] Keep prestige boost unchanged.

### `app/services/orchestrator.py`
- [ ] Capture `jobs_raw` before scoring.
- [ ] Pass `jobs_final`, `jobs_raw`, and `errors_rows` to exporter.
- [ ] Add failed/degraded/completed status logic.
- [ ] Add shortage record if final jobs <50.
- [ ] Sort with salary_max tie-breaker.

### `app/services/exporter.py`
- [ ] Accept `jobs_final`, `jobs_raw`, and `errors_rows`.
- [ ] Write truthful `jobs_raw`.
- [ ] Write populated `errors`.
- [ ] Add summary counts and LinkedIn status counts.
- [ ] Export `Salary Raw`.

### `app/db/repositories.py`
- [ ] Add `count_errors`.
- [ ] Add `list_errors`.

### `app/services/query_builder.py`
- [ ] Expand CA Fresher aliases.
- [ ] Add Chartered Accountant aliases.

### Tests
- [ ] `tests/test_salary.py`
- [ ] `tests/test_scorer.py`
- [ ] `tests/test_linkedin_public.py`
- [ ] New `tests/test_orchestrator_status.py`

### Docs
- [ ] `docs/IMPLEMENTATION_V0_7_DETAILED2.md`
- [ ] `docs/ROADMAP.md`
- [ ] `docs/CODEBASE_SUMMARY.md`
- [ ] `PROJECT_CONTEXT.md`

---

## 5. Mandatory Validation Commands

### A. Unit tests

```powershell
python -m pytest tests -q
```

All tests must pass.

---

### B. Live LinkedIn run with normal network

Run role:

```text
Direct Tax
```

Expected:
- Must attempt real LinkedIn URLs.
- Must print/log exact URLs.
- Must print/log HTTP status counts.
- Should produce ≥50 jobs if LinkedIn returns enough 24h results.
- Must create Excel.
- Must inspect workbook.

---

### C. Live LinkedIn run for CA Fresher

Run role:

```text
CA Fresher
```

Expected:
- Must use expanded queries.
- Must attempt real LinkedIn URLs.
- Must print/log exact URLs.
- Must print/log HTTP status counts.
- If <50 jobs, mark `degraded` with shortage reason.
- Do not claim 50+ success unless actual live count is ≥50.

---

### D. Broken proxy regression

Set:

```powershell
$env:HTTP_PROXY  = 'http://127.0.0.1:9'
$env:HTTPS_PROXY = 'http://127.0.0.1:9'
$env:ALL_PROXY   = 'http://127.0.0.1:9'
```

Run a LinkedIn request.

Expected:
- Scraper must still work because `session.trust_env = False`.
- If live LinkedIn blocks due to real 429/403, that must be reported honestly, not hidden.

---

### E. Excel inspection

Use pandas/openpyxl to print:

```text
jobs_final row count
jobs_raw row count
salary non-null count
numeric salary count
top 10 companies
top 10 scores
errors sheet row count
run_summary rows
linkedin_status_counts
```

---

## 6. Documentation Requirement

Create:

```text
C:\Users\Pushakar\Desktop\LifeLmao\docs\IMPLEMENTATION_V0_7_DETAILED2.md
```

Must include:
1. Files modified
2. Files added
3. Old code snippets removed/replaced
4. New code snippets added
5. Why each change was needed
6. Exact live LinkedIn URLs used
7. HTTP status counts
8. Unit test results
9. Live Direct Tax run result
10. Live CA Fresher run result
11. Excel output paths
12. Whether 50+ was actually achieved
13. If not achieved, exact reason and evidence
14. Remaining risks

---

## 7. Updated Code Mode Prompt

```text
/maxeffort
/reset
/analyze
/verify
/review
/debug
/refactor
/optimize
/lint
/test
/doc
/summarize

ROLE:
Senior Production Engineer + Web Scraping Debugger + QA Auditor.

OBJECTIVE:
Implement v0.7.1 fixes and validate against REAL LIVE LinkedIn listings, not only fake fixtures or unit tests.

REFERENCE FILES:
C:\\Users\\Pushakar\\Desktop\\LifeLmao\\blockers\\linkedin_50_jobs_scraping_blocker_logs.txt
C:\\Users\\Pushakar\\Desktop\\LifeLmao\\docs\\IMPLEMENTATION_V0_7_DETAILED.md
C:\\Users\\Pushakar\\Desktop\\LifeLmao\\docs\\IMPLEMENTATION_V0_7_PART1.md
C:\\Users\\Pushakar\\Desktop\\LifeLmao\\docs\\IMPLEMENTATION_V0_7_PART2.md
C:\\Users\\Pushakar\\Desktop\\LifeLmao\\docs\\IMPLEMENTATION_V0_7_PART3.md
C:\\Users\\Pushakar\\Desktop\\LifeLmao\\docs\\CODEBASE_SUMMARY.md
C:\\Users\\Pushakar\\Desktop\\LifeLmao\\docs\\ROADMAP.md
C:\\Users\\Pushakar\\Desktop\\LifeLmao\\PROJECT_CONTEXT.md

PRIMARY BLOCKERS TO FIX:
1. LinkedIn scraper fails due to inherited proxy env vars.
2. Run is marked completed even when 0 jobs are scraped.
3. Salary extraction gives false positives.
4. LinkedIn /yr and /mo salary ranges are misparsed.
5. Salary scoring only checks presence, not higher pay.
6. 50+ jobs target is not reliably reached.
7. Excel jobs_raw/errors sheets are not truthful.

IMPLEMENTATION REQUIREMENTS:
1. Fix LinkedIn scraper runtime blocker using session.trust_env = False.
2. Keep real LinkedIn guest endpoint usage.
3. Do not validate using only fake HTML.
4. Log exact LinkedIn URLs and HTTP status counts.
5. Keep f_TPR=r86400 last-24h filter.
6. Expand low-volume CA Fresher queries.
7. Mark shortage honestly if live LinkedIn returns <50 jobs.
8. Improve salary parsing and reject vague salary false positives.
9. Add tiered salary magnitude scoring.
10. Export truthful jobs_raw, errors, run_summary.
11. Keep email disabled.

MANDATORY LIVE VALIDATION:
A. Run python -m pytest tests -q.
B. Run live Direct Tax LinkedIn job run.
C. Run live CA Fresher LinkedIn job run.
D. Run broken-proxy regression with HTTP_PROXY/HTTPS_PROXY/ALL_PROXY set to http://127.0.0.1:9.
E. Inspect generated Excel with pandas/openpyxl.

FINAL RESPONSE FORMAT:
1. Did you run live LinkedIn? YES/NO
2. Live LinkedIn URLs tested
3. HTTP status counts
4. Direct Tax final job count
5. CA Fresher final job count
6. Excel output paths
7. Tests passed/failed
8. Files changed
9. Remaining blockers
10. Final verdict

IMPORTANT:
Do not say "50+ fixed" unless live run actually produces 50+ rows.
Do not hide LinkedIn 429/403 failures.
Do not claim success if Excel exists but has 0 jobs.
```

---

## 8. Definition of Done

- [ ] Unit tests pass.
- [ ] Live LinkedIn Direct Tax run completed.
- [ ] Live LinkedIn CA Fresher run completed or honestly marked degraded.
- [ ] Exact LinkedIn URLs are recorded.
- [ ] HTTP status counts are recorded.
- [ ] Workbook has non-empty `jobs_final` for live runs unless LinkedIn blocks all requests.
- [ ] Workbook has truthful `jobs_raw`, `errors`, and `run_summary`.
- [ ] 50+ achieved only if live count is actually ≥50.
- [ ] Shortage recorded if <50.
- [ ] Broken proxy env no longer breaks request session.
- [ ] Salary false positives reduced.
- [ ] `/yr` and `/mo` salaries parse correctly.
- [ ] Higher salary can improve ranking.
- [ ] Email remains disabled.
- [ ] `IMPLEMENTATION_V0_7_DETAILED2.md` created with code changes and live validation evidence.

---

## 9. Critical Reminder

This is not done when tests pass.  
This is done only when a real LinkedIn run is attempted, the workbook is inspected, and the final documentation states clearly whether 50+ was achieved or not.
