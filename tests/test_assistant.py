import urllib.request

from app.assistant import _search_live_web

pytest_plugins = ["tests.test_main"]


class _FakeResp:
    def __init__(self, body: str):
        self._body = body.encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_search_live_web_parses_ddg_and_rss(monkeypatch):
    ddg_html = (
        '<a class="result__a" href="https://duckduckgo.com/l/?uddg=https%3A%2F%2F'
        'agmarknet.gov.in%2Ftomato">Tomato Mandi Rate</a>'
        '<a class="result__snippet">Retail price is Rs. 40 per kg today.</a>'
    )
    rss_xml = (
        "<rss><channel><item>"
        "<title>India Retail Food Prices Update</title>"
        "<link>https://news.example.com/food-prices</link>"
        "<description>Tomatoes at Rs. 42 per kg across metros.</description>"
        "<pubDate>Mon, 14 Dec 2026</pubDate>"
        "</item></channel></rss>"
    )

    def fake_urlopen(req, timeout=4):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "duckduckgo.com" in url:
            return _FakeResp(ddg_html)
        return _FakeResp(rss_xml)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    hits = _search_live_web("Tomatoes 1 kg")
    assert len(hits) == 2
    assert hits[0]["url"] == "https://agmarknet.gov.in/tomato"
    assert "Rs. 40" in hits[0]["snippet"]
    assert hits[1]["url"] == "https://news.example.com/food-prices"


def test_ask_balla_live_web_and_dynamic_items(client, monkeypatch):
    monkeypatch.setattr(
        "app.assistant._search_live_web",
        lambda topic: [
            {
                "title": f"{topic} Wholesale & Retail Price Report India",
                "snippet": f"Current retail benchmark for {topic} is Rs. 60 per unit.",
                "url": "https://example.com/mandi-report",
            }
        ],
    )

    milk_res = client.post(
        "/api/ask-balla",
        json={
            "message": (
                "Milk price history to view the 2021-2026 market comparison table live"
            )
        },
    )
    assert milk_res.status_code == 200
    milk_data = milk_res.json()
    assert milk_data["source"] == "web-market-research"
    assert len(milk_data["price_history"]) == 6
    assert len(milk_data["web_results"]) == 1
    assert "mandi-report" in milk_data["web_results"][0]["url"]

    created = client.post(
        "/api/products",
        json={
            "sku": "FRT-MANGO-1K",
            "name": "Banganapalli Mangoes",
            "category": "Fruits & Veg",
            "unit": "1 kg",
            "description": "Sweet Andhra Banganapalli mangoes",
            "price_inr": 120,
            "mrp_inr": 150,
            "stock": 25,
            "delivery_mins": 10,
            "icon": "produce",
        },
    )
    assert created.status_code == 201

    mango_res = client.post(
        "/api/ask-balla",
        json={"message": "research Banganapalli mangoes price history over the net"},
    )
    assert mango_res.status_code == 200
    mango_data = mango_res.json()
    assert "Banganapalli Mangoes" in mango_data["reply"]
    assert len(mango_data["price_history"]) == 6
    assert mango_data["price_history"][-1]["store_inr"] == "Rs. 120"

    all_res = client.post(
        "/api/ask-balla",
        json={"message": "yearly price list all items"},
    )
    assert all_res.status_code == 200
    all_rows = all_res.json()["price_history"]
    assert any("Banganapalli Mangoes" in row["year"] for row in all_rows)

    custom_res = client.post(
        "/api/ask-balla",
        json={"message": "research dragon fruit price over the net"},
    )
    assert custom_res.status_code == 200
    assert custom_res.json()["price_history"][-1]["store_inr"] == "Not in store"
