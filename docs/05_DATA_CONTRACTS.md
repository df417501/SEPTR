# Data Contracts

**Architecture version: 1.0 (frozen)**

## Module interface

Every enrichment module implements the same contract.

### Module metadata

| Field | Description |
|-------|-------------|
| `name` | `identity` \| `site` \| `contacts` \| `outreach` \| … |
| `version` | Module version string |

### Methods (logical)

| Method | Contract |
|--------|----------|
| `input_requirements` | Required and optional `HospitalProfile` paths |
| `eligibility(profile)` | `eligible` \| `skip` \| `blocked` |
| `run(profile, context)` | Returns `EnrichmentResult` |

### EnrichmentResult

| Field | Description |
|-------|-------------|
| `module` | Module name |
| `profile_id` | Target profile |
| `status` | `verified` \| `needs_enrichment` \| `needs_review` \| `failed` |
| `confidence` | 0–100 or null |
| `reason` | Short human-readable summary |
| `decision_log` | Structured stage trace |
| `data` | Module payload only |
| `candidates` | Alternatives considered (optional) |
| `writes` | Explicit allowlisted paths written (e.g. `identity.*`) |

## Hard write rules

1. A module may write only `/{module_key}/**` (and profile `updated_at`).
2. Writes to `cms.*` by enrichers are **rejected**.
3. Modules do not mutate sibling enrichment blocks.
4. Cross-module discoveries go to `signals` (or equivalent), not silent overwrites.
5. Prefer additive updates; re-runs refresh the module block with new evidence and `last_checked`.
6. Runs should be idempotent with respect to structured outcome (timestamps aside).

## Identity module contract

**Reads:** `cms.name`, `cms.address` (and optional signals addressed to identity)

**Writes:** `identity.*`

**Pipeline stages (logical):**

1. Query builder  
2. Search (multiple results)  
3. URL normalization  
4. Bad-domain filter  
5. Score (domain, title, geo, system relationship, homepage-likeness, penalties)  
6. Decide (`verified` / `needs_enrichment` / `needs_review`)  
7. Persist identity seed + decision log  

**Must handle:**

- Non-official first hits (Wikipedia, US News, Healthgrades, etc.) via denylist filter  
- Health-system domains where hospital name is not in the host  
- Observable per-stage logging  

**Identity seed fields:** see [03_DATABASE_SCHEMA.md](./03_DATABASE_SCHEMA.md) (`identity.data`).

## Site module contract

**Reads:** `identity` (especially `official_domain`, `ownership_type`, `homepage_url`), `cms` for disambiguation

**Writes:** `site.*`

**Behavior:** Explore from the official domain root. Do not treat open-web hospital-name search as the primary strategy once identity is verified.

## Contacts module contract

**Reads:** `cms`, `identity`, `site.data.pages`

**Writes:** `contacts.*`

**Behavior:** Discover people/roles from known pages. Discovered phones/emails live under `contacts`, never as replacements for `cms.phone`.

## Outreach module contract

**Reads:** `contacts` plus read-only context from `cms` / `identity`

**Writes:** `outreach.*`

**Behavior:** Manage sequences, events, and suppressions only.

## Confidence scale

Enrichment confidence is stored as an integer **0–100**.

## Decision log minimum content

For debugging, identity (and similarly other modules where applicable) should record:

- Hospital identity context used (name, city, state)
- Queries issued
- Results returned with filter outcomes
- Score breakdown per eligible candidate
- Final status and reason

## Compatibility

Contracts are Version 1.0. Breaking contract changes require a Decision Log entry and a deliberate version bump — not an ad-hoc rewrite during feature work.
