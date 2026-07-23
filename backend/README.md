# Backend README — SEPTR MVP

## Install

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Commands

```bash
# CMS ingest
python -m septr.profile ingest-cms --csv ../mock-data/cms/hospitals_sample.csv --db ../data/hospital_profiles.sqlite

# Bootstrap sample enriched profiles (offline identity mocks)
python ../scripts/bootstrap_mvp.py --skip-site-contacts

# API server
python -m septr serve --host 127.0.0.1 --port 8000

# Background worker
python -m septr worker
python -m septr worker --once

# Tests
python -m pytest -q
```

## Packages

| Package | Role |
|---------|------|
| `septr.profile` | HospitalProfile store, ingest, guards |
| `septr.enrichment` | identity / site / contacts / outreach modules |
| `septr.api` | FastAPI REST API |
| `septr.jobs` | SQLite job queue + worker |
| `septr.analytics` | Dashboard/funnel metrics |
| `septr.runner` | Module orchestration |

## Configuration

YAML files in `backend/config/`:

- `identity.yaml` — search, denylist, scoring, thresholds
- `site.yaml` — crawl limits, page keywords, robots
- `contacts.yaml` — role titles
- `outreach.yaml` — pipeline stages
- `app.yaml` — API host/port, DB paths, job limits
