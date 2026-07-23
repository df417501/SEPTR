# Installation Guide

## Prerequisites

- Python 3.11+
- Node.js 20+
- npm

## Local install

```bash
git clone <repo-url> SEPTR
cd SEPTR
chmod +x scripts/dev_setup.sh
./scripts/dev_setup.sh
```

This will:

1. Create `backend/.venv` and install Python dependencies
2. Ingest sample CMS hospitals and run offline identity + outreach bootstrap
3. Install frontend npm dependencies

## Verify

```bash
cd backend && source .venv/bin/activate && python -m pytest -q
cd ../frontend && npm run build
curl http://127.0.0.1:8000/api/health   # after starting API
```

## Docker (optional)

```bash
docker compose up --build
```

API on `:8000`, frontend on `:5173`.
