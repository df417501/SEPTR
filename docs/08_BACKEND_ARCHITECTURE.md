# Backend Architecture

**Architecture version: 1.0 (frozen)**

## Role

The backend owns the **HospitalProfile store** and enforces architecture rules for ingest and enrichment.

## Responsibilities

1. Persist and retrieve `HospitalProfile` records.
2. Enforce write allowlists:
   - Ingest may write `cms.*`
   - Module `X` may write only `X.*` (+ `updated_at`)
   - Enrichers never write `cms.*`
3. Accept `EnrichmentResult` payloads and apply them transactionally to the target profile.
4. Expose queries for module eligibility and review queues.
5. Store decision logs, candidates, and signals.

## Logical components

| Component | Responsibility |
|-----------|----------------|
| Profile Store | HospitalProfile persistence |
| Ingest Service | CMS → `cms.*` |
| Module Runner | Eligibility checks, invoke module, apply result |
| Rule Guard | Reject illegal writes |
| Query API | Profile access and operational filters |

## Module runtime

Enrichment modules (likely under `ml/` initially) are independent workers:

- They receive a profile snapshot (or id + fetch).
- They return an `EnrichmentResult`.
- They do not write arbitrary profile paths directly without going through the store’s rule guard.

## Identity pipeline placement

The Digital Identity Finder is an enrichment module writing `identity.*`. It is not a one-off script with a side CSV as the system of record.

## Framework note

Concrete frameworks (e.g. FastAPI) are implementation choices. They must not redefine the HospitalProfile-centric architecture.

## Change control

Backend structure details may be filled in during implementation. Violations of immutability, module write scope, or three-state status semantics are architectural issues and belong in [11_DECISION_LOG.md](./11_DECISION_LOG.md).
