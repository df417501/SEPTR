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
