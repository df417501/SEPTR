"""HospitalProfile domain models (Architecture Version 1.0).

These types mirror docs/03_DATABASE_SCHEMA.md and docs/05_DATA_CONTRACTS.md.
They are the in-memory representation of profiles loaded from and saved to
the HospitalProfile store.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from septr.profile.constants import ENRICHMENT_MODULES, PROFILE_ID_PREFIX, SCHEMA_VERSION
from septr.profile.enums import (
    ContactPersonStatus,
    EnrichmentStatus,
    OwnershipType,
    OutreachChannel,
    OutreachSequenceStatus,
    RoleCategory,
)


def utc_now() -> datetime:
    """Return the current UTC time as a timezone-aware datetime."""

    return datetime.now(timezone.utc)


def datetime_to_iso(value: datetime | None) -> str | None:
    """Serialize a datetime to ISO-8601, or return None."""

    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def datetime_from_iso(value: str | datetime | None) -> datetime | None:
    """Parse an ISO-8601 datetime string, or pass through datetime/None."""

    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def make_profile_id(facility_id: str) -> str:
    """Derive a deterministic SEPTR profile_id from a CMS facility_id.

    Args:
        facility_id: CMS facility identifier.

    Returns:
        A stable profile id of the form ``hp_<facility_id>``.
    """

    return f"{PROFILE_ID_PREFIX}{facility_id}"


@dataclass
class CmsAddress:
    """Postal address fields from verified CMS data."""

    street: str | None = None
    city: str | None = None
    state: str | None = None
    zip: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> CmsAddress:
        """Build a CmsAddress from a dictionary."""

        data = data or {}
        return cls(
            street=data.get("street"),
            city=data.get("city"),
            state=data.get("state"),
            zip=data.get("zip"),
        )


@dataclass
class CmsData:
    """Verified CMS core. Immutable to enrichment modules.

    Updates to these fields are allowed only through the CMS ingest path.
    """

    facility_id: str
    name: str
    address: CmsAddress
    phone: str | None = None
    ownership_type: str | None = None
    hospital_type: str | None = None
    overall_rating: float | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    ingested_at: datetime = field(default_factory=utc_now)
    source: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return {
            "facility_id": self.facility_id,
            "name": self.name,
            "address": self.address.to_dict(),
            "phone": self.phone,
            "ownership_type": self.ownership_type,
            "hospital_type": self.hospital_type,
            "overall_rating": self.overall_rating,
            "raw": dict(self.raw),
            "ingested_at": datetime_to_iso(self.ingested_at),
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CmsData:
        """Build CmsData from a dictionary."""

        rating = data.get("overall_rating")
        if rating is not None and rating != "":
            rating = float(rating)
        else:
            rating = None
        return cls(
            facility_id=str(data["facility_id"]),
            name=str(data["name"]),
            address=CmsAddress.from_dict(data.get("address")),
            phone=data.get("phone"),
            ownership_type=data.get("ownership_type"),
            hospital_type=data.get("hospital_type"),
            overall_rating=rating,
            raw=dict(data.get("raw") or {}),
            ingested_at=datetime_from_iso(data.get("ingested_at")) or utc_now(),
            source=str(data.get("source") or ""),
        )


@dataclass
class IdentityData:
    """Payload for the identity enrichment namespace."""

    official_domain: str | None = None
    homepage_url: str | None = None
    ownership_type: OwnershipType | None = None
    health_system_name: str | None = None
    health_system_domain: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return {
            "official_domain": self.official_domain,
            "homepage_url": self.homepage_url,
            "ownership_type": self.ownership_type.value if self.ownership_type else None,
            "health_system_name": self.health_system_name,
            "health_system_domain": self.health_system_domain,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> IdentityData:
        """Build IdentityData from a dictionary."""

        data = data or {}
        ownership = data.get("ownership_type")
        return cls(
            official_domain=data.get("official_domain"),
            homepage_url=data.get("homepage_url"),
            ownership_type=OwnershipType(ownership) if ownership else None,
            health_system_name=data.get("health_system_name"),
            health_system_domain=data.get("health_system_domain"),
        )


@dataclass
class SiteSubdomain:
    """A discovered subdomain under the hospital digital identity root."""

    host: str
    role: str | None = None
    url: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SiteSubdomain:
        """Build SiteSubdomain from a dictionary."""

        return cls(host=str(data["host"]), role=data.get("role"), url=data.get("url"))


@dataclass
class SiteData:
    """Payload for the site enrichment namespace."""

    base_domain: str | None = None
    pages: dict[str, str | None] = field(default_factory=dict)
    subdomains: list[SiteSubdomain] = field(default_factory=list)
    sitemap_urls: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return {
            "base_domain": self.base_domain,
            "pages": dict(self.pages),
            "subdomains": [item.to_dict() for item in self.subdomains],
            "sitemap_urls": list(self.sitemap_urls),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> SiteData:
        """Build SiteData from a dictionary."""

        data = data or {}
        return cls(
            base_domain=data.get("base_domain"),
            pages=dict(data.get("pages") or {}),
            subdomains=[SiteSubdomain.from_dict(item) for item in data.get("subdomains") or []],
            sitemap_urls=list(data.get("sitemap_urls") or []),
        )


@dataclass
class PersonContact:
    """A person discovered under the contacts enrichment namespace.

    Additive fields ``department``, ``priority``, and ``emails`` support the
    sepsis-first contact list workflow without changing CMS data.
    """

    person_id: str
    full_name: str | None = None
    title: str | None = None
    role_category: RoleCategory | None = None
    department: str | None = None
    priority: int | None = None
    email: str | None = None
    emails: list[str] = field(default_factory=list)
    phone: str | None = None
    source_url: str | None = None
    confidence: int = 0
    status: ContactPersonStatus = ContactPersonStatus.INFERRED

    def all_emails(self) -> list[str]:
        """Return unique email addresses preserving discovery order."""

        values: list[str] = []
        for item in [*self.emails, self.email or ""]:
            cleaned = (item or "").strip().lower()
            if cleaned and cleaned not in values:
                values.append(cleaned)
        return values

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        emails = self.all_emails()
        return {
            "person_id": self.person_id,
            "full_name": self.full_name,
            "title": self.title,
            "role_category": self.role_category.value if self.role_category else None,
            "department": self.department,
            "priority": self.priority,
            "email": emails[0] if emails else self.email,
            "emails": emails,
            "phone": self.phone,
            "source_url": self.source_url,
            "confidence": self.confidence,
            "status": self.status.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PersonContact:
        """Build PersonContact from a dictionary."""

        role = data.get("role_category")
        status = data.get("status") or ContactPersonStatus.INFERRED.value
        emails = [str(item).strip() for item in (data.get("emails") or []) if str(item).strip()]
        primary = data.get("email")
        if primary and str(primary).strip() and str(primary).strip().lower() not in {
            e.lower() for e in emails
        }:
            emails = [str(primary).strip(), *emails]
        return cls(
            person_id=str(data["person_id"]),
            full_name=data.get("full_name"),
            title=data.get("title"),
            role_category=RoleCategory(role) if role else None,
            department=data.get("department"),
            priority=int(data["priority"]) if data.get("priority") is not None else None,
            email=primary,
            emails=emails,
            phone=data.get("phone"),
            source_url=data.get("source_url"),
            confidence=int(data.get("confidence") or 0),
            status=ContactPersonStatus(status),
        )


@dataclass
class ContactsData:
    """Payload for the contacts enrichment namespace."""

    people: list[PersonContact] = field(default_factory=list)
    grouped_by_role: dict[str, list[dict[str, Any]]] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        payload: dict[str, Any] = {"people": [person.to_dict() for person in self.people]}
        if self.grouped_by_role is not None:
            payload["grouped_by_role"] = self.grouped_by_role
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> ContactsData:
        """Build ContactsData from a dictionary."""

        data = data or {}
        return cls(
            people=[PersonContact.from_dict(item) for item in data.get("people") or []],
            grouped_by_role=data.get("grouped_by_role"),
        )

@dataclass
class OutreachSequence:
    """An outreach sequence tied to a contact person."""

    sequence_id: str
    person_id: str
    channel: OutreachChannel
    status: OutreachSequenceStatus = OutreachSequenceStatus.NOT_STARTED
    template_id: str | None = None
    last_event_at: datetime | None = None
    events: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return {
            "sequence_id": self.sequence_id,
            "person_id": self.person_id,
            "channel": self.channel.value,
            "status": self.status.value,
            "template_id": self.template_id,
            "last_event_at": datetime_to_iso(self.last_event_at),
            "events": list(self.events),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OutreachSequence:
        """Build OutreachSequence from a dictionary."""

        return cls(
            sequence_id=str(data["sequence_id"]),
            person_id=str(data["person_id"]),
            channel=OutreachChannel(data["channel"]),
            status=OutreachSequenceStatus(
                data.get("status") or OutreachSequenceStatus.NOT_STARTED.value
            ),
            template_id=data.get("template_id"),
            last_event_at=datetime_from_iso(data.get("last_event_at")),
            events=list(data.get("events") or []),
        )


@dataclass
class OutreachData:
    """Payload for the outreach enrichment namespace.

    ``pipeline`` is an additive MVP extension for hospital-level pipeline
    tracking (emails/calls/notes/meetings/stage). See Decision Log.
    """

    sequences: list[OutreachSequence] = field(default_factory=list)
    suppressions: list[dict[str, Any]] = field(default_factory=list)
    pipeline: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        payload = {
            "sequences": [seq.to_dict() for seq in self.sequences],
            "suppressions": list(self.suppressions),
        }
        if self.pipeline is not None:
            payload["pipeline"] = dict(self.pipeline)
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> OutreachData:
        """Build OutreachData from a dictionary."""

        data = data or {}
        return cls(
            sequences=[OutreachSequence.from_dict(item) for item in data.get("sequences") or []],
            suppressions=list(data.get("suppressions") or []),
            pipeline=dict(data["pipeline"]) if data.get("pipeline") is not None else None,
        )


def _default_data_for_module(module: str) -> dict[str, Any]:
    """Return the empty typed data payload for an enrichment module."""

    if module == "identity":
        return IdentityData().to_dict()
    if module == "site":
        return SiteData().to_dict()
    if module == "contacts":
        return ContactsData().to_dict()
    if module == "outreach":
        return OutreachData().to_dict()
    return {}


@dataclass
class EnrichmentBlock:
    """Shared enrichment envelope used by every module namespace."""

    status: EnrichmentStatus = EnrichmentStatus.NOT_STARTED
    confidence: int | None = None
    reason: str | None = None
    last_checked: datetime | None = None
    decision_log: dict[str, Any] | None = None
    data: dict[str, Any] = field(default_factory=dict)
    candidates: list[Any] | None = None
    errors: list[Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return {
            "status": self.status.value,
            "confidence": self.confidence,
            "reason": self.reason,
            "last_checked": datetime_to_iso(self.last_checked),
            "decision_log": self.decision_log,
            "data": dict(self.data),
            "candidates": None if self.candidates is None else list(self.candidates),
            "errors": None if self.errors is None else list(self.errors),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None, *, module: str | None = None) -> EnrichmentBlock:
        """Build an EnrichmentBlock from a dictionary.

        Args:
            data: Serialized block, or None for defaults.
            module: Optional module name used to seed empty typed ``data``.
        """

        data = data or {}
        default_data = _default_data_for_module(module) if module else {}
        payload = data.get("data")
        if payload is None:
            payload = default_data
        status_value = data.get("status") or EnrichmentStatus.NOT_STARTED.value
        return cls(
            status=EnrichmentStatus(status_value),
            confidence=data.get("confidence"),
            reason=data.get("reason"),
            last_checked=datetime_from_iso(data.get("last_checked")),
            decision_log=data.get("decision_log"),
            data=dict(payload),
            candidates=None if data.get("candidates") is None else list(data.get("candidates")),
            errors=None if data.get("errors") is None else list(data.get("errors")),
        )


def empty_enrichment_block(module: str) -> EnrichmentBlock:
    """Create an empty enrichment block for a module namespace.

    Args:
        module: One of ``identity``, ``site``, ``contacts``, ``outreach``.

    Returns:
        An EnrichmentBlock with ``status=not_started`` and empty typed data.
    """

    return EnrichmentBlock(
        status=EnrichmentStatus.NOT_STARTED,
        confidence=None,
        reason=None,
        last_checked=None,
        decision_log=None,
        data=_default_data_for_module(module),
        candidates=None,
        errors=None,
    )


@dataclass
class Signal:
    """Cross-module hint that does not mutate another module's data."""

    from_module: str
    to_module: str
    type: str
    payload: dict[str, Any] = field(default_factory=dict)
    at: datetime = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return {
            "from_module": self.from_module,
            "to_module": self.to_module,
            "type": self.type,
            "payload": dict(self.payload),
            "at": datetime_to_iso(self.at),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Signal:
        """Build a Signal from a dictionary."""

        return cls(
            from_module=str(data["from_module"]),
            to_module=str(data["to_module"]),
            type=str(data["type"]),
            payload=dict(data.get("payload") or {}),
            at=datetime_from_iso(data.get("at")) or utc_now(),
        )


@dataclass
class HospitalProfile:
    """Central SEPTR entity: verified CMS core plus enrichment namespaces.

    Enrichment modules may update only their own namespace. CMS fields are
    immutable outside the ingest path.
    """

    profile_id: str
    cms: CmsData
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    schema_version: str = SCHEMA_VERSION
    identity: EnrichmentBlock = field(default_factory=lambda: empty_enrichment_block("identity"))
    site: EnrichmentBlock = field(default_factory=lambda: empty_enrichment_block("site"))
    contacts: EnrichmentBlock = field(default_factory=lambda: empty_enrichment_block("contacts"))
    outreach: EnrichmentBlock = field(default_factory=lambda: empty_enrichment_block("outreach"))
    signals: list[Signal] = field(default_factory=list)

    def enrichment_block(self, module: str) -> EnrichmentBlock:
        """Return the enrichment block for a module key.

        Args:
            module: Enrichment module name.

        Returns:
            The corresponding EnrichmentBlock.

        Raises:
            KeyError: If the module name is unknown.
        """

        blocks = {
            "identity": self.identity,
            "site": self.site,
            "contacts": self.contacts,
            "outreach": self.outreach,
        }
        if module not in blocks:
            raise KeyError(f"Unknown enrichment module: {module}")
        return blocks[module]

    def set_enrichment_block(self, module: str, block: EnrichmentBlock) -> None:
        """Replace the enrichment block for a module key.

        Args:
            module: Enrichment module name.
            block: Replacement EnrichmentBlock.

        Raises:
            KeyError: If the module name is unknown.
        """

        if module == "identity":
            self.identity = block
        elif module == "site":
            self.site = block
        elif module == "contacts":
            self.contacts = block
        elif module == "outreach":
            self.outreach = block
        else:
            raise KeyError(f"Unknown enrichment module: {module}")

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary of the full profile."""

        return {
            "profile_id": self.profile_id,
            "created_at": datetime_to_iso(self.created_at),
            "updated_at": datetime_to_iso(self.updated_at),
            "schema_version": self.schema_version,
            "cms": self.cms.to_dict(),
            "identity": self.identity.to_dict(),
            "site": self.site.to_dict(),
            "contacts": self.contacts.to_dict(),
            "outreach": self.outreach.to_dict(),
            "signals": [signal.to_dict() for signal in self.signals],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HospitalProfile:
        """Build a HospitalProfile from a dictionary."""

        return cls(
            profile_id=str(data["profile_id"]),
            created_at=datetime_from_iso(data.get("created_at")) or utc_now(),
            updated_at=datetime_from_iso(data.get("updated_at")) or utc_now(),
            schema_version=str(data.get("schema_version") or SCHEMA_VERSION),
            cms=CmsData.from_dict(data["cms"]),
            identity=EnrichmentBlock.from_dict(data.get("identity"), module="identity"),
            site=EnrichmentBlock.from_dict(data.get("site"), module="site"),
            contacts=EnrichmentBlock.from_dict(data.get("contacts"), module="contacts"),
            outreach=EnrichmentBlock.from_dict(data.get("outreach"), module="outreach"),
            signals=[Signal.from_dict(item) for item in data.get("signals") or []],
        )

    @classmethod
    def create_from_cms(cls, cms: CmsData) -> HospitalProfile:
        """Create a new profile from CMS data with empty enrichment blocks.

        Args:
            cms: Verified CMS core payload.

        Returns:
            A new HospitalProfile ready to be saved.
        """

        now = utc_now()
        return cls(
            profile_id=make_profile_id(cms.facility_id),
            cms=cms,
            created_at=now,
            updated_at=now,
            schema_version=SCHEMA_VERSION,
            identity=empty_enrichment_block("identity"),
            site=empty_enrichment_block("site"),
            contacts=empty_enrichment_block("contacts"),
            outreach=empty_enrichment_block("outreach"),
            signals=[],
        )


@dataclass
class EnrichmentResult:
    """Result payload returned by a future enrichment module.

    The HospitalProfile store applies this result under RuleGuard constraints.
    No enrichment modules are implemented in Phase 1; this type exists so
    future modules can write without modifying the store.
    """

    module: str
    profile_id: str
    status: EnrichmentStatus
    confidence: int | None
    reason: str
    decision_log: dict[str, Any] | None
    data: dict[str, Any]
    candidates: list[Any] | None = None
    errors: list[Any] | None = None
    writes: list[str] = field(default_factory=list)
    signals: list[Signal] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Normalize defaults after initialization."""

        if self.module not in ENRICHMENT_MODULES:
            raise ValueError(f"Unknown enrichment module: {self.module}")
        if not self.writes:
            self.writes = [f"{self.module}.*"]

    def to_enrichment_block(self) -> EnrichmentBlock:
        """Convert this result into an EnrichmentBlock for persistence."""

        return EnrichmentBlock(
            status=self.status,
            confidence=self.confidence,
            reason=self.reason,
            last_checked=utc_now(),
            decision_log=self.decision_log,
            data=dict(self.data),
            candidates=None if self.candidates is None else list(self.candidates),
            errors=None if self.errors is None else list(self.errors),
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return {
            "module": self.module,
            "profile_id": self.profile_id,
            "status": self.status.value,
            "confidence": self.confidence,
            "reason": self.reason,
            "decision_log": self.decision_log,
            "data": dict(self.data),
            "candidates": None if self.candidates is None else list(self.candidates),
            "writes": list(self.writes),
            "errors": None if self.errors is None else list(self.errors),
            "signals": [signal.to_dict() for signal in self.signals],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EnrichmentResult:
        """Build an EnrichmentResult from a dictionary."""

        return cls(
            module=str(data["module"]),
            profile_id=str(data["profile_id"]),
            status=EnrichmentStatus(data["status"]),
            confidence=data.get("confidence"),
            reason=str(data.get("reason") or ""),
            decision_log=data.get("decision_log"),
            data=dict(data.get("data") or {}),
            candidates=None if data.get("candidates") is None else list(data.get("candidates")),
            errors=None if data.get("errors") is None else list(data.get("errors")),
            writes=list(data.get("writes") or []),
            signals=[Signal.from_dict(item) for item in data.get("signals") or []],
        )
