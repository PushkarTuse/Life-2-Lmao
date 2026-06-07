# Website Local Workflow Validation

Date: 2026-05-01
Environment: Windows local dev, FastAPI served frontend at `http://127.0.0.1:8000/`

## What was tested

- Managed backend startup through `start-server.ps1`
- Backend health/docs/root endpoints
- Local website load at `/`
- Role preset UI visibility and request construction
- Browser-triggered scrape runs
- Live progress polling during real LinkedIn scraping
- Reload-resume while a run was still active
- Reload-resume after a run reached terminal state
- Real workbook download path through `/runs/{id}/download`
- Workbook content inspection with `pandas`
- Managed backend shutdown through `stop-server.ps1`

## Exact commands run

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-server.ps1
python -m pytest tests -q
```

Health checks were verified with Python:

```powershell
python -c "import urllib.request; [print(path, urllib.request.urlopen('http://127.0.0.1:8000'+path).status) for path in ('/health','/docs','/')]"
```

Workbook inspection was done with `pandas` and `openpyxl` after each terminal run.

## Backend and frontend URLs

- Backend URL: `http://127.0.0.1:8000`
- Frontend URL: `http://127.0.0.1:8000/`

## Roles validated

### Browser-triggered live runs

- `Direct Tax`
  - run id: `207188ee-9efc-4380-8195-60eae56aa73e`
  - status: `degraded`
  - export: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\website-direct-tax-2026-05-01t04-10-52-627z.xlsx`
  - final jobs: `46`
  - raw jobs: `46`
  - salary non-null: `2`
  - numeric salary rows: `2`
- `CA Fresher`
  - run id: `a98596b4-35d1-417c-8d81-ce85c8c3333c`
  - status: `degraded`
  - export: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\website-ca-fresher-2026-05-01t04-15-09-841z.xlsx`
  - final jobs: `34`
  - raw jobs: `34`
  - salary non-null: `1`
  - numeric salary rows: `1`
- `CA Finance All`
  - run id: `e6902d7a-493a-4c28-8ef4-343faf7f40db`
  - status: `completed`
  - export: `C:\Users\Pushakar\Desktop\LifeLmao\data\exports\website-ca-finance-all-2026-05-01t04-17-23-415z.xlsx`
  - final jobs: `50`
  - raw jobs: `50`
  - salary non-null: `1`
  - numeric salary rows: `1`

### Preset coverage verified without full live runs

- `Audit Associate`
- `Finance Analyst`
- `Risk Advisory`
- `Transaction Advisory`

These were verified through:

- frontend dropdown options in `frontend/index.html`
- direct request payload mapping in `frontend/app.js`
- backend taxonomy coverage in `configs/job_role_queries.csv` via `app/services/query_builder.py`

## Browser workflow observations

- The page loaded cleanly and showed `API Online`.
- Clicking `Start Discovery` created a real backend run and switched into the progress screen.
- The UI polled `/runs/{id}` during scraping and showed changing job counts, URL counts, phase text, and elapsed time.
- Reloading the page during the `CA Fresher` run restored the active run and continued polling the same run id.
- Reloading after the `Direct Tax` run restored the degraded completion screen instead of dropping back to idle.
- Clicking the download button triggered the real backend download endpoint and showed the in-page `Download started` toast.

## Logs checked

- `logs/server.log`
- FastAPI access logs for:
  - `GET /`
  - `GET /health`
  - `GET /docs`
  - `POST /runs`
  - `GET /runs/{id}`
  - `GET /runs/{id}/download`
- LinkedIn runtime logs showing:
  - real guest listing URLs
  - real guest detail URLs
  - `200` responses
  - `429` retries and backoff

Notable log evidence:

- `Direct Tax` ended with status counts `{'200': 94, '429': 10}`
- `CA Finance All` ended with status counts `{'200': 101, '429': 13}`
- Email stayed disabled and logged `Email not configured (SMTP_USER/SMTP_PASSWORD missing). Skipping.`

## Workbook inspection summary

### Direct Tax

- top companies: `EY`, `ATMS`, `Shine.com`, `BNP Paribas`, `JPMorganChase`
- errors sheet rows: `1`
- run_summary rows: `13`
- shortage was honest: `Only 46 jobs found in 24h for roles: Direct Tax`

### CA Fresher

- top companies: `EY`, `ATMS`, `BNP Paribas`, `Quik Hire Staffing`, `Citi`
- role_mapping sheet confirmed fresher-specific aliases such as:
  - `ca fresher`
  - `chartered accountant fresher`
  - `audit associate`
  - `statutory audit associate`
  - `assurance associate`
- errors sheet rows: `1`
- run_summary rows: `13`

### CA Finance All

- top companies: `Citi`, `EY`, `Deutsche Bank`, `ATMS`, `JPMorganChase`
- role_mapping sheet confirmed broad preset coverage such as:
  - `audit associate`
  - `direct tax analyst`
  - `finance analyst`
  - `fp&a analyst`
  - `financial reporting analyst`
  - `risk advisory analyst`
  - `transaction advisory analyst`
  - `deloitte chartered accountant`
- errors sheet rows: `1`
- run_summary rows: `13`

## Remaining issues

- `CA Fresher` precision is still weaker than desired. Some generic finance/accounting jobs still slip through.
- LinkedIn `429` rate limits remain normal in healthy runs.
- Salary coverage remains sparse because many live postings publish no pay.
- The browser download interaction is verified through the endpoint hit and toast behavior, but browser-managed download storage is not tracked inside this local validation report.

## Deployment readiness notes

Local workflow is now validated strongly enough to begin deployment planning later, but not to claim production readiness.

Reasons:

- local launcher is deterministic
- website trigger/poll/resume/download flow is real
- workbook generation is real
- LinkedIn volatility and `CA Fresher` relevance quality still need to be treated as MVP risks

## Shutdown command

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\stop-server.ps1
```
