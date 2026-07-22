# System Architecture

**Architecture version: 1.0 (frozen)**

## Central entity

SEPTR is organized around **HospitalProfile**.

Modules are workers. The profile is the integration point.

```
CMS ingest
    │
    ▼
HospitalProfile
    │
    ├── identity          (Digital Identity)
    ├── site              (Site Exploration)
    ├── contacts          (Contact Discovery)
    └── outreach          (Outreach)
```

## Enrichment model

Each module:

1. Reads the current `HospitalProfile`.
2. Adds knowledge only under its own namespace.
3. Never overwrites verified CMS data.
4. Records status, confidence, reason, decision log, and timestamp.

## Dependency flow

```
cms (verified, immutable to enrichers)
  └── identity
        └── site
              └── contacts
                    └── outreach
```

| Module | Responsibility |
|--------|----------------|
| **Ingest** | Create/update `cms.*` from CMS sources only |
| **Identity** | Find hospital digital identity root (domain, homepage, ownership) |
| **Site** | Explore pages/subdomains under the official domain |
| **Contacts** | Discover people/roles from site (and related) sources |
| **Outreach** | Track sequences and engagement against contacts |

## Digital identity (not homepage-only)

Identity establishes the **root** of the hospital’s digital presence.

Example (illustrative):

| Concern | Example |
|---------|---------|
| Official domain | `northside.com` |
| Homepage | `https://www.northside.com` |
| Leadership | discovered later under that domain |
| Quality / innovation / contact / news / careers | discovered by Site Exploration |

Once the official domain is known, later modules explore from that root instead of rediscovering the hospital on the open web.

## Ownership model

Hospitals may be independent or members of a health system.

```
Hospital
   ├── Independent → hospital-branded domain expected
   └── System member → health-system domain may be correct
                       (e.g. Piedmont Fayette → piedmont.org)
```

Identity scoring must use domain similarity **and** title/geo/system signals. Domain token match alone is insufficient.

## Three-state enrichment outcomes

| Status | Meaning |
|--------|---------|
| `verified` | High-confidence result for this module |
| `needs_enrichment` | Plausible partial result; another automated step should investigate |
| `needs_review` | No reliable candidate; human review |

Do not route all low-confidence cases to humans by default.

## Observability

Module runs are not black boxes. Each run records stage-level decision logs (queries, filters, scores, penalties, final status) so failures are diagnosable without re-speculation.

## Runtime topology (logical)

| Area | Role |
|------|------|
| `backend/` | HospitalProfile store, enforcement of write rules, APIs |
| `ml/` | Enrichment modules / pipelines |
| `mock-data/` | Fixtures for local development and tests |
| `frontend/` | Review and operations UI (later) |

Framework choices (e.g. Next.js, FastAPI) are implementation details constrained by this architecture, not replacements for it.

## Change control

This document is frozen as Version 1.0. Implementation findings go to [11_DECISION_LOG.md](./11_DECISION_LOG.md) before any architectural revision.
