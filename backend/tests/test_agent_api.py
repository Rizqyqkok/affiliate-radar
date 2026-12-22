"""Tests for API-key-protected external agent endpoints & tunnel middleware."""
from decimal import Decimal

from app.config import settings
from app.models import ProductSnapshot
from tests.conftest import TestSession

TEST_KEY = "test-agent-secret-key-123456"


def test_agent_briefing_503_when_key_not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "AGENT_API_KEY", None)
    resp = client.get("/api/agent/briefing")
    assert resp.status_code == 503


def test_agent_briefing_401_without_or_wrong_key(client, monkeypatch):
    monkeypatch.setattr(settings, "AGENT_API_KEY", TEST_KEY)

    assert client.get("/api/agent/briefing").status_code == 401
    assert (
        client.get(
            "/api/agent/briefing", headers={"X-API-Key": "wrong-key"}
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/agent/briefing",
            headers={"Authorization": "Bearer wrong-key"},
        ).status_code
        == 401
    )


def test_agent_briefing_accepts_x_api_key_and_bearer(
    client, platform_ids, monkeypatch
):
    monkeypatch.setattr(settings, "AGENT_API_KEY", TEST_KEY)

    # Seed one real product and one demo product; briefing must exclude demo.
    client.post(
        "/api/products",
        json={
            "platform_id": platform_ids["Shopee"],
            "product_name": "Kemeja Linen Oversize Wanita Hijab Friendly",
            "category": "Kemeja & Blouse",
            "current_price": "99000",
            "commission_rate": "10",
            "total_sold": 500,
        },
    )
    client.post(
        "/api/products",
        json={
            "platform_id": platform_ids["Shopee"],
            "product_name": "[DEMO] Produk Contoh",
            "current_price": "50000",
        },
    )

    r1 = client.get("/api/agent/briefing", headers={"X-API-Key": TEST_KEY})
    assert r1.status_code == 200
    data = r1.json()
    assert data["total_real_products"] == 1
    assert len(data["preset_categories"]) == 18
    assert len(data["top_opportunities"]) == 1
    assert data["top_opportunities"][0]["is_demo"] is False

    r2 = client.get(
        "/api/agent/briefing?limit=3",
        headers={"Authorization": f"Bearer {TEST_KEY}"},
    )
    assert r2.status_code == 200
    assert r2.json()["total_real_products"] == 1


def test_agent_ingest_create_autocategorize_dedupe_and_snapshot(
    client, platform_ids, monkeypatch
):
    monkeypatch.setattr(settings, "AGENT_API_KEY", TEST_KEY)
    headers = {"X-API-Key": TEST_KEY}

    # 1. Initial ingest: one OOTD hijab item (auto-categorized) + one non-OOTD item (None)
    payload = {
        "recalculate": True,
        "items": [
            {
                "platform_name": "Shopee",
                "product_name": "Gamis Rayon Polos Busui Friendly Modern",
                "product_url": "https://shopee.co.id/product/100/200?utm_source=test",
                "current_price": "125000",
                "commission_rate": "10",
                "total_sold": 300,
                "data_source": "apify",
            },
            {
                "platform_name": "TikTok Shop",
                "product_name": "Tumbler Stainless 890ml Tahan Dingin",
                "product_url": "https://shop.tiktok.com/product/999",
                "current_price": "65000",
                "data_source": "apify",
            },
        ],
    }
    r1 = client.post("/api/agent/ingest", json=payload, headers=headers)
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["created"] == 2
    assert b1["updated"] == 0
    assert b1["skipped"] == 0
    assert b1["failed"] == 0
    assert len(b1["product_ids"]) == 2

    gamis_id, tumbler_id = b1["product_ids"]
    gamis = client.get(f"/api/products/{gamis_id}").json()
    tumbler = client.get(f"/api/products/{tumbler_id}").json()
    assert gamis["category"] == "Gamis & Dress"
    assert gamis["data_source"] == "apify"
    assert gamis["is_demo"] is False
    assert tumbler["category"] is None

    # 2. Re-ingest identical data -> skipped (no duplicate row)
    r2 = client.post(
        "/api/agent/ingest",
        json={"recalculate": False, "items": [payload["items"][0]]},
        headers=headers,
    )
    assert r2.status_code == 200
    assert r2.json()["created"] == 0
    assert r2.json()["updated"] == 0
    assert r2.json()["skipped"] == 1

    # 3. Re-ingest with missing metadata + changed price/sold -> updated + snapshot created
    r3 = client.post(
        "/api/agent/ingest",
        json={
            "recalculate": True,
            "items": [
                {
                    "platform_name": "Shopee",
                    "product_name": "Gamis Rayon Polos Busui Friendly Modern",
                    "product_url": "https://shopee.co.id/product/100/200",
                    "brand": "Label Hijabku",
                    "current_price": "119000",
                    "total_sold": 350,
                    "data_source": "apify",
                }
            ],
        },
        headers=headers,
    )
    assert r3.status_code == 200
    assert r3.json()["created"] == 0
    assert r3.json()["updated"] == 1

    updated = client.get(f"/api/products/{gamis_id}").json()
    assert updated["brand"] == "Label Hijabku"
    assert Decimal(updated["current_price"]) == Decimal("119000.00")
    assert updated["total_sold"] == 350

    with TestSession() as db:
        snap_count = (
            db.query(ProductSnapshot)
            .filter(ProductSnapshot.product_id == gamis_id)
            .count()
        )
    assert snap_count == 2


def test_agent_creative_brief_reports_missing_fields_and_compliance(
    client, platform_ids, monkeypatch
):
    monkeypatch.setattr(settings, "AGENT_API_KEY", TEST_KEY)
    created = client.post(
        "/api/products",
        json={
            "platform_id": platform_ids["Shopee"],
            "product_name": "Pashmina Voal Ultrafine Hijab Daily",
            "category": "Hijab Daily",
            "current_price": "45000",
            "commission_rate": "12",
        },
    ).json()

    resp = client.get(
        f"/api/agent/products/{created['id']}/creative-brief",
        headers={"X-API-Key": TEST_KEY},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["product"]["id"] == created["id"]
    assert "total_score" in data["score"]
    assert len(data["content_angles"]) > 0
    assert "rating" in data["missing_fields"]
    assert "brand" in data["missing_fields"]
    assert "discount_rate" in data["missing_fields"]
    assert len(data["compliance_reminders"]) >= 3


def test_public_tunnel_middleware_enforces_api_key(
    client, monkeypatch
):
    monkeypatch.setattr(settings, "AGENT_API_KEY", TEST_KEY)
    monkeypatch.setattr(settings, "PUBLIC_API_KEY_REQUIRED", True)
    monkeypatch.setattr(settings, "TRUST_LOCALHOST_WITHOUT_KEY", True)

    # /api/health always stays reachable
    assert client.get("/api/health").status_code == 200

    # Direct localhost/testclient without proxy headers stays allowed on normal routes
    assert client.get("/api/products").status_code == 200

    # Proxied traffic (e.g. Cloudflare Tunnel) WITHOUT key is blocked with 401
    blocked = client.get(
        "/api/products",
        headers={"X-Forwarded-For": "203.0.113.10"},
    )
    assert blocked.status_code == 401

    blocked_cf = client.get(
        "/api/products",
        headers={"CF-Connecting-IP": "203.0.113.10"},
    )
    assert blocked_cf.status_code == 401

    # Proxied traffic WITH valid key is allowed
    allowed = client.get(
        "/api/products",
        headers={
            "X-Forwarded-For": "203.0.113.10",
            "X-API-Key": TEST_KEY,
        },
    )
    assert allowed.status_code == 200

    # /api/agent/* still requires the key even from direct localhost
    assert client.get("/api/agent/briefing").status_code == 401
