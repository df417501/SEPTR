# Product Requirements

**Architecture version: 1.0 (frozen)**

## Problem

SEPTR does not solve “find a hospital website.”

SEPTR builds and maintains a **HospitalProfile**: a progressively enriched record of a hospital’s verified CMS identity and its digital presence, contacts, and outreach state.

## Goal

For each hospital in scope, maintain one **HospitalProfile** that:

1. Starts from **verified CMS data**.
2. Is enriched by **independent modules** that only add knowledge.
3. Never allows enrichment modules to overwrite verified CMS fields.
4. Gives later modules a durable root (official domain / digital identity) so they do not rediscover basics from scratch.

## In scope (Architecture 1.0)

- Ingest CMS hospital ranking / facility data into `HospitalProfile.cms`.
- Digital identity discovery (official domain, homepage, system vs independent ownership).
- Site exploration from the official domain (leadership, quality, contact, news, careers, etc.).
- Contact discovery from explored pages.
- Outreach state layered on discovered contacts.
- Observable module runs (status, confidence, reason, decision log).
- Manual review only when automation has no useful next step (`needs_review`).

## Out of scope (for now)

- Building full application features before the profile model and first modules exist.
- Optimizing enrichment for speed before accuracy and maintainability are proven.
- Speculative architecture redesigns without implementation evidence.

## Primary user outcomes

| Outcome | Description |
|---------|-------------|
| Trusted core | CMS facts remain authoritative and immutable to enrichers |
| Digital identity seed | Official domain + homepage + ownership classification |
| Progressive depth | Site map, contacts, and outreach accumulate on the same profile |
| Routed uncertainty | `verified` / `needs_enrichment` / `needs_review` instead of guessing |
| Debuggability | Every module decision is explainable via logs and retained candidates |

## Success criteria

1. Every hospital in the working set has a `HospitalProfile`.
2. CMS fields are never mutated by identity, site, contacts, or outreach modules.
3. Identity establishes an official domain (hospital-owned or health-system-owned) with confidence and reason.
4. Downstream modules consume the profile (especially `official_domain`) rather than re-searching blindly.
5. Low-quality open-web hits (Wikipedia, US News, Healthgrades, etc.) are filtered, not saved as identity.
6. Architecture changes are proposed via the Decision Log, not silent rewrites.
