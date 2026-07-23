"""Unit tests for SqliteHospitalProfileStore."""

from __future__ import annotations

from pathlib import Path

import pytest

from septr.profile.enums import EnrichmentStatus
from septr.profile.exceptions import (
    CmsImmutabilityError,
    DuplicateFacilityError,
    ProfileNotFoundError,
)
from septr.profile.models import (
    CmsAddress,
    CmsData,
    EnrichmentResult,
    HospitalProfile,
)
from septr.profile.store import SqliteHospitalProfileStore


def _make_profile(facility_id: str, name: str) -> HospitalProfile:
    return HospitalProfile.create_from_cms(
        CmsData(
            facility_id=facility_id,
            name=name,
            address=CmsAddress(city="Atlanta", state="GA"),
            phone="4045550100",
            source="test",
        )
    )


def test_create_and_get_round_trip(tmp_path: Path) -> None:
    """Profiles can be created and loaded by profile_id and facility_id."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    profile = _make_profile("100001", "Northside Hospital Atlanta")
    store.create(profile)

    loaded = store.get(profile.profile_id)
    by_facility = store.get_by_facility_id("100001")
    assert loaded.cms.name == "Northside Hospital Atlanta"
    assert by_facility.profile_id == profile.profile_id
    assert store.count() == 1


def test_duplicate_facility_rejected(tmp_path: Path) -> None:
    """Creating a second profile for the same facility_id fails."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    store.create(_make_profile("100001", "Hospital A"))
    with pytest.raises(DuplicateFacilityError):
        store.create(_make_profile("100001", "Hospital A Duplicate"))


def test_get_missing_raises(tmp_path: Path) -> None:
    """Missing profiles raise ProfileNotFoundError."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    with pytest.raises(ProfileNotFoundError):
        store.get("hp_missing")


def test_apply_enrichment_persists_identity_without_touching_cms(tmp_path: Path) -> None:
    """apply_enrichment writes identity.* and leaves cms.* unchanged."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    profile = _make_profile("100001", "Northside Hospital Atlanta")
    store.create(profile)
    cms_before = store.get(profile.profile_id).cms.to_dict()

    result = EnrichmentResult(
        module="identity",
        profile_id=profile.profile_id,
        status=EnrichmentStatus.VERIFIED,
        confidence=92,
        reason="test apply",
        decision_log={"ok": True},
        data={
            "official_domain": "northside.com",
            "homepage_url": "https://www.northside.com",
            "ownership_type": "independent",
            "health_system_name": None,
            "health_system_domain": None,
        },
    )
    updated = store.apply_enrichment(result)
    assert updated.identity.status == EnrichmentStatus.VERIFIED
    assert updated.identity.data["official_domain"] == "northside.com"
    assert store.get(profile.profile_id).cms.to_dict() == cms_before

    needs_review = store.list_by_enrichment_status("identity", EnrichmentStatus.NEEDS_REVIEW)
    verified = store.list_by_enrichment_status("identity", EnrichmentStatus.VERIFIED)
    assert needs_review == []
    assert len(verified) == 1


def test_apply_enrichment_rejects_cms_write_declaration(tmp_path: Path) -> None:
    """Store rejects enrichment results that declare cms writes."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    profile = _make_profile("100001", "Test Hospital")
    store.create(profile)
    result = EnrichmentResult(
        module="identity",
        profile_id=profile.profile_id,
        status=EnrichmentStatus.VERIFIED,
        confidence=10,
        reason="illegal",
        decision_log={},
        data={},
        writes=["cms.phone"],
    )
    with pytest.raises(CmsImmutabilityError):
        store.apply_enrichment(result)


def test_update_cms_preserves_enrichments(tmp_path: Path) -> None:
    """CMS re-ingest updates cms fields and preserves enrichment blocks."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    profile = _make_profile("100001", "Old Name")
    store.create(profile)
    store.apply_enrichment(
        EnrichmentResult(
            module="identity",
            profile_id=profile.profile_id,
            status=EnrichmentStatus.NEEDS_ENRICHMENT,
            confidence=55,
            reason="partial",
            decision_log={},
            data={"official_domain": "example.org"},
        )
    )

    refreshed = HospitalProfile.create_from_cms(
        CmsData(
            facility_id="100001",
            name="New Name",
            address=CmsAddress(city="Atlanta", state="GA"),
            phone="4045559999",
            source="reingest",
        )
    )
    merged = store.update_cms(profile.profile_id, refreshed)
    assert merged.cms.name == "New Name"
    assert merged.cms.phone == "4045559999"
    assert merged.identity.status == EnrichmentStatus.NEEDS_ENRICHMENT
    assert merged.identity.data["official_domain"] == "example.org"
