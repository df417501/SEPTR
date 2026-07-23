"""Identity module unit tests with mock search fixtures."""

from __future__ import annotations

from pathlib import Path

from septr.config import load_yaml
from septr.enrichment import ModuleContext
from septr.enrichment.identity import IdentityModule
from septr.enrichment.identity.search import MockSearchClient, SearchResult
from septr.profile.enums import EnrichmentStatus
from septr.profile.models import CmsAddress, CmsData, HospitalProfile
from septr.profile.store import SqliteHospitalProfileStore
from septr.runner import ModuleRunner

CONFIG = load_yaml(Path(__file__).resolve().parents[2] / "config" / "identity.yaml")


def _profile() -> HospitalProfile:
    return HospitalProfile.create_from_cms(
        CmsData(
            facility_id="100001",
            name="Northside Hospital Atlanta",
            address=CmsAddress(city="Atlanta", state="GA"),
            source="test",
        )
    )


def test_identity_filters_bad_domains_and_verifies_official() -> None:
    fixtures = {
        "northside": [
            SearchResult("Northside Hospital - Wikipedia", "https://en.wikipedia.org/wiki/Northside", rank=1),
            SearchResult("Northside Hospital", "https://healthgrades.com/hospital/northside", rank=2),
            SearchResult(
                "Northside Hospital Atlanta | Official Site",
                "https://www.northside.com/",
                snippet="Atlanta GA hospital quality and leadership",
                rank=3,
            ),
        ]
    }
    module = IdentityModule(CONFIG, search_client=MockSearchClient(fixtures))
    result = module.run(_profile(), ModuleContext())
    assert result.status == EnrichmentStatus.VERIFIED
    assert result.data["official_domain"] == "northside.com"
    assert result.confidence and result.confidence >= 75
    assert result.decision_log is not None


def test_identity_system_domain_can_verify_or_enrich() -> None:
    fixtures = {
        "piedmont": [
            SearchResult("Piedmont Fayette Hospital", "https://www.piedmont.org/locations/piedmont-fayette", snippet="Piedmont Fayette Hospital in Fayetteville GA", rank=1),
            SearchResult("Piedmont Fayette - US News", "https://health.usnews.com/piedmont-fayette", rank=2),
        ]
    }
    cfg = dict(CONFIG)
    module = IdentityModule(cfg, search_client=MockSearchClient(fixtures))
    profile = HospitalProfile.create_from_cms(
        CmsData(
            facility_id="100002",
            name="Piedmont Fayette Hospital",
            address=CmsAddress(city="Fayetteville", state="GA"),
            source="test",
        )
    )
    result = module.run(profile, ModuleContext())
    assert result.status in {EnrichmentStatus.VERIFIED, EnrichmentStatus.NEEDS_ENRICHMENT}
    assert result.data.get("official_domain") == "piedmont.org"


def test_runner_persists_identity(tmp_path) -> None:
    store = SqliteHospitalProfileStore(tmp_path / "db.sqlite")
    profile = _profile()
    store.create(profile)
    fixtures = {
        "northside": [
            SearchResult("Northside", "https://www.northside.com/", snippet="Northside Hospital Atlanta GA", rank=1),
        ]
    }
    module = IdentityModule(CONFIG, search_client=MockSearchClient(fixtures))
    runner = ModuleRunner(store, modules={"identity": module})
    updated = runner.run_module(profile.profile_id, "identity")
    assert updated.identity.data["official_domain"] == "northside.com"
