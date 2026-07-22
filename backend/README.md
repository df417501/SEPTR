# SEPTR Backend — HospitalProfile Store (Phase 1)

Architecture Version **1.0** (frozen). This package implements only the
HospitalProfile foundation: models, write guards, SQLite store, and CMS ingest.

Enrichment modules (identity, site, contacts, outreach), APIs, and frontend are
**not** included in Phase 1.

## Layout

```
backend/
  septr/
    profile/
      models.py      # HospitalProfile aggregate
      guard.py       # CMS immutability + write scope
      store.py       # SQLite HospitalProfileStore
      ingest.py      # CMS CSV ingest
      __main__.py    # CLI
  tests/
    profile/
mock-data/cms/hospitals_sample.csv
```

## Setup

From the `backend/` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Runtime depends on the Python standard library only. `pytest` is optional for tests.

## Run CMS ingest

```bash
cd backend
python -m septr.profile ingest-cms \
  --csv ../mock-data/cms/hospitals_sample.csv \
  --db ../data/hospital_profiles.sqlite
```

Useful commands:

```bash
# Count profiles
python -m septr.profile count --db ../data/hospital_profiles.sqlite

# Fetch one profile as JSON
python -m septr.profile get --db ../data/hospital_profiles.sqlite --facility-id 100001
```

## Run unit tests

```bash
cd backend
python -m pytest -q
```

## Design notes

- Profiles are stored as JSON documents in SQLite with indexed query columns.
- `apply_enrichment()` is available for future modules; Phase 1 does not implement those modules.
- Re-ingest updates `cms.*` only and preserves enrichment namespaces.
