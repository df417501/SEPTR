"""Digital Identity enrichment module (Architecture Version 1.0)."""

from __future__ import annotations

import logging
from typing import Any

from septr.config import load_yaml
from septr.enrichment import Eligibility, EnrichmentModule, ModuleContext
from septr.enrichment.identity.decide import decide
from septr.enrichment.identity.filter import filter_results
from septr.enrichment.identity.query_builder import build_queries
from septr.enrichment.identity.scorer import IdentityScorer
from septr.enrichment.identity.search import (
    DuckDuckGoSearchClient,
    MockSearchClient,
    SearchClient,
    SearchResult,
)
from septr.profile.enums import EnrichmentStatus
from septr.profile.models import EnrichmentResult, HospitalProfile

logger = logging.getLogger(__name__)


class IdentityModule(EnrichmentModule):
    """Discover a hospital's official digital identity root."""

    name = "identity"
    version = "1.0.0"

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        *,
        search_client: SearchClient | None = None,
        config_path: str | None = None,
    ) -> None:
        """Initialize identity module with config and search adapter.

        Args:
            config: Identity YAML config dictionary.
            search_client: Optional injected search client.
            config_path: Optional path to identity.yaml.
        """

        if config is None and config_path:
            config = load_yaml(config_path)
        self.config = config or {}
        provider = str(self.config.get("search", {}).get("provider", "duckduckgo"))
        timeout = float(self.config.get("search", {}).get("timeout_seconds", 20))
        if search_client is not None:
            self.search_client = search_client
        elif provider == "mock":
            self.search_client = MockSearchClient()
        else:
            self.search_client = DuckDuckGoSearchClient(timeout_seconds=timeout)
        self.scorer = IdentityScorer(self.config)

    def input_requirements(self) -> dict[str, list[str]]:
        """Return required CMS paths."""

        return {
            "required": ["cms.name", "cms.address"],
            "optional": ["signals"],
        }

    def eligibility(self, profile: HospitalProfile) -> Eligibility:
        """Skip if already verified; otherwise eligible."""

        if profile.identity.status == EnrichmentStatus.VERIFIED and profile.identity.data.get(
            "official_domain"
        ):
            return Eligibility.SKIP
        if not profile.cms.name:
            return Eligibility.BLOCKED
        return Eligibility.ELIGIBLE

    def run(self, profile: HospitalProfile, context: ModuleContext) -> EnrichmentResult:
        """Execute identity discovery pipeline and return EnrichmentResult."""

        cfg = {**self.config, **(context.config or {})}
        templates = list(cfg.get("queries", {}).get("templates", ['"{name}" {city} {state} hospital']))
        limit = int(cfg.get("search", {}).get("result_limit", 10))
        bad_domains = list(cfg.get("bad_domains", []))
        thresholds = cfg.get("thresholds", {})
        verified_threshold = int(thresholds.get("verified", 75))
        enrichment_threshold = int(thresholds.get("needs_enrichment", 50))

        queries = build_queries(profile, templates)
        decision_log: dict[str, Any] = {
            "hospital": {
                "name": profile.cms.name,
                "city": profile.cms.address.city,
                "state": profile.cms.address.state,
            },
            "queries": [],
            "filter_outcomes": [],
            "scoring": [],
        }

        all_results: list[SearchResult] = []
        seen_urls: set[str] = set()
        for query in queries:
            hits = self.search_client.search(query, limit=limit)
            decision_log["queries"].append(
                {"query": query, "result_count": len(hits), "results": [
                    {"rank": h.rank, "title": h.title, "url": h.url} for h in hits
                ]}
            )
            for hit in hits:
                key = hit.url.lower()
                if key not in seen_urls:
                    seen_urls.add(key)
                    all_results.append(hit)

        # Re-rank combined list by first-seen order already preserved; ensure ranks.
        for index, result in enumerate(all_results, start=1):
            all_results[index - 1] = SearchResult(
                title=result.title,
                url=result.url,
                snippet=result.snippet,
                rank=index,
            )

        eligible, outcomes = filter_results(all_results, bad_domains)
        decision_log["filter_outcomes"] = [
            {
                "url": item.result.url,
                "kept": item.kept,
                "reason": item.reason,
            }
            for item in outcomes
        ]

        scored = self.scorer.score_all(profile, eligible)
        decision_log["scoring"] = [item.to_dict() for item in scored]

        decision = decide(
            scored,
            verified_threshold=verified_threshold,
            enrichment_threshold=enrichment_threshold,
        )
        decision_log["decision"] = {
            "status": decision.status.value,
            "confidence": decision.confidence,
            "reason": decision.reason,
        }

        # Optional enrichment path for needs_enrichment system candidates.
        if decision.status == EnrichmentStatus.NEEDS_ENRICHMENT and decision.selected:
            decision = self._enrichment_pass(profile, decision, scored, decision_log, cfg)

        logger.info(
            "Identity decision profile_id=%s status=%s confidence=%s domain=%s",
            profile.profile_id,
            decision.status.value,
            decision.confidence,
            decision.official_domain,
        )

        return EnrichmentResult(
            module=self.name,
            profile_id=profile.profile_id,
            status=decision.status,
            confidence=decision.confidence,
            reason=decision.reason,
            decision_log=decision_log,
            data=decision.data_payload(),
            candidates=[item.to_dict() for item in scored[:10]],
            writes=["identity.*"],
        )

    def _enrichment_pass(
        self,
        profile: HospitalProfile,
        decision,
        scored,
        decision_log: dict[str, Any],
        cfg: dict[str, Any],
    ):
        """Attempt automated enrichment for plausible system/related sites."""

        selected = decision.selected
        # If hospital name strongly in title and known system domain, promote to verified.
        title_points = selected.breakdown.get("title_hospital_name", 0)
        system_points = selected.breakdown.get("domain_system_similarity", 0)
        if system_points >= 20 and title_points >= 12 and selected.score >= 60:
            from septr.enrichment.identity.decide import IdentityDecision
            from septr.profile.enums import OwnershipType

            promoted = IdentityDecision(
                status=EnrichmentStatus.VERIFIED,
                confidence=min(100, selected.score + 10),
                reason=(
                    f"Verified via enrichment path: system domain {selected.domain} "
                    f"with hospital title evidence"
                ),
                official_domain=selected.domain,
                homepage_url=selected.url,
                ownership_type=OwnershipType.SYSTEM,
                health_system_name=selected.health_system_name,
                health_system_domain=selected.health_system_domain,
                selected=selected,
            )
            decision_log["enrichment_path"] = {"promoted": True, "reason": promoted.reason}
            return promoted
        decision_log["enrichment_path"] = {"promoted": False}
        return decision
