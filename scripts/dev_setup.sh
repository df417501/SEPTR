#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Backend setup"
cd "$ROOT/backend"
if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e ".[dev]"

echo "==> Bootstrap sample data"
python "$ROOT/scripts/bootstrap_mvp.py" --skip-site-contacts

echo "==> Frontend setup"
cd "$ROOT/frontend"
npm install

echo "==> Done"
echo "Start API:    cd backend && source .venv/bin/activate && python -m septr serve --host 127.0.0.1 --port 8000"
echo "Start UI:     cd frontend && npm run dev -- --host 127.0.0.1 --port 5173"
echo "Run worker:   cd backend && source .venv/bin/activate && python -m septr worker"
echo "Open:         http://127.0.0.1:5173"
