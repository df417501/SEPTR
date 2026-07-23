"""Contact discovery tests with mocked HTML pages."""

from __future__ import annotations

import httpx

from septr.enrichment import ModuleContext
from septr.enrichment.contacts import ContactDiscoveryModule
from septr.profile.enums import EnrichmentStatus
from septr.profile.models import CmsAddress, CmsData, EnrichmentBlock, HospitalProfile

HTML = """
<html><body>
Jane Doe, Chief Executive Officer
jane.doe@example.org
Phone: 404-555-1212
John Smith - Chief Medical Officer
</body></html>
"""


def test_contact_extraction() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=HTML, headers={"content-type": "text/html"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    module = ContactDiscoveryModule(
        {
            "roles": [
                {
                    "category": "leadership",
                    "titles": ["Chief Executive Officer", "CEO", "Chief Medical Officer", "CMO"],
                },
            ],
            "extraction": {"min_confidence": 40},
        },
        http_client=client,
    )
    profile = HospitalProfile.create_from_cms(
        CmsData(facility_id="1", name="Test", address=CmsAddress(city="Atlanta", state="GA"), source="t")
    )
    profile.site = EnrichmentBlock(
        status=EnrichmentStatus.VERIFIED,
        data={"pages": {"leadership": "https://example.org/leadership"}, "base_domain": "example.org"},
    )
    result = module.run(profile, ModuleContext())
    people = result.data["people"]
    assert result.status in {EnrichmentStatus.VERIFIED, EnrichmentStatus.NEEDS_ENRICHMENT}
    assert any("Chief Executive Officer" in (p.get("title") or "") for p in people)
