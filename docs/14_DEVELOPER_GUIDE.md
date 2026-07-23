# Developer Guide

## Principles

- Follow Architecture Version 1.0 in `docs/`
- Modules write only their own namespace through `HospitalProfileStore.apply_enrichment`
- Never mutate `cms.*` from enrichment code
- Log implementation findings in `11_DECISION_LOG.md`

## Day-to-day

```bash
# Backend tests
cd backend && source .venv/bin/activate && pytest -q

# Run one enrichment module
python - <<'PY'
from septr.profile.store import SqliteHospitalProfileStore
from septr.runner import ModuleRunner
store = SqliteHospitalProfileStore('../data/hospital_profiles.sqlite')
ModuleRunner(store).run_module('hp_100001', 'identity')
PY

# Frontend
cd frontend && npm run dev
```

## Adding a module

1. Implement `EnrichmentModule` under `septr/enrichment/<name>/`
2. Return `EnrichmentResult` with `writes=["<name>.*"]`
3. Register in `septr.runner.build_default_modules`
4. Add YAML config under `backend/config/`
5. Add unit tests with mocks (no network)

## API development

- App factory: `septr.api.create_app`
- Interactive docs: `/docs`
- Enqueue work via `POST /api/jobs/enqueue` then `python -m septr worker`
