# Deployment Guide

## Recommended MVP deployment

1. Provision a VM or container host
2. Persist `data/` volume for SQLite databases
3. Run API + worker + frontend (compose or process manager)

### docker compose

```bash
docker compose up --build -d
```

Services:

| Service | Port | Role |
|---------|------|------|
| api | 8000 | FastAPI |
| worker | n/a | enrichment jobs |
| frontend | 5173→80 | nginx static UI |

Set frontend build arg `VITE_API_URL` to the public API URL.

## Environment / config

- Database path: `backend/config/app.yaml` → `database.path`
- Jobs DB: `jobs.database_path`
- CORS: `api.cors_origins`
- Identity search provider: `identity.yaml` → `search.provider` (`duckduckgo` or `mock`)

## Backups

Copy `data/hospital_profiles.sqlite` and `data/jobs.sqlite` regularly.

## Scaling notes

SQLite is suitable for tens of thousands of hospitals on a single operator node. For multi-writer scale-out, replace the store implementation behind `HospitalProfileStore` (Decision Log required).
