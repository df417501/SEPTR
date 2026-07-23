"""Site exploration enrichment module."""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from septr.config import load_yaml
from septr.enrichment import Eligibility, EnrichmentModule, ModuleContext
from septr.enrichment.identity.normalize import registrable_domain
from septr.profile.enums import EnrichmentStatus
from septr.profile.models import EnrichmentResult, HospitalProfile

logger = logging.getLogger(__name__)


class SiteExplorerModule(EnrichmentModule):
    """Crawl an official domain and discover important pages/subdomains."""

    name = "site"
    version = "1.0.0"

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        *,
        config_path: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        """Initialize site explorer."""

        if config is None and config_path:
            config = load_yaml(config_path)
        self.config = config or {}
        self._client = http_client

    def input_requirements(self) -> dict[str, list[str]]:
        """Require verified/usable identity domain."""

        return {"required": ["identity.data.official_domain"], "optional": ["identity.data.homepage_url"]}

    def eligibility(self, profile: HospitalProfile) -> Eligibility:
        """Block when identity is not verified; skip if site already verified with pages."""

        if profile.site.status == EnrichmentStatus.VERIFIED and profile.site.data.get("pages"):
            # Allow refresh by not hard-skipping forever; skip only when pages exist and not forced.
            if profile.site.data.get("pages"):
                return Eligibility.SKIP
        domain = profile.identity.data.get("official_domain")
        if not domain:
            return Eligibility.BLOCKED
        if profile.identity.status != EnrichmentStatus.VERIFIED:
            return Eligibility.BLOCKED
        return Eligibility.ELIGIBLE

    def run(self, profile: HospitalProfile, context: ModuleContext) -> EnrichmentResult:
        """Crawl from homepage/domain and classify important URLs."""

        cfg = {**self.config, **(context.config or {})}
        crawl_cfg = cfg.get("crawl", {})
        max_pages = int(crawl_cfg.get("max_pages", 40))
        timeout = float(crawl_cfg.get("timeout_seconds", 20))
        user_agent = str(crawl_cfg.get("user_agent", "SEPTR-SiteExplorer/1.0"))
        respect_robots = bool(crawl_cfg.get("respect_robots_txt", True))
        page_keywords: dict[str, list[str]] = dict(cfg.get("page_keywords", {}))
        subdomain_roles: dict[str, list[str]] = dict(cfg.get("subdomain_roles", {}))

        domain = str(profile.identity.data.get("official_domain"))
        homepage = profile.identity.data.get("homepage_url") or f"https://www.{domain}"
        if not str(homepage).startswith("http"):
            homepage = f"https://{homepage}"

        decision_log: dict[str, Any] = {
            "base_domain": domain,
            "start_url": homepage,
            "fetched": [],
            "skipped": [],
            "robots": {},
        }

        rp = robotparser.RobotFileParser()
        robots_url = f"https://{domain}/robots.txt"
        if respect_robots:
            try:
                with self._owned_client(timeout, user_agent) as client:
                    robots_resp = client.get(robots_url)
                    if robots_resp.status_code == 200:
                        rp.parse(robots_resp.text.splitlines())
                        decision_log["robots"] = {"url": robots_url, "loaded": True}
                    else:
                        rp = None  # type: ignore[assignment]
                        decision_log["robots"] = {"url": robots_url, "loaded": False}
            except Exception as exc:  # noqa: BLE001
                rp = None  # type: ignore[assignment]
                decision_log["robots"] = {"error": str(exc)}

        discovered_links: list[str] = []
        html_by_url: dict[str, str] = {}
        sitemap_urls: list[str] = []

        seed_urls = [homepage, f"https://{domain}", f"https://www.{domain}"]
        queue: list[str] = []
        for seed in seed_urls:
            if seed not in queue:
                queue.append(seed)

        # Try common sitemaps.
        for path in ("/sitemap.xml", "/sitemap_index.xml"):
            sm = f"https://{domain}{path}"
            body = self._fetch(sm, timeout, user_agent, rp, decision_log)
            if body and "<url" in body.lower():
                sitemap_urls.append(sm)
                for match in re.findall(r"<loc>(.*?)</loc>", body, flags=re.I):
                    queue.append(match.strip())

        seen: set[str] = set()
        while queue and len(html_by_url) < max_pages:
            url = queue.pop(0)
            if url in seen:
                continue
            seen.add(url)
            if registrable_domain(url) not in {domain, registrable_domain("https://" + domain)}:
                decision_log["skipped"].append({"url": url, "reason": "external_domain"})
                continue
            if rp is not None and hasattr(rp, "can_fetch") and not rp.can_fetch(user_agent, url):
                decision_log["skipped"].append({"url": url, "reason": "robots_disallow"})
                continue
            body = self._fetch(url, timeout, user_agent, rp, decision_log)
            if body is None:
                continue
            html_by_url[url] = body
            for link in _extract_links(url, body):
                discovered_links.append(link)
                if link not in seen and registrable_domain(link) == domain:
                    queue.append(link)

        pages = _classify_pages(html_by_url, page_keywords, homepage=homepage)
        subdomains = _discover_subdomains(discovered_links + list(html_by_url.keys()), domain, subdomain_roles)

        confidence = 40
        if pages.get("homepage"):
            confidence += 20
        if pages.get("leadership") or pages.get("about"):
            confidence += 15
        if pages.get("contact"):
            confidence += 10
        if sitemap_urls:
            confidence += 5
        confidence = min(100, confidence)

        status = EnrichmentStatus.VERIFIED if confidence >= 60 else EnrichmentStatus.NEEDS_ENRICHMENT
        if not html_by_url:
            status = EnrichmentStatus.NEEDS_REVIEW
            confidence = 0

        data = {
            "base_domain": domain,
            "pages": pages,
            "subdomains": subdomains,
            "sitemap_urls": sitemap_urls,
        }
        reason = (
            f"Site exploration complete: {len(html_by_url)} pages fetched, "
            f"{sum(1 for v in pages.values() if v)} classified URLs"
        )
        decision_log["classified_pages"] = pages
        decision_log["subdomains"] = subdomains

        return EnrichmentResult(
            module=self.name,
            profile_id=profile.profile_id,
            status=status,
            confidence=confidence,
            reason=reason,
            decision_log=decision_log,
            data=data,
            candidates=[{"url": u} for u in list(html_by_url.keys())[:20]],
            writes=["site.*"],
        )

    def _http(self, timeout: float, user_agent: str) -> httpx.Client:
        if self._client is not None:
            return self._client
        return httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": user_agent})

    def _owned_client(self, timeout: float, user_agent: str):
        """Yield an HTTP client without closing an injected client."""

        from contextlib import contextmanager

        @contextmanager
        def _cm():
            if self._client is not None:
                yield self._client
            else:
                with httpx.Client(
                    timeout=timeout, follow_redirects=True, headers={"User-Agent": user_agent}
                ) as client:
                    yield client

        return _cm()

    def _fetch(
        self,
        url: str,
        timeout: float,
        user_agent: str,
        rp,
        decision_log: dict[str, Any],
    ) -> str | None:
        try:
            with self._owned_client(timeout, user_agent) as client:
                response = client.get(url)
                decision_log["fetched"].append({"url": url, "status": response.status_code})
                if response.status_code >= 400:
                    return None
                content_type = response.headers.get("content-type", "")
                if "html" not in content_type and "xml" not in content_type and not url.endswith(".xml"):
                    return None
                return response.text
        except Exception as exc:  # noqa: BLE001
            decision_log["fetched"].append({"url": url, "error": str(exc)})
            logger.debug("Fetch failed url=%s error=%s", url, exc)
            return None


def _extract_links(base_url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    links: list[str] = []
    for tag in soup.find_all("a", href=True):
        href = tag.get("href", "").strip()
        if not href or href.startswith("#") or href.startswith("mailto:") or href.startswith("tel:"):
            continue
        absolute = urljoin(base_url, href)
        if absolute.startswith("http"):
            links.append(absolute.split("#")[0])
    return links


def _classify_pages(
    html_by_url: dict[str, str],
    page_keywords: dict[str, list[str]],
    *,
    homepage: str,
) -> dict[str, str | None]:
    pages: dict[str, str | None] = {key: None for key in page_keywords}
    pages["homepage"] = homepage
    for url in html_by_url:
        path = (urlparse(url).path or "/").lower()
        for role, keywords in page_keywords.items():
            if pages.get(role):
                continue
            if any(keyword in path for keyword in keywords):
                pages[role] = url
    # Fallbacks from link text in homepage HTML.
    home_html = html_by_url.get(homepage) or next(iter(html_by_url.values()), "")
    if home_html:
        soup = BeautifulSoup(home_html, "lxml")
        for tag in soup.find_all("a", href=True):
            text = " ".join(tag.get_text(" ").split()).lower()
            href = urljoin(homepage, tag["href"])
            for role, keywords in page_keywords.items():
                if pages.get(role):
                    continue
                if any(keyword.replace("-", " ") in text or keyword in text for keyword in keywords):
                    pages[role] = href
    return pages


def _discover_subdomains(
    urls: list[str],
    base_domain: str,
    role_map: dict[str, list[str]],
) -> list[dict[str, str | None]]:
    found: dict[str, dict[str, str | None]] = {}
    for url in urls:
        host = urlparse(url).hostname or ""
        if host.endswith(base_domain) and host != base_domain and host != f"www.{base_domain}":
            role = None
            label = host[: -(len(base_domain) + 1)]
            for role_name, keywords in role_map.items():
                if any(k in label for k in keywords):
                    role = role_name
                    break
            found[host] = {"host": host, "role": role, "url": f"https://{host}"}
    return list(found.values())
