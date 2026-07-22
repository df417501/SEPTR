# State Machine

**Architecture version: 1.0 (frozen)**

## Enrichment block statuses

Each enrichment module block (`identity`, `site`, `contacts`, `outreach`) uses:

```
not_started
    │
    ▼
in_progress
    │
    ├──► verified
    ├──► needs_enrichment
    ├──► needs_review
    └──► failed
```

| Status | Meaning | Typical next step |
|--------|---------|-------------------|
| `not_started` | Module has not run | Run module when eligible |
| `in_progress` | Run underway | Wait / resume |
| `verified` | High-confidence module result | Downstream modules may proceed |
| `needs_enrichment` | Plausible partial result | Automated enrichment / sibling resolver |
| `needs_review` | No reliable candidate | Human review queue |
| `failed` | Technical failure | Retry / ops |

## Profile lifecycle

```
Ingest CMS
    → profile exists with cms + empty enrichment blocks
Identity
    → verified | needs_enrichment | needs_review | failed
Site Exploration   (requires usable identity root)
    → fills site pages/subdomains
Contact Discovery  (uses site pages / identity context)
    → fills people
Outreach
    → sequences and events against contacts
```

## Downstream gating

| Upstream | Downstream rule |
|----------|-----------------|
| `identity.verified` | Site may run against `official_domain` |
| `identity.needs_enrichment` | Prefer automated identity enrichment; do not treat as final root for aggressive crawl unless explicitly allowed |
| `identity.needs_review` | Site and contacts are blocked for open-ended discovery |
| `site` partial or verified | Contacts may run on available page URLs |
| Usable contacts | Outreach may run |

## Identity decision policy (conceptual)

```
no eligible candidates           → needs_review
strong coherent ownership signals → verified
plausible system/related site,
  not fully confirmed            → needs_enrichment
otherwise                        → needs_review
```

“Coherent ownership” means either:

- independent-style hospital domain with supporting title/geo signals, or
- system-style domain with hospital identity evidenced (title/geo/system relationship), not domain token match alone.

## Outreach sequence statuses

```
not_started → queued → sent → replied
                         └─► bounced
any point may move to do_not_contact via suppression rules
```

## Important rule

`needs_enrichment` is **not** the same as `needs_review`.

- Enrichment: another module/step can likely resolve it.
- Review: automation has no reliable next action.
