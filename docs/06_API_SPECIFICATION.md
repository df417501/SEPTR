# API Specification

**Architecture version: 1.0 (frozen)**

## Status

Detailed HTTP endpoints are **not frozen** in Version 1.0 beyond the architectural requirements below.

APIs must expose and protect the `HospitalProfile` model defined in [03_DATABASE_SCHEMA.md](./03_DATABASE_SCHEMA.md) and [05_DATA_CONTRACTS.md](./05_DATA_CONTRACTS.md).

## Architectural requirements

Any API layer MUST:

1. Allow reading a `HospitalProfile` by `profile_id` and by `cms.facility_id`.
2. Allow CMS ingest to write `cms.*` only through ingest pathways.
3. Allow enrichment writes only to the calling module’s namespace.
4. Reject enrichment attempts to mutate `cms.*`.
5. Support querying profiles by enrichment status (e.g. `identity.status = needs_review`).
6. Preserve decision logs and candidates for accepted module results.

## Expected resource families (logical)

| Resource | Purpose |
|----------|---------|
| Profiles | CRUD-lite / get / list HospitalProfile |
| Ingest | CMS import jobs |
| Module runs | Trigger/status for identity, site, contacts, outreach |
| Review queue | Profiles in `needs_review` |
| Signals | Cross-module hints |

## Non-goals for this document (v1.0)

- Exact routes, payloads, auth schemes, and pagination details  
- Framework choice  

Those are implementation tasks constrained by this architecture. When finalized, record concrete endpoint decisions in [11_DECISION_LOG.md](./11_DECISION_LOG.md) and extend this file without contradicting Version 1.0 rules.
