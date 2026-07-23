"""Analytics aggregations over HospitalProfile store."""

from __future__ import annotations

import logging
from collections import Counter
from typing import Any

from septr.profile.store import HospitalProfileStore

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Compute dashboard and funnel metrics from stored profiles."""

    def __init__(self, store: HospitalProfileStore) -> None:
        """Create analytics service."""

        self.store = store

    def summary(self) -> dict[str, Any]:
        """Return high-level hospital/identity/contact/pipeline counts."""

        profiles = list(self.store.iter_profiles())
        identity_status = Counter(p.identity.status.value for p in profiles)
        contact_counts = sum(len((p.contacts.data or {}).get("people") or []) for p in profiles)
        pipeline_stages = Counter(
            ((p.outreach.data or {}).get("pipeline") or {}).get("stage") or "Unassigned"
            for p in profiles
        )
        with_domain = sum(1 for p in profiles if (p.identity.data or {}).get("official_domain"))
        with_contacts = sum(1 for p in profiles if (p.contacts.data or {}).get("people"))
        total = len(profiles) or 1
        confidences = [p.identity.confidence for p in profiles if p.identity.confidence is not None]
        avg_identity_confidence = round(sum(confidences) / len(confidences), 2) if confidences else 0
        return {
            "hospital_count": len(profiles),
            "identity_status_counts": dict(identity_status),
            "contact_count": contact_counts,
            "pipeline_stage_counts": dict(pipeline_stages),
            "coverage": {
                "identity_domain_pct": round(100 * with_domain / total, 2),
                "contacts_pct": round(100 * with_contacts / total, 2),
            },
            "confidence": {
                "avg_identity_confidence": avg_identity_confidence,
                "identity_verified": identity_status.get("verified", 0),
                "identity_needs_review": identity_status.get("needs_review", 0),
                "identity_needs_enrichment": identity_status.get("needs_enrichment", 0),
            },
            "success": {
                "identity_success_pct": round(100 * identity_status.get("verified", 0) / total, 2),
                "contact_success_pct": round(100 * with_contacts / total, 2),
            },
        }

    def funnel(self) -> dict[str, Any]:
        """Return conversion funnel across enrichment + pipeline stages."""

        profiles = list(self.store.iter_profiles())
        stages = [
            ("imported", len(profiles)),
            ("identity_verified", sum(1 for p in profiles if p.identity.status.value == "verified")),
            ("site_explored", sum(1 for p in profiles if p.site.status.value in {"verified", "needs_enrichment"})),
            ("has_contacts", sum(1 for p in profiles if (p.contacts.data or {}).get("people"))),
            ("pipeline_ready", sum(1 for p in profiles if ((p.outreach.data or {}).get("pipeline") or {}).get("stage") in {"Ready", "Contacted", "Follow Up", "Meeting Scheduled", "Pilot", "Negotiation", "Won"})),
            ("won", sum(1 for p in profiles if ((p.outreach.data or {}).get("pipeline") or {}).get("stage") == "Won")),
        ]
        return {"steps": [{"name": name, "count": count} for name, count in stages]}

    def dashboard(self) -> dict[str, Any]:
        """Combined dashboard payload for the frontend."""

        return {"summary": self.summary(), "funnel": self.funnel()}
