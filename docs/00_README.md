# SEPTR Documentation

**Architecture version: 1.0 (frozen)**

This directory is the source of truth for SEPTR’s architecture.

## Freeze policy

- Documentation in this directory is **Architecture Version 1.0**.
- Implementation must **follow** this architecture rather than rewrite it.
- Do **not** redesign the project unless a major issue is discovered during implementation.
- If implementation reveals a flaw, **document it in [11_DECISION_LOG.md](./11_DECISION_LOG.md)** instead of changing the architecture immediately.
- Architecture improves through **implementation evidence**, not speculation.

## Document index

| Doc | Purpose |
|-----|---------|
| [01_PRODUCT_REQUIREMENTS.md](./01_PRODUCT_REQUIREMENTS.md) | Product goals and scope |
| [02_SYSTEM_ARCHITECTURE.md](./02_SYSTEM_ARCHITECTURE.md) | System shape and enrichment model |
| [03_DATABASE_SCHEMA.md](./03_DATABASE_SCHEMA.md) | HospitalProfile schema |
| [04_STATE_MACHINE.md](./04_STATE_MACHINE.md) | Enrichment statuses and lifecycle |
| [05_DATA_CONTRACTS.md](./05_DATA_CONTRACTS.md) | Module contracts and write rules |
| [06_API_SPECIFICATION.md](./06_API_SPECIFICATION.md) | API surface (deferred details) |
| [07_FRONTEND_ARCHITECTURE.md](./07_FRONTEND_ARCHITECTURE.md) | Frontend boundaries (deferred details) |
| [08_BACKEND_ARCHITECTURE.md](./08_BACKEND_ARCHITECTURE.md) | Profile store and module runtime |
| [09_CURSOR_RULES.md](./09_CURSOR_RULES.md) | Rules for agents and contributors |
| [10_BUILD_ORDER.md](./10_BUILD_ORDER.md) | Implementation sequence |
| [11_DECISION_LOG.md](./11_DECISION_LOG.md) | Decisions and implementation findings |
| [12_DESIGN_PRINCIPLES.md](./12_DESIGN_PRINCIPLES.md) | Non-negotiable design principles |
| [13_INSTALLATION.md](./13_INSTALLATION.md) | Clean install guide |
| [14_DEVELOPER_GUIDE.md](./14_DEVELOPER_GUIDE.md) | Contributor workflow |
| [15_DEPLOYMENT.md](./15_DEPLOYMENT.md) | Deployment guide |

## Repository layout

```
SEPTR/
├── docs/           # Architecture Version 1.0
├── frontend/       # UI (not initialized yet)
├── backend/        # Profile store / APIs (not initialized yet)
├── mock-data/      # Fixtures for development and tests
├── ml/             # Enrichment modules / pipelines
└── README.md
```
