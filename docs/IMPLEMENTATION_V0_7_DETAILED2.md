# Implementation v0.7.1 - Live LinkedIn Validation Record

Last updated: 2026-05-01
Scope: implement only the fixes defined in `LifeLmao_v0_7_1_Live_LinkedIn_Validation_Plan.md` and validate against real live LinkedIn guest listings.

## 1. Plan compliance

Status: followed in spirit and in scope.

What was intentionally done:

- fixed only the blockers listed in the v0.7.1 plan
- kept the single-source LinkedIn-first architecture
- did not add new dependencies
- kept email disabled for this validation iteration
- validated with real live LinkedIn runs, not fixtures alone

## 2. Files modified

Code:

- `app/scrapers/base.py`
- `app/services/query_builder.py`
- `app/utils/salary.py`
- `app/scrapers/adapters/linkedin_public.py`
- `app/services/scorer.py`
- `app/db/repositories.py`
- `app/services/exporter.py`
- `app/services/orchestrator.py`

Tests:

- `tests/test_salary.py`
- `tests/test_scorer.py`
- `tests/test_linkedin_public.py`

Docs and context:

- `README.md`
- `docs/ROADMAP.md`
- `docs/CODEBASE_SUMMARY.md`
- `PROJECT_CONTEXT.md`

## 3. Files added

- `tests/test_orchestrator_status.py`
- `docs/IMPLEMENTATION_V0_7_DETAILED2.md`

## 4. Old behavior replaced

### Proxy inheritance

Old behavior:

- LinkedIn requests inherited broken system proxy env vars and could fail before any real scrape happened.

New behavior:

- the LinkedIn session explicitly sets `session.trust_env = False`

### Run terminal status

Old behavior:

- a run could end as `completed` even when it scraped `0` jobs and logged many runtime errors.

New behavior:

- `failed` for `0 jobs + runtime errors`
- `degraded` for shortage or heavy error volume
- `completed` only for healthy runs

### Salary extraction

Old behavior:

- loose salary matching accepted vague lines like `Compensation Structure` and salary-report prose.

New behavior:

- salary extraction requires both context and numeric/unit evidence
- vague and non-job salary lines are rejected
- `/yr`, `/year`, `/yearly`, `/mo`, decimal groups, and `k` shorthand are parsed

### Salary scoring

Old behavior:

- salary boost only checked presence

New behavior:

- salary boost is tiered by numeric `salary_max`

### Workbook truthfulness

Old behavior:

- `jobs_raw` could collapse into a duplicate of final data and `errors` did not reflect real runtime state

New behavior:

- `jobs_raw` is deduped but unscored
- `jobs_final` is scored and sorted
- `errors` is populated from DB-backed error rows or a single explicit info row
- `run_summary` includes LinkedIn status counts and tested URLs

## 5. Why each code change was needed

- `app/scrapers/base.py`: to carry `status_counts` and `tested_urls` back to the orchestrator and exporter
- `app/services/query_builder.py`: to increase low-volume CA-role coverage, especially `CA Fresher`
- `app/utils/salary.py`: to parse real LinkedIn salary formats and reject noisy text
- `app/scrapers/adapters/linkedin_public.py`: to fix proxies, capture live URL/status evidence, and improve salary extraction quality
- `app/services/scorer.py`: to let higher-paying jobs outrank equally relevant lower-paying jobs
- `app/db/repositories.py`: to support honest run status and truthful error export
- `app/services/exporter.py`: to export real raw/final/error states and audit-friendly summary fields
- `app/services/orchestrator.py`: to enforce honest terminal status, shortage recording, and salary-aware sorting

## 6. Blocker-to-fix mapping

| Blocker | Status | Fix |
|---|---|---|
| B1 proxy inheritance | YES | `session.trust_env = False` in LinkedIn session builder |
| B2 false success status | YES | honest `failed/degraded/completed` logic in orchestrator |
| B3 salary false positives | PARTIAL | strong reduction via stricter evidence gate; not mathematically perfect |
| B4 `/yr` and `/mo` parsing | YES | salary parser expanded and live-verified |
| B5 salary presence-only scoring | YES | tiered numeric salary boost |
| B6 50+ target reliability | YES for validated roles | deeper pagination + alias expansion + honest shortage logic |
| B7 untruthful workbook sheets | YES | truthful raw/errors/summary export |
| B8 fake-only validation risk | YES | real live LinkedIn runs and workbook inspection completed |

## 7. Unit test results

Command:

```powershell
python -m pytest tests -q
```

Result:

- `55 passed, 1 warning in 2.47s`

Warning:

- pytest cache creation warning under `.pytest_cache`
- not a product-code failure

## 8. Live LinkedIn URLs used

The run summary stores the tested listing URLs exactly as executed.

### Direct Tax run

```text
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=Direct+Tax&location=India&f_TPR=r7200&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=Direct+Tax&location=India&f_TPR=r86400&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=Direct+Tax&location=India&f_TPR=r86400&sortBy=DD&start=25
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=Direct+Tax&location=India&f_TPR=r86400&sortBy=DD&start=50
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=Direct+Tax&location=India&f_TPR=r86400&sortBy=DD&start=75
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=corporate+tax&location=India&f_TPR=r7200&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=corporate+tax&location=India&f_TPR=r86400&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=corporate+tax&location=India&f_TPR=r86400&sortBy=DD&start=25
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=corporate+tax&location=India&f_TPR=r86400&sortBy=DD&start=50
```

### CA Fresher run

```text
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=CA+Fresher&location=India&f_TPR=r7200&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=CA+Fresher&location=India&f_TPR=r86400&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=CA+Fresher&location=India&f_TPR=r86400&sortBy=DD&start=25
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=CA+Fresher&location=India&f_TPR=r86400&sortBy=DD&start=50
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=CA+Fresher&location=India&f_TPR=r86400&sortBy=DD&start=75
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=chartered+accountant+fresher&location=India&f_TPR=r7200&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=chartered+accountant+fresher&location=India&f_TPR=r86400&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=chartered+accountant+fresher&location=India&f_TPR=r86400&sortBy=DD&start=25
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=chartered+accountant+fresher&location=India&f_TPR=r86400&sortBy=DD&start=50
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=chartered+accountant+fresher&location=India&f_TPR=r86400&sortBy=DD&start=75
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=ca+inter&location=India&f_TPR=r7200&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=ca+inter&location=India&f_TPR=r86400&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=ca+inter&location=India&f_TPR=r86400&sortBy=DD&start=25
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=ca+inter&location=India&f_TPR=r86400&sortBy=DD&start=50
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=ca+inter&location=India&f_TPR=r86400&sortBy=DD&start=75
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=semi+qualified+ca&location=India&f_TPR=r7200&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=semi+qualified+ca&location=India&f_TPR=r86400&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=semi+qualified+ca&location=India&f_TPR=r86400&sortBy=DD&start=25
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=semi+qualified+ca&location=India&f_TPR=r86400&sortBy=DD&start=50
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=semi+qualified+ca&location=India&f_TPR=r86400&sortBy=DD&start=75
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=audit+associate&location=India&f_TPR=r7200&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=audit+associate&location=India&f_TPR=r86400&sortBy=DD&start=0
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search/?keywords=audit+associate&location=India&f_TPR=r86400&sortBy=DD&start=25
```

## 9. HTTP status counts

### Direct Tax

- `{"200": 69, "429": 6}`

### CA Fresher

- `{"200": 90, "429": 10}`

### Proxy regression

Broken env vars set:

```text
HTTP_PROXY=http://127.0.0.1:9
HTTPS_PROXY=http://127.0.0.1:9
ALL_PROXY=http://127.0.0.1:9
```

Observed result:

- session still worked
- `SESSION_TRUST_ENV False`
- job count `10`
- status counts `{"200": 12, "429": 1}`

## 10. Live Direct Tax run result

Run id:

- `1a5856a9-8324-42a2-9f6d-7828a797426f`

Workbook:

- `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\live_direct_tax_v071_final_fix1.xlsx`

Observed output:

- `jobs_final_count = 55`
- `jobs_raw_count = 55`
- `salary_non_null_count = 1`
- `numeric_salary_count = 1`
- `shortage_flag = false`
- `error_count = 0`
- `errors` sheet contains one info row: `No errors recorded.`

Top companies:

- `Acquara Management Consultant`
- `Exide Energy Solutions Ltd`
- `BDO India`
- `Accenture services Pvt Ltd`
- `EY`

Top scores:

- `50, 50, 50, 40, 40`

Salary rows confirmed:

- `Weekday AI`: `INR 550000 to 800000 /yr`

## 11. Live CA Fresher run result

Run id:

- `449130c5-5af1-452d-a58d-491be09ecae7`

Workbook:

- `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\live_ca_fresher_v071_final_fix1.xlsx`

Observed output:

- `jobs_final_count = 60`
- `jobs_raw_count = 60`
- `salary_non_null_count = 5`
- `numeric_salary_count = 5`
- `shortage_flag = false`
- `error_count = 0`
- `errors` sheet contains one info row: `No errors recorded.`

Top companies:

- `Lgrow Mapcorp Solutions Private Limited`
- `Citi`
- `Barclays`
- `CF Corporation`
- `IMA India`
- `Johnson & Johnson`

Top scores:

- `50, 40, 40, 35, 35`

Salary rows confirmed:

- `Lgrow Mapcorp Solutions Private Limited`: `Salary- Rs 30,000 to 55,000 per month`
- `CF Corporation`: `Rs 8,900,000.00/yr - Rs 15,200,000.00/yr`
- `SpaceRelays`: `Rs 40k to 50k per month`
- `Shinkly`: `base salary of Rs 20,000 INR/month`
- `Serigor Inc`: `Rs 6,000,000.00/yr - Rs 9,000,000.00/yr`

Important caveat:

- the latest run no longer shows the earlier article-style India Today salary false positive, but `CA Fresher` still includes some generic finance/accounting roles that are not ideal.

## 12. Excel output paths

- `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\live_direct_tax_v071_final_fix1.xlsx`
- `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\live_ca_fresher_v071_final_fix1.xlsx`

## 13. Was 50+ actually achieved

Yes, for the two validated live roles:

- `Direct Tax`: `55`
- `CA Fresher`: `60`

This claim is based on the real final workbook row counts, not tests alone.

## 14. Remaining risks

- LinkedIn public markup and guest endpoints can still change without warning.
- `429` rate limits are still common and visible in the status counts.
- `CA Fresher` relevance precision is still weaker than desired.
- Salary coverage remains sparse because many employers do not publish compensation.
- Email delivery was intentionally not part of this validation path.
