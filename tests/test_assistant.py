import json
import urllib.request

from app.assistant import _fetch_wikipedia, _search_commons_image, _search_live_web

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


def test_wikipedia_commons_and_web_parsers(monkeypatch):
    wiki_search = json.dumps({"query": {"search": [{"title": "Quantum computing"}]}})
    wiki_summary = json.dumps(
        {
            "title": "Quantum computing",
            "description": "Type of computation",
            "extract": "Quantum computing uses qubits in superposition.",
            "content_urls": {
                "desktop": {"page": "https://en.wikipedia.org/wiki/Quantum_computing"}
            },
        }
    )
    commons_resp = json.dumps(
        {
            "query": {
                "pages": {
                    "101": {
                        "title": "File:Quantum_computer.jpg",
                        "imageinfo": [
                            {"thumburl": "https://upload.wikimedia.org/quantum600.jpg"}
                        ],
                    }
                }
            }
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
        if "commons.wikimedia.org" in url:
            return _FakeResp(commons_resp)
        if "w/api.php" in url:
            return _FakeResp(wiki_search)
        if "rest_v1/page/summary" in url:
            return _FakeResp(wiki_summary)
        if "duckduckgo.com" in url:
            return _FakeResp(ddg_html)
        return _FakeResp(rss_xml)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    img = _search_commons_image("Quantum computing")
    assert img == "https://upload.wikimedia.org/quantum600.jpg"

    card = _fetch_wikipedia("quantum computing")
    assert card is not None
    assert card["image_url"] == "https://upload.wikimedia.org/quantum600.jpg"

    hits = _search_live_web("Mango 1 kg")
    assert len(hits) == 2


def test_ask_balla_every_response_has_visual_card(client, monkeypatch):
    monkeypatch.setattr(
        "app.assistant._search_commons_image",
        lambda topic: f"https://upload.wikimedia.org/{topic.replace(' ', '_')}.jpg",
    )
    monkeypatch.setattr(
        "app.assistant._fetch_wikipedia",
        lambda topic: {
            "title": topic.title(),
            "subtitle": "Encyclopedia Knowledge",
            "summary": f"{topic.title()} verified summary.",
            "highlights": [f"Fact about {topic}"],
            "image_url": f"https://upload.wikimedia.org/{topic.replace(' ', '_')}.jpg",
            "source_name": "Wikipedia",
            "source_url": f"https://en.wikipedia.org/wiki/{topic.replace(' ', '_')}",
        },
    )
    monkeypatch.setattr(
        "app.assistant._search_live_web",
        lambda topic, suffix="": [
            {
                "title": f"{topic} Report",
                "snippet": "Latest market quote Rs. 133.",
                "url": "https://example.com/report",
            }
        ],
    )

    for prompt in [
        "What is quantum computing?",
        "price of bread",
        "add 2 milk",
        "yearly price list all items",
        "18% of 1250",
        "mango origin and calories",
    ]:
        res = client.post("/api/ask-balla", json={"message": prompt})
        assert res.status_code == 200
        card = res.json().get("knowledge_card")
        assert card is not None, f"Missing visual card for: {prompt}"
        assert card["image_url"].startswith(("http", "data:image/"))
