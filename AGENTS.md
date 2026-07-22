# AGENTS.md

## Cursor Cloud specific instructions

### Where the code lives
- The implemented product (Phase 1 — HospitalProfile Store) is a pure-Python, stdlib-only
  package under `backend/`. `main` is an empty scaffold; the real code lives on the
  `cursor/hospital-profile-store-7869` branch lineage. If `backend/pyproject.toml` is
  missing, you are on an empty branch and there is nothing to run.
- There are no external services, databases, containers, or frontend. Persistence is a
  local SQLite file under `data/` (gitignored, auto-created by the CLI).

### Running / testing (standard commands are in `README.md` and `backend/README.md`)
- Dependencies are installed into `backend/.venv` by the startup update script. Activate it
  first: `source backend/.venv/bin/activate` (or call `backend/.venv/bin/python` directly).
- Run all commands from the `backend/` directory. Tests: `python -m pytest -q`.
- The CLI is `python -m septr.profile <command>` (`ingest-cms`, `count`, `get`). The
  `ingest-cms` command exits non-zero if the ingest report contains errors.

### Gotchas
- `python3 -m venv` requires the `python3.12-venv` apt package; it is provisioned in the
  VM snapshot, so the update script only refreshes Python deps (it does not install apt
  packages). If venv creation ever fails with an `ensurepip` error, reinstall
  `python3.12-venv`.
- No linter/formatter is configured. Use `python -m compileall septr` (from `backend/`)
  plus `pytest` as the correctness check.
