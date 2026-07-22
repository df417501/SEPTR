"""Unit tests for CmsIngestService."""

from __future__ import annotations

from pathlib import Path

import pytest

from septr.profile.enums import EnrichmentStatus
from septr.profile.exceptions import IngestError
from septr.profile.ingest import CmsIngestService
from septr.profile.models import EnrichmentResult
from septr.profile.store import SqliteHospitalProfileStore

SAMPLE_CSV = (
    Path(__file__).resolve().parents[3] / "mock-data" / "cms" / "hospitals_sample.csv"
)


def test_ingest_sample_csv_creates_profiles(tmp_path: Path) -> None:
    """Sample CMS CSV creates one profile per hospital with empty enrichments."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    service = CmsIngestService(store)
    report = service.ingest_csv(SAMPLE_CSV, source="hospitals_sample.csv")

    assert report.created == 3
    assert report.updated == 0
    assert report.errors == []
    assert store.count() == 3

    profile = store.get_by_facility_id("100002")
    assert profile.cms.name == "Piedmont Fayette Hospital"
    assert profile.cms.address.city == "Fayetteville"
    assert profile.cms.raw["facility_id"] == "100002"
    assert profile.identity.status == EnrichmentStatus.NOT_STARTED
    assert profile.schema_version == "1.0"


def test_reingest_updates_cms_preserves_identity(tmp_path: Path) -> None:
    """Re-ingest refreshes CMS data and keeps enrichment namespaces."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    service = CmsIngestService(store)
    service.ingest_csv(SAMPLE_CSV)

    profile = store.get_by_facility_id("100001")
    store.apply_enrichment(
        EnrichmentResult(
            module="identity",
            profile_id=profile.profile_id,
            status=EnrichmentStatus.VERIFIED,
            confidence=90,
            reason="seeded for reingest test",
            decision_log={},
            data={"official_domain": "northside.com"},
        )
    )

    # Second ingest with same file should update CMS timestamps/source and preserve identity.
    report = service.ingest_csv(SAMPLE_CSV, source="hospitals_sample.csv#2")
    assert report.created == 0
    assert report.updated == 3

    reloaded = store.get_by_facility_id("100001")
    assert reloaded.cms.source == "hospitals_sample.csv#2"
    assert reloaded.identity.status == EnrichmentStatus.VERIFIED
    assert reloaded.identity.data["official_domain"] == "northside.com"


def test_ingest_missing_file_raises(tmp_path: Path) -> None:
    """Missing CSV path raises IngestError."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    service = CmsIngestService(store)
    with pytest.raises(IngestError):
        service.ingest_csv(tmp_path / "missing.csv")


def test_skip_existing(tmp_path: Path) -> None:
    """skip/update_existing=False leaves existing profiles untouched."""

    store = SqliteHospitalProfileStore(tmp_path / "profiles.sqlite")
    service = CmsIngestService(store)
    service.ingest_csv(SAMPLE_CSV)
    report = service.ingest_csv(SAMPLE_CSV, update_existing=False)
    assert report.created == 0
    assert report.updated == 0
    assert report.skipped == 3
