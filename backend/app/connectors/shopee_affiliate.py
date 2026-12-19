"""Official Shopee Affiliate Open API connector (GraphQL productOfferV2).

Authentication follows Shopee Affiliate Open API documentation:
  Authorization: SHA256 Credential={AppId}, Timestamp={Timestamp}, Signature={SHA256(AppId + Timestamp + Payload + Secret)}

Credentials are read strictly from backend/.env via `app.config.settings`.
"""
from decimal import Decimal
import hashlib
import json
import time
from typing import Callable
import urllib.request

from app.config import settings
from app.connectors.base import (
    ConnectorInfo,
    MarketplaceConnector,
    NormalizedOffer,
    RateLimiter,
    retry_with_backoff,
)

PRODUCT_OFFER_QUERY = """
query ProductOffer($keyword: String, $limit: Int, $page: Int) {
  productOfferV2(keyword: $keyword, limit: $limit, page: $page) {
    nodes {
      itemId
      productName
      commissionRate
      priceMin
      priceMax
      ratingStar
      sales
      imageUrl
      productLink
      offerLink
    }
  }
}
"""


def build_shopee_auth_header(
    app_id: str, secret: str, payload: str, timestamp: int | None = None
) -> tuple[str, int]:
    ts = int(time.time()) if timestamp is None else int(timestamp)
    raw = f"{app_id}{ts}{payload}{secret}".encode("utf-8")
    signature = hashlib.sha256(raw).hexdigest()
    header = f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={signature}"
    return header, ts


def _to_decimal(val) -> Decimal | None:
    if val is None or val == "":
        return None
    return Decimal(str(val))


def parse_shopee_offers(response_json: dict) -> list[NormalizedOffer]:
    """Map official Shopee GraphQL productOfferV2 nodes into NormalizedOffer."""
    nodes = (
        response_json.get("data", {})
        .get("productOfferV2", {})
        .get("nodes", [])
    )
    offers: list[NormalizedOffer] = []
    for node in nodes:
        item_id = node.get("itemId")
        name = (node.get("productName") or "").strip()
        if not item_id or not name:
            continue
        # Shopee returns commissionRate as a decimal fraction (e.g. 0.085 = 8.5%)
        # or percentage depending on version; normalize values <= 1 as percentage.
        raw_comm = _to_decimal(node.get("commissionRate"))
        if raw_comm is not None and raw_comm <= Decimal("1"):
            raw_comm = (raw_comm * Decimal("100")).quantize(Decimal("0.0001"))

        offers.append(
            NormalizedOffer(
                external_id=str(item_id),
                product_name=name,
                product_url=node.get("productLink") or node.get("offerLink"),
                image_url=node.get("imageUrl"),
                current_price=_to_decimal(node.get("priceMin") or node.get("priceMax")),
                commission_rate=raw_comm,
                rating=_to_decimal(node.get("ratingStar")),
                total_sold=int(node["sales"]) if node.get("sales") is not None else None,
                data_source="shopee_api",
            )
        )
    return offers


class ShopeeAffiliateConnector(MarketplaceConnector):
    platform_key = "shopee"
    platform_name = "Shopee"
    connector_name = "shopee_affiliate_open_api"

    def __init__(self, rate_limiter: RateLimiter | None = None):
        self.rate_limiter = rate_limiter or RateLimiter(min_interval_seconds=1.0)

    def status(self) -> ConnectorInfo:
        missing = []
        if not settings.SHOPEE_AFFILIATE_APP_ID:
            missing.append("SHOPEE_AFFILIATE_APP_ID")
        if not settings.SHOPEE_AFFILIATE_SECRET:
            missing.append("SHOPEE_AFFILIATE_SECRET")
        return ConnectorInfo(
            platform_key=self.platform_key,
            platform_name=self.platform_name,
            connector_name=self.connector_name,
            configured=len(missing) == 0,
            missing_env_vars=missing,
            official_docs_url="https://affiliate.shopee.co.id/",
            required_scopes=["productOfferV2", "conversionReport"],
            notes=(
                "Membutuhkan persetujuan Shopee Affiliate Open API (App ID & Secret). "
                "Simpan kredensial hanya di backend/.env, jangan di kode atau Git."
            ),
        )

    def _default_transport(self, url: str, headers: dict, payload: str) -> dict:
        req = urllib.request.Request(
            url,
            data=payload.encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def fetch_offers(
        self,
        *,
        keyword: str | None = None,
        limit: int = 20,
        transport: Callable | None = None,
    ) -> list[NormalizedOffer]:
        info = self.status()
        if not info.configured:
            raise RuntimeError(
                f"Shopee connector not configured. Set {', '.join(info.missing_env_vars)} in backend/.env."
            )

        payload = json.dumps(
            {
                "query": PRODUCT_OFFER_QUERY,
                "variables": {
                    "keyword": keyword or "",
                    "limit": min(max(1, limit), 50),
                    "page": 1,
                },
            },
            separators=(",", ":"),
        )
        auth_header, _ = build_shopee_auth_header(
            settings.SHOPEE_AFFILIATE_APP_ID or "",
            settings.SHOPEE_AFFILIATE_SECRET or "",
            payload,
        )
        headers = {
            "Content-Type": "application/json",
            "Authorization": auth_header,
        }
        send = transport or self._default_transport

        def _call():
            self.rate_limiter.wait()
            return send(settings.SHOPEE_AFFILIATE_API_URL, headers, payload)

        response_json = retry_with_backoff(_call, max_attempts=3, base_delay_seconds=0.3)
        if response_json.get("errors"):
            first_msg = response_json["errors"][0].get("message", "GraphQL API error")
            raise RuntimeError(f"Shopee API error: {first_msg}")
        return parse_shopee_offers(response_json)
