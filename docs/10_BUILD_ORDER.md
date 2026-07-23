# Build Order

**Architecture version: 1.0 (frozen)**

Implement in this order. Do not skip upstream foundations to chase downstream features.

## 1. Profile foundation

1. Define/persist `HospitalProfile` per [03_DATABASE_SCHEMA.md](./03_DATABASE_SCHEMA.md).
2. Implement write guards (`cms` immutable to enrichers; module write scopes).
3. CMS ingest → create profiles with empty enrichment blocks.

## 2. Digital Identity module

1. Query builder, search adapter, normalization, denylist filter.
2. Scorer with independent + health-system awareness.
3. Decision policy → `verified` / `needs_enrichment` / `needs_review`.
4. Persist `identity.*` with confidence, reason, candidates, decision log.

## 3. Identity enrichment path

1. Handle `needs_enrichment` with automated follow-up (system resolution / confirmation).
2. Keep `needs_review` for true dead-ends.

## 4. Site Exploration module

1. Consume `identity.official_domain`.
2. Discover key pages and subdomains.
3. Persist `site.*`.

## 5. Contact Discovery module

1. Consume site pages (+ identity/CMS context).
2. Persist `contacts.*` without mutating CMS phone/name fields.

## 6. Outreach module

1. Consume contacts.
2. Persist `outreach.*` sequences/events/suppressions.

## 7. Operator surfaces

1. APIs for profile read/query/review queues.
2. Frontend for review and inspection of decision logs.

## Parallelism note

Mock data and tests may be added alongside each module. Frontend/framework initialization happens when Build Order step 7 (or an earlier thin review CLI) requires it — not before profile + identity foundations exist.
