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
    assert "BallaBlink" in res.text
    assert "Delivery in 10 minutes" in res.text


def test_healthz_and_version(client):
    assert client.get("/healthz").json()["status"] == "ok"
    res = client.get("/version")
    assert res.status_code == 200
    assert res.json()["service"] == "catalog-service"


def test_legacy_items_and_simulated_failure(client):
    res = client.get("/items")
    assert res.status_code == 200
    assert len(res.json()["items"]) == 8

    main_mod.SIMULATED_ERROR_RATE = 1.0
    assert client.get("/items").status_code == 500
    assert client.get("/api/products").status_code == 500
    main_mod.SIMULATED_ERROR_RATE = 0.0


def test_product_search_filter_and_detail(client):
    res = client.get("/api/products", params={"category": "Dairy & Bread"})
    assert res.status_code == 200
    assert len(res.json()["products"]) == 2

    search_res = client.get("/api/products", params={"q": "Tomatoes"})
    assert len(search_res.json()["products"]) == 1

    assert client.get("/api/products/1").status_code == 200
    assert client.get("/api/products/999").status_code == 404


def test_create_update_delete_grocery_item(client):
    new_item = {
        "sku": "FRT-901",
        "name": "Banganapalli Mangoes",
        "category": "Fruits & Veg",
        "unit": "1 kg",
        "description": "Naturally ripened sweet mangoes from Andhra orchards.",
        "price_inr": 140,
        "mrp_inr": 180,
        "stock": 25,
        "delivery_mins": 9,
        "icon": "produce",
        "image_url": "https://example.com/mango.jpg",
    }
    created = client.post("/api/products", json=new_item)
    assert created.status_code == 201
    prod = created.json()
    pid = prod["id"]
    assert prod["unit"] == "1 kg"
    assert prod["delivery_mins"] == 9

    assert client.post("/api/products", json=new_item).status_code == 400

    updated_payload = new_item | {"name": "Organic Banganapalli Mangoes", "price_inr": 160}
    updated = client.put(f"/api/products/{pid}", json=updated_payload)
    assert updated.status_code == 200
    assert updated.json()["name"] == "Organic Banganapalli Mangoes"

    dup_update = new_item | {"sku": "DRY-101"}
    assert client.put(f"/api/products/{pid}", json=dup_update).status_code == 400
    assert client.put("/api/products/999", json=updated_payload).status_code == 404

    assert client.delete(f"/api/products/{pid}").status_code == 200
    assert client.delete(f"/api/products/{pid}").status_code == 404


def test_quick_commerce_order_fees_and_free_delivery(client):
    # Small order (< Rs. 199) incurs Rs. 25 delivery fee + Rs. 5 handling + 5% GST
    before_milk = client.get("/api/products/1").json()["stock"]
    small_order = client.post(
        "/api/orders",
        json={
            "customer_name": "Suresh Varma",
            "customer_email": "buyer@balla.world",
            "shipping_address": "Bhimavaram, AP",
            "payment_method": "UPI",
            "items": [{"product_id": 1, "quantity": 2}],
        },
    )
    assert small_order.status_code == 201
    order1 = small_order.json()
    assert order1["order_id"].startswith("BLK-")
    assert order1["subtotal_inr"] == 56
    assert order1["delivery_fee_inr"] == 25
    assert order1["handling_fee_inr"] == 5
    assert order1["tax_inr"] == 3
    assert order1["total_inr"] == 89
    assert client.get("/api/products/1").json()["stock"] == before_milk - 2

    # Order >= Rs. 199 unlocks FREE delivery
    big_order = client.post(
        "/api/orders",
        json={
            "customer_name": "Suresh Varma",
            "customer_email": "buyer@balla.world",
            "shipping_address": "Bhimavaram, AP",
            "payment_method": "CARD",
            "items": [{"product_id": 7, "quantity": 1}],
        },
    )
    assert big_order.status_code == 201
    order2 = big_order.json()
    assert order2["subtotal_inr"] == 265
    assert order2["delivery_fee_inr"] == 0
    assert order2["handling_fee_inr"] == 5
    assert order2["tax_inr"] == 13
    assert order2["total_inr"] == 283

    assert len(client.get("/api/orders").json()["orders"]) == 2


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
        "items": [{"product_id": 7, "quantity": 50}],
    }
    assert client.post("/api/orders", json=too_many).status_code == 400


def test_metrics_endpoint(client):
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "catalog_http_requests_total" in res.text
    assert "catalog_orders_total" in res.text


def test_ask_balla_widget_and_voice_commands(client):
    js_res = client.get("/ask-balla.js")
    assert js_res.status_code == 200
    assert "Ask Balla" in js_res.text

    greet = client.post("/api/ask-balla", json={"message": "Hey Balla hello"})
    assert greet.status_code == 200
    assert "Ask Balla" in greet.json()["reply"]

    add_cmd = client.post("/api/ask-balla", json={"message": "Hey Balla add 2 milk"})
    assert add_cmd.status_code == 200
    assert add_cmd.json()["action"]["type"] == "add_to_cart"
    assert add_cmd.json()["action"]["quantity"] == 2

    budget = client.post("/api/ask-balla", json={"message": "items under 50"})
    assert budget.status_code == 200
    assert "under Rs. 50" in budget.json()["reply"]

    aisle = client.post("/api/ask-balla", json={"message": "show cold drinks"})
    assert aisle.status_code == 200
    assert aisle.json()["action"] == {
        "type": "filter_category",
        "category": "Cold Drinks",
    }

    cart_cmd = client.post(
        "/api/ask-balla",
        json={
            "message": "open my cart",
            "cart": [{"product_id": 1, "price_inr": 28, "quantity": 2}],
        },
    )
    assert cart_cmd.status_code == 200
    assert cart_cmd.json()["action"]["type"] == "open_cart"
    assert "Rs. 56" in cart_cmd.json()["reply"]

    orders_cmd = client.post("/api/ask-balla", json={"message": "track my orders"})
    assert orders_cmd.json()["action"]["type"] == "open_orders"

    delivery_cmd = client.post("/api/ask-balla", json={"message": "free delivery?"})
    assert "199" in delivery_cmd.json()["reply"]

    deals_cmd = client.post("/api/ask-balla", json={"message": "show best deals"})
    assert "off" in deals_cmd.json()["reply"].lower()

    price_cmd = client.post("/api/ask-balla", json={"message": "price of tomatoes"})
    assert "Tomatoes" in price_cmd.json()["reply"]


def test_ask_balla_price_and_product_details(client):
    tomato_price = client.post("/api/ask-balla", json={"message": "price of tomatoes"})
    assert tomato_price.status_code == 200
    body = tomato_price.json()["reply"]
    assert "Tomatoes" in body
    assert "Rs. 42" in body
    assert "MRP Rs. 56" in body
    assert "25% off" in body

    # Ensure category words like "bread" or "atta" return product price details instead of aisle filter
    bread_price = client.post("/api/ask-balla", json={"message": "what is the price of bread?"})
    assert bread_price.status_code == 200
    assert "Harvest Gold" in bread_price.json()["reply"]
    assert "Rs. 55" in bread_price.json()["reply"]

    coke_price = client.post("/api/ask-balla", json={"message": "how much is coke"})
    assert coke_price.status_code == 200
    assert "Coca-Cola" in coke_price.json()["reply"]
    assert "Rs. 38" in coke_price.json()["reply"]

    all_prices = client.post("/api/ask-balla", json={"message": "show all prices"})
    assert all_prices.status_code == 200
    assert "current dark store prices" in all_prices.json()["reply"].lower()


def test_ask_balla_yearly_market_history(client, monkeypatch):
    monkeypatch.setattr(
        "app.assistant._fetch_live_web_market",
        lambda topic: {
            "snippet": f"Live market benchmark data for {topic}.",
            "url": "https://example.com/market",
        },
    )

    milk_hist = client.post(
        "/api/ask-balla",
        json={"message": "research milk price history over the net"},
    )
    assert milk_hist.status_code == 200
    data = milk_hist.json()
    assert data["source"] == "web-market-research"
    assert len(data["price_history"]) == 6
    assert data["price_history"][0]["year"] == "2021"
    assert data["price_history"][-1]["year"] == "2026"
    assert "Rs. 23" in data["reply"]

    yearly_all = client.post(
        "/api/ask-balla",
        json={"message": "real time price list every year by real market"},
    )
    assert yearly_all.status_code == 200
    all_data = yearly_all.json()
    assert len(all_data["price_history"]) == 5
    assert "2021-2026" in all_data["reply"]
