# Design Principles

**Architecture version: 1.0 (frozen)**

## 1. HospitalProfile is the product

Modules are workers. Scripts are not the system of record.

## 2. CMS data is verified and immutable to enrichers

Enrichment may only add knowledge. It must not overwrite `cms.*`.

## 3. Add knowledge; don’t redistribute truth

Each module writes only under its own namespace. Cross-module hints use signals, not silent mutation.

## 4. Digital identity, not a single URL

Establish the official domain root and ownership classification so later modules explore from a trusted base.

## 5. Prefer abstention to guessing

Use `needs_enrichment` or `needs_review` instead of saving unreliable open-web hits as verified identity.

## 6. Three states for uncertainty

`verified` / `needs_enrichment` / `needs_review` — humans are for dead-ends, not every low score.

## 7. Health systems are first-class

A correct system domain can be the hospital’s digital home even when the hospital name is absent from the hostname.

## 8. Observability over opacity

Record queries, filters, scores, reasons, and candidates. Failures must be diagnosable.

## 9. Accuracy and maintainability before speed

Do not optimize throughput until identity quality and contracts are proven.

## 10. Improve architecture through implementation

Version 1.0 is frozen. Document flaws in the Decision Log; do not redesign on speculation.
