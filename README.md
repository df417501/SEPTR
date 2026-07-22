# SEPTR

SEPTR builds and maintains **HospitalProfile** records: verified CMS hospital data progressively enriched by independent modules (digital identity, site exploration, contact discovery, outreach).

## Architecture

**Version 1.0 is frozen** in [`docs/`](./docs/00_README.md).

Implementation follows the architecture. If implementation reveals a flaw, record it in [`docs/11_DECISION_LOG.md`](./docs/11_DECISION_LOG.md) instead of redesigning immediately.

## Repository layout

```
SEPTR/
├── docs/           # Architecture Version 1.0
├── frontend/       # UI (not initialized)
├── backend/        # HospitalProfile store (Phase 1)
├── mock-data/      # Fixtures (CMS sample CSV)
├── ml/             # Enrichment modules (not started)
├── data/           # Local SQLite DB (gitignored)
└── README.md
```

## Status

Phase 1 — **HospitalProfile Store** — is implemented under [`backend/`](./backend/README.md).

Not started: Identity, Site Exploration, Contact Discovery, Outreach, APIs, frontend.

## Quick start (Phase 1)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

python -m septr.profile ingest-cms \
  --csv ../mock-data/cms/hospitals_sample.csv \
  --db ../data/hospital_profiles.sqlite

python -m pytest -q
```

See [`backend/README.md`](./backend/README.md) for full commands.
