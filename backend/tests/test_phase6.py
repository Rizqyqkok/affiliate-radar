"""Tests for Phase 6: cross-platform matching, watchlist, alerts, performance, content angles."""


def make(client, platform_id, **overrides):
    body = {"platform_id": platform_id, "product_name": "Mini Vacuum Cleaner"}
    body.update(overrides)
    return client.post("/api/products", json=body)


def test_cross_platform_scan_and_manual_review(client, platform_ids):
    s, t = platform_ids["Shopee"], platform_ids["TikTok Shop"]
    p1 = make(
        client, s,
        product_name="Mini Vacuum Cleaner Portable USB",
        brand="CleanPro", category="Home",
        current_price="89000", commission_rate="8",
    ).json()
    p2 = make(
        client, t,
        product_name="Mini Vacuum Cleaner Portable",
        brand="CleanPro", category="Home",
        current_price="79000", commission_rate="12",
    ).json()
    make(
        client, t,
        product_name="Lip Tint Matte Merah",
        brand="Glow", category="Beauty",
        current_price="29000", commission_rate="15",
    )

    scan = client.post("/api/cross-platform/scan").json()
    assert scan["created"] == 1

    matches = client.get("/api/cross-platform/matches").json()
    assert len(matches) == 1
    m = matches[0]
    assert m["match_status"] == "suggested"  # uncertain matches require manual review
    assert float(m["similarity_score"]) >= 70.0
    assert "TikTok Shop" in m["comparison_note"]

    # Confirm match
    confirmed = client.patch(
        f"/api/cross-platform/matches/{m['id']}",
        json={"match_status": "confirmed"},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["match_status"] == "confirmed"

    # Content angles for p1 now include cross-platform insight
    angles = client.get(f"/api/products/{p1['id']}/content-angles").json()
    assert any("Lintas Marketplace" in a["angle"] for a in angles["angles"])


def test_watchlist_and_alerts_generation(client, platform_ids):
    s = platform_ids["Shopee"]
    p = make(
        client, s,
        product_name="Lampu Sensor LED",
        current_price="45000",
        discount_rate="15",
        commission_rate="12",
        rating="4.9",
        total_sold=100,
    ).json()

    # Add to watchlist with target price >= current price and target commission <= current commission
    w = client.post(
        "/api/watchlist",
        json={"product_id": p["id"], "target_price": "50000", "target_commission": "10", "notes": "Pantau"},
    )
    assert w.status_code == 201
    wid = w.json()["id"]
    assert w.json()["target_price_met"] is True
    assert w.json()["target_commission_met"] is True

    # Duplicate watch -> 409
    assert client.post("/api/watchlist", json={"product_id": p["id"]}).status_code == 409

    # Add a 2nd snapshot with a >=10% price drop
    assert client.post(
        f"/api/products/{p['id']}/snapshots",
        json={"price": "35000", "commission_rate": "14", "total_sold": 250, "captured_at": "2026-12-21T09:00:00"},
    ).status_code == 201

    # Check alerts -> target met + price drop + commission up!
    chk = client.post("/api/alerts/check").json()
    assert chk["created"] >= 3
    assert chk["unread_total"] == chk["created"]

    # Running check again does NOT duplicate identical unread alerts
    chk2 = client.post("/api/alerts/check").json()
    assert chk2["created"] == 0

    alerts = client.get("/api/alerts", params={"unread_only": True}).json()
    types = {a["alert_type"] for a in alerts}
    assert "target_met" in types
    assert "price_drop" in types
    assert "commission_up" in types

    # Mark one read, then mark all read
    assert client.patch(f"/api/alerts/{alerts[0]['id']}/read").json()["is_read"] is True
    assert client.post("/api/alerts/read-all").status_code == 200
    assert client.get("/api/alerts", params={"unread_only": True}).json() == []

    # Remove from watchlist
    assert client.delete(f"/api/watchlist/{wid}").status_code == 204


def test_affiliate_performance_crud_and_csv_import(client, platform_ids):
    s = platform_ids["Shopee"]
    # Manual record
    r = client.post(
        "/api/performance",
        json={
            "platform_id": s,
            "external_product_name": "Earbuds Pro",
            "clicks": 1000,
            "orders": 25,
            "gmv": "2500000",
            "commission": "250000",
            "report_date": "2026-12-18",
        },
    )
    assert r.status_code == 201

    # CSV template & import
    tpl = client.get("/api/performance/import-template")
    assert tpl.status_code == 200 and "report_date" in tpl.text

    csv_body = (
        "report_date,platform,product_name,clicks,orders,gmv,commission\n"
        "2026-12-19,TikTok Shop,Serum B3,500,15,1500000,150000\n"
    ).encode("utf-8")
    imp = client.post(
        "/api/performance/import-csv",
        files={"file": ("perf.csv", csv_body, "text/csv")},
    ).json()
    assert imp["created"] == 1

    perf = client.get("/api/performance").json()
    assert perf["total_records"] == 2
    assert perf["total_clicks"] == 1500
    assert perf["total_orders"] == 40
    assert perf["total_commission"] == "400000.00"
    assert perf["actual_cvr_pct"] == "2.67"
    assert len(perf["daily"]) == 2
