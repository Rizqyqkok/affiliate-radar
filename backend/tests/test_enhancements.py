"""Tests for Phase 2 hardening: category normalisation, duplicate URL blocking, CSV import."""
from app.utils.normalize import normalize_product_url


def make(client, platform_id, **overrides):
    body = {"platform_id": platform_id, "product_name": "Sample Product"}
    body.update(overrides)
    return client.post("/api/products", json=body)


# ---- category normalisation ---------------------------------------------

def test_category_reuses_existing_spelling(client, platform_ids):
    s, t = platform_ids["Shopee"], platform_ids["TikTok Shop"]
    r1 = make(client, s, product_name="Item A", category="Electronics")
    r2 = make(client, t, product_name="Item B", category="  electronics  ")
    r3 = make(client, s, product_name="Item C", category="ELECTRONICS")
    assert r1.status_code == 201
    assert r2.status_code == 201 and r2.json()["category"] == "Electronics"
    assert r3.status_code == 201 and r3.json()["category"] == "Electronics"
    assert client.get("/api/products/categories").json() == ["Electronics"]


def test_category_collapses_spaces_and_matches_filter(client, platform_ids):
    s = platform_ids["Shopee"]
    r1 = make(client, s, product_name="Lampu Meja", category="  Home   Decor ")
    assert r1.status_code == 201
    assert r1.json()["category"] == "Home Decor"

    r2 = make(client, s, product_name="Vas Bunga", category="home decor")
    assert r2.status_code == 201
    assert r2.json()["category"] == "Home Decor"

    filtered = client.get("/api/products", params={"category": "home   decor"}).json()
    assert filtered["total"] == 2


def test_patch_canonicalizes_category(client, platform_ids):
    s = platform_ids["Shopee"]
    make(client, s, product_name="Item 1", category="Skincare")
    p2 = make(client, s, product_name="Item 2", category="Beauty").json()

    r = client.patch(f"/api/products/{p2['id']}", json={"category": "skincare"})
    assert r.status_code == 200
    assert r.json()["category"] == "Skincare"


# ---- duplicate product URL prevention -----------------------------------

def test_url_normalizer_marketplace_tracking_vs_generic_query():
    assert normalize_product_url(
        "https://shopee.co.id/Earbuds-i.12.34?sp_atk=abc&xptdk=xyz"
    ) == normalize_product_url(
        "http://www.shopee.co.id/Earbuds-i.12.34/#reviews"
    )
    assert normalize_product_url(
        "https://m.tiktok.com/v/12345?utm_source=copy"
    ) == normalize_product_url(
        "https://tiktok.com/v/12345/"
    )
    # Non-marketplace sites keep query strings so different ?id= aren't merged.
    assert normalize_product_url(
        "https://example.com/item?id=1"
    ) != normalize_product_url(
        "https://example.com/item?id=2"
    )


def test_duplicate_url_rejected_with_clear_409(client, platform_ids):
    s, t = platform_ids["Shopee"], platform_ids["TikTok Shop"]
    first = make(
        client,
        s,
        product_name="Earbuds Asli",
        product_url="https://shopee.co.id/Earbuds-i.100.200?sp_atk=abc",
    )
    assert first.status_code == 201
    first_id = first.json()["id"]

    # Same product with different scheme, www, trailing slash & tracking params.
    dup = make(
        client,
        t,
        product_name="Earbuds Duplikat",
        product_url="http://www.shopee.co.id/Earbuds-i.100.200/#top",
    )
    assert dup.status_code == 409
    detail = dup.json()["detail"]
    assert detail["field"] == "product_url"
    assert detail["existing_product_id"] == first_id
    assert "Earbuds Asli" in detail["message"]


def test_patch_url_conflict_and_self_update(client, platform_ids):
    s = platform_ids["Shopee"]
    p1 = make(
        client, s, product_name="P1", product_url="https://shopee.co.id/item-1"
    ).json()
    p2 = make(
        client, s, product_name="P2", product_url="https://shopee.co.id/item-2"
    ).json()

    # Updating P1's own URL to normalized equivalent is allowed.
    ok = client.patch(
        f"/api/products/{p1['id']}",
        json={"product_url": "https://www.shopee.co.id/item-1/?sp_atk=999"},
    )
    assert ok.status_code == 200

    # Changing P2's URL to P1's URL is blocked.
    conflict = client.patch(
        f"/api/products/{p2['id']}",
        json={"product_url": "https://shopee.co.id/item-1"},
    )
    assert conflict.status_code == 409

    # Clearing P1's URL frees it up.
    assert client.patch(f"/api/products/{p1['id']}", json={"product_url": None}).status_code == 200
    assert client.patch(
        f"/api/products/{p2['id']}",
        json={"product_url": "https://shopee.co.id/item-1"},
    ).status_code == 200


def test_multiple_null_urls_allowed(client, platform_ids):
    s = platform_ids["Shopee"]
    assert make(client, s, product_name="No URL 1").status_code == 201
    assert make(client, s, product_name="No URL 2").status_code == 201


# ---- CSV import ---------------------------------------------------------

def test_download_csv_template(client):
    r = client.get("/api/products/import-template")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    assert "product_name,platform" in r.text


def test_csv_import_dry_run_and_commit(client, platform_ids):
    # Pre-existing product to test DB duplicate detection + category reuse.
    make(
        client,
        platform_ids["Shopee"],
        product_name="Existing Earbuds",
        category="Electronics",
        product_url="https://shopee.co.id/earbuds-1",
    )

    csv_text = "\n".join([
        "product_name,platform,category,current_price,commission_rate,rating,product_url",
        "Mouse Wireless,TikTok Shop,electronics,89000,7.5,4.8,https://tiktok.com/shop/mouse-1",
        "Keyboard Mini,Shopee,ELECTRONICS,250000,5,4.9,https://shopee.co.id/kb-1",
        "Duplicate DB URL,Shopee,Electronics,100000,5,4.5,https://www.shopee.co.id/earbuds-1?sp_atk=1",
        "Duplicate In CSV,TikTok Shop,Electronics,90000,5,4.5,https://www.tiktok.com/shop/mouse-1/",
        "Bad Price,Shopee,Home,-5000,5,4.5,",
        "Bad Platform,Tokopedia,Home,50000,5,4.5,",
        ",Shopee,Home,50000,5,4.5,",
    ])

    files = {"file": ("products.csv", csv_text.encode("utf-8"), "text/csv")}

    # Dry run: reports exact counts, writes nothing.
    preview = client.post("/api/products/import-csv?dry_run=true", files=files)
    assert preview.status_code == 200, preview.text
    p = preview.json()
    assert p["dry_run"] is True
    assert p["total_rows"] == 7
    assert p["created"] == 2
    assert p["skipped_duplicates"] == 2
    assert p["failed"] == 3
    assert len(p["issues"]) == 5
    assert [i["row"] for i in p["issues"]] == [4, 5, 6, 7, 8]
    assert client.get("/api/products").json()["total"] == 1  # untouched

    # Actual import: writes the 2 valid rows.
    res = client.post("/api/products/import-csv", files=files)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["dry_run"] is False
    assert body["created"] == 2
    assert body["skipped_duplicates"] == 2
    assert body["failed"] == 3

    listed = client.get("/api/products").json()
    assert listed["total"] == 3
    # Category casing unified to "Electronics" for all 3 items.
    assert client.get("/api/products/categories").json() == ["Electronics"]


def test_csv_import_semicolon_bom_indonesian_headers(client):
    csv_text = (
        "nama_produk;marketplace;kategori;harga;komisi;link_produk\n"
        "Serum Vitamin C;TikTok Shop;Beauty;75000;12.5;https://tiktok.com/shop/serum-c\n"
        "Toner Gentle;Shopee;beauty;65000;10;\n"
    )
    raw = csv_text.encode("utf-8-sig")
    r = client.post(
        "/api/products/import-csv",
        files={"file": ("excel-id.csv", raw, "text/csv")},
    )
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 2
    assert client.get("/api/products/categories").json() == ["Beauty"]


def test_csv_import_rejects_bad_files(client):
    # Empty file
    r1 = client.post("/api/products/import-csv", files={"file": ("empty.csv", b"", "text/csv")})
    assert r1.status_code == 400

    # Non-UTF-8 binary
    r2 = client.post("/api/products/import-csv", files={"file": ("bad.xlsx", b"\x80\x81\x82\xff", "application/octet-stream")})
    assert r2.status_code == 400

    # Missing required columns
    r3 = client.post("/api/products/import-csv", files={"file": ("cols.csv", b"category,price\nBeauty,50000\n", "text/csv")})
    assert r3.status_code == 400


# ---- product image upload & serving -------------------------------------

# Minimal valid 1x1 PNG bytes.
TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_upload_image_attach_serve_and_cleanup(client, platform_ids):
    from app.services.image_service import PRODUCT_UPLOAD_DIR, UPLOAD_URL_PREFIX

    up = client.post(
        "/api/products/upload-image",
        files={"file": ("photo.png", TINY_PNG, "image/png")},
    )
    assert up.status_code == 201, up.text
    image_url = up.json()["image_url"]
    assert image_url.startswith(UPLOAD_URL_PREFIX)
    assert image_url.endswith(".png")

    # Uploaded image is served via /uploads
    served = client.get(image_url)
    assert served.status_code == 200
    assert served.content == TINY_PNG

    # Can attach uploaded image to a product
    created = make(client, platform_ids["Shopee"], product_name="With Photo", image_url=image_url)
    assert created.status_code == 201
    pid = created.json()["id"]

    # Deleting the product removes the unused local image file
    saved_path = PRODUCT_UPLOAD_DIR / image_url[len(UPLOAD_URL_PREFIX):]
    assert saved_path.exists()
    assert client.delete(f"/api/products/{pid}").status_code == 204
    assert not saved_path.exists()


def test_upload_image_rejects_invalid_files(client):
    # Fake PNG (actually text/script)
    r1 = client.post(
        "/api/products/upload-image",
        files={"file": ("evil.png", b"<script>alert(1)</script>", "image/png")},
    )
    assert r1.status_code == 400

    # Empty file
    r2 = client.post(
        "/api/products/upload-image",
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert r2.status_code == 400


def test_image_url_rejects_traversal_and_allows_demo_static(client, platform_ids):
    s = platform_ids["Shopee"]
    assert make(client, s, image_url="/uploads/products/../../.env").status_code == 422
    assert make(client, s, image_url="javascript:alert(1)").status_code == 422

    ok = make(client, s, image_url="/static/demo/demo-earbuds.svg")
    assert ok.status_code == 201
    assert client.get("/static/demo/demo-earbuds.svg").status_code == 200


def test_lookup_product_by_normalized_url(client, platform_ids):
    s = platform_ids["Shopee"]
    created = make(
        client,
        s,
        product_name="Earbuds Lookup",
        product_url="https://shopee.co.id/earbuds-lookup-i.1.2?sp_atk=aaa",
    ).json()

    # Different scheme, www, and tracking query -> still finds the saved product
    found = client.get(
        "/api/products/lookup-url",
        params={"url": "http://www.shopee.co.id/earbuds-lookup-i.1.2/?xptdk=zzz"},
    )
    assert found.status_code == 200
    assert found.json()["id"] == created["id"]

    # Unknown URL -> null
    missing = client.get(
        "/api/products/lookup-url",
        params={"url": "https://shopee.co.id/does-not-exist"},
    )
    assert missing.status_code == 200
    assert missing.json() is None


def test_preset_categories_separate_from_saved_categories(client, platform_ids):
    presets = client.get("/api/products/preset-categories")
    assert presets.status_code == 200
    items = presets.json()
    assert "Hijab Daily" in items
    assert "Celana Kulot & Loose" in items
    assert "Rok Panjang" in items
    assert len(items) == len(set(items))

    # Empty DB still returns [] for saved /categories
    assert client.get("/api/products/categories").json() == []

    # Saving a preset category with different casing canonicalizes cleanly to the preset spelling
    r = make(client, platform_ids["Shopee"], product_name="Pashmina Kaos", category="hijab daily")
    assert r.status_code == 201
    assert client.get("/api/products/categories").json() == ["Hijab Daily"]


def test_auto_categorize_only_fills_missing_and_skips_unrelated(client, platform_ids):
    s = platform_ids["Shopee"]
    p_dress = make(client, s, product_name="Rania Gamis Dress Rayon").json()
    p_rain = make(client, s, product_name="Jas Hujan Setelan Anti Rembes").json()
    p_keep = make(client, s, product_name="Gamis Pesta", category="Custom Kategori").json()

    res = client.post("/api/products/auto-categorize").json()
    assert res["updated"] == 1
    assert res["skipped"] == 1

    assert client.get(f"/api/products/{p_dress['id']}").json()["category"] == "Gamis & Dress"
    assert client.get(f"/api/products/{p_rain['id']}").json()["category"] is None
    assert client.get(f"/api/products/{p_keep['id']}").json()["category"] == "Custom Kategori"

