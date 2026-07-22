# Database Schema

**Architecture version: 1.0 (frozen)**

Logical schema for **HospitalProfile**. Physical storage (SQL tables, document store, etc.) must preserve these boundaries and immutability rules.

## HospitalProfile

### System fields

| Field | Type | Notes |
|-------|------|-------|
| `profile_id` | string | Stable SEPTR identifier |
| `created_at` | datetime | |
| `updated_at` | datetime | Last successful write |
| `schema_version` | string | Profile schema version |

### `cms` — verified core (immutable to enrichers)

| Field | Type | Notes |
|-------|------|-------|
| `cms.facility_id` | string | CMS facility identifier |
| `cms.name` | string | CMS hospital name |
| `cms.address` | object | street, city, state, zip |
| `cms.phone` | string \| null | CMS phone if present |
| `cms.ownership_type` | string \| null | CMS-reported ownership |
| `cms.hospital_type` | string \| null | |
| `cms.overall_rating` | number \| null | If present in source ranking data |
| `cms.raw` | object | Original source row/payload for audit |
| `cms.ingested_at` | datetime | |
| `cms.source` | string | Dataset id / file identity |

**Rule:** Enrichment modules cannot write `cms.*`. CMS updates happen only via ingest (or an explicit controlled override path outside normal enrichment).

### Enrichment blocks

Each of `identity`, `site`, `contacts`, `outreach` uses the shared envelope:

| Field | Type | Notes |
|-------|------|-------|
| `status` | enum | `not_started` \| `in_progress` \| `verified` \| `needs_enrichment` \| `needs_review` \| `failed` |
| `confidence` | int 0–100 \| null | |
| `reason` | string \| null | Human-readable decision summary |
| `last_checked` | datetime \| null | |
| `decision_log` | object \| null | Stage traces |
| `data` | object | Module-specific payload |
| `candidates` | array \| null | Alternatives considered |
| `errors` | array \| null | |

### `identity.data`

| Field | Type | Notes |
|-------|------|-------|
| `official_domain` | string \| null | Root domain, e.g. `northside.com` |
| `homepage_url` | string \| null | |
| `ownership_type` | enum \| null | `independent` \| `system` \| `unknown` |
| `health_system_name` | string \| null | |
| `health_system_domain` | string \| null | If known / distinct |

### `site.data`

| Field | Type | Notes |
|-------|------|-------|
| `base_domain` | string | Domain explored (from identity) |
| `pages` | object | Named URLs: homepage, leadership, quality, innovation, contact, news, careers, about, … |
| `subdomains` | array | `{ host, role, url }` |
| `sitemap_urls` | array of string | Optional |

### `contacts.data`

| Field | Type | Notes |
|-------|------|-------|
| `people` | array | Contact records |

Person record:

| Field | Type | Notes |
|-------|------|-------|
| `person_id` | string | Stable within profile |
| `full_name` | string \| null | |
| `title` | string \| null | |
| `role_category` | enum \| null | `quality` \| `leadership` \| `innovation` \| `communications` \| `other` |
| `email` | string \| null | |
| `phone` | string \| null | Discovered phone (not a CMS overwrite) |
| `source_url` | string \| null | |
| `confidence` | int 0–100 | |
| `status` | enum | `verified` \| `needs_review` \| `inferred` |

### `outreach.data`

| Field | Type | Notes |
|-------|------|-------|
| `sequences` | array | Outreach sequences tied to `person_id` |
| `suppressions` | array | Do-not-contact / suppression records |

Sequence record (minimum):

| Field | Type | Notes |
|-------|------|-------|
| `sequence_id` | string | |
| `person_id` | string | |
| `channel` | enum | `email` \| `linkedin` \| `phone` \| `other` |
| `status` | enum | `not_started` \| `queued` \| `sent` \| `replied` \| `bounced` \| `do_not_contact` |
| `template_id` | string \| null | |
| `last_event_at` | datetime \| null | |
| `events` | array | `{ at, type, meta }` |

### Optional `signals`

Cross-module hints without writing another module’s data:

| Field | Type | Notes |
|-------|------|-------|
| `from_module` | string | |
| `to_module` | string | |
| `type` | string | e.g. `suspected_domain` |
| `payload` | object | |
| `at` | datetime | |

## Indexing (logical)

- Unique: `profile_id`
- Unique: `cms.facility_id`
- Query helpers: enrichment `status` fields, `identity.data.official_domain`, `updated_at`

## Storage note

Version 1.0 freezes the **logical** schema and ownership rules. Table/collection mapping is an implementation choice that must enforce the same write boundaries.
