"""Official Shopee Affiliate Open API v2.0 connector (GraphQL).

Supported official operations:
- productOfferV2   : fetch product offers (with price, discount, commission, rating, sales)
- generateShortLink: create affiliate tracking short links (up to 5 subIds)
- conversionReport : fetch conversion/commission reports (scrollId pagination, max 3 months)

Authentication follows Shopee Affiliate Open API documentation:
  Authorization: SHA256 Credential={AppId}, Timestamp={Timestamp}, Signature={SHA256(AppId + Timestamp + Payload + Secret)}

Credentials are read strictly from backend/.env via `app.config.settings`.
"""
from datetime import datetime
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
)

# Valid values per official productOfferV2 docs.
PRODUCT_SORT_TYPES = {
    1: "RELEVANCE_DESC",
    2: "ITEM_SOLD_DESC",
    3: "PRICE_DESC",
    4: "PRICE_ASC",
    5: "COMMISSION_DESC",
}

PRODUCT_OFFER_QUERY = """
query ProductOffer($keyword: String, $limit: Int, $page: Int, $sortType: Int, $isAMSOffer: Boolean, $isKeySeller: Boolean) {
  productOfferV2(keyword: $keyword, limit: $limit, page: $page, sortType: $sortType, isAMSOffer: $isAMSOffer, isKeySeller: $isKeySeller) {
    nodes {
      itemId
      productName
      commissionRate
      sellerCommissionRate
      shopeeCommissionRate
      commission
      priceMin
      priceMax
      priceDiscountRate
      ratingStar
      sales
      imageUrl
      productLink
      offerLink
      shopId
      shopName
      productCatIds
      periodStartTime
      periodEndTime
    }
    pageInfo {
      page
      limit
      hasNextPage
    }
  }
}
"""

SHORT_LINK_MUTATION = """
mutation GenerateShortLink($input: ShortLinkInput!) {
  generateShortLink(input: $input) {
    shortLink
  }
}
"""

CONVERSION_REPORT_QUERY = """
query ConversionReport($purchaseTimeStart: Int, $purchaseTimeEnd: Int, $limit: Int, $scrollId: String) {
  conversionReport(purchaseTimeStart: $purchaseTimeStart, purchaseTimeEnd: $purchaseTimeEnd, limit: $limit, scrollId: $scrollId) {
    nodes {
      conversionId
      purchaseTime
      totalCommission
      netCommission
      orders {
        orderId
        orderStatus
        items {
          itemId
          itemName
          actualAmount
          qty
          itemTotalCommission
          fraudStatus
        }
      }
    }
    pageInfo {
      limit
      hasNextPage
      scrollId
    }
  }
}
"""

SHOPEE_ACCESS_HELP_URL = "https://help.shopee.co.id/portal/article/123212?source=10"

SHOPEE_ERROR_MESSAGES = {
    10000: "Shopee system error (sementara, bisa dicoba lagi).",
    10010: "Request parsing error (syntax/field GraphQL tidak sesuai).",
    10020: "Autentikasi gagal (cek AppID/Secret di backend/.env, status app, dan pastikan jam komputer akurat ±10 menit).",
    10030: "Melebihi batas rate limit Shopee (8000 req/jam). Tunggu jendela waktu berikutnya.",
    10031: "Akses ditolak (access deny).",
    10032: "Affiliate ID tidak valid.",
    10033: "Akun Shopee Affiliate sedang dibekukan (frozen).",
    10034: "Affiliate ID masuk daftar hitam (blacklist).",
    10035: f"Akun belum memiliki akses Open API Shopee Affiliate. Ajukan akses melalui: {SHOPEE_ACCESS_HELP_URL}",
    11000: "Business processing error dari Shopee.",
    11001: "Parameter request tidak valid (Params Error).",
    11002: "Gagal menghubungkan akun (Bind Account Error).",
}
RETRYABLE_SHOPEE_CODES = {10000, 10030}

MAX_CONVERSION_RANGE_SECONDS = 93 * 24 * 3600  # ~3 months per official docs
MAX_CONVERSION_PAGES = 20  # safety cap per sync


class ShopeeApiError(RuntimeError):
    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code

    @property
    def retryable(self) -> bool:
        return self.code in RETRYABLE_SHOPEE_CODES


def _parse_shopee_error(errors: list[dict]) -> ShopeeApiError:
    first = errors[0] if errors else {}
    ext = first.get("extensions") or {}
    code = ext.get("code")
    ext_msg = ext.get("message") or first.get("message") or "Unknown GraphQL error"
    hint = SHOPEE_ERROR_MESSAGES.get(code)
    if code is not None and hint:
        return ShopeeApiError(f"Shopee API error {code}: {ext_msg} — {hint}", code=code)
    return ShopeeApiError(f"Shopee API error: {ext_msg}", code=code)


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
        # Official spec: commissionRate is a decimal string fraction, e.g. "0.0123" = 1.23%.
        raw_comm = _to_decimal(node.get("commissionRate"))
        if raw_comm is not None and raw_comm <= Decimal("1"):
            raw_comm = (raw_comm * Decimal("100")).quantize(Decimal("0.0001"))

        # Official spec: priceDiscountRate is an integer percentage (10 = 10%).
        raw_discount = _to_decimal(node.get("priceDiscountRate"))
        if raw_discount is not None:
            raw_discount = raw_discount.quantize(Decimal("0.01"))

        offers.append(
            NormalizedOffer(
                external_id=str(item_id),
                product_name=name,
                product_url=node.get("productLink") or node.get("offerLink"),
                image_url=node.get("imageUrl"),
                current_price=_to_decimal(node.get("priceMin") or node.get("priceMax")),
                discount_rate=raw_discount,
                commission_rate=raw_comm,
                rating=_to_decimal(node.get("ratingStar")),
                total_sold=int(node["sales"]) if node.get("sales") is not None else None,
                data_source="shopee_api",
            )
        )
    return offers


def parse_conversion_items(response_json: dict) -> tuple[list[dict], dict]:
    """Extract item-level rows + pageInfo from Shopee conversionReport response."""
    conn = response_json.get("data", {}).get("conversionReport", {})
    nodes = conn.get("nodes") or []
    page_info = conn.get("pageInfo") or {}
    records: list[dict] = []

    for conv in nodes:
        purchase_ts = conv.get("purchaseTime")
        report_date = (
            datetime.fromtimestamp(int(purchase_ts)).date()
            if purchase_ts
            else datetime.now().date()
        )
        for order in conv.get("orders") or []:
            if order.get("orderStatus") == "CANCELLED":
                continue
            for item in order.get("items") or []:
                if item.get("fraudStatus") == "FRAUD":
                    continue
                records.append(
                    {
                        "report_date": report_date,
                        "external_item_id": str(item["itemId"]) if item.get("itemId") is not None else None,
                        "external_product_name": (item.get("itemName") or "").strip() or None,
                        "qty": int(item["qty"]) if item.get("qty") is not None else 1,
                        "gmv": _to_decimal(item.get("actualAmount")),
                        "commission": _to_decimal(item.get("itemTotalCommission")),
                    }
                )
    return records, page_info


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
            official_docs_url=SHOPEE_ACCESS_HELP_URL,
            required_scopes=["productOfferV2", "generateShortLink", "conversionReport"],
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

    def _execute_graphql(
        self,
        query: str,
        variables: dict | None = None,
        *,
        transport: Callable | None = None,
    ) -> dict:
        info = self.status()
        if not info.configured:
            raise RuntimeError(
                f"Shopee connector not configured. Set {', '.join(info.missing_env_vars)} in backend/.env."
            )

        body: dict = {"query": query}
        if variables is not None:
            body["variables"] = variables
        payload = json.dumps(body, separators=(",", ":"))
        send = transport or self._default_transport

        last_err: Exception | None = None
        for attempt in range(1, 4):
            # Re-sign on every attempt so the timestamp stays fresh (±10 min window).
            auth_header, _ = build_shopee_auth_header(
                settings.SHOPEE_AFFILIATE_APP_ID or "",
                settings.SHOPEE_AFFILIATE_SECRET or "",
                payload,
            )
            headers = {
                "Content-Type": "application/json",
                "Authorization": auth_header,
            }
            try:
                self.rate_limiter.wait()
                resp = send(settings.SHOPEE_AFFILIATE_API_URL, headers, payload)
                if resp.get("errors"):
                    raise _parse_shopee_error(resp["errors"])
                return resp
            except ShopeeApiError as exc:
                last_err = exc
                if not exc.retryable or attempt >= 3:
                    raise
                time.sleep(0.3 * (2 ** (attempt - 1)))
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if attempt >= 3:
                    raise
                time.sleep(0.3 * (2 ** (attempt - 1)))
        assert last_err is not None
        raise last_err

    def fetch_offers(
        self,
        *,
        keyword: str | None = None,
        limit: int = 20,
        page: int = 1,
        sort_type: int | None = 2,
        is_ams_offer: bool | None = None,
        is_key_seller: bool | None = None,
        transport: Callable | None = None,
    ) -> list[NormalizedOffer]:
        variables: dict = {
            "keyword": keyword or "",
            "limit": min(max(1, limit), 500),
            "page": max(1, page),
        }
        # Per official docs: sortType=1 (RELEVANCE_DESC) is only valid with a keyword.
        if sort_type in PRODUCT_SORT_TYPES and (sort_type != 1 or keyword):
            variables["sortType"] = sort_type
        if is_ams_offer is not None:
            variables["isAMSOffer"] = is_ams_offer
        if is_key_seller is not None:
            variables["isKeySeller"] = is_key_seller

        response_json = self._execute_graphql(
            PRODUCT_OFFER_QUERY, variables, transport=transport
        )
        return parse_shopee_offers(response_json)

    def generate_short_link(
        self,
        origin_url: str,
        *,
        sub_ids: list[str] | None = None,
        transport: Callable | None = None,
    ) -> str:
        clean_url = origin_url.strip()
        if not clean_url.lower().startswith(("http://", "https://")):
            raise ValueError("origin_url must start with http:// or https://")

        link_input: dict = {"originUrl": clean_url}
        if sub_ids:
            cleaned = [s.strip() for s in sub_ids if s and s.strip()][:5]
            if cleaned:
                link_input["subIds"] = cleaned

        response_json = self._execute_graphql(
            SHORT_LINK_MUTATION, {"input": link_input}, transport=transport
        )
        short_link = (
            response_json.get("data", {})
            .get("generateShortLink", {})
            .get("shortLink")
        )
        if not short_link:
            raise ShopeeApiError("Shopee API did not return a shortLink.")
        return short_link

    def fetch_conversion_report(
        self,
        *,
        purchase_time_start: int,
        purchase_time_end: int,
        limit: int = 100,
        transport: Callable | None = None,
    ) -> list[dict]:
        """Fetch conversion report across scrollId pages (each cursor valid 30s)."""
        if purchase_time_end <= purchase_time_start:
            raise ValueError("purchase_time_end must be greater than purchase_time_start.")
        if (purchase_time_end - purchase_time_start) > MAX_CONVERSION_RANGE_SECONDS:
            raise ValueError(
                "Shopee conversionReport only allows querying up to the recent 3 months."
            )

        all_records: list[dict] = []
        scroll_id: str | None = None
        page_limit = min(max(1, limit), 500)

        for _ in range(MAX_CONVERSION_PAGES):
            variables: dict = {
                "purchaseTimeStart": int(purchase_time_start),
                "purchaseTimeEnd": int(purchase_time_end),
                "limit": page_limit,
            }
            if scroll_id:
                variables["scrollId"] = scroll_id

            resp = self._execute_graphql(
                CONVERSION_REPORT_QUERY, variables, transport=transport
            )
            records, page_info = parse_conversion_items(resp)
            all_records.extend(records)

            next_scroll = page_info.get("scrollId")
            if not page_info.get("hasNextPage") or not next_scroll:
                break
            scroll_id = next_scroll

        return all_records
