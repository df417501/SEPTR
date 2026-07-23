# SEPTR — Hospital Contact Finder

SEPTR builds an organized contact list for hospitals from the CMS dataset.

**Primary workflow**

1. Import CMS CSV/Excel  
2. Filter hospitals (SEP-1 and other configurable rules)  
3. Identify the **official** hospital/health-system website (directories blocked)  
4. Crawl that official site only  
5. Extract leadership/contacts with **sepsis roles first**  
6. Organize contacts by hospital, then by role  
7. Search and export to CSV/Excel  

Architecture Version **1.0** remains frozen in [`docs/`](./docs/00_README.md).

## Quick start

```bash
chmod +x scripts/dev_setup.sh
./scripts/dev_setup.sh

# API
cd backend && source .venv/bin/activate
python -m septr serve --host 127.0.0.1 --port 8000

# UI
cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

- App: http://127.0.0.1:5173  
- Contact directory: http://127.0.0.1:5173/contacts  
- Export CSV: http://127.0.0.1:8000/api/export/contacts.csv  
- Export Excel: http://127.0.0.1:8000/api/export/contacts.xlsx  
- API docs: http://127.0.0.1:8000/docs  

**No login** in MVP.

## Key config

| File | Purpose |
|------|---------|
| `backend/config/filters.yaml` | SEP-1 / state / type selection |
| `backend/config/identity.yaml` | Official-site discovery + denylist |
| `backend/config/site.yaml` | Crawl targets (leadership, sepsis, quality, …) |
| `backend/config/contacts.yaml` | Priority 1–4 sepsis-first role titles |

## Accuracy rules

- Crawl only after official website is **verified**
- Never select Wikipedia/Healthgrades/US News/social/maps/news directories
- Contacts are **append-only**; emails are preserved unless identical
- Same role, multiple people → keep all
- Export = one row per contact email, hospital fields repeated
