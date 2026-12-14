import json
import urllib.request

from app.assistant import _fetch_wikipedia, _search_live_web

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


def test_wikipedia_and_live_web_parsers(monkeypatch):
    wiki_search = json.dumps({"query": {"search": [{"title": "Quantum computing"}]}})
    wiki_summary = json.dumps(
        {
            "title": "Quantum computing",
            "description": "Type of computation",
            "extract": (
                "Quantum computing uses quantum mechanical phenomena. "
                "Qubits can exist in superposition."
            ),
            "thumbnail": {"source": "https://upload.wikimedia.org/quantum.png"},
            "content_urls": {
                "desktop": {"page": "https://en.wikipedia.org/wiki/Quantum_computing"}
            },
        }
    )
    ddg_html = (
        '<a class="result__a" href="https://duckduckgo.com/l/?uddg=https%3A%2F%2F'
        'agmarknet.gov.in%2Fmango">Mango Mandi Rate</a>'
        '<a class="result__snippet">Retail price is Rs. 133 per kg.</a>'
    )
    rss_xml = (
        "<rss><channel><item>"
        "<title>India Market Prices Update</title>"
        "<link>https://news.example.com/prices</link>"
        "<description>Mangoes at Rs. 133 per kg.</description>"
        "<pubDate>Mon, 14 Dec 2026</pubDate>"
        "</item></channel></rss>"
    )

    def fake_urlopen(req, timeout=4):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "w/api.php" in url:
            return _FakeResp(wiki_search)
        if "rest_v1/page/summary" in url:
            return _FakeResp(wiki_summary)
        if "duckduckgo.com" in url:
            return _FakeResp(ddg_html)
        return _FakeResp(rss_xml)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    card = _fetch_wikipedia("quantum computing")
    assert card is not None
    assert card["title"] == "Quantum computing"
    assert "superposition" in card["summary"]
    assert card["image_url"] == "https://upload.wikimedia.org/quantum.png"

    hits = _search_live_web("Mango 1 kg")
    assert len(hits) == 2
    assert hits[0]["url"] == "https://agmarknet.gov.in/mango"


def test_ask_balla_alexa_plus_universal_knowledge_and_math(client, monkeypatch):
    monkeypatch.setattr(
        "app.assistant._fetch_wikipedia",
        lambda topic: {
            "title": topic.title(),
            "subtitle": "Encyclopedia Knowledge",
            "summary": f"{topic.title()} is a verified knowledge topic with global context.",
            "highlights": [f"Fact 1 about {topic}", f"Fact 2 about {topic}"],
            "image_url": "https://upload.wikimedia.org/sample.png",
            "source_name": "Wikipedia",
            "source_url": f"https://en.wikipedia.org/wiki/{topic.replace(' ', '_')}",
        },
    )
    monkeypatch.setattr(
        "app.assistant._search_live_web",
        lambda topic, suffix="": [
            {
                "title": f"{topic} Live Report",
                "snippet": f"Latest update on {topic} at Rs. 133 per unit.",
                "url": "https://example.com/report",
            }
        ],
    )

    # 1. Universal science / general knowledge question
    sci = client.post("/api/ask-balla", json={"message": "What is quantum computing?"})
    assert sci.status_code == 200
    sdata = sci.json()
    assert sdata["source"] == "wikipedia-live-web"
    assert sdata["knowledge_card"]["title"] == "Quantum Computing"
    assert sdata["knowledge_card"]["source_name"] == "Wikipedia"
    assert len(sdata["web_results"]) == 1

    # 2. Instant math & percentage calculation
    calc = client.post("/api/ask-balla", json={"message": "18% of 1250"})
    assert calc.status_code == 200
    assert "225" in calc.json()["reply"]

    # 3. Typo-tolerant produce origin + calories + 2021-2026 history
    mango = client.post(
        "/api/ask-balla",
        json={"message": "mango historywere it was get and calry and how much"},
    )
    assert mango.status_code == 200
    mdata = mango.json()
    assert mdata["source"] == "web-market-research"
    assert len(mdata["price_history"]) == 6
    assert mdata["knowledge_card"] is not None

    # 4. Full catalog yearly price list
    all_res = client.post("/api/ask-balla", json={"message": "yearly price list all items"})
    assert all_res.status_code == 200
    assert len(all_res.json()["price_history"]) >= 8
