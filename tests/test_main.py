from fastapi.testclient import TestClient
import pytest

from app import db
import app.main as main_mod


@pytest.fixture()
def client(tmp_path):
    db.set_db_path(str(tmp_path / "test_catalog.db"))
    db.init_db()
    main_mod.SIMULATED_ERROR_RATE = 0.0
    with TestClient(main_mod.app) as test_client:
        yield test_client


def test_storefront_html(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "Balla Neu" in res.text
    assert "Product Studio" in res.text


def test_healthz_and_version(client):
    assert client.get("/healthz").json()["status"] == "ok"
    res = client.get("/version")
    assert res.status_code == 200
    assert res.json()["service"] == "catalog-service"


def test_legacy_items_and_simulated_failure(client):
    res = client.get("/items")
    assert res.status_code == 200
    assert len(res.json()["items"]) == 6

    main_mod.SIMULATED_ERROR_RATE = 1.0
    assert client.get("/items").status_code == 500
    assert client.get("/api/products").status_code == 500
    main_mod.SIMULATED_ERROR_RATE = 0.0


def test_product_search_filter_and_detail(client):
    res = client.get("/api/products", params={"category": "Sensors"})
    assert res.status_code == 200
    assert all(p["category"] == "Sensors" for p in res.json()["products"])

    search_res = client.get("/api/products", params={"q": "Gateway"})
    assert len(search_res.json()["products"]) == 1

    assert client.get("/api/products/1").status_code == 200
    assert client.get("/api/products/999").status_code == 404


def test_create_update_delete_custom_product(client):
    new_prod = {
        "sku": "MY-001",
        "name": "Custom Smart Watch",
        "category": "Wearables",
        "description": "AMOLED display with heart-rate and SpO2 tracking.",
        "price_inr": 3999,
        "mrp_inr": 5999,
        "stock": 15,
        "icon": "compute",
        "image_url": "https://example.com/watch.jpg",
    }
    created = client.post("/api/products", json=new_prod)
    assert created.status_code == 201
    prod = created.json()
    pid = prod["id"]
    assert prod["sku"] == "MY-001"
    assert prod["neucoins"] == 200

    # Duplicate SKU rejected
    assert client.post("/api/products", json=new_prod).status_code == 400

    # Update product
    updated_payload = new_prod | {"name": "Custom Smart Watch Pro", "price_inr": 4499}
    updated = client.put(f"/api/products/{pid}", json=updated_payload)
    assert updated.status_code == 200
    assert updated.json()["name"] == "Custom Smart Watch Pro"

    # Update error cases: duplicate SKU & missing ID
    dup_update = new_prod | {"sku": "SNS-101"}
    assert client.put(f"/api/products/{pid}", json=dup_update).status_code == 400
    assert client.put("/api/products/999", json=updated_payload).status_code == 404

    # Delete product & verify missing delete returns 404
    assert client.delete(f"/api/products/{pid}").status_code == 200
    assert client.delete(f"/api/products/{pid}").status_code == 404


def test_purchase_order_flow_and_stock_deduction(client):
    before = client.get("/api/products/1").json()["stock"]
    order_payload = {
        "customer_name": "Suresh Varma",
        "customer_email": "buyer@balla.world",
        "shipping_address": "Bhimavaram, Andhra Pradesh",
        "payment_method": "UPI",
        "items": [{"product_id": 1, "quantity": 2}],
    }
    res = client.post("/api/orders", json=order_payload)
    assert res.status_code == 201
    order = res.json()
    assert order["order_id"].startswith("ORD-")
    assert order["subtotal_inr"] == 9000
    assert order["tax_inr"] == 1620
    assert order["total_inr"] == 10620
    assert order["neucoins_earned"] == 450

    after = client.get("/api/products/1").json()["stock"]
    assert after == before - 2

    orders_res = client.get("/api/orders")
    assert orders_res.status_code == 200
    assert len(orders_res.json()["orders"]) == 1


def test_order_validation_errors(client):
    bad_product = {
        "customer_name": "Test Buyer",
        "customer_email": "test@balla.world",
        "shipping_address": "Hyderabad, India",
        "payment_method": "CARD",
        "items": [{"product_id": 999, "quantity": 1}],
    }
    assert client.post("/api/orders", json=bad_product).status_code == 404

    too_many = {
        "customer_name": "Test Buyer",
        "customer_email": "test@balla.world",
        "shipping_address": "Hyderabad, India",
        "payment_method": "COD",
        "items": [{"product_id": 3, "quantity": 50}],
    }
    assert client.post("/api/orders", json=too_many).status_code == 400


def test_metrics_endpoint(client):
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "catalog_http_requests_total" in res.text
    assert "catalog_orders_total" in res.text
