"""Contact discovery enrichment module — sepsis-first, append-only."""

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
    r"(?P<name>[A-Z][a-z]+(?:\s[A-Z][a-z'\-]+){1,3})\s*[,|\-|–|—|:]\s*(?P<title>[^<\n]{3,100})"
)


class ContactDiscoveryModule(EnrichmentModule):
    """Extract hospital contacts with sepsis leadership prioritized.

    Existing contacts are never overwritten. New discoveries are appended.
    Exact duplicates (same name + title + email set) are skipped.
    """

    name = "contacts"
    version = "1.1.0"

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        *,
        config_path: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        """Initialize contact discovery from YAML config."""

        if config is None and config_path:
            config = load_yaml(config_path)
        self.config = config or {}
        self._client = http_client

    def input_requirements(self) -> dict[str, list[str]]:
        """Require site pages discovered from an official domain."""

        return {"required": ["site.data.pages", "identity.data.official_domain"], "optional": ["cms"]}

    def eligibility(self, profile: HospitalProfile) -> Eligibility:
        """Block until official identity and site pages exist; allow re-runs to append."""

        if profile.identity.status != EnrichmentStatus.VERIFIED:
            return Eligibility.BLOCKED
        if not profile.identity.data.get("official_domain"):
            return Eligibility.BLOCKED
        pages = profile.site.data.get("pages") or {}
        if not any(pages.values()):
            return Eligibility.BLOCKED
        return Eligibility.ELIGIBLE

    def run(self, profile: HospitalProfile, context: ModuleContext) -> EnrichmentResult:
        """Crawl likely leadership pages and append prioritized contacts."""

        cfg = {**self.config, **(context.config or {})}
        priorities = list(cfg.get("priorities") or [])
        # Backward compatibility with older roles schema.
        if not priorities and cfg.get("roles"):
            priorities = [
                {
                    "priority": index + 1,
                    "department": group.get("category"),
                    "category": group.get("category", "other"),
                    "titles": group.get("titles", []),
                }
                for index, group in enumerate(cfg.get("roles", []))
            ]
        min_confidence = int(cfg.get("extraction", {}).get("min_confidence", 40))
        page_keys = list(
            cfg.get(
                "page_keys",
                [
                    "leadership",
                    "executive_team",
                    "administration",
                    "about",
                    "contact",
                    "patient_safety",
                    "quality",
                    "emergency",
                    "infection_prevention",
                    "foundation",
                    "medical_staff",
                    "board",
                    "sepsis",
                    "physician_leadership",
                ],
            )
        )
        pages = dict(profile.site.data.get("pages") or {})
        unique_urls = _unique([pages[key] for key in page_keys if pages.get(key)])

        title_map = _build_title_map(priorities)
        decision_log: dict[str, Any] = {
            "pages_scanned": [],
            "matches": [],
            "priority_counts": {},
            "append_only": True,
        }
        discovered: list[PersonContact] = []

        owned_client = self._client is None
        client = self._client or httpx.Client(
            timeout=25.0, follow_redirects=True, headers={"User-Agent": "SEPTR-Contacts/1.1"}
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

                page_emails = [e.lower() for e in EMAIL_RE.findall(text)]
                page_phones = PHONE_RE.findall(text)

                for match in NAME_TITLE_RE.finditer(text):
                    person = _person_from_match(
                        match=match,
                        title_map=title_map,
                        min_confidence=min_confidence,
                        text=text,
                        page_emails=page_emails,
                        page_phones=page_phones,
                        source_url=url,
                    )
                    if person:
                        discovered.append(person)
                        decision_log["matches"].append(person.to_dict())

                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                for index, line in enumerate(lines):
                    mapped = _match_title(line, title_map)
                    if mapped is None or mapped["confidence"] < 70:
                        continue
                    name = lines[index - 1] if index > 0 else None
                    if not name or len(name.split()) < 2 or len(name) > 60:
                        continue
                    if any(ch.isdigit() for ch in name):
                        continue
                    person = PersonContact(
                        person_id=f"p_{uuid.uuid4().hex[:12]}",
                        full_name=name,
                        title=mapped["canonical"],
                        role_category=mapped["category"],
                        department=mapped["department"],
                        priority=mapped["priority"],
                        emails=_nearby_emails(text, text.find(line), page_emails),
                        phone=_nearby_phone(text, text.find(line), page_phones),
                        source_url=url,
                        confidence=mapped["confidence"],
                        status=(
                            ContactPersonStatus.VERIFIED
                            if mapped["confidence"] >= 75
                            else ContactPersonStatus.INFERRED
                        ),
                    )
                    if person.emails:
                        person.email = person.emails[0]
                    discovered.append(person)
                    decision_log["matches"].append(person.to_dict())
        finally:
            if owned_client:
                client.close()

        existing = [
            PersonContact.from_dict(item) if isinstance(item, dict) else item
            for item in (profile.contacts.data.get("people") or [])
        ]
        # Existing people may already be dicts from JSON.
        normalized_existing: list[PersonContact] = []
        for item in profile.contacts.data.get("people") or []:
            if isinstance(item, PersonContact):
                normalized_existing.append(item)
            else:
                normalized_existing.append(PersonContact.from_dict(item))

        merged = merge_contacts(normalized_existing, discovered)
        grouped = group_contacts_by_role(merged)
        for person in merged:
            key = str(person.priority or "unknown")
            decision_log["priority_counts"][key] = decision_log["priority_counts"].get(key, 0) + 1

        has_sepsis = any(person.priority == 1 for person in merged)
        if not has_sepsis and cfg.get("extraction", {}).get("continue_without_sepsis", True):
            decision_log["note"] = (
                "No sepsis-specific contact found; retained quality/IP/ED/executive contacts"
            )

        confidence = 0
        if merged:
            confidence = min(100, int(sum(p.confidence for p in merged) / len(merged)))
        status = (
            EnrichmentStatus.VERIFIED
            if merged and confidence >= 50
            else EnrichmentStatus.NEEDS_ENRICHMENT
            if merged
            else EnrichmentStatus.NEEDS_REVIEW
        )
        reason = (
            f"Appended contacts; total={len(merged)} "
            f"(new_discovered={len(discovered)}, sepsis={sum(1 for p in merged if p.priority == 1)})"
        )
        return EnrichmentResult(
            module=self.name,
            profile_id=profile.profile_id,
            status=status,
            confidence=confidence,
            reason=reason,
            decision_log=decision_log,
            data={"people": [p.to_dict() for p in merged], "grouped_by_role": grouped},
            candidates=[p.to_dict() for p in discovered[:50]],
            writes=["contacts.*"],
        )


def merge_contacts(
    existing: list[PersonContact],
    discovered: list[PersonContact],
) -> list[PersonContact]:
    """Merge contacts without overwriting; keep all non-identical records.

    Args:
        existing: Contacts already stored on the profile.
        discovered: Newly extracted contacts.

    Returns:
        Combined list sorted by priority then title.
    """

    merged = [PersonContact.from_dict(p.to_dict()) for p in existing]
    index = {_identity_key(person): person for person in merged}
    for person in discovered:
        key = _identity_key(person)
        current = index.get(key)
        if current is None:
            merged.append(person)
            index[key] = person
            continue
        if _exact_duplicate(current, person):
            continue
        # Same person/title: append any new emails/phones/source; never remove.
        emails = current.all_emails()
        for email in person.all_emails():
            if email not in emails:
                emails.append(email)
        current.emails = emails
        current.email = emails[0] if emails else current.email
        if person.phone and not current.phone:
            current.phone = person.phone
        if person.source_url and not current.source_url:
            current.source_url = person.source_url
        if person.confidence > current.confidence:
            current.confidence = person.confidence
        if person.priority is not None and (
            current.priority is None or person.priority < current.priority
        ):
            current.priority = person.priority
            current.department = person.department or current.department
    merged.sort(key=lambda p: (p.priority or 99, (p.title or "").lower(), (p.full_name or "").lower()))
    return merged


def group_contacts_by_role(people: list[PersonContact]) -> dict[str, list[dict[str, Any]]]:
    """Group contacts by title/role for hospital-centric display."""

    grouped: dict[str, list[dict[str, Any]]] = {}
    for person in people:
        role = person.title or "Unknown Role"
        grouped.setdefault(role, []).append(person.to_dict())
    return grouped


def _identity_key(person: PersonContact) -> str:
    """Match key for merge: same person+title collapses; emails are accumulated."""

    return f"{(person.full_name or '').strip().lower()}|{(person.title or '').strip().lower()}"


def _exact_duplicate(left: PersonContact, right: PersonContact) -> bool:
    """Return True when two contacts are identical including email set."""

    return (
        _identity_key(left) == _identity_key(right)
        and left.all_emails() == right.all_emails()
        and (left.phone or "") == (right.phone or "")
    )


def _unique(values: list[str | None]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        out.append(value)
    return out


def _build_title_map(priorities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    mapping: list[dict[str, Any]] = []
    for group in priorities:
        category = RoleCategory(group.get("category", "other"))
        department = group.get("department")
        priority = int(group.get("priority", 99))
        for title in group.get("titles", []):
            mapping.append(
                {
                    "needle": str(title).lower(),
                    "canonical": str(title),
                    "category": category,
                    "department": department,
                    "priority": priority,
                }
            )
    # Prefer longer title needles first for better matches.
    mapping.sort(key=lambda item: len(item["needle"]), reverse=True)
    return mapping


def _match_title(title: str, title_map: list[dict[str, Any]]) -> dict[str, Any] | None:
    lowered = title.lower()
    best = None
    best_score = 0
    for item in title_map:
        needle = item["needle"]
        if needle in lowered:
            confidence = 92 if lowered.strip() == needle else 78
            if len(needle) < 4:
                confidence = 55
            # Stronger confidence for sepsis priority titles.
            if item["priority"] == 1:
                confidence = min(100, confidence + 5)
            if confidence > best_score:
                best_score = confidence
                best = {**item, "confidence": confidence}
    return best


def _person_from_match(
    *,
    match: re.Match[str],
    title_map: list[dict[str, Any]],
    min_confidence: int,
    text: str,
    page_emails: list[str],
    page_phones: list[str],
    source_url: str,
) -> PersonContact | None:
    name = " ".join(match.group("name").split())
    title = " ".join(match.group("title").split())
    mapped = _match_title(title, title_map)
    if mapped is None or mapped["confidence"] < min_confidence:
        return None
    emails = _nearby_emails(text, match.start(), page_emails)
    phone = _nearby_phone(text, match.start(), page_phones)
    return PersonContact(
        person_id=f"p_{uuid.uuid4().hex[:12]}",
        full_name=name,
        title=mapped["canonical"],
        role_category=mapped["category"],
        department=mapped["department"],
        priority=mapped["priority"],
        email=emails[0] if emails else None,
        emails=emails,
        phone=phone,
        source_url=source_url,
        confidence=mapped["confidence"],
        status=(
            ContactPersonStatus.VERIFIED if mapped["confidence"] >= 75 else ContactPersonStatus.INFERRED
        ),
    )


def _nearby_emails(text: str, position: int, emails: list[str]) -> list[str]:
    if not emails:
        return []
    window = text[max(0, position - 260) : position + 260].lower()
    found = [email for email in emails if email in window]
    # Preserve all page emails near the match; if none near, keep none (avoid wrong attribution).
    return _unique(found)


def _nearby_phone(text: str, position: int, phones: list[str]) -> str | None:
    if not phones:
        return None
    window = text[max(0, position - 260) : position + 260]
    for phone in phones:
        if phone in window:
            return phone
    return None
