"""Scoring for hospital digital identity candidates."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from septr.enrichment.identity.normalize import normalize_url, registrable_domain
from septr.enrichment.identity.search import SearchResult
from septr.profile.models import HospitalProfile


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2}


def _similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


@dataclass
class ScoredCandidate:
    """A scored identity candidate with provenance."""

    url: str
    domain: str
    title: str
    snippet: str
    rank: int
    score: int
    ownership_hypothesis: str
    health_system_name: str | None
    health_system_domain: str | None
    breakdown: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize candidate for decision logs / candidates list."""

        return {
            "url": self.url,
            "domain": self.domain,
            "title": self.title,
            "snippet": self.snippet,
            "rank": self.rank,
            "score": self.score,
            "ownership_hypothesis": self.ownership_hypothesis,
            "health_system_name": self.health_system_name,
            "health_system_domain": self.health_system_domain,
            "breakdown": dict(self.breakdown),
        }


class IdentityScorer:
    """Score eligible search results for official digital identity."""

    def __init__(self, config: dict[str, Any]) -> None:
        """Create scorer from identity config section."""

        self.weights = dict(config.get("scoring", {}).get("weights", {}))
        self.preferred_tlds = list(
            config.get("scoring", {}).get("preferred_tlds", [".org", ".edu", ".gov", ".com"])
        )
        self.max_score = int(config.get("scoring", {}).get("max_score", 100))
        self.known_systems = list(config.get("known_health_systems", []))

    def score_all(
        self,
        profile: HospitalProfile,
        results: list[SearchResult],
    ) -> list[ScoredCandidate]:
        """Score and sort candidates descending by score."""

        scored = [self.score_one(profile, result) for result in results]
        scored.sort(key=lambda item: (-item.score, item.rank))
        return scored

    def score_one(self, profile: HospitalProfile, result: SearchResult) -> ScoredCandidate:
        """Score a single search result against CMS hospital context."""

        url = normalize_url(result.url)
        domain = registrable_domain(url)
        hospital_name = profile.cms.name or ""
        city = profile.cms.address.city or ""
        state = profile.cms.address.state or ""
        title_snip = f"{result.title} {result.snippet}"
        breakdown: dict[str, int] = {}

        # Rank position (earlier is better, capped).
        rank_weight = int(self.weights.get("rank_position", 15))
        rank_score = max(0, rank_weight - max(0, result.rank - 1) * 2)
        breakdown["rank_position"] = rank_score

        # Domain similarity to hospital name.
        dom_sim = _similarity(hospital_name, domain.replace(".", " "))
        dom_points = int(round(dom_sim * int(self.weights.get("domain_hospital_similarity", 40))))
        breakdown["domain_hospital_similarity"] = dom_points

        # Known / likely health system domain.
        system_name = None
        system_domain = None
        system_points = 0
        for system in self.known_systems:
            sys_domain = str(system.get("domain", "")).lower()
            sys_name = str(system.get("name", ""))
            if domain == sys_domain or domain.endswith("." + sys_domain):
                system_points = int(self.weights.get("domain_system_similarity", 35))
                system_name = sys_name
                system_domain = sys_domain
                break
            if sys_name and _similarity(sys_name, domain.replace(".", " ")) >= 0.5:
                system_points = int(self.weights.get("domain_system_similarity", 35) * 0.7)
                system_name = sys_name
                system_domain = sys_domain or domain
        breakdown["domain_system_similarity"] = system_points

        # Title/snippet contains hospital name tokens.
        name_sim = _similarity(hospital_name, title_snip)
        title_points = int(round(name_sim * int(self.weights.get("title_hospital_name", 25))))
        breakdown["title_hospital_name"] = title_points

        # Geo cues.
        geo_points = 0
        lowered = title_snip.lower()
        if city and city.lower() in lowered:
            geo_points += int(self.weights.get("title_geo", 15) // 2 + self.weights.get("title_geo", 15) % 2)
        if state and re.search(rf"\b{re.escape(state.lower())}\b", lowered):
            geo_points += int(self.weights.get("title_geo", 15) // 2)
        breakdown["title_geo"] = geo_points

        # Homepage-like path.
        path = urlparse(url).path or "/"
        homepage_like = path in {"", "/"} or path.count("/") <= 1
        breakdown["homepage_like"] = int(self.weights.get("homepage_like", 10)) if homepage_like else 0

        # Preferred TLD.
        tld_points = 0
        for tld in self.preferred_tlds:
            suffix = tld if tld.startswith(".") else f".{tld}"
            if domain.endswith(suffix):
                tld_points = int(self.weights.get("preferred_tld", 8))
                break
        breakdown["preferred_tld"] = tld_points

        breakdown["https"] = int(self.weights.get("https", 5)) if url.startswith("https://") else 0

        # Penalties.
        deep_penalty = 0
        if path.count("/") >= 3 or len(path) > 40:
            deep_penalty = int(self.weights.get("deep_path_penalty", -12))
        breakdown["deep_path_penalty"] = deep_penalty

        directory_penalty = 0
        directory_words = ("best", "review", "ranking", "near-me", "doctors", "jobs")
        if any(word in lowered for word in directory_words):
            directory_penalty = int(self.weights.get("directory_penalty", -20))
        breakdown["directory_penalty"] = directory_penalty

        total = sum(breakdown.values())
        total = max(0, min(self.max_score, total))

        if system_points >= dom_points and system_points > 0:
            ownership = "system"
        elif dom_points >= 15:
            ownership = "independent"
        else:
            ownership = "unknown"

        return ScoredCandidate(
            url=url,
            domain=domain,
            title=result.title,
            snippet=result.snippet,
            rank=result.rank,
            score=total,
            ownership_hypothesis=ownership,
            health_system_name=system_name,
            health_system_domain=system_domain,
            breakdown=breakdown,
        )
