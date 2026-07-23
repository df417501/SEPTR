#!/usr/bin/env python3
"""Bootstrap a local MVP database with sample hospitals and enrichment.

Uses mock identity search fixtures so a clean install works offline.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from septr.config import DEFAULT_CONFIG_DIR, load_yaml
from septr.enrichment import ModuleContext
from septr.enrichment.contacts import ContactDiscoveryModule
from septr.enrichment.identity import IdentityModule
from septr.enrichment.identity.search import MockSearchClient, SearchResult
from septr.enrichment.outreach import OutreachModule
from septr.enrichment.site import SiteExplorerModule
from septr.profile.enums import EnrichmentStatus
from septr.profile.ingest import CmsIngestService, configure_logging
from septr.profile.models import EnrichmentResult
from septr.profile.store import SqliteHospitalProfileStore
from septr.runner import ModuleRunner

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = ROOT / "mock-data" / "cms" / "hospitals_sample.csv"
DEFAULT_DB = ROOT / "data" / "hospital_profiles.sqlite"


def build_mock_identity() -> IdentityModule:
    """Identity module with offline fixtures for sample hospitals."""

    cfg = load_yaml(DEFAULT_CONFIG_DIR / "identity.yaml")
    fixtures = {
        "northside": [
            SearchResult("Northside Hospital Wikipedia", "https://en.wikipedia.org/wiki/Northside", rank=1),
            SearchResult(
                "Northside Hospital Atlanta Official",
                "https://www.northside.com/",
                snippet="Northside Hospital Atlanta GA quality care",
                rank=2,
            ),
        ],
        "piedmont": [
            SearchResult(
                "Piedmont Fayette Hospital",
                "https://www.piedmont.org/locations/piedmont-fayette",
                snippet="Piedmont Fayette Hospital Fayetteville GA",
                rank=1,
            ),
            SearchResult("Piedmont Fayette Healthgrades", "https://www.healthgrades.com/piedmont", rank=2),
        ],
        "example county": [
            SearchResult(
                "Example County Medical Center",
                "https://www.examplecountymed.org/",
                snippet="Example County Medical Center Austin TX",
                rank=1,
            ),
        ],
    }
    return IdentityModule(cfg, search_client=MockSearchClient(fixtures))


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap SEPTR MVP sample data")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--csv", type=Path, default=SAMPLE_CSV)
    parser.add_argument("--skip-site-contacts", action="store_true", help="Skip live site/contact crawl")
    args = parser.parse_args()
    configure_logging(logging.INFO)

    store = SqliteHospitalProfileStore(args.db)
    ingest = CmsIngestService(store)
    report = ingest.ingest_csv(args.csv, source=args.csv.name)
    print("ingest:", report.to_dict())

    identity = build_mock_identity()
    outreach = OutreachModule(load_yaml(DEFAULT_CONFIG_DIR / "outreach.yaml"))
    modules = {"identity": identity, "outreach": outreach}
    if not args.skip_site_contacts:
        modules["site"] = SiteExplorerModule(load_yaml(DEFAULT_CONFIG_DIR / "site.yaml"))
        modules["contacts"] = ContactDiscoveryModule(load_yaml(DEFAULT_CONFIG_DIR / "contacts.yaml"))

    runner = ModuleRunner(store, modules=modules)
    for profile_id in store.list_profile_ids():
        runner.run_module(profile_id, "identity", ModuleContext())
        if args.skip_site_contacts:
            _seed_offline_site_and_contacts(store, profile_id)
        else:
            try:
                runner.run_module(profile_id, "site", ModuleContext())
                runner.run_module(profile_id, "contacts", ModuleContext())
            except Exception as exc:  # noqa: BLE001
                logging.warning("site/contacts failed for %s: %s", profile_id, exc)
                _seed_offline_site_and_contacts(store, profile_id)
        runner.run_module(profile_id, "outreach", ModuleContext())

    print(f"bootstrapped profiles={store.count()} db={args.db}")
    return 0


def _seed_offline_site_and_contacts(store: SqliteHospitalProfileStore, profile_id: str) -> None:
    """Apply deterministic site/contact enrichment without network access."""

    profile = store.get(profile_id)
    domain = (profile.identity.data or {}).get("official_domain") or "example.org"
    homepage = (profile.identity.data or {}).get("homepage_url") or f"https://www.{domain}"
    site_data = {
        "base_domain": domain,
        "pages": {
            "homepage": homepage,
            "leadership": f"https://www.{domain}/about/leadership",
            "about": f"https://www.{domain}/about",
            "quality": f"https://www.{domain}/about/quality",
            "contact": f"https://www.{domain}/contact",
            "careers": f"https://www.{domain}/careers",
            "foundation": f"https://www.{domain}/foundation",
        },
        "subdomains": [{"host": f"careers.{domain}", "role": "careers", "url": f"https://careers.{domain}"}],
        "sitemap_urls": [f"https://www.{domain}/sitemap.xml"],
    }
    store.apply_enrichment(
        EnrichmentResult(
            module="site",
            profile_id=profile_id,
            status=EnrichmentStatus.VERIFIED,
            confidence=85,
            reason="Offline bootstrap site map seed",
            decision_log={"source": "bootstrap_offline"},
            data=site_data,
            writes=["site.*"],
        )
    )
    contacts_data = {
        "people": [
            {
                "person_id": f"p_{profile_id}_sepsis",
                "full_name": "Casey Nguyen",
                "title": "Sepsis Coordinator",
                "role_category": "quality",
                "department": "Sepsis",
                "priority": 1,
                "email": f"sepsis@{domain}",
                "emails": [f"sepsis@{domain}", f"sepsis.coordinator@{domain}"],
                "phone": "404-555-0110",
                "source_url": site_data["pages"]["quality"],
                "confidence": 92,
                "status": "verified",
            },
            {
                "person_id": f"p_{profile_id}_ceo",
                "full_name": "Alex Morgan",
                "title": "Chief Executive Officer",
                "role_category": "leadership",
                "department": "Executive & Administration",
                "priority": 4,
                "email": f"ceo@{domain}",
                "emails": [f"ceo@{domain}"],
                "phone": "404-555-0100",
                "source_url": site_data["pages"]["leadership"],
                "confidence": 90,
                "status": "verified",
            },
            {
                "person_id": f"p_{profile_id}_cmo",
                "full_name": "Jordan Lee",
                "title": "Chief Medical Officer",
                "role_category": "leadership",
                "department": "Executive Clinical Leadership",
                "priority": 3,
                "email": f"cmo@{domain}",
                "emails": [f"cmo@{domain}"],
                "phone": None,
                "source_url": site_data["pages"]["leadership"],
                "confidence": 85,
                "status": "inferred",
            },
            {
                "person_id": f"p_{profile_id}_quality",
                "full_name": "Sam Rivera",
                "title": "Quality Director",
                "role_category": "quality",
                "department": "Quality & Infection Prevention",
                "priority": 2,
                "email": f"quality@{domain}",
                "emails": [f"quality@{domain}"],
                "phone": "404-555-0140",
                "source_url": site_data["pages"]["quality"],
                "confidence": 80,
                "status": "inferred",
            },
        ]
    }
    store.apply_enrichment(
        EnrichmentResult(
            module="contacts",
            profile_id=profile_id,
            status=EnrichmentStatus.VERIFIED,
            confidence=85,
            reason="Offline bootstrap contact seed",
            decision_log={"source": "bootstrap_offline"},
            data=contacts_data,
            writes=["contacts.*"],
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
