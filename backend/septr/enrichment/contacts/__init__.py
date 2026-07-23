"""Contact discovery enrichment module."""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any

import httpx
from bs4 import BeautifulSoup

from septr.config import load_yaml
from septr.enrichment import Eligibility, EnrichmentModule, ModuleContext
from septr.profile.enums import ContactPersonStatus, EnrichmentStatus, RoleCategory
from septr.profile.models import EnrichmentResult, HospitalProfile, PersonContact

logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")
NAME_TITLE_RE = re.compile(
    r"(?P<name>[A-Z][a-z]+(?:\s[A-Z][a-z'\-]+){1,3})\s*[,|\-|–|—|:]\s*(?P<title>[^<\n]{3,80})"
)


class ContactDiscoveryModule(EnrichmentModule):
    """Extract leadership and quality contacts from explored site pages."""

    name = "contacts"
    version = "1.0.0"

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        *,
        config_path: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        if config is None and config_path:
            config = load_yaml(config_path)
        self.config = config or {}
        self._client = http_client

    def input_requirements(self) -> dict[str, list[str]]:
        return {"required": ["site.data.pages"], "optional": ["cms.name", "identity"]}

    def eligibility(self, profile: HospitalProfile) -> Eligibility:
        if profile.contacts.status == EnrichmentStatus.VERIFIED and profile.contacts.data.get("people"):
            return Eligibility.SKIP
        pages = profile.site.data.get("pages") or {}
        if not any(pages.values()):
            return Eligibility.BLOCKED
        return Eligibility.ELIGIBLE

    def run(self, profile: HospitalProfile, context: ModuleContext) -> EnrichmentResult:
        cfg = {**self.config, **(context.config or {})}
        role_groups = list(cfg.get("roles", []))
        min_confidence = int(cfg.get("extraction", {}).get("min_confidence", 40))
        pages = dict(profile.site.data.get("pages") or {})
        target_urls = [
            url
            for key, url in pages.items()
            if url and key in {"leadership", "about", "administration", "physician_leadership", "quality", "contact", "foundation"}
        ]
        # Deduplicate
        seen = set()
        unique_urls = []
        for url in target_urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)

        decision_log: dict[str, Any] = {"pages_scanned": [], "matches": []}
        people: list[PersonContact] = []

        title_map: list[tuple[str, RoleCategory, str]] = []
        for group in role_groups:
            category = RoleCategory(group.get("category", "other"))
            for title in group.get("titles", []):
                title_map.append((title.lower(), category, title))

        owned_client = self._client is None
        client = self._client or httpx.Client(
            timeout=20.0, follow_redirects=True, headers={"User-Agent": "SEPTR-Contacts/1.0"}
        )
        try:
            for url in unique_urls:
                try:
                    response = client.get(url)
                    decision_log["pages_scanned"].append({"url": url, "status": response.status_code})
                    if response.status_code >= 400:
                        continue
                    text = BeautifulSoup(response.text, "lxml").get_text("\n")
                except Exception as exc:  # noqa: BLE001
                    decision_log["pages_scanned"].append({"url": url, "error": str(exc)})
                    continue

                emails = EMAIL_RE.findall(text)
                phones = PHONE_RE.findall(text)
                for match in NAME_TITLE_RE.finditer(text):
                    name = " ".join(match.group("name").split())
                    title = " ".join(match.group("title").split())
                    category, canonical, confidence = _match_role(title, title_map)
                    if confidence < min_confidence:
                        continue
                    email = _nearby_email(text, match.start(), emails)
                    phone = _nearby_phone(text, match.start(), phones)
                    person = PersonContact(
                        person_id=f"p_{uuid.uuid4().hex[:12]}",
                        full_name=name,
                        title=canonical or title,
                        role_category=category,
                        email=email,
                        phone=phone,
                        source_url=url,
                        confidence=confidence,
                        status=ContactPersonStatus.VERIFIED if confidence >= 75 else ContactPersonStatus.INFERRED,
                    )
                    people.append(person)
                    decision_log["matches"].append(person.to_dict())

                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                for index, line in enumerate(lines):
                    category, canonical, confidence = _match_role(line, title_map)
                    if confidence < 70:
                        continue
                    name = lines[index - 1] if index > 0 else None
                    if not name or len(name.split()) < 2 or len(name) > 60:
                        continue
                    if any(p.full_name == name and p.title == canonical for p in people):
                        continue
                    person = PersonContact(
                        person_id=f"p_{uuid.uuid4().hex[:12]}",
                        full_name=name,
                        title=canonical,
                        role_category=category,
                        email=_nearby_email(text, text.find(line), emails),
                        phone=_nearby_phone(text, text.find(line), phones),
                        source_url=url,
                        confidence=confidence,
                        status=ContactPersonStatus.INFERRED,
                    )
                    people.append(person)
                    decision_log["matches"].append(person.to_dict())
        finally:
            if owned_client:
                client.close()

        # Deduplicate by name+title
        deduped: dict[str, PersonContact] = {}
        for person in people:
            key = f"{(person.full_name or '').lower()}|{(person.title or '').lower()}"
            existing = deduped.get(key)
            if not existing or person.confidence > existing.confidence:
                deduped[key] = person
        final_people = list(deduped.values())

        confidence = 0
        if final_people:
            confidence = min(100, int(sum(p.confidence for p in final_people) / len(final_people)))
        status = EnrichmentStatus.VERIFIED if final_people and confidence >= 60 else (
            EnrichmentStatus.NEEDS_ENRICHMENT if final_people else EnrichmentStatus.NEEDS_REVIEW
        )
        reason = f"Discovered {len(final_people)} contacts from {len(unique_urls)} pages"
        return EnrichmentResult(
            module=self.name,
            profile_id=profile.profile_id,
            status=status,
            confidence=confidence,
            reason=reason,
            decision_log=decision_log,
            data={"people": [p.to_dict() for p in final_people]},
            candidates=[p.to_dict() for p in final_people],
            writes=["contacts.*"],
        )


def _match_role(
    title: str,
    title_map: list[tuple[str, RoleCategory, str]],
) -> tuple[RoleCategory | None, str | None, int]:
    lowered = title.lower()
    best: tuple[RoleCategory | None, str | None, int] = (None, None, 0)
    for needle, category, canonical in title_map:
        if needle in lowered:
            confidence = 90 if lowered.strip() == needle else 75
            if len(needle) < 4:
                confidence = 60
            if confidence > best[2]:
                best = (category, canonical, confidence)
    return best


def _nearby_email(text: str, position: int, emails: list[str]) -> str | None:
    if not emails:
        return None
    window = text[max(0, position - 200) : position + 200]
    for email in emails:
        if email in window:
            return email.lower()
    return None


def _nearby_phone(text: str, position: int, phones: list[str]) -> str | None:
    if not phones:
        return None
    window = text[max(0, position - 200) : position + 200]
    for phone in phones:
        if phone in window:
            return phone
    return None
