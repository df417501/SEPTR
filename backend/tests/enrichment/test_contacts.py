"""Tests for sepsis-priority contacts, filters, export, and merge behavior."""

from __future__ import annotations

from pathlib import Path

import httpx

from septr.config import load_yaml
from septr.enrichment import ModuleContext
from septr.enrichment.contacts import ContactDiscoveryModule, merge_contacts
from septr.export import export_csv, iter_contact_rows
from septr.filters import HospitalFilterService
from septr.profile.enums import EnrichmentStatus, RoleCategory
from septr.profile.models import (
    CmsAddress,
    CmsData,
    EnrichmentBlock,
    HospitalProfile,
    PersonContact,
)
from septr.profile.store import SqliteHospitalProfileStore


def test_merge_contacts_appends_and_preserves_emails() -> None:
    existing = [
        PersonContact(
            person_id="1",
            full_name="Alex Morgan",
            title="Sepsis Coordinator",
            emails=["alex@hospital.org"],
            priority=1,
            role_category=RoleCategory.QUALITY,
        )
    ]
    discovered = [
        PersonContact(
            person_id="2",
            full_name="Alex Morgan",
            title="Sepsis Coordinator",
            emails=["a.morgan@hospital.org"],
            priority=1,
            role_category=RoleCategory.QUALITY,
        ),
        PersonContact(
            person_id="3",
            full_name="Sam Rivera",
            title="Quality Director",
            emails=["quality@hospital.org"],
            priority=2,
            role_category=RoleCategory.QUALITY,
        ),
    ]
    merged = merge_contacts(existing, discovered)
    assert len(merged) == 2
    alex = next(p for p in merged if p.full_name == "Alex Morgan")
    assert set(alex.all_emails()) == {"alex@hospital.org", "a.morgan@hospital.org"}


def test_contact_module_priority_extraction() -> None:
    html = """
    <html><body>
    Casey Nguyen, Sepsis Coordinator
    casey@example.org
    Riley Quinn - Quality Director
    </body></html>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=html, headers={"content-type": "text/html"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    cfg = load_yaml(Path(__file__).resolve().parents[2] / "config" / "contacts.yaml")
    module = ContactDiscoveryModule(cfg, http_client=client)
    profile = HospitalProfile.create_from_cms(
        CmsData(facility_id="1", name="Test", address=CmsAddress(city="Atlanta", state="GA"), source="t")
    )
    profile.identity = EnrichmentBlock(
        status=EnrichmentStatus.VERIFIED,
        data={"official_domain": "example.org", "homepage_url": "https://www.example.org"},
    )
    profile.site = EnrichmentBlock(
        status=EnrichmentStatus.VERIFIED,
        data={"pages": {"leadership": "https://example.org/leadership"}, "base_domain": "example.org"},
    )
    result = module.run(profile, ModuleContext())
    people = result.data["people"]
    assert any(p.get("title") == "Sepsis Coordinator" and p.get("priority") == 1 for p in people)
    assert "grouped_by_role" in result.data


def test_filter_sep1_and_export_rows(tmp_path) -> None:
    store = SqliteHospitalProfileStore(tmp_path / "p.sqlite")
    low = HospitalProfile.create_from_cms(
        CmsData(
            facility_id="1",
            name="Low SEP",
            address=CmsAddress(city="A", state="GA"),
            source="t",
            raw={"sep1": "40"},
        )
    )
    high = HospitalProfile.create_from_cms(
        CmsData(
            facility_id="2",
            name="High SEP",
            address=CmsAddress(city="B", state="GA"),
            source="t",
            raw={"sep1": "95"},
        )
    )
    low.identity = EnrichmentBlock(
        status=EnrichmentStatus.VERIFIED,
        data={"official_domain": "low.org", "homepage_url": "https://low.org"},
    )
    low.contacts = EnrichmentBlock(
        status=EnrichmentStatus.VERIFIED,
        data={
            "people": [
                {
                    "person_id": "p1",
                    "full_name": "Pat Lee",
                    "title": "Sepsis Coordinator",
                    "department": "Sepsis",
                    "priority": 1,
                    "emails": ["pat@low.org", "p.lee@low.org"],
                    "confidence": 90,
                    "status": "verified",
                }
            ]
        },
    )
    store.create(low)
    store.create(high)

    filters = HospitalFilterService(
        {
            "enabled": True,
            "rules": {
                "sep1": {
                    "enabled": True,
                    "column_names": ["sep1"],
                    "max_score": 80,
                    "min_score": None,
                    "include_when_missing": False,
                },
                "states": {"enabled": False},
                "hospital_types": {"enabled": False},
                "overall_rating": {"enabled": False},
                "facility_ids": {"enabled": False},
            },
        }
    )
    selected = filters.select(list(store.iter_profiles()))
    assert [p.cms.facility_id for p in selected] == ["1"]

    rows = iter_contact_rows(selected)
    # Two emails => two rows for same person
    assert len(rows) == 2
    assert all(row["Hospital Name"] == "Low SEP" for row in rows)
    csv_bytes = export_csv(selected)
    assert b"Sepsis Coordinator" in csv_bytes
    assert b"pat@low.org" in csv_bytes
