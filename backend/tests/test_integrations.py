"""Tests for Phase 5 authorized marketplace connectors, signing, retries, and sync logs."""
from app.config import settings
from app.connectors.shopee_affiliate import build_shopee_auth_header, parse_shopee_offers
from app.connectors.tiktok_shop_affiliate import build_tiktok_signature, parse_tiktok_offers
from app.services import integration_service
from tests.conftest import TestSession


def test_connectors_status_never_exposes_secrets(client, monkeypatch):
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_APP_ID", "secret-app-id-123")
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_SECRET", "super-secret-value-xyz")
    monkeypatch.setattr(settings, "TIKTOK_SHOP_APP_KEY", None)

    r = client.get("/api/integrations/status")
    assert r.status_code == 200
    assert "super-secret-value-xyz" not in r.text
    assert "secret-app-id-123" not in r.text

    items = {c["platform_key"]: c for c in r.json()}
    assert items["shopee"]["configured"] is True
    assert items["shopee"]["missing_env_vars"] == []
    assert items["tiktok_shop"]["configured"] is False
    assert "TIKTOK_SHOP_APP_KEY" in items["tiktok_shop"]["missing_env_vars"]


def test_unconfigured_sync_logs_skipped_gracefully(client, monkeypatch):
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_APP_ID", None)
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_SECRET", None)

    r = client.post("/api/integrations/shopee/sync", json={"keyword": "vacuum", "limit": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "skipped_unconfigured"
    assert "SHOPEE_AFFILIATE_APP_ID" in body["error_message"]

    logs = client.get("/api/integrations/logs").json()
    assert len(logs) == 1
    assert logs[0]["status"] == "skipped_unconfigured"


def test_shopee_official_signature_test_vector():
    """Verify exact signature from Shopee Affiliate Open API Authentication docs."""
    payload = (
        '{"query":"{\\nbrandOffer{\\n    nodes{\\n        commissionRate\\n'
        '        offerName\\n    }\\n}\\n}"}'
    )
    header, ts = build_shopee_auth_header(
        "123456", "demo", payload, timestamp=1577836800
    )
    assert ts == 1577836800
    assert header == (
        "SHA256 Credential=123456, Timestamp=1577836800, "
        "Signature=dc88d72feea70c80c52c3399751a7d34966763f51a7f056aa070a5e9df645412"
    )


def test_shopee_non_retryable_auth_error_10020(client, monkeypatch):
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_APP_ID", "bad")
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_SECRET", "bad")
    calls = {"n": 0}

    def auth_fail_transport(url, headers, payload):
        calls["n"] += 1
        return {
            "errors": [
                {
                    "message": "Invalid signature",
                    "extensions": {"code": 10020, "message": "Identity authentication error"},
                }
            ]
        }

    with TestSession() as db:
        log = integration_service.sync_connector(
            db, "shopee", transport=auth_fail_transport
        )
        assert calls["n"] == 1  # 10020 must NOT retry!
        assert log.status == "failed"
        assert "10020" in log.error_message


def test_shopee_signing_parsing_retry_and_upsert(client, monkeypatch):
    header, ts = build_shopee_auth_header("app1", "sec1", '{"q":1}', timestamp=1700000000)
    assert header.startswith("SHA256 Credential=app1, Timestamp=1700000000, Signature=")
    assert ts == 1700000000

    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_APP_ID", "app1")
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_SECRET", "sec1")

    attempts = {"n": 0}
    sample_response = {
        "data": {
            "productOfferV2": {
                "nodes": [
                    {
                        "itemId": "SP-9001",
                        "productName": "Mini Vacuum Official",
                        "commissionRate": "0.085",
                        "priceMin": "89000",
                        "ratingStar": "4.8",
                        "sales": 320,
                        "imageUrl": "https://cf.shopee.co.id/file/sample.jpg",
                        "productLink": "https://shopee.co.id/mini-vacuum-9001",
                    }
                ]
            }
        }
    }

    # Verify parsing separately
    parsed = parse_shopee_offers(sample_response)
    assert len(parsed) == 1
    assert str(parsed[0].commission_rate) == "8.5000"

    def flaky_transport(url, headers, payload):
        attempts["n"] += 1
        assert headers["Authorization"].startswith("SHA256 Credential=app1")
        if attempts["n"] == 1:
            raise ConnectionError("transient network blip")
        return sample_response

    with TestSession() as db:
        log = integration_service.sync_connector(
            db, "shopee", keyword="vacuum", limit=10, transport=flaky_transport
        )
        assert attempts["n"] == 2  # retried once and succeeded
        assert log.status == "success"
        assert log.items_fetched == 1
        assert log.items_created == 1
        assert log.snapshots_created == 1

        # Second sync updates existing item & adds a 2nd snapshot instead of duplicating product
        sample_response["data"]["productOfferV2"]["nodes"][0]["sales"] = 380
        log2 = integration_service.sync_connector(
            db, "shopee", keyword="vacuum", limit=10, transport=flaky_transport
        )
        assert log2.items_created == 0
        assert log2.items_updated == 1
        assert log2.snapshots_created == 1

    listed = client.get("/api/products").json()
    assert listed["total"] == 1
    prod = listed["items"][0]
    assert prod["data_source"] == "shopee_api"
    assert prod["is_demo"] is False
    assert prod["total_sold"] == 380

    snaps = client.get(f"/api/products/{prod['id']}/snapshots").json()
    assert snaps["summary"]["total"] == 2
    assert snaps["summary"]["sold_change"] == 60


def test_tiktok_signing_and_parsing(monkeypatch):
    sig1 = build_tiktok_signature("sec", "/path", {"app_key": "k", "timestamp": "1"}, '{"a":1}')
    sig2 = build_tiktok_signature("sec", "/path", {"timestamp": "1", "app_key": "k"}, '{"a":1}')
    assert sig1 == sig2 and len(sig1) == 64

    parsed = parse_tiktok_offers(
        {
            "code": 0,
            "data": {
                "products": [
                    {
                        "id": "TT-55",
                        "title": "Lampu Sensor LED",
                        "brand_name": "BrightID",
                        "category_name": "Home",
                        "commission_rate": 1200,  # 12% in basis points
                        "price": {"sale_price": "35000", "original_price": "49000"},
                        "rating": "4.9",
                        "units_sold": 850,
                        "detail_link": "https://www.tiktok.com/shop/p/55",
                    }
                ]
            },
        }
    )
    assert len(parsed) == 1
    assert parsed[0].external_id == "TT-55"
    assert str(parsed[0].commission_rate) == "12.0000"
    assert parsed[0].data_source == "tiktok_api"


def test_shopee_discount_rate_and_error_10035(monkeypatch):
    # priceDiscountRate=10 means 10% (NOT 0.10)
    parsed = parse_shopee_offers(
        {
            "data": {
                "productOfferV2": {
                    "nodes": [
                        {
                            "itemId": "17979995178",
                            "productName": "IKEA starfish",
                            "commissionRate": "0.0123",
                            "priceMin": "45990",
                            "priceMax": "55990",
                            "priceDiscountRate": 10,
                            "ratingStar": "4.7",
                            "sales": 25,
                            "imageUrl": "https://cf.shopee.co.id/file/img.jpg",
                            "productLink": "https://shopee.co.id/product/14318452/4058376611",
                        }
                    ]
                }
            }
        }
    )
    assert len(parsed) == 1
    assert str(parsed[0].commission_rate) == "1.2300"
    assert str(parsed[0].discount_rate) == "10.00"
    assert str(parsed[0].current_price) == "45990"

    # Error 10035 must NOT retry and must include the official help link
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_APP_ID", "app")
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_SECRET", "sec")
    calls = {"n": 0}

    def no_access_transport(url, headers, payload):
        calls["n"] += 1
        return {
            "errors": [
                {
                    "message": "No access",
                    "extensions": {"code": 10035, "message": "You currently do not have access"},
                }
            ]
        }

    with TestSession() as db:
        log = integration_service.sync_connector(db, "shopee", transport=no_access_transport)
        assert calls["n"] == 1
        assert log.status == "failed"
        assert "10035" in log.error_message
        assert "123212" in log.error_message


def test_shopee_short_link_and_conversion_scroll_sync(client, monkeypatch):
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_APP_ID", "app1")
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_SECRET", "sec1")

    def short_link_transport(url, headers, payload):
        assert "generateShortLink" in payload
        assert "s1" in payload
        return {"data": {"generateShortLink": {"shortLink": "https://shope.ee/abc123"}}}

    link = integration_service.generate_shopee_short_link(
        "https://shopee.co.id/product/1/2",
        sub_ids=["s1", "s2"],
        transport=short_link_transport,
    )
    assert link == "https://shope.ee/abc123"

    # Two-page scrollId conversion report (skips CANCELLED order & FRAUD item)
    seen_scrolls: list[str | None] = []

    def conv_transport(url, headers, payload):
        import json
        body = json.loads(payload)
        scroll = body.get("variables", {}).get("scrollId")
        seen_scrolls.append(scroll)
        if scroll is None:
            return {
                "data": {
                    "conversionReport": {
                        "nodes": [
                            {
                                "conversionId": 1,
                                "purchaseTime": 1766000000,
                                "orders": [
                                    {
                                        "orderId": "O1",
                                        "orderStatus": "COMPLETED",
                                        "items": [
                                            {
                                                "itemId": "SP-10",
                                                "itemName": "Mini Vacuum",
                                                "actualAmount": "100000",
                                                "qty": 2,
                                                "itemTotalCommission": "10000",
                                                "fraudStatus": "VERIFIED",
                                            },
                                            {
                                                "itemId": "SP-BAD",
                                                "itemName": "Fraud Item",
                                                "actualAmount": "50000",
                                                "qty": 1,
                                                "itemTotalCommission": "5000",
                                                "fraudStatus": "FRAUD",
                                            },
                                        ],
                                    },
                                    {
                                        "orderId": "O2",
                                        "orderStatus": "CANCELLED",
                                        "items": [
                                            {
                                                "itemId": "SP-CAN",
                                                "itemName": "Cancelled Item",
                                                "actualAmount": "99000",
                                                "qty": 1,
                                                "itemTotalCommission": "9000",
                                                "fraudStatus": "VERIFIED",
                                            }
                                        ],
                                    },
                                ],
                            }
                        ],
                        "pageInfo": {"limit": 100, "hasNextPage": True, "scrollId": "CUR-2"},
                    }
                }
            }
        return {
            "data": {
                "conversionReport": {
                    "nodes": [
                        {
                            "conversionId": 2,
                            "purchaseTime": 1766000000,
                            "orders": [
                                {
                                    "orderId": "O3",
                                    "orderStatus": "PENDING",
                                    "items": [
                                        {
                                            "itemId": "SP-10",
                                            "itemName": "Mini Vacuum",
                                            "actualAmount": "50000",
                                            "qty": 1,
                                            "itemTotalCommission": "5000",
                                            "fraudStatus": "UNVERIFIED",
                                        }
                                    ],
                                }
                            ],
                        }
                    ],
                    "pageInfo": {"limit": 100, "hasNextPage": False, "scrollId": ""},
                }
            }
        }

    with TestSession() as db:
        log = integration_service.sync_shopee_conversions(
            db, days=7, limit=100, transport=conv_transport
        )
        assert seen_scrolls == [None, "CUR-2"]
        assert log.status == "success"
        assert log.items_fetched == 2  # FRAUD & CANCELLED filtered out
        assert log.items_created == 1  # aggregated per (date, item)

    perf = client.get("/api/performance").json()
    assert perf["total_orders"] == 3
    assert perf["total_gmv"] == "150000.00"
    assert perf["total_commission"] == "15000.00"


def test_short_link_endpoint_returns_503_when_unconfigured(client, monkeypatch):
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_APP_ID", None)
    monkeypatch.setattr(settings, "SHOPEE_AFFILIATE_SECRET", None)
    r = client.post(
        "/api/integrations/shopee/short-link",
        json={"origin_url": "https://shopee.co.id/product/1/2"},
    )
    assert r.status_code == 503
