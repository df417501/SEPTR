"""URL normalization helpers for identity candidates."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "gclid",
    "fbclid",
    "mc_cid",
    "mc_eid",
}


def normalize_url(url: str) -> str:
    """Normalize a URL for comparison and storage.

    - Prefer https
    - Lowercase host
    - Strip www.
    - Remove tracking query params
    - Drop fragments
    """

    raw = url.strip()
    if not raw:
        return raw
    if raw.startswith("//"):
        raw = "https:" + raw
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower() if parsed.scheme else "https"
    if scheme not in {"http", "https"}:
        return raw
    scheme = "https"
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    query_items = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if key.lower() not in TRACKING_PARAMS
    ]
    query = urlencode(query_items)
    netloc = host
    if parsed.port and parsed.port not in {80, 443}:
        netloc = f"{host}:{parsed.port}"
    return urlunparse((scheme, netloc, path, "", query, ""))


def registrable_domain(url_or_host: str) -> str:
    """Best-effort registrable domain extraction (not a full PSL implementation)."""

    value = url_or_host.strip()
    if "://" in value:
        host = urlparse(value).hostname or ""
    else:
        host = value
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    parts = [part for part in host.split(".") if part]
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return host
