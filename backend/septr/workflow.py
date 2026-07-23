"""End-to-end hospital contact-list workflow.

Import → filter → official website → crawl → extract contacts.
Crawling and contact extraction run only after identity is verified.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from septr.config import DEFAULT_CONFIG_DIR, load_yaml
from septr.enrichment import ModuleContext
from septr.filters import HospitalFilterService
from septr.profile.enums import EnrichmentStatus
from septr.profile.store import HospitalProfileStore
from septr.runner import ModuleRunner

logger = logging.getLogger(__name__)


@dataclass
class WorkflowResult:
    """Summary of a contact-list workflow run."""

    profile_id: str
    facility_id: str
    selected: bool
    filter_reasons: list[str] = field(default_factory=list)
    stages: dict[str, Any] = field(default_factory=dict)
    skipped_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "facility_id": self.facility_id,
            "selected": self.selected,
            "filter_reasons": self.filter_reasons,
            "stages": self.stages,
            "skipped_reason": self.skipped_reason,
        }


class ContactListWorkflow:
    """Orchestrate accuracy-first contact discovery per selected hospital."""

    def __init__(
        self,
        store: HospitalProfileStore,
        runner: ModuleRunner | None = None,
        filters: HospitalFilterService | None = None,
    ) -> None:
        """Create workflow with store, runner, and filter dependencies."""

        self.store = store
        self.runner = runner or ModuleRunner(store)
        self.filters = filters or HospitalFilterService(load_yaml(DEFAULT_CONFIG_DIR / "filters.yaml"))

    def run_hospital(self, profile_id: str, *, force: bool = False) -> WorkflowResult:
        """Run identity → site → contacts for one hospital when selected.

        Args:
            profile_id: Target HospitalProfile id.
            force: When True, ignore selection filters.

        Returns:
            WorkflowResult describing what ran and why.
        """

        profile = self.store.get(profile_id)
        decision = self.filters.evaluate(profile)
        result = WorkflowResult(
            profile_id=profile.profile_id,
            facility_id=profile.cms.facility_id,
            selected=decision.selected or force,
            filter_reasons=decision.reasons,
        )
        if not result.selected:
            result.skipped_reason = "filtered_out"
            return result

        # 1) Official website
        identity_profile = self.runner.run_module(profile_id, "identity", ModuleContext())
        result.stages["identity"] = {
            "status": identity_profile.identity.status.value,
            "domain": identity_profile.identity.data.get("official_domain"),
            "confidence": identity_profile.identity.confidence,
            "reason": identity_profile.identity.reason,
        }
        if identity_profile.identity.status != EnrichmentStatus.VERIFIED:
            result.skipped_reason = "official_website_not_verified"
            logger.info(
                "Stopping workflow; official website not verified profile_id=%s status=%s",
                profile_id,
                identity_profile.identity.status.value,
            )
            return result

        # 2) Crawl official site only
        site_profile = self.runner.run_module(profile_id, "site", ModuleContext())
        result.stages["site"] = {
            "status": site_profile.site.status.value,
            "pages": {
                key: value
                for key, value in (site_profile.site.data.get("pages") or {}).items()
                if value
            },
        }

        # 3) Extract contacts (append-only)
        contacts_profile = self.runner.run_module(profile_id, "contacts", ModuleContext())
        people = (contacts_profile.contacts.data or {}).get("people") or []
        result.stages["contacts"] = {
            "status": contacts_profile.contacts.status.value,
            "count": len(people),
            "sepsis_count": sum(1 for p in people if (p.get("priority") if isinstance(p, dict) else p.priority) == 1),
        }
        return result

    def run_selected(self, *, limit: int | None = None, force: bool = False) -> list[WorkflowResult]:
        """Run workflow for all (or limited) selected hospitals."""

        profiles = list(self.store.iter_profiles())
        if not force:
            profiles = self.filters.select(profiles)
        if limit is not None:
            profiles = profiles[:limit]
        results = [self.run_hospital(profile.profile_id, force=True) for profile in profiles]
        logger.info("Workflow batch complete hospitals=%s", len(results))
        return results
