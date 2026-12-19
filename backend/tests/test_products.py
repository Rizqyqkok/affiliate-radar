"""Product API tests (run against affiliate_radar_test, never the dev DB)."""
import pytest


def make(client, platform_id, **overrides):
    body = {"platform_id": platform_id, "product_name": "Wireless Earbuds X1"}
    body.update(overrides)
    return client.post("/api/products", json=body)


# ---- list ---------------------------------------------------------------

def test_list_empty(client):
    r = client.get("/api/products")
    assert r.status_code == 200
    assert r.json() == {
        "items": [], "total": 0, "page": 1, "page_size": 10, "total_pages": 0
    }


# ---- create -------------------------------------------------------------

def test_create_valid_product(client, platform_ids):
    r = make(
        client,
        platform_ids["Shopee"],
        category="Electronics",
        current_price="149000",
        commission_rate="7.5",
        rating="4.8",
        total_sold=120,
        product_url="https://shopee.co.id/example",
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["id"] > 0
    assert data["platform_name"] == "Shopee"
    assert data["current_price"] == "149000.00"
    assert data["commission_rate"] == "7.5000"
    assert data["rating"] == "4.80"
    assert data["total_sold"] == 120
    assert data["created_at"] and data["updated_at"]


def test_optional_fields_stay_null(client, platform_ids):
    r = make(client, platform_ids["Shopee"], category="  ", current_price="")
    assert r.status_code == 201
    data = r.json()
    # Missing values must be NULL, not silently turned into 0.
    for field in ("category", "current_price", "commission_rate", "rating", "total_sold"):
        assert data[field] is None, field


@pytest.mark.parametrize("name", ["", "   "])
def test_empty_name_rejected(client, platform_ids, name):
    r = make(client, platform_ids["Shopee"], product_name=name)
    assert r.status_code == 422


def test_unknown_platform_rejected(client):
    r = make(client, 9999)
    assert r.status_code == 422
    assert "does not exist" in r.text


def test_negative_price_rejected(client, platform_ids):
    assert make(client, platform_ids["Shopee"], current_price="-1").status_code == 422


@pytest.mark.parametrize("value", ["-0.01", "100.01", "250"])
def test_commission_out_of_range_rejected(client, platform_ids, value):
    assert make(client, platform_ids["Shopee"], commission_rate=value).status_code == 422


@pytest.mark.parametrize("field,value", [("rating", "5.1"), ("rating", "-1"), ("total_sold", -5)])
def test_other_ranges_rejected(client, platform_ids, field, value):
    assert make(client, platform_ids["Shopee"], **{field: value}).status_code == 422


def test_bad_url_rejected(client, platform_ids):
    assert make(client, platform_ids["Shopee"], product_url="javascript:alert(1)").status_code == 422


def test_unknown_field_rejected(client, platform_ids):
    assert make(client, platform_ids["Shopee"], hacker_field=1).status_code == 422


def test_duplicate_external_id_conflict(client, platform_ids):
    pid = platform_ids["Shopee"]
    assert make(client, pid, external_id="SKU-1").status_code == 201
    assert make(client, pid, external_id="SKU-1").status_code == 409
    # Same external id on another platform is fine.
    assert make(client, platform_ids["TikTok Shop"], external_id="SKU-1").status_code == 201


# ---- read ---------------------------------------------------------------

def test_get_product(client, platform_ids):
    created = make(client, platform_ids["Shopee"]).json()
    r = client.get(f"/api/products/{created['id']}")
    assert r.status_code == 200
    assert r.json() == created


def test_unknown_product_404(client):
    assert client.get("/api/products/987654").status_code == 404
    assert client.patch("/api/products/987654", json={"brand": "x"}).status_code == 404
    assert client.delete("/api/products/987654").status_code == 404


# ---- update -------------------------------------------------------------

def test_patch_updates_only_supplied_fields(client, platform_ids):
    created = make(
        client, platform_ids["Shopee"], category="Electronics", current_price="100000"
    ).json()
    r = client.patch(f"/api/products/{created['id']}", json={"current_price": "95000"})
    assert r.status_code == 200
    data = r.json()
    assert data["current_price"] == "95000.00"
    assert data["category"] == "Electronics"          # untouched
    assert data["product_name"] == created["product_name"]  # untouched


def test_patch_can_clear_optional_field(client, platform_ids):
    created = make(client, platform_ids["Shopee"], brand="Acme").json()
    r = client.patch(f"/api/products/{created['id']}", json={"brand": None})
    assert r.status_code == 200
    assert r.json()["brand"] is None


def test_patch_rejects_null_required_and_bad_values(client, platform_ids):
    pid = make(client, platform_ids["Shopee"]).json()["id"]
    assert client.patch(f"/api/products/{pid}", json={"product_name": None}).status_code == 422
    assert client.patch(f"/api/products/{pid}", json={"platform_id": 9999}).status_code == 422
    assert client.patch(f"/api/products/{pid}", json={"commission_rate": "101"}).status_code == 422


# ---- delete -------------------------------------------------------------

def test_delete_product(client, platform_ids):
    pid = make(client, platform_ids["Shopee"]).json()["id"]
    assert client.delete(f"/api/products/{pid}").status_code == 204
    assert client.get(f"/api/products/{pid}").status_code == 404


# ---- search / filter / sort / paginate ----------------------------------

@pytest.fixture()
def catalog(client, platform_ids):
    s, t = platform_ids["Shopee"], platform_ids["TikTok Shop"]
    rows = [
        (s, "Wireless Earbuds Pro", "Electronics", "250000"),
        (s, "Kaos Polos Cotton", "Fashion", "45000"),
        (t, "WIRELESS Mouse", "Electronics", "120000"),
        (t, "Serum Wajah 50% Off", "Beauty", "89000"),
        (s, "Rice Cooker Mini", "Home", None),
    ]
    for platform, name, cat, price in rows:
        assert make(client, platform, product_name=name, category=cat, current_price=price).status_code == 201
    return rows


def test_search_case_insensitive(client, catalog):
    r = client.get("/api/products", params={"search": "wireless"}).json()
    assert r["total"] == 2
    assert {i["product_name"] for i in r["items"]} == {"Wireless Earbuds Pro", "WIRELESS Mouse"}


def test_search_literal_percent(client, catalog):
    r = client.get("/api/products", params={"search": "50%"}).json()
    assert r["total"] == 1


def test_platform_filter(client, catalog, platform_ids):
    r = client.get("/api/products", params={"platform_id": platform_ids["TikTok Shop"]}).json()
    assert r["total"] == 2
    assert all(i["platform_name"] == "TikTok Shop" for i in r["items"])


def test_category_filter_and_categories_endpoint(client, catalog):
    r = client.get("/api/products", params={"category": "Electronics"}).json()
    assert r["total"] == 2
    cats = client.get("/api/products/categories").json()
    assert cats == ["Beauty", "Electronics", "Fashion", "Home"]


def test_combined_filters(client, catalog, platform_ids):
    r = client.get(
        "/api/products",
        params={"search": "wireless", "platform_id": platform_ids["Shopee"], "category": "Electronics"},
    ).json()
    assert r["total"] == 1
    assert r["items"][0]["product_name"] == "Wireless Earbuds Pro"


def test_pagination(client, catalog):
    p1 = client.get("/api/products", params={"page_size": 2, "page": 1}).json()
    p3 = client.get("/api/products", params={"page_size": 2, "page": 3}).json()
    assert p1["total"] == 5 and p1["total_pages"] == 3 and len(p1["items"]) == 2
    assert len(p3["items"]) == 1
    all_ids = {i["id"] for page in (1, 2, 3)
               for i in client.get("/api/products", params={"page_size": 2, "page": page}).json()["items"]}
    assert len(all_ids) == 5  # no duplicates / gaps between pages


def test_sorting(client, catalog):
    r = client.get("/api/products", params={"sort_by": "product_name", "sort_order": "asc"}).json()
    names = [i["product_name"] for i in r["items"]]
    assert names == sorted(names, key=str.lower)


@pytest.mark.parametrize(
    "params",
    [
        {"sort_by": "password"},
        {"sort_by": "id; DROP TABLE products"},
        {"sort_order": "sideways"},
        {"page": 0},
        {"page_size": 101},
    ],
)
def test_invalid_query_rejected(client, params):
    assert client.get("/api/products", params=params).status_code == 422


# ---- platforms untouched -------------------------------------------------

def test_platforms_intact(client):
    r = client.get("/api/platforms").json()
    assert [p["name"] for p in r] == ["Shopee", "TikTok Shop"]
