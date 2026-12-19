"""Normalisation helpers used to keep product data consistent.

Kept free of database code so migrations and tests can import them.
"""
import hashlib
from urllib.parse import urlsplit, urlunsplit

# Marketplaces where the product identity is in the PATH, and the query
# string only carries tracking / affiliate parameters (sp_atk, xptdk, utm_*).
# For these hosts the query is dropped before comparing URLs.
PATH_IDENTIFIED_HOSTS = (
    "shopee.co.id",
    "shopee.com",
    "tiktok.com",
    "tokopedia.com",
)


def normalize_category(value: str | None) -> str | None:
    """'  home   decor ' -> 'home decor'. Casing is decided by the service."""
    if value is None:
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _is_path_identified(host: str) -> bool:
    return any(host == h or host.endswith("." + h) for h in PATH_IDENTIFIED_HOSTS)


def normalize_product_url(url: str | None) -> str | None:
    """Canonical form used ONLY for duplicate detection (the original URL is
    stored unchanged).

    - scheme ignored (http == https), host lower-cased, leading "www." / "m."
      removed
    - fragment (#...) removed, trailing "/" removed
    - query removed for known marketplaces (tracking params), kept otherwise
    """
    if not url or not url.strip():
        return None
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    for prefix in ("www.", "m."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    path = parts.path.rstrip("/") or ""
    query = "" if _is_path_identified(host) else parts.query
    return urlunsplit(("", host, path, query, ""))


def product_url_hash(url: str | None) -> str | None:
    normalized = normalize_product_url(url)
    if normalized is None:
        return None
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
