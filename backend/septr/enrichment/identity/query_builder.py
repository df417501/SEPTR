"""Query construction for hospital digital identity search."""

from __future__ import annotations

from septr.profile.models import HospitalProfile


def build_queries(profile: HospitalProfile, templates: list[str]) -> list[str]:
    """Build search queries from CMS hospital fields and templates.

    Args:
        profile: Hospital profile with CMS name/address.
        templates: Query templates using ``{name}``, ``{city}``, ``{state}``.

    Returns:
        Deduplicated query strings.
    """

    values = {
        "name": profile.cms.name or "",
        "city": profile.cms.address.city or "",
        "state": profile.cms.address.state or "",
    }
    queries: list[str] = []
    seen: set[str] = set()
    for template in templates:
        query = template.format(**values).strip()
        query = " ".join(query.split())
        key = query.lower()
        if query and key not in seen:
            seen.add(key)
            queries.append(query)
    return queries
