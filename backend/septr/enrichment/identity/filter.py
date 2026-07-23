"""Bad-domain filtering for identity candidates."""

from __future__ import annotations

from dataclasses import dataclass

from septr.enrichment.identity.normalize import registrable_domain
from septr.enrichment.identity.search import SearchResult


@dataclass
class FilterOutcome:
    """Result of filtering a search hit."""

    result: SearchResult
    kept: bool
    reason: str


def filter_results(
    results: list[SearchResult],
    bad_domains: list[str],
) -> tuple[list[SearchResult], list[FilterOutcome]]:
    """Drop known non-official domains before scoring.

    Args:
        results: Raw search results.
        bad_domains: Domains/suffixes to reject.

    Returns:
        Tuple of (eligible results, per-result outcomes).
    """

    normalized_bad = [domain.lower().lstrip(".") for domain in bad_domains]
    eligible: list[SearchResult] = []
    outcomes: list[FilterOutcome] = []
    for result in results:
        domain = registrable_domain(result.url)
        blocked = False
        matched = None
        for bad in normalized_bad:
            if domain == bad or domain.endswith("." + bad) or bad in domain:
                blocked = True
                matched = bad
                break
        if blocked:
            outcomes.append(
                FilterOutcome(result=result, kept=False, reason=f"filtered denylist:{matched}")
            )
        else:
            outcomes.append(FilterOutcome(result=result, kept=True, reason="eligible"))
            eligible.append(result)
    return eligible, outcomes
