# Public Backend Deployment

Date: 2026-05-01

## Platform

- host: Railway
- service name: `life2-job-discovery-tool`
- project id: `bc0cb088-2f9f-41e1-a3eb-30a1e3175cff`
- service id: `e44436b6-d8b7-4fb9-8138-b4263f8e25fb`
- volume id: `41df157e-c672-47c8-bbcb-4f9431d16953`

## Public URL

- backend URL: `https://life2-job-discovery-tool-production.up.railway.app`

## Deploy contract

Files used:

- `railway.json`
- `requirements.txt`
- `.railwayignore`

Start command:

```text
python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Health check:

- path: `/health`

## Persistence

Railway volume mount:

- `/app/data`

Used for:

- SQLite database
- workbook exports
- runtime artifact persistence

## Environment used

- `APP_ENV=production`
- `APP_BASE_URL=https://life2-job-discovery-tool-production.up.railway.app`
- `FRONTEND_ORIGINS=https://frontend-amber-three-62.vercel.app http://127.0.0.1:8000 http://127.0.0.1:5173 http://localhost:5173`
- `EMAIL_ENABLED=false`

## Verification

Public checks passed:

- `GET /health` -> `200`
- `GET /docs` -> `200`
- browser CORS check from Vercel origin returned:
  - `access-control-allow-origin: https://frontend-amber-three-62.vercel.app`
  - `access-control-allow-credentials: true`

## Important limitation

This is a working public MVP backend, not a production-grade data plane:

- single service
- single volume
- SQLite
- no durable object store
- no queue/worker split
- no hosted email in use
