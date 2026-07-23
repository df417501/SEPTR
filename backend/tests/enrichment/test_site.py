"""Site explorer tests with mocked HTTP."""

from __future__ import annotations

import httpx

from septr.enrichment import ModuleContext
from septr.enrichment.site import SiteExplorerModule
from septr.profile.enums import EnrichmentStatus
from septr.profile.models import CmsAddress, CmsData, EnrichmentBlock, HospitalProfile


HOME_HTML = """
<html><body>
<a href="/about/leadership">Leadership</a>
<a href="/about-us">About Us</a>
<a href="/contact-us">Contact</a>
<a href="/careers">Careers</a>
<a href="/quality">Quality</a>
</body></html>
"""

LEADERSHIP_HTML = "<html><body><h1>Leadership</h1></body></html>"


def test_site_explorer_classifies_pages() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("robots.txt"):
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if "sitemap" in url:
            return httpx.Response(404, text="missing")
        if "leadership" in url:
            return httpx.Response(200, text=LEADERSHIP_HTML, headers={"content-type": "text/html"})
        return httpx.Response(200, text=HOME_HTML, headers={"content-type": "text/html"})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport, follow_redirects=True)
    module = SiteExplorerModule(
        {
            "crawl": {"max_pages": 10, "respect_robots_txt": True, "timeout_seconds": 5},
            "page_keywords": {
                "homepage": ["home"],
                "about": ["about"],
                "leadership": ["leadership"],
                "contact": ["contact"],
                "careers": ["careers"],
                "quality": ["quality"],
            },
            "subdomain_roles": {},
        },
        http_client=client,
    )
    profile = HospitalProfile.create_from_cms(
        CmsData(facility_id="1", name="Test", address=CmsAddress(city="X", state="GA"), source="t")
    )
    profile.identity = EnrichmentBlock(
        status=EnrichmentStatus.VERIFIED,
        confidence=90,
        data={"official_domain": "example.org", "homepage_url": "https://www.example.org"},
    )
    result = module.run(profile, ModuleContext())
    assert result.status in {EnrichmentStatus.VERIFIED, EnrichmentStatus.NEEDS_ENRICHMENT}
    assert result.data["pages"]["leadership"]
    assert result.data["base_domain"] == "example.org"
