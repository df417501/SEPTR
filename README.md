# SEPTR

SEPTR Outreach Manager builds and maintains **HospitalProfile** records: verified CMS hospital data progressively enriched by independent modules (digital identity, site exploration, contact discovery, outreach/pipeline).

## Architecture

**Version 1.0 is frozen** in [`docs/`](./docs/00_README.md). Implementation follows the architecture. Flaws discovered during implementation are recorded in [`docs/11_DECISION_LOG.md`](./docs/11_DECISION_LOG.md).

## Quick start (clean install)

```bash
# One-time setup + sample data (offline identity fixtures)
chmod +x scripts/dev_setup.sh
./scripts/dev_setup.sh

# Terminal 1 — API
cd backend
source .venv/bin/activate
python -m septr serve --host 127.0.0.1 --port 8000

# Terminal 2 — Worker (optional)
python -m septr worker

# Terminal 3 — Frontend
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173

API docs: http://127.0.0.1:8000/docs

**Authentication:** none in MVP (open local operator UI).

## Tests

```bash
cd backend && source .venv/bin/activate && python -m pytest -q
cd frontend && npm run build
```

## Repository layout

```
SEPTR/
├── backend/          # HospitalProfile store, enrichment modules, API, jobs, analytics
├── frontend/         # React + TypeScript + Vite operator UI
├── docs/             # Architecture Version 1.0 + guides
├── mock-data/        # CMS sample CSV and fixtures
├── scripts/          # bootstrap + setup
├── data/             # local SQLite databases (gitignored)
├── ml/               # reserved for future ML experiments
└── docker-compose.yml
```

## MVP capabilities

- CMS CSV import → HospitalProfile
- Identity resolution (search, denylist, scoring, review queue)
- Site exploration (robots.txt, sitemaps, page discovery)
- Contact extraction (leadership/quality roles)
- Outreach hospital pipeline + notes/events
- REST API with search, pagination, analytics
- Background job queue + worker
- Operator dashboard UI
