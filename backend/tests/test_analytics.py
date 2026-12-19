"""Tests for Phase 4 analytics: trend detection, scoring engine, weights, revenue."""
from decimal import Decimal


def make(client, platform_id, **overrides):
    body = {"platform_id": platform_id, "product_name": "Analytics Product"}
    body.update(overrides)
    return client.post("/api/products", json=body)


def test_revenue_estimator_exact_formula_and_disclaimer(client):
    # Matches blueprint example: 10,000 * 2% * Rp100,000 * 10% = Rp2,000,000
    r = client.post(
        "/api/analytics/revenue-estimate",
        json={
            "clicks": 10000,
            "conversion_rate_pct": "2",
            "aov": "100000",
            "commission_rate_pct": "10",
        },
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["estimated_orders"] == "200.00"
    assert data["estimated_gmv"] == "20000000.00"
    assert data["estimated_commission"] == "2000000.00"
    assert data["earnings_per_click"] == "200.00"
    assert data["is_projection"] is True
    assert "proyeksi" in data["disclaimer"].lower()
    assert len(data["scenarios"]) == 3


def test_scoring_weights_validation_and_recalc(client, platform_ids):
    # Default weights sum to 100%
    w = client.get("/api/analytics/weights").json()
    assert Decimal(w["sales_velocity_weight"]) == Decimal("25.00")
    assert Decimal(w["competition_weight"]) == Decimal("10.00")

    # Invalid sum (!= 100) rejected with 422
    bad = client.put(
        "/api/analytics/weights",
        json={
            "sales_velocity_weight": 50,
            "demand_weight": 50,
            "commission_weight": 10,
            "trend_growth_weight": 0,
            "competition_weight": 0,
            "quality_weight": 0,
        },
    )
    assert bad.status_code == 422

    # Valid update works & recalculates
    make(client, platform_ids["Shopee"], product_name="Item W", commission_rate="15")
    ok = client.put(
        "/api/analytics/weights",
        json={
            "sales_velocity_weight": 20,
            "demand_weight": 20,
            "commission_weight": 30,
            "trend_growth_weight": 10,
            "competition_weight": 10,
            "quality_weight": 10,
        },
    )
    assert ok.status_code == 200
    assert Decimal(ok.json()["commission_weight"]) == Decimal("30.00")

    # Restore default weights
    client.put(
        "/api/analytics/weights",
        json={
            "sales_velocity_weight": 25,
            "demand_weight": 20,
            "commission_weight": 20,
            "trend_growth_weight": 15,
            "competition_weight": 10,
            "quality_weight": 10,
        },
    )


def test_trend_detection_and_explainable_scoring(client, platform_ids):
    s, t = platform_ids["Shopee"], platform_ids["TikTok Shop"]

    # Product 1: strong accelerating sales across 3 days -> "trending"
    p_hot = make(
        client, s,
        product_name="Mini Vacuum Hot",
        category="Home",
        current_price="89000",
        commission_rate="12",
        rating="4.9",
        total_sold=100,
    ).json()
    # Replace initial auto snapshot with 3 clean dated snapshots
    init_snaps = client.get(f"/api/products/{p_hot['id']}/snapshots").json()["items"]
    for sn in init_snaps:
        client.delete(f"/api/products/{p_hot['id']}/snapshots/{sn['id']}")

    for day, sold in (("2026-12-17T09:00:00", 100), ("2026-12-18T09:00:00", 160), ("2026-12-19T09:00:00", 300)):
        r = client.post(
            f"/api/products/{p_hot['id']}/snapshots",
            json={"price": "89000", "total_sold": sold, "commission_rate": "12", "rating": "4.9", "captured_at": day},
        )
        assert r.status_code == 201

    # Product 2: single observation only -> "insufficient_data", never fakes velocity!
    p_new = make(
        client, t,
        product_name="Single Snap Item",
        category="Beauty",
        current_price="50000",
        commission_rate="5",
        rating="4.2",
        total_sold=20,
    ).json()

    # Recalculate all
    rec = client.post("/api/analytics/recalculate")
    assert rec.status_code == 200
    assert rec.json()["recalculated"] == 2

    hot_score = client.get(f"/api/analytics/products/{p_hot['id']}/score").json()
    assert hot_score["trend_status"] == "trending"
    assert Decimal(hot_score["daily_sales_velocity"]) == Decimal("100.00")
    assert Decimal(hot_score["data_completeness"]) == Decimal("100.00")
    assert Decimal(hot_score["total_score"]) >= Decimal("75.00")
    assert len(hot_score["breakdown"]["factors"]) == 6
    assert hot_score["breakdown"]["missing_indicators"] == []

    new_score = client.get(f"/api/analytics/products/{p_new['id']}/score").json()
    assert new_score["trend_status"] == "insufficient_data"
    assert new_score["daily_sales_velocity"] is None
    assert new_score["sales_velocity_score"] is None
    assert "Sales Velocity" in new_score["breakdown"]["missing_indicators"]
    assert Decimal(new_score["data_completeness"]) == Decimal("60.00")

    # Opportunities endpoint ranks hot product #1
    opps = client.get("/api/analytics/opportunities").json()
    assert opps["total"] == 2
    assert opps["items"][0]["product_id"] == p_hot["id"]
    assert opps["status_counts"]["trending"] == 1
    assert opps["status_counts"]["insufficient_data"] == 1

    # Trending filter works
    only_trending = client.get("/api/analytics/trending", params={"trend_status": "trending"}).json()
    assert only_trending["total"] == 1
    assert only_trending["items"][0]["product_id"] == p_hot["id"]


def test_competition_score_is_inverted(client, platform_ids):
    s = platform_ids["Shopee"]
    # Category with 1 product (0 competitors)
    solo = make(client, s, product_name="Solo Niche", category="NicheUnique", rating="4.5").json()
    # Crowded category with 7 products (6 competitors each)
    crowded_ids = []
    for i in range(7):
        crowded_ids.append(
            make(client, s, product_name=f"Crowded {i}", category="CrowdedCat", rating="4.5").json()["id"]
        )

    client.post("/api/analytics/recalculate")
    solo_sc = client.get(f"/api/analytics/products/{solo['id']}/score").json()
    crowded_sc = client.get(f"/api/analytics/products/{crowded_ids[0]}/score").json()

    assert solo_sc["competitor_count"] == 0
    assert crowded_sc["competitor_count"] == 6
    # Inverted: fewer competitors MUST yield strictly higher competition score!
    assert Decimal(solo_sc["competition_score"]) > Decimal(crowded_sc["competition_score"])
