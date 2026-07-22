# Frontend Architecture

**Architecture version: 1.0 (frozen)**

## Status

Frontend implementation is deferred. Version 1.0 freezes **boundaries and purpose**, not UI framework details.

## Purpose

The frontend exists to operate on `HospitalProfile` entities:

- Browse/search profiles
- Inspect CMS core vs enrichment layers
- Review `needs_review` queues
- Inspect decision logs and candidates
- (Later) manage outreach state

## Architectural constraints

1. The UI is a **consumer** of HospitalProfile; it is not the source of truth.
2. Verified CMS fields are display-authoritative and not editable by normal enrichment operators.
3. Review workflows act on enrichment blocks (`identity`, `site`, `contacts`, `outreach`) and signals.
4. Decision logs must be viewable for debugging module outcomes.
5. Do not invent parallel data models in the UI that diverge from [03_DATABASE_SCHEMA.md](./03_DATABASE_SCHEMA.md).

## Non-goals for this document (v1.0)

- Component structure
- Design system
- Framework initialization (e.g. Next.js)

Record UI implementation choices in the Decision Log when they are made during build.
