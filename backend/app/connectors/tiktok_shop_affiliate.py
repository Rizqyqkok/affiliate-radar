"""Official TikTok Shop Affiliate Open API connector (Open Collaboration).

Authentication follows TikTok Shop Open API HMAC-SHA256 signing using
TIKTOK_SHOP_APP_KEY, TIKTOK_SHOP_APP_SECRET, and authorized creator/partner
TIKTOK_SHOP_ACCESS_TOKEN stored strictly in backend/.env.
"""
from decimal import Decimal
import hashlib
import hmac
import json
import time
from typing import Callable
from urllib.parse import urlencode
import urllib.request

from app.config import settings
from app.connectors.base import (
    ConnectorInfo,
    MarketplaceConnector,
    NormalizedOffer,
    RateLimiter,
    retry_with_backoff,
)

OPEN_COLLAB_PATH = "/affiliate_creator/202405/open_collaborations/products/search"


def build_tiktok_signature(
    app_secret: str, path: str, query_params: dict[str, str], body: str = ""
) -> str:
    """Official TikTok Shop Open API v2 HMAC-SHA256 signature."""
    sorted_pairs = "".join(
        f"{k}{query_params[k]}"
        for k in sorted(query_params)
        if k not in ("sign", "access_token")
    )
    signing_str = f"{app_secret}{path}{sorted_pairs}{body}{app_secret}"
    return hmac.new(
        app_secret.encode("utf-8"),
        signing_str.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _to_decimal(val) -> Decimal | None:
    if val is None or val == "":
        return None
    return Decimal(str(val))


def parse_tiktok_offers(response_json: dict) -> list[NormalizedOffer]:
    """Map official TikTok Shop Open Collaboration product items into NormalizedOffer."""
    products = response_json.get("data", {}).get("products", [])
    offers: list[NormalizedOffer] = []
    for item in products:
        pid = item.get("id") or item.get("product_id")
        title = (item.get("title") or item.get("product_name") or "").strip()
        if not pid or not title:
            continue

        # TikTok commission_rate is often in basis points (e.g. 1200 = 12%) or percent.
        raw_comm = _to_decimal(item.get("commission_rate"))
        if raw_comm is not None and raw_comm > Decimal("100"):
            raw_comm = (raw_comm / Decimal("100")).quantize(Decimal("0.0001"))

        price_obj = item.get("price") if isinstance(item.get("price"), dict) else {}
        sale_price = _to_decimal(
            price_obj.get("sale_price")
            or price_obj.get("amount")
            or item.get("sale_price")
        )
        orig_price = _to_decimal(price_obj.get("original_price"))

        offers.append(
            NormalizedOffer(
                external_id=str(pid),
                product_name=title,
                brand=item.get("brand_name"),
                category=item.get("category_name"),
                product_url=item.get("detail_link") or item.get("product_url"),
                image_url=item.get("main_image_url") or item.get("image_url"),
                current_price=sale_price,
                original_price=orig_price,
                commission_rate=raw_comm,
                rating=_to_decimal(item.get("rating")),
                total_sold=int(item["units_sold"])
                if item.get("units_sold") is not None
                else None,
                data_source="tiktok_api",
            )
        )
    return offers


class TikTokShopAffiliateConnector(MarketplaceConnector):
    platform_key = "tiktok_shop"
    platform_name = "TikTok Shop"
    connector_name = "tiktok_shop_affiliate_api"

    def __init__(self, rate_limiter: RateLimiter | None = None):
        self.rate_limiter = rate_limiter or RateLimiter(min_interval_seconds=1.0)

    def status(self) -> ConnectorInfo:
        missing = []
        if not settings.TIKTOK_SHOP_APP_KEY:
            missing.append("TIKTOK_SHOP_APP_KEY")
        if not settings.TIKTOK_SHOP_APP_SECRET:
            missing.append("TIKTOK_SHOP_APP_SECRET")
        if not settings.TIKTOK_SHOP_ACCESS_TOKEN:
            missing.append("TIKTOK_SHOP_ACCESS_TOKEN")
        return ConnectorInfo(
            platform_key=self.platform_key,
            platform_name=self.platform_name,
            connector_name=self.connector_name,
            configured=len(missing) == 0,
            missing_env_vars=missing,
            official_docs_url="https://partner.tiktokshop.com/",
            required_scopes=[
                "affiliate.creator.open_collaboration.read",
                "affiliate.creator.order.read",
            ],
            notes=(
                "Membutuhkan registrasi TikTok Shop Partner Center, persetujuan scope "
                "Affiliate Open Collaboration, dan otorisasi akun kreator. Simpan "
                "kredensial hanya di backend/.env."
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
                f"TikTok Shop connector not configured. Set {', '.join(info.missing_env_vars)} in backend/.env."
            )

        body = json.dumps(
            {
                "title_keyword": keyword or "",
                "page_size": min(max(1, limit), 50),
            },
            separators=(",", ":"),
        )
        params = {
            "app_key": settings.TIKTOK_SHOP_APP_KEY or "",
            "timestamp": str(int(time.time())),
        }
        params["sign"] = build_tiktok_signature(
            settings.TIKTOK_SHOP_APP_SECRET or "",
            OPEN_COLLAB_PATH,
            params,
            body,
        )
        url = f"{settings.TIKTOK_SHOP_API_URL.rstrip('/')}{OPEN_COLLAB_PATH}?{urlencode(params)}"
        headers = {
            "Content-Type": "application/json",
            "x-tts-access-token": settings.TIKTOK_SHOP_ACCESS_TOKEN or "",
        }
        send = transport or self._default_transport

        def _call():
            self.rate_limiter.wait()
            return send(url, headers, body)

        response_json = retry_with_backoff(_call, max_attempts=3, base_delay_seconds=0.3)
        if response_json.get("code") not in (None, 0):
            raise RuntimeError(
                f"TikTok Shop API error ({response_json.get('code')}): {response_json.get('message')}"
            )
        return parse_tiktok_offers(response_json)
