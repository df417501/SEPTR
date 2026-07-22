# Cursor Rules

**Architecture version: 1.0 (frozen)**

Rules for humans and coding agents working in SEPTR.

## Architecture freeze

1. Treat `docs/` as **Architecture Version 1.0**.
2. Implement against the docs; do not redesign the project by default.
3. If implementation reveals a flaw, add an entry to [11_DECISION_LOG.md](./11_DECISION_LOG.md) instead of silently changing architecture.
4. Do not “improve” the architecture through speculation. Prefer evidence from running modules.

## HospitalProfile rules

1. `HospitalProfile` is the system of record for hospital knowledge.
2. Never overwrite verified CMS fields from enrichment code.
3. Modules only add knowledge under their own namespace.
4. Use three-state outcomes: `verified`, `needs_enrichment`, `needs_review` (plus operational `not_started` / `in_progress` / `failed`).
5. Persist confidence (0–100), reason, and decision logs for enrichment results.

## Identity module rules

1. Problem framing: find the hospital’s **digital identity root**, not merely “a website.”
2. Search multiple results; filter known bad domains; score remaining candidates.
3. Account for health-system domains (hospital may not appear in the hostname).
4. Do not guess when no reliable candidate exists — use `needs_review` or `needs_enrichment` appropriately.
5. Optimize for accuracy and maintainability before speed.

## Engineering hygiene

1. Do not initialize frameworks or install packages unless the current task requires it.
2. Do not generate placeholder application features unrelated to the task.
3. Prefer config for denylists and thresholds over hardcoding opaque behavior.
4. Keep modules independent; integrate through HospitalProfile (and signals), not cross-file side effects.

## Documentation hygiene

1. Update the Decision Log when a non-trivial implementation choice or flaw is found.
2. Keep schema/contract docs aligned when intentionally version-bumping — not via drive-by edits during unrelated work.
