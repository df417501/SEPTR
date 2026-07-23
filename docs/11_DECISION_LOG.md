# Decision Log

**Architecture version: 1.0 (frozen)**

## Purpose

Record architectural decisions and **implementation findings**.

If implementation reveals a flaw in Architecture 1.0:

1. Document it here.
2. Do **not** immediately rewrite the architecture.
3. Propose a change only after evidence is recorded.

## Entry format

```
### YYYY-MM-DD — Title
- Status: accepted | proposed | superseded
- Context:
- Decision:
- Evidence / rationale:
- Consequences:
```

---

### 2026-07-22 — Architecture Version 1.0 freeze

- Status: accepted
- Context: SEPTR began as an empty repository. Design discussion established HospitalProfile-centric progressive enrichment, digital identity (not homepage-only), three-state outcomes, health-system ownership awareness, and observable module runs.
- Decision: Freeze the documentation in `docs/` as Architecture Version 1.0. Implementation must follow these docs. Flaws discovered during implementation are logged here before architectural revision.
- Evidence / rationale: Prevents speculative redesign loops; forces learning through building.
- Consequences:
  - Agents and contributors treat docs as binding.
  - Redesign requires Decision Log evidence, not preference.
  - API/frontend framework details remain intentionally under-specified and will be filled during implementation without breaking Version 1.0 rules.

### 2026-07-22 — HospitalProfile is the system of record

- Status: accepted
- Context: Early thinking framed work as individual scripts (e.g. website finder writing a URL).
- Decision: All enrichment integrates through `HospitalProfile`. Modules only add knowledge under their own keys. CMS data is immutable to enrichers.
- Evidence / rationale: Prevents rediscovery, overwrites, and fragmented side files.
- Consequences: Identity/site/contacts/outreach are modules, not standalone script products.

### 2026-07-22 — Digital identity over homepage lookup

- Status: accepted
- Context: Taking the first web search result often yields Wikipedia/US News/Healthgrades. Homepage-only storage forces later modules to rediscover structure.
- Decision: Identity module finds official domain + homepage + ownership classification; site exploration discovers paths under that domain later.
- Evidence / rationale: Accuracy and reuse across modules.
- Consequences: Persist domain root, status, confidence, reason, candidates, and decision logs.

### 2026-07-22 — Three-state module outcomes

- Status: accepted
- Context: Binary “accept or manual review” overloads humans and blocks automation.
- Decision: Use `verified`, `needs_enrichment`, and `needs_review` (plus operational states).
- Evidence / rationale: Many ambiguous system-site cases can be resolved by another automated step.
- Consequences: Downstream gating depends on status; review queues are for true dead-ends.

### 2026-07-22 — Health system ownership awareness

- Status: accepted
- Context: Many hospitals live under system domains (e.g. Piedmont Fayette → piedmont.org). Name-in-domain scoring alone is wrong.
- Decision: Scoring/decisioning must consider title, geo, and system relationship signals, not only domain token similarity.
- Evidence / rationale: Reflects real hospital digital ownership patterns.
- Consequences: `ownership_type` and health system fields are part of `identity.data`.

### 2026-07-22 — HospitalProfile Store uses SQLite JSON documents

- Status: accepted
- Context: Architecture Version 1.0 freezes the logical HospitalProfile schema but leaves physical storage as an implementation choice. Phase 1 must support tens of thousands of hospitals, enforce unique `profile_id` / `cms.facility_id`, and accept future enrichment fields without store redesign.
- Decision: Persist each HospitalProfile as a JSON document in SQLite, with indexed columns for `facility_id`, enrichment statuses, `official_domain`, and `updated_at`. Access is behind a `HospitalProfileStore` protocol so the engine can be replaced later if needed.
- Evidence / rationale: Stdlib `sqlite3` requires no external database; JSON documents preserve enrichment namespaces/decision logs without per-field migrations; indexes support Architecture query helpers at expected scale.
- Consequences:
  - Phase 1 runtime dependency set remains Python stdlib for persistence.
  - Future modules call `apply_enrichment` rather than writing ad-hoc files.
  - Switching to PostgreSQL or another backend later is a Decision Log + protocol implementation change, not an architecture rewrite.

### 2026-07-22 — CMS re-ingest preserves enrichment namespaces

- Status: accepted
- Context: CMS extracts will be re-imported as source data refreshes. Enrichment work must not be wiped when CMS fields update.
- Decision: Re-ingest updates `cms.*` (and timestamps/schema_version) via an ingest-only `update_cms` path while preserving existing enrichment blocks and signals. `facility_id` cannot change on an existing profile.
- Evidence / rationale: Matches Architecture rule that CMS updates happen through ingest, and modules only add knowledge under their own keys.
- Consequences: Identity/site/contacts/outreach progress survives CMS refresh; CMS field corrections never flow through enrichment modules.

### 2026-07-23 — Enrichment modules packaged under backend/septr/enrichment

- Status: accepted
- Context: Architecture suggested modules may live under `ml/` initially. MVP needs a single installable Python package shared by API and workers.
- Decision: Place identity/site/contacts/outreach modules in `backend/septr/enrichment/` and reserve `ml/` for future experimental models.
- Evidence / rationale: Simplifies packaging, imports, and deployment without changing HospitalProfile contracts.
- Consequences: `ml/` remains available; no architecture rewrite.

### 2026-07-23 — Outreach hospital pipeline stored in outreach.data.pipeline

- Status: accepted
- Context: MVP requires hospital-level pipeline stages (New → Won/Lost/Archived) plus emails/calls/notes/meetings. Architecture 1.0 defined outreach sequences/suppressions but not hospital pipeline stages.
- Decision: Add additive `pipeline` object under `outreach.data` owned by the outreach module. Do not alter CMS or other namespaces.
- Evidence / rationale: Fits module write-scope rules; avoids architecture redesign.
- Consequences: Frontend/API pipeline features read/write `outreach.data.pipeline`.

### 2026-07-23 — MVP has no authentication

- Status: accepted
- Context: Operator UI needed for local MVP without identity provider setup.
- Decision: Ship open local API/UI with no login. Document clearly.
- Evidence / rationale: Unblocks end-to-end MVP; auth can be added later without changing HospitalProfile.
- Consequences: Not safe for public internet exposure without additional controls.

### 2026-07-23 — Config directory resolved from backend package

- Status: accepted
- Context: `DEFAULT_CONFIG_DIR` initially pointed at repo-root `/config` (missing), so YAML denylists/weights were not loaded at runtime.
- Decision: Resolve config from `backend/config` relative to the `septr` package (`Path(__file__).parents[1] / "config"`).
- Evidence / rationale: Implementation bug fix; configs already lived under `backend/config`.
- Consequences: API, worker, bootstrap, and modules share the same YAML files.

### 2026-07-23 — Product focus: CMS hospital contact list for sepsis influence

- Status: accepted
- Context: Product simplified to automatically build organized hospital contact lists from CMS data, prioritizing sepsis-related leadership while keeping Architecture 1.0 HospitalProfile enrichment model.
- Decision: Keep HospitalProfile + modules; specialize contacts config/priorities, require verified official website before crawl, append-only contacts, add SEP-1 filters, CSV/XLSX export, and hospital-grouped contact directory UI.
- Evidence / rationale: Matches clarified objective without redesigning frozen architecture.
- Consequences: Outreach/pipeline remain available but contact directory + export are the primary operator workflow.

### 2026-07-23 — Contacts are append-only with multi-email preservation

- Status: accepted
- Context: Requirement to never overwrite contacts and preserve all emails unless identical.
- Decision: Contact discovery merges discoveries into existing `contacts.data.people`, appending emails on same name+title and keeping distinct people for the same role.
- Evidence / rationale: Prevents data loss across re-runs.
- Consequences: Export emits one row per email address while also including an All Email Addresses column.
