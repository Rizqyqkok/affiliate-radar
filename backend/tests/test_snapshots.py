"""Tests for Phase 3 (historical snapshots, provenance, Modul A advanced filters)."""


def make(client, platform_id, **overrides):
    body = {"platform_id": platform_id, "product_name": "Mini Vacuum Cleaner"}
    body.update(overrides)
    return client.post("/api/products", json=body)


# ---- Modul A advanced filters & provenance ------------------------------

def test_advanced_filters_and_demo_separation(client, platform_ids):
    s, t = platform_ids["Shopee"], platform_ids["TikTok Shop"]
    make(
        client, s,
        product_name="Lampu Sensor",
        current_price="35000", discount_rate="20", commission_rate="12",
        rating="4.8", total_sold=500,
    )
    make(
        client, t,
        product_name="Mini Vacuum",
        current_price="89000", discount_rate="10", commission_rate="8",
        rating="4.5", total_sold=1200,
    )
    make(
        client, s,
        product_name="[DEMO] Sample Gadget",
        current_price="150000", discount_rate="5", commission_rate="15",
        rating="4.9", total_sold=50,
    )

    # Price range
    r = client.get("/api/products", params={"min_price": 40000, "max_price": 100000}).json()
    assert [i["product_name"] for i in r["items"]] == ["Mini Vacuum"]

    # Inverted price range -> 400
    assert client.get("/api/products", params={"min_price": 100000, "max_price": 50000}).status_code == 400

    # Min commission + min rating + min sold
    r = client.get("/api/products", params={"min_commission": 10, "min_sold": 100}).json()
    assert [i["product_name"] for i in r["items"]] == ["Lampu Sensor"]

    r = client.get("/api/products", params={"min_rating": 4.85}).json()
    assert [i["product_name"] for i in r["items"]] == ["[DEMO] Sample Gadget"]

    # Demo separation
    real_only = client.get("/api/products", params={"demo_filter": "real"}).json()
    assert real_only["total"] == 2
    assert all(not i["is_demo"] for i in real_only["items"])

    demo_only = client.get("/api/products", params={"demo_filter": "demo"}).json()
    assert demo_only["total"] == 1
    assert demo_only["items"][0]["is_demo"] is True
    assert demo_only["items"][0]["data_source"] == "demo"

    # Sort by discount_rate desc
    by_disc = client.get("/api/products", params={"sort_by": "discount_rate", "sort_order": "desc"}).json()
    assert by_disc["items"][0]["product_name"] == "Lampu Sensor"


# ---- Automatic snapshots on create & metric update ----------------------

def test_auto_snapshot_on_create_and_metric_patch(client, platform_ids):
    s = platform_ids["Shopee"]
    created = make(
        client, s,
        current_price="100000", commission_rate="8", total_sold=100,
    ).json()
    pid = created["id"]

    # 1 initial snapshot recorded automatically
    hist = client.get(f"/api/products/{pid}/snapshots").json()
    assert hist["summary"]["total"] == 1
    assert hist["summary"]["price_change"] is None  # < 2 observations -> never fabricated

    # Non-metric PATCH (brand) should NOT add a redundant snapshot
    assert client.patch(f"/api/products/{pid}", json={"brand": "CleanCo"}).status_code == 200
    assert client.get(f"/api/products/{pid}/snapshots").json()["summary"]["total"] == 1

    # Metric PATCH (price & sold) records a new snapshot
    assert client.patch(
        f"/api/products/{pid}",
        json={"current_price": "90000", "total_sold": 150},
    ).status_code == 200
    hist2 = client.get(f"/api/products/{pid}/snapshots").json()
    assert hist2["summary"]["total"] == 2
    assert hist2["summary"]["price_change"] == "-10000.00"
    assert hist2["summary"]["sold_change"] == 50


# ---- Manual snapshot CRUD, ordering, and sync ---------------------------

def test_snapshot_crud_chronological_and_sync(client, platform_ids):
    s = platform_ids["Shopee"]
    pid = make(client, s, product_name="Trackable Item").json()["id"]

    # Product created with no metrics -> 0 snapshots
    assert client.get(f"/api/products/{pid}/snapshots").json()["summary"]["total"] == 0

    # Snapshot with no metrics at all is rejected (422)
    assert client.post(f"/api/products/{pid}/snapshots", json={"notes": "empty"}).status_code == 422

    # Add newer snapshot first, then an older backdated snapshot
    s_day3 = client.post(
        f"/api/products/{pid}/snapshots",
        json={
            "price": "89000",
            "total_sold": 400,
            "commission_rate": "10",
            "rating": "4.8",
            "captured_at": "2026-12-20T09:00:00",
            "source": "manual",
        },
    )
    assert s_day3.status_code == 201

    # Product's current values synced from day 3
    p = client.get(f"/api/products/{pid}").json()
    assert p["current_price"] == "89000.00"
    assert p["total_sold"] == 400

    # Backdated day 1 snapshot should NOT overwrite newer current_price on product!
    s_day1 = client.post(
        f"/api/products/{pid}/snapshots",
        json={
            "price": "99000",
            "total_sold": 100,
            "commission_rate": "8",
            "rating": "4.6",
            "captured_at": "2026-12-18T09:00:00",
            "source": "manual",
        },
    )
    assert s_day1.status_code == 201
    p_after = client.get(f"/api/products/{pid}").json()
    assert p_after["current_price"] == "89000.00"
    assert p_after["total_sold"] == 400

    # List returns chronological order (day 1 -> day 3) and exact deltas
    hist = client.get(f"/api/products/{pid}/snapshots").json()
    assert [item["total_sold"] for item in hist["items"]] == [100, 400]
    assert hist["summary"]["price_change"] == "-10000.00"
    assert hist["summary"]["sold_change"] == 300
    assert hist["summary"]["commission_change"] == "2.0000"
    assert hist["summary"]["rating_change"] == "0.20"

    # Delete day 1 snapshot
    snap_id = s_day1.json()["id"]
    assert client.delete(f"/api/products/{pid}/snapshots/{snap_id}").status_code == 204
    assert client.delete(f"/api/products/{pid}/snapshots/{snap_id}").status_code == 404
    assert client.get(f"/api/products/{pid}/snapshots").json()["summary"]["total"] == 1


# ---- Bulk CSV snapshot import & dashboard summary -----------------------

def test_snapshot_csv_template_and_import(client, platform_ids):
    tpl = client.get("/api/products/snapshots/import-template")
    assert tpl.status_code == 200
    assert "text/csv" in tpl.headers["content-type"]
    assert "captured_at" in tpl.text

    s = platform_ids["Shopee"]
    p = make(
        client, s,
        product_name="CSV Tracked Item",
        product_url="https://shopee.co.id/csv-tracked-item",
    ).json()

    csv_text = "\n".join([
        "product_url,captured_at,price,total_sold,commission_rate,rating,notes",
        "https://www.shopee.co.id/csv-tracked-item?sp_atk=9,2026-12-18 09:00,100000,50,8,4.5,Day 1",
        "https://shopee.co.id/csv-tracked-item,2026-12-19 09:00,95000,90,9,4.6,Day 2",
        "https://shopee.co.id/csv-tracked-item,2026-12-19 09:00,95000,90,9,4.6,Dup timestamp",
        "https://shopee.co.id/unknown-item,2026-12-19 09:00,50000,10,5,4.0,Missing product",
        "https://shopee.co.id/csv-tracked-item,not-a-date,50000,10,5,4.0,Bad date",
    ])
    files = {"file": ("snaps.csv", csv_text.encode("utf-8"), "text/csv")}

    # Dry run
    dry = client.post("/api/products/snapshots/import-csv?dry_run=true", files=files).json()
    assert dry["dry_run"] is True
    assert dry["created"] == 2
    assert dry["skipped_duplicates"] == 1
    assert dry["failed"] == 2
    assert client.get(f"/api/products/{p['id']}/snapshots").json()["summary"]["total"] == 0

    # Commit
    real = client.post("/api/products/snapshots/import-csv", files=files).json()
    assert real["created"] == 2
    hist = client.get(f"/api/products/{p['id']}/snapshots").json()
    assert hist["summary"]["total"] == 2
    assert hist["summary"]["sold_change"] == 40

    # Product synced with Day 2 latest metrics
    updated = client.get(f"/api/products/{p['id']}").json()
    assert updated["current_price"] == "95000.00"
    assert updated["total_sold"] == 90

    # Dashboard summary reflects real counts
    summary = client.get("/api/dashboard/summary").json()
    assert summary["total_products"] == 1
    assert summary["real_products"] == 1
    assert summary["demo_products"] == 0
    assert summary["total_snapshots"] == 2
    assert summary["products_with_history"] == 1
    assert summary["marketplaces"] == 2
