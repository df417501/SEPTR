# API Specification (MVP)

**Architecture version: 1.0 (frozen)** — concrete routes implemented for MVP.

Base URL: `http://127.0.0.1:8000`

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health + hospital count |
| GET | `/api/hospitals` | Search/list (`q`, `page`, `page_size`, `identity_status`, `pipeline_stage`) |
| GET | `/api/hospitals/{profile_id}` | Full profile |
| GET | `/api/hospitals/{profile_id}/identity` | Identity block |
| GET | `/api/hospitals/{profile_id}/contacts` | Contacts block |
| GET | `/api/hospitals/{profile_id}/pipeline` | Pipeline/outreach |
| PATCH | `/api/hospitals/{profile_id}/pipeline` | Update stage / next action |
| POST | `/api/hospitals/{profile_id}/notes` | Add note |
| POST | `/api/hospitals/{profile_id}/events` | Add email/call/meeting |
| POST | `/api/hospitals/{profile_id}/run/{module}` | Run enrichment module sync |
| GET | `/api/identity/review` | Review queues |
| GET | `/api/analytics/summary` | Counts/coverage/confidence |
| GET | `/api/analytics/funnel` | Conversion funnel |
| GET | `/api/stats/dashboard` | Dashboard payload |
| POST | `/api/jobs/enqueue` | Enqueue background job |
| GET | `/api/jobs` | List jobs |
| POST | `/api/jobs/process-one` | Process one job synchronously |
| POST | `/api/ingest/cms` | Ingest CMS CSV path |

Interactive OpenAPI: `/docs`
