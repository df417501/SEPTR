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
├── backend/        # Profile store / APIs (not initialized)
├── mock-data/      # Fixtures
├── ml/             # Enrichment modules
└── README.md
```

## Status

Architecture documentation is in place. Application frameworks and packages are not initialized yet. Build order starts with the HospitalProfile foundation and the Digital Identity module — see [`docs/10_BUILD_ORDER.md`](./docs/10_BUILD_ORDER.md).
