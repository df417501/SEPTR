"""Unit tests for RuleGuard write enforcement."""

from __future__ import annotations

import pytest

from septr.profile.enums import EnrichmentStatus
from septr.profile.exceptions import CmsImmutabilityError, WriteScopeError
from septr.profile.guard import RuleGuard
from septr.profile.models import (
    CmsAddress,
    CmsData,
    EnrichmentResult,
    HospitalProfile,
    Signal,
)


def _profile() -> HospitalProfile:
    return HospitalProfile.create_from_cms(
        CmsData(
            facility_id="100001",
            name="Test Hospital",
            address=CmsAddress(city="Atlanta", state="GA"),
            source="test",
        )
    )


def test_validate_rejects_cms_write_path() -> None:
    """Declaring a cms.* write path is rejected."""

    guard = RuleGuard()
    result = EnrichmentResult(
        module="identity",
        profile_id="hp_100001",
        status=EnrichmentStatus.VERIFIED,
        confidence=80,
        reason="bad",
        decision_log={},
        data={},
        writes=["cms.name"],
    )
    with pytest.raises(CmsImmutabilityError):
        guard.validate_enrichment_result(result)


def test_validate_rejects_sibling_module_write() -> None:
    """A module cannot declare writes into a sibling namespace."""

    guard = RuleGuard()
    result = EnrichmentResult(
        module="identity",
        profile_id="hp_100001",
        status=EnrichmentStatus.VERIFIED,
        confidence=80,
        reason="bad",
        decision_log={},
        data={},
        writes=["site.*"],
    )
    with pytest.raises(WriteScopeError):
        guard.validate_enrichment_result(result)


def test_apply_result_updates_only_target_module() -> None:
    """apply_result replaces only the target enrichment block."""

    guard = RuleGuard()
    profile = _profile()
    result = EnrichmentResult(
        module="identity",
        profile_id=profile.profile_id,
        status=EnrichmentStatus.VERIFIED,
        confidence=95,
        reason="domain match",
        decision_log={"stages": ["filter", "score"]},
        data={
            "official_domain": "northside.com",
            "homepage_url": "https://www.northside.com",
            "ownership_type": "independent",
            "health_system_name": None,
            "health_system_domain": None,
        },
        writes=["identity.*"],
        signals=[
            Signal(
                from_module="identity",
                to_module="site",
                type="domain_ready",
                payload={"domain": "northside.com"},
            )
        ],
    )

    updated = guard.apply_result(profile, result)
    assert updated.identity.status == EnrichmentStatus.VERIFIED
    assert updated.identity.data["official_domain"] == "northside.com"
    assert updated.site.status == EnrichmentStatus.NOT_STARTED
    assert updated.cms.to_dict() == profile.cms.to_dict()
    assert len(updated.signals) == 1


def test_apply_result_profile_id_mismatch() -> None:
    """EnrichmentResult must target the profile being updated."""

    guard = RuleGuard()
    profile = _profile()
    result = EnrichmentResult(
        module="identity",
        profile_id="hp_other",
        status=EnrichmentStatus.NEEDS_REVIEW,
        confidence=0,
        reason="mismatch",
        decision_log={},
        data={},
    )
    with pytest.raises(ValueError):
        guard.apply_result(profile, result)
