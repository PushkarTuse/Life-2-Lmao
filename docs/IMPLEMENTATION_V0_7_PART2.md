# v0.7 Implementation Record — Part 2: Orchestrator, Scraper, Config Changes

---

## SECTION 2 (continued): Modified Files

---

### File: `app/services/orchestrator.py`

**Executive Summary:** Added email notification step after successful export. The mailer is called inside a dedicated `_send_notification` method wrapped in try/except so SMTP failures never kill the run.

#### OLD CODE (v0.6 — execute_run, after export, 109 lines total)

```python
from app.services.exporter import write_workbook
from app.services.query_builder import build_queries
from app.services.scorer import score_job
from app.utils.dates import utc_now_iso

# ... in execute_run():
            export_path = write_workbook(
                run_id=run_id, request=request,
                jobs=scored_jobs, export_dir=self.settings.export_dir,
            )
            self.repository.update_run(
                run_id, status="completed",
                export_path=str(export_path), completed_at=utc_now_iso(),
            )
```

#### NEW CODE (v0.7 — execute_run, after export, 166 lines total)

```python
from app.services.mailer import send_workbook_email  # ← NEW IMPORT

# ... in execute_run():
            export_path = write_workbook(
                run_id=run_id, request=request,
                jobs=scored_jobs, export_dir=self.settings.export_dir,
            )

            logger.info(                                    # ← NEW
                "Run %s exported %d jobs to %s",
                run_id, len(scored_jobs), export_path,
            )

            # Send email notification (never fails the run)  # ← NEW BLOCK
            self._send_notification(
                run_id=run_id, export_path=export_path,
                jobs=scored_jobs, request=request,
            )

            self.repository.update_run(
                run_id, status="completed",
                export_path=str(export_path), completed_at=utc_now_iso(),
            )

    # ← ENTIRE NEW METHOD:
    def _send_notification(self, *, run_id, export_path, jobs, request) -> None:
        """Attempt to send email notification. Never raises."""
        try:
            salary_jobs = sum(1 for j in jobs if j.salary_text)
            seen_companies: list[str] = []
            for job in jobs[:20]:
                if job.company_name and job.company_name not in seen_companies:
                    seen_companies.append(job.company_name)
            send_workbook_email(
                settings=self.settings, run_id=run_id,
                export_path=export_path, total_jobs=len(jobs),
                salary_jobs=salary_jobs, top_companies=seen_companies[:10],
                roles=request.roles,
            )
        except Exception as exc:
            logger.error("Email notification failed for run %s: %s", run_id, exc)
```

**Impact:** Workbook is always saved. Email is best-effort. Run status is always "completed" even if email fails.

---

### File: `app/scrapers/adapters/linkedin_public.py`

**Executive Summary:** Major pagination and resilience upgrade. Pages per query doubled (2→4), queries per role increased (4→6), HTTP retry with exponential backoff added, structured salary extraction from LinkedIn's salary rail section added.

#### Change 1: Constants and imports

```diff
+import logging
+
+logger = logging.getLogger(__name__)
+
 LISTING_PAGE_SIZE = 25
 REQUEST_TIMEOUT_SECONDS = 30
+MAX_RETRIES = 2
+RETRY_BACKOFF_BASE = 3.0
 LINKEDIN_BASE_URL = "https://www.linkedin.com"
-SALARY_PATTERN = re.compile(r"(₹|\b(?:rs|inr|salary|ctc|lpa|lakhs?|crores?)\b)", re.IGNORECASE)
+SALARY_PATTERN = re.compile(r"(₹|\b(?:rs|inr|salary|ctc|lpa|lakhs?|crores?|stipend|compensation|pay)\b)", re.IGNORECASE)
```

#### Change 2: Pagination tuning

```diff
 def __init__(self) -> None:
-    self.max_pages_per_query = 2
-    self.max_queries_per_role = 4
+    self.max_pages_per_query = 4
+    self.max_queries_per_role = 6
     self.sleep_range_seconds = (0.35, 0.8)
```

#### Change 3: `_fetch_text` → `_fetch_with_retry`

Old method (v0.6):
```python
def _fetch_text(self, session, url):
    response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.text
```

New method (v0.7):
```python
def _fetch_with_retry(self, session, url):
    """Fetch URL with retry on 429 (rate limit) and 5xx errors."""
    last_exc = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
            if response.status_code == 429:
                wait = RETRY_BACKOFF_BASE * (2 ** attempt) + random.uniform(0.5, 2.0)
                logger.warning("Rate limited (429). Waiting %.1fs", wait)
                time.sleep(wait)
                continue
            if response.status_code >= 500 and attempt < MAX_RETRIES:
                wait = RETRY_BACKOFF_BASE * (2 ** attempt)
                time.sleep(wait)
                continue
            response.raise_for_status()
            return response.text
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_BASE * (2 ** attempt))
                continue
            raise
```

#### Change 4: New `_extract_salary_from_criteria` method

```python
# ← ENTIRELY NEW METHOD
def _extract_salary_from_criteria(self, soup):
    """Try to extract salary from LinkedIn's structured salary section."""
    salary_node = soup.select_one(".salary-main-rail__salary-range")
    if salary_node:
        return normalize_whitespace(salary_node.get_text(" ", strip=True))
    compensation_node = soup.select_one(".compensation__salary")
    if compensation_node:
        return normalize_whitespace(compensation_node.get_text(" ", strip=True))
    return None
```

#### Change 5: `_parse_detail_payload` salary extraction

```diff
-            "salary_text": self._extract_salary_text(description),
+            # Extract salary from both criteria section and description
+            salary_text = self._extract_salary_from_criteria(soup) or self._extract_salary_text(description)
+            # ...
+            "salary_text": salary_text,
```

#### Change 6: Logging at end of search

```diff
+        logger.info(
+            "LinkedIn scraper collected %d jobs for role_seed=%s (%d URLs visited)",
+            len(jobs), role_seed, result.urls_visited,
+        )
         result.jobs = jobs
         return result
```

**Impact:** Scraper can now reach 50+ jobs per role (4 pages × 6 queries × 25 cards = 600 max listings). Survives LinkedIn rate limiting.

---

### File: `.env.example`

#### OLD (v0.6)

```env
APP_NAME=CA Job Discovery Tool
APP_ENV=local
APP_BASE_URL=http://127.0.0.1:8000
DATABASE_PATH=data/runs.db
DEFAULT_DAYS_BACK=1
MAX_DETAIL_PAGES_PER_SOURCE=100
PLAYWRIGHT_HEADLESS=true
```

#### NEW (v0.7)

```env
APP_NAME=CA Job Discovery Tool
APP_ENV=local
APP_BASE_URL=http://127.0.0.1:8000
DATABASE_PATH=data/runs.db
DEFAULT_DAYS_BACK=1
MAX_DETAIL_PAGES_PER_SOURCE=100
PLAYWRIGHT_HEADLESS=true

# SMTP / Email notification
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM_EMAIL=

# Recipient list file
NOTIFY_RECIPIENTS_FILE=configs/notify_recipients.txt

# Company prestige list file
PRESTIGIOUS_COMPANIES_FILE=configs/prestigious_companies.txt
```

| Variable | Purpose | Default |
|----------|---------|---------|
| `SMTP_HOST` | SMTP server hostname | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP server port | `587` |
| `SMTP_USER` | Login email for SMTP auth | (empty = email disabled) |
| `SMTP_PASSWORD` | App Password for SMTP auth | (empty = email disabled) |
| `SMTP_FROM_EMAIL` | Sender "From" address | defaults to `SMTP_USER` |
| `NOTIFY_RECIPIENTS_FILE` | Path to recipient list | `configs/notify_recipients.txt` |
| `PRESTIGIOUS_COMPANIES_FILE` | Path to prestige company list | `configs/prestigious_companies.txt` |

---

### File: `tests/test_query_builder.py`

**Executive Summary:** Pre-existing bug fix — case mismatch in assertion.

```diff
-    assert "corporate tax Mumbai" in [query.lower() for query in queries]
+    assert "corporate tax mumbai" in [query.lower() for query in queries]
```

**Impact:** Test was failing before the fix. The `.lower()` call made everything lowercase but the expected string had uppercase "M".
