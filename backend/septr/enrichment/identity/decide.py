"""Decision policy for identity enrichment outcomes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from septr.enrichment.identity.scorer import ScoredCandidate
from septr.profile.enums import EnrichmentStatus, OwnershipType


@dataclass
class IdentityDecision:
    """Final identity decision for persistence."""

    status: EnrichmentStatus
    confidence: int
    reason: str
    official_domain: str | None
    homepage_url: str | None
    ownership_type: OwnershipType | None
    health_system_name: str | None
    health_system_domain: str | None
    selected: ScoredCandidate | None

    def data_payload(self) -> dict[str, Any]:
        """Build identity.data payload."""

        return {
            "official_domain": self.official_domain,
            "homepage_url": self.homepage_url,
            "ownership_type": self.ownership_type.value if self.ownership_type else None,
            "health_system_name": self.health_system_name,
            "health_system_domain": self.health_system_domain,
        }


def decide(
    candidates: list[ScoredCandidate],
    *,
    verified_threshold: int = 75,
    enrichment_threshold: int = 50,
) -> IdentityDecision:
    """Apply three-state identity decision policy.

    Args:
        candidates: Scored eligible candidates (best first).
        verified_threshold: Minimum score for verified.
        enrichment_threshold: Minimum score for needs_enrichment.

    Returns:
        IdentityDecision for EnrichmentResult construction.
    """

    if not candidates:
        return IdentityDecision(
            status=EnrichmentStatus.NEEDS_REVIEW,
            confidence=0,
            reason="Manual review: all results filtered or no search hits",
            official_domain=None,
            homepage_url=None,
            ownership_type=None,
            health_system_name=None,
            health_system_domain=None,
            selected=None,
        )

    best = candidates[0]
    ownership = {
        "independent": OwnershipType.INDEPENDENT,
        "system": OwnershipType.SYSTEM,
        "unknown": OwnershipType.UNKNOWN,
    }.get(best.ownership_hypothesis, OwnershipType.UNKNOWN)

    coherent = _is_coherent(best)
    if best.score >= verified_threshold and coherent:
        return IdentityDecision(
            status=EnrichmentStatus.VERIFIED,
            confidence=best.score,
            reason=(
                f"Verified: {best.domain} score={best.score} "
                f"ownership={best.ownership_hypothesis}; { _summary(best) }"
            ),
            official_domain=best.domain,
            homepage_url=best.url if best.url.endswith(best.domain) or "/" in best.url else f"https://{best.domain}",
            ownership_type=ownership,
            health_system_name=best.health_system_name,
            health_system_domain=best.health_system_domain,
            selected=best,
        )

    if best.score >= enrichment_threshold:
        return IdentityDecision(
            status=EnrichmentStatus.NEEDS_ENRICHMENT,
            confidence=best.score,
            reason=(
                f"Needs enrichment: plausible candidate {best.domain} "
                f"score={best.score}; another automated step should investigate"
            ),
            official_domain=best.domain,
            homepage_url=best.url,
            ownership_type=ownership,
            health_system_name=best.health_system_name,
            health_system_domain=best.health_system_domain,
            selected=best,
        )

    return IdentityDecision(
        status=EnrichmentStatus.NEEDS_REVIEW,
        confidence=best.score,
        reason=(
            f"Manual review: best remaining score {best.score} "
            f"({best.domain}) below enrichment threshold"
        ),
        official_domain=None,
        homepage_url=None,
        ownership_type=None,
        health_system_name=None,
        health_system_domain=None,
        selected=best,
    )


def _is_coherent(candidate: ScoredCandidate) -> bool:
    """Ownership signals are coherent enough to verify."""

    b = candidate.breakdown
    if candidate.ownership_hypothesis == "independent":
        return b.get("domain_hospital_similarity", 0) >= 10 and (
            b.get("title_hospital_name", 0) >= 8 or b.get("title_geo", 0) >= 5
        )
    if candidate.ownership_hypothesis == "system":
        return b.get("domain_system_similarity", 0) >= 15 and b.get("title_hospital_name", 0) >= 8
    return b.get("title_hospital_name", 0) >= 15 and b.get("title_geo", 0) >= 5


def _summary(candidate: ScoredCandidate) -> str:
    parts = [f"{key}={value}" for key, value in candidate.breakdown.items() if value]
    return ", ".join(parts[:6])
