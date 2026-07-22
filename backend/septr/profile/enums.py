"""Enumerations defined by Architecture Version 1.0."""

from __future__ import annotations

from enum import Enum


class EnrichmentStatus(str, Enum):
    """Status values for an enrichment module block."""

    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    VERIFIED = "verified"
    NEEDS_ENRICHMENT = "needs_enrichment"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class OwnershipType(str, Enum):
    """Hospital digital ownership classification (identity.data)."""

    INDEPENDENT = "independent"
    SYSTEM = "system"
    UNKNOWN = "unknown"


class RoleCategory(str, Enum):
    """Contact role categories (contacts.data.people)."""

    QUALITY = "quality"
    LEADERSHIP = "leadership"
    INNOVATION = "innovation"
    COMMUNICATIONS = "communications"
    OTHER = "other"


class ContactPersonStatus(str, Enum):
    """Per-person contact verification status."""

    VERIFIED = "verified"
    NEEDS_REVIEW = "needs_review"
    INFERRED = "inferred"


class OutreachChannel(str, Enum):
    """Outreach channel for a sequence."""

    EMAIL = "email"
    LINKEDIN = "linkedin"
    PHONE = "phone"
    OTHER = "other"


class OutreachSequenceStatus(str, Enum):
    """Lifecycle status for an outreach sequence."""

    NOT_STARTED = "not_started"
    QUEUED = "queued"
    SENT = "sent"
    REPLIED = "replied"
    BOUNCED = "bounced"
    DO_NOT_CONTACT = "do_not_contact"
