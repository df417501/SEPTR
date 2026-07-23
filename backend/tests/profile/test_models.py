"""Unit tests for HospitalProfile models."""

from __future__ import annotations

from septr.profile.constants import SCHEMA_VERSION
from septr.profile.enums import EnrichmentStatus
from septr.profile.models import (
    CmsAddress,
    CmsData,
    EnrichmentResult,
    HospitalProfile,
    empty_enrichment_block,
    make_profile_id,
)


def test_make_profile_id_is_deterministic() -> None:
    """profile_id is derived stably from facility_id."""

    assert make_profile_id("100001") == "hp_100001"


def test_create_from_cms_seeds_empty_enrichment_namespaces() -> None:
    """New profiles include empty enrichment envelopes and schema version."""

    cms = CmsData(
        facility_id="100001",
        name="Northside Hospital Atlanta",
        address=CmsAddress(city="Atlanta", state="GA"),
        source="test",
    )
    profile = HospitalProfile.create_from_cms(cms)

    assert profile.profile_id == "hp_100001"
    assert profile.schema_version == SCHEMA_VERSION
    assert profile.identity.status == EnrichmentStatus.NOT_STARTED
    assert profile.site.status == EnrichmentStatus.NOT_STARTED
    assert profile.contacts.status == EnrichmentStatus.NOT_STARTED
    assert profile.outreach.status == EnrichmentStatus.NOT_STARTED
    assert profile.identity.data["official_domain"] is None
    assert profile.contacts.data["people"] == []
    assert profile.signals == []


def test_profile_round_trip_dict() -> None:
    """HospitalProfile survives dict serialization."""

    cms = CmsData(
        facility_id="100002",
        name="Piedmont Fayette Hospital",
        address=CmsAddress(city="Fayetteville", state="GA", zip="30214"),
        overall_rating=5,
        source="test",
    )
    original = HospitalProfile.create_from_cms(cms)
    restored = HospitalProfile.from_dict(original.to_dict())
    assert restored.to_dict() == original.to_dict()


def test_empty_enrichment_block_module_data() -> None:
    """empty_enrichment_block seeds typed empty data payloads."""

    identity = empty_enrichment_block("identity")
    site = empty_enrichment_block("site")
    assert identity.data["homepage_url"] is None
    assert "pages" in site.data


def test_enrichment_result_defaults_writes() -> None:
    """EnrichmentResult defaults writes to module.* when omitted."""

    result = EnrichmentResult(
        module="identity",
        profile_id="hp_1",
        status=EnrichmentStatus.VERIFIED,
        confidence=90,
        reason="test",
        decision_log={},
        data={"official_domain": "example.org"},
    )
    assert result.writes == ["identity.*"]
