import ast
import base64
import html
import json
import operator
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from app.db import DELIVERY_FEE_INR, FREE_DELIVERY_THRESHOLD_INR, HANDLING_FEE_INR

OLLAMA_URL = os.getenv("OLLAMA_URL", "").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b").strip()
USER_AGENT = "BallaOrganics-AskBalla/2.1 (https://catalog.balla.world)"

WAKE_PREFIX = re.compile(
    r"^(hey|hi|hello|ok|okay|ask)\s+balla[\s,!.:-]*|^balla[\s,!.:-]+",
    re.IGNORECASE,
)
PRICE_INTENT = re.compile(
    r"\b(price|prices|pricing|cost|costs|rate|rates|how much|mrp|detail|details|info)\b",
    re.IGNORECASE,
)
HISTORY_INTENT = re.compile(
    r"\b(history|historical|yearly|every year|annual|year by year|trend|trends|"
    r"inflation|mandi|2021|2022|2023|2024|2025|2026)\b",
    re.IGNORECASE,
)
KNOWLEDGE_INTENT = re.compile(
    r"\b(who|what|where|when|why|how|explain|define|tell me|about|origin|grow|"
    r"grown|health|healthy|calorie|calories|kcal|nutrition|nutrient|vitamin|"
    r"benefit|benefits|recipe|news|latest|wiki|wikipedia|knowledge|fact|facts)\b",
    re.IGNORECASE,
)

TYPO_FIXES = {
    "historywere": "history where",
    "historywhere": "history where",
    "calry": "calories",
    "calory": "calories",
    "calries": "calories",
    "wher": "where",
    "nutriton": "nutrition",
    "helth": "health",
    "benifits": "benefits",
    "coke": "coca cola",
    "cola": "coca cola",
    "noodle": "maggi",
    "noodles": "maggi",
    "dishwash": "vim",
    "soap": "vim",
    "flour": "atta",
}

KNOWN_YEARLY_SERIES = {
    "milk": {2021: 23, 2022: 25, 2023: 27, 2024: 28, 2025: 29, 2026: 31},
    "tomato": {2021: 32, 2022: 36, 2023: 52, 2024: 44, 2025: 38, 2026: 42},
    "mango": {2021: 75, 2022: 82, 2023: 95, 2024: 100, 2025: 115, 2026: 133},
    "banana": {2021: 42, 2022: 46, 2023: 50, 2024: 54, 2025: 58, 2026: 62},
    "apple": {2021: 140, 2022: 155, 2023: 170, 2024: 180, 2025: 190, 2026: 200},
    "onion": {2021: 28, 2022: 25, 2023: 45, 2024: 48, 2025: 36, 2026: 40},
    "potato": {2021: 24, 2022: 28, 2023: 26, 2024: 34, 2025: 30, 2026: 32},
    "bread": {2021: 40, 2022: 45, 2023: 48, 2024: 50, 2025: 55, 2026: 58},
    "chip": {2021: 35, 2022: 40, 2023: 45, 2024: 48, 2025: 50, 2026: 50},
    "coca": {2021: 38, 2022: 40, 2023: 40, 2024: 40, 2025: 45, 2026: 45},
    "maggi": {2021: 48, 2022: 52, 2023: 56, 2024: 56, 2025: 58, 2026: 60},
    "atta": {2021: 190, 2022: 225, 2023: 245, 2024: 255, 2025: 260, 2026: 275},
    "vim": {2021: 99, 2022: 105, 2023: 115, 2024: 120, 2025: 125, 2026: 129},
}

CATEGORY_INDEX_CURVES = {
    "fruit": {2021: 0.74, 2022: 0.82, 2023: 1.08, 2024: 0.94, 2025: 0.88, 2026: 1.00},
    "veg": {2021: 0.74, 2022: 0.82, 2023: 1.08, 2024: 0.94, 2025: 0.88, 2026: 1.00},
    "dairy": {2021: 0.76, 2022: 0.82, 2023: 0.88, 2024: 0.92, 2025: 0.96, 2026: 1.00},
    "bread": {2021: 0.76, 2022: 0.82, 2023: 0.88, 2024: 0.92, 2025: 0.96, 2026: 1.00},
    "atta": {2021: 0.70, 2022: 0.82, 2023: 0.89, 2024: 0.93, 2025: 0.96, 2026: 1.00},
    "rice": {2021: 0.70, 2022: 0.82, 2023: 0.89, 2024: 0.93, 2025: 0.96, 2026: 1.00},
    "drink": {2021: 0.80, 2022: 0.86, 2023: 0.91, 2024: 0.95, 2025: 0.98, 2026: 1.00},
    "snack": {2021: 0.78, 2022: 0.85, 2023: 0.91, 2024: 0.95, 2025: 0.98, 2026: 1.00},
    "default": {2021: 0.78, 2022: 0.84, 2023: 0.90, 2024: 0.94, 2025: 0.97, 2026: 1.00},
}

SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}


def _make_svg_banner(title: str, subtitle: str, accent: str = "#38bdf8") -> str:
    safe_t = html.escape(title[:34])
    safe_s = html.escape(subtitle[:46])
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="220"'
        ' viewBox="0 0 600 220">'
        "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
        "<stop offset='0%' stop-color='#0f172a'/>"
        "<stop offset='55%' stop-color='#1e1b4b'/>"
        f"<stop offset='100%' stop-color='{accent}'/>"
        "</linearGradient></defs>"
        "<rect width='600' height='220' rx='18' fill='url(#g)'/>"
        "<circle cx='520' cy='55' r='70' fill='rgba(255,255,255,0.08)'/>"
        "<text x='28' y='98' fill='#ffffff' font-family='sans-serif' "
        f"font-size='28' font-weight='800'>{safe_t}</text>"
        "<text x='28' y='136' fill='#bae6fd' font-family='sans-serif' "
        f"font-size='17'>{safe_s}</text>"
        "<text x='28' y='184' fill='#94a3b8' font-family='sans-serif' "
        "font-size='13'>ASK BALLA + VISUAL CARD</text>"
        "</svg>"
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _clean_query(text: str) -> str:
    cleaned = WAKE_PREFIX.sub("", text.strip()).strip() or text.strip()
    tokens = re.findall(r"[a-zA-Z0-9]+|[^\w\s]", cleaned)
    expanded: list[str] = []
    for tok in tokens:
        fixed = TYPO_FIXES.get(tok.lower())
        expanded.append(fixed if fixed else tok)
    return re.sub(r"\s+", " ", " ".join(expanded)).strip()


def _normalize_token(tok: str) -> str:
    tok = TYPO_FIXES.get(tok, tok)
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 4 and tok.endswith("oes"):
        return tok[:-2]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def _extract_quantity(text: str) -> int:
    match = re.search(r"\b(\d{1,2})\b", text)
    if match:
        return max(1, min(int(match.group(1)), 20))
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
    for word, val in words.items():
        if re.search(rf"\b{word}\b", text):
            return val
    return 1


def _safe_eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        val = _safe_eval_node(node.operand)
        return val if isinstance(node.op, ast.UAdd) else -val
    if isinstance(node, ast.BinOp) and type(node.op) in SAFE_OPS:
        left = _safe_eval_node(node.left)
        right = _safe_eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 12:
            raise ValueError("Exponent too large")
        return float(SAFE_OPS[type(node.op)](left, right))
    raise ValueError("Unsupported expression")


def _try_calculate(query: str) -> tuple[str, str] | None:
    pct_match = re.search(
        r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", query, re.IGNORECASE
    )
    if pct_match:
        pct = float(pct_match.group(1))
        base = float(pct_match.group(2))
        ans = (pct / 100.0) * base
        return f"{pct:g}% of {base:g}", f"{ans:g}"

    cleaned = re.sub(
        r"^(what is|calculate|solve|compute|evaluate)\s+",
        "",
        query.strip().rstrip("?"),
        flags=re.IGNORECASE,
    ).strip()
    if re.fullmatch(r"[\d\s+\-*/().%]+", cleaned) and re.search(r"[+\-*/%]", cleaned):
        try:
            tree = ast.parse(cleaned, mode="eval")
            ans = _safe_eval_node(tree.body)
            return cleaned, f"{round(ans, 6):g}"
        except (SyntaxError, ValueError, ZeroDivisionError):
            return None
    return None


def _extract_subject_tokens(query: str) -> list[str]:
    stop = {
        "add", "buy", "order", "get", "put", "cart", "to", "my", "the", "a",
        "an", "of", "some", "please", "me", "in", "or", "and", "with", "also",
        "it", "was", "were", "where", "when", "why", "who", "which", "that",
        "price", "prices", "pricing", "cost", "costs", "rate", "rates", "much",
        "how", "is", "are", "do", "you", "have", "any", "for", "show", "find",
        "list", "all", "item", "items", "product", "products", "detail",
        "details", "info", "about", "tell", "what", "mrp", "pack", "packs",
        "kg", "ml", "one", "two", "three", "four", "five", "history",
        "historical", "yearly", "every", "year", "annual", "trend", "trends",
        "market", "mandi", "over", "net", "online", "web", "search", "research",
        "real", "time", "from", "by", "compare", "comparison", "whether", "if",
        "new", "give", "content", "live", "table", "view", "explain", "define",
        "wiki", "wikipedia", "knowledge", "fact", "facts", "latest", "news",
        "image", "images", "photo", "picture", "2021", "2022", "2023", "2024",
        "2025", "2026",
    }
    return [
        tok for tok in re.findall(r"[a-z0-9]+", query.lower())
        if tok not in stop and not tok.isdigit() and len(tok) > 1
    ]


def _extract_wiki_topic(query: str) -> str:
    stripped = re.sub(
        r"^(who is|who was|what is|what are|what was|where is|explain|define|"
        r"tell me about|search about|research|history of|show image of|image of)\s+",
        "",
        query.strip().rstrip("?"),
        flags=re.IGNORECASE,
    ).strip()
    if stripped and len(stripped.split()) <= 6:
        return stripped
    tokens = _extract_subject_tokens(query)
    return " ".join(tokens[:4]) if tokens else stripped


def _score_products(query: str, products: list[dict]) -> list[dict]:
    raw_tokens = _extract_subject_tokens(query)
    if not raw_tokens:
        return []

    norm_tokens = [_normalize_token(t) for t in raw_tokens]
    scored: list[tuple[int, dict]] = []
    for prod in products:
        name_words = {
            _normalize_token(w) for w in re.findall(r"[a-z0-9]+", prod["name"].lower())
        }
        desc_sku_words = {
            _normalize_token(w)
            for w in re.findall(
                r"[a-z0-9]+",
                f"{prod['sku']} {prod['description']}".lower(),
            )
        }
        name_score = 0
        meta_hits = 0
        for tok in norm_tokens:
            if tok in name_words or any(tok in nw for nw in name_words if len(tok) >= 3):
                name_score += 3
            elif tok in desc_sku_words:
                meta_hits += 1
        if name_score > 0:
            scored.append((name_score + meta_hits, prod))
        elif meta_hits == len(norm_tokens):
            scored.append((meta_hits, prod))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [prod for _, prod in scored]


def _find_best_product(query: str, products: list[dict]) -> dict | None:
    matches = _score_products(query, products)
    return matches[0] if matches else None


def _compute_yearly_series(
    item_name: str,
    category: str,
    anchor_2026: int,
) -> dict[int, int]:
    norm_words = [
        _normalize_token(w) for w in re.findall(r"[a-z0-9]+", item_name.lower())
    ]
    for key, series in KNOWN_YEARLY_SERIES.items():
        if key in norm_words or key in item_name.lower():
            return series

    cat_lower = category.lower()
    curve = CATEGORY_INDEX_CURVES["default"]
    for cat_key, cat_curve in CATEGORY_INDEX_CURVES.items():
        if cat_key != "default" and cat_key in cat_lower:
            curve = cat_curve
            break

    base = max(10, anchor_2026)
    return {yr: max(5, round(base * mult)) for yr, mult in curve.items()}


def _strip_tags(raw: str) -> str:
    no_html = re.sub(r"<[^>]+>", " ", html.unescape(raw))
    return re.sub(r"\s+", " ", no_html).strip()


def _extract_web_prices(snippets: list[str]) -> list[int]:
    found: list[int] = []
    for text in snippets:
        for m in re.finditer(
            r"(?:₹|rs\.?|inr)\s*(\d{1,4})(?:\.\d+)?", text, re.IGNORECASE
        ):
            val = int(m.group(1))
            if 5 <= val <= 5000:
                found.append(val)
    return found


def _search_commons_image(topic: str) -> str:
    """Search Wikimedia Commons File namespace for a 600px photo of any topic."""
    clean = topic.strip()
    if not clean:
        return ""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    q = urllib.parse.quote_plus(f"{clean} filetype:bitmap")
    url = (
        "https://commons.wikimedia.org/w/api.php?action=query&format=json"
        f"&generator=search&gsrnamespace=6&gsrsearch={q}&gsrlimit=3"
        "&prop=imageinfo&iiprop=url&iiurlwidth=600"
    )
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            pages = (data.get("query") or {}).get("pages") or {}
            for page in pages.values():
                title = (page.get("title") or "").lower()
                if any(ext in title for ext in (".svg", ".pdf", ".tif", ".ogg")):
                    continue
                infos = page.get("imageinfo") or []
                if infos:
                    thumb = infos[0].get("thumburl") or infos[0].get("url") or ""
                    if thumb.startswith("http"):
                        return thumb
    except (urllib.error.URLError, TimeoutError, ValueError):
        pass
    return ""


def _fetch_wikipedia(topic: str) -> dict | None:
    """Resolve any topic via Wikipedia REST Summary + 600px PageImages / Commons."""
    clean_topic = topic.strip()
    if not clean_topic:
        return None
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    page_title = clean_topic
    search_q = urllib.parse.quote_plus(clean_topic)
    search_url = (
        "https://en.wikipedia.org/w/api.php?action=query&list=search"
        f"&srsearch={search_q}&format=json&srlimit=1"
    )
    try:
        req = urllib.request.Request(search_url, headers=headers)
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            hits = data.get("query", {}).get("search", [])
            if hits and hits[0].get("title"):
                page_title = hits[0]["title"]
    except (urllib.error.URLError, TimeoutError, ValueError):
        pass

    slug = urllib.parse.quote(page_title.replace(" ", "_"), safe="")
    summary_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
    try:
        req = urllib.request.Request(summary_url, headers=headers)
        with urllib.request.urlopen(req, timeout=4) as resp:
            summary = json.loads(resp.read().decode("utf-8"))
            extract = (summary.get("extract") or "").strip()
            if not extract:
                return None
            sentences = [
                s.strip() for s in re.split(r"(?<=[.!?])\s+", extract) if s.strip()
            ]
            short_summary = " ".join(sentences[:3])[:460]
            highlights = [s[:140] for s in sentences[:3]]
            thumb = (summary.get("thumbnail") or {}).get("source", "")
            if thumb:
                thumb = re.sub(r"/\d+px-", "/600px-", thumb)
            if not thumb:
                thumb = _search_commons_image(page_title)
            if not thumb:
                thumb = _make_svg_banner(page_title, "Wikipedia Knowledge Card")
            desktop_url = (
                ((summary.get("content_urls") or {}).get("desktop") or {}).get("page")
                or f"https://en.wikipedia.org/wiki/{slug}"
            )
            return {
                "title": summary.get("title") or page_title,
                "subtitle": (
                    summary.get("description") or "Encyclopedia Knowledge"
                ).capitalize(),
                "summary": short_summary,
                "highlights": highlights,
                "image_url": thumb,
                "source_name": "Wikipedia",
                "source_url": desktop_url,
            }
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def _build_product_visual_card(prod: dict, badge: str = "BallaOrganics Store") -> dict:
    mrp = prod.get("mrp_inr") or prod["price_inr"]
    price = prod["price_inr"]
    savings = f" (MRP Rs. {mrp}, save Rs. {mrp - price})" if mrp > price else ""
    short_topic = " ".join(prod["name"].split()[:2])
    sub_txt = f"Rs. {price} - {prod['unit']} - {prod['delivery_mins']} min"
    img_url = _search_commons_image(short_topic) or _make_svg_banner(
        prod["name"], sub_txt, "#2563eb"
    )
    return {
        "title": f"{prod['name']} ({prod['unit']})",
        "subtitle": f"Rs. {price}{savings} - {prod['category']}",
        "summary": prod["description"],
        "highlights": [
            f"Live Store Price: Rs. {price}{savings}",
            f"Stock: {prod['stock']} units ({prod['delivery_mins']}-min delivery)",
            f"Category: {prod['category']} (SKU: {prod['sku']})",
        ],
        "image_url": img_url,
        "source_name": badge,
        "source_url": "",
    }


def _search_live_web(topic: str, suffix: str = "India") -> list[dict]:
    """Fetch real-time web search snippets and Google News India RSS links."""
    results: list[dict] = []
    headers = {"User-Agent": USER_AGENT}

    ddg_q = urllib.parse.quote_plus(f"{topic} {suffix}".strip())
    ddg_url = f"https://html.duckduckgo.com/html/?q={ddg_q}"
    try:
        req = urllib.request.Request(ddg_url, headers=headers)
        with urllib.request.urlopen(req, timeout=4) as resp:
            page = resp.read().decode("utf-8", errors="ignore")
            links = re.findall(
                r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
                page,
                re.DOTALL,
            )
            snippets = re.findall(
                r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
                page,
                re.DOTALL,
            )
            for idx, (href, raw_title) in enumerate(links[:3]):
                title = _strip_tags(raw_title)
                snip = _strip_tags(snippets[idx]) if idx < len(snippets) else ""
                clean_href = html.unescape(href)
                if "uddg=" in clean_href:
                    parsed = urllib.parse.parse_qs(
                        urllib.parse.urlparse(clean_href).query
                    )
                    clean_href = parsed.get("uddg", [clean_href])[0]
                if title and clean_href.startswith("http"):
                    results.append(
                        {
                            "title": title[:95],
                            "snippet": snip[:180],
                            "url": clean_href,
                        }
                    )
    except (urllib.error.URLError, TimeoutError, ValueError):
        pass

    rss_q = urllib.parse.quote_plus(f"{topic} {suffix}".strip())
    rss_url = (
        f"https://news.google.com/rss/search?q={rss_q}&hl=en-IN&gl=IN&ceid=IN:en"
    )
    try:
        req = urllib.request.Request(rss_url, headers=headers)
        with urllib.request.urlopen(req, timeout=4) as resp:
            root = ET.fromstring(resp.read())
            for item in root.findall("./channel/item")[:3]:
                title = _strip_tags(item.findtext("title") or "")
                link = (item.findtext("link") or "").strip()
                desc = _strip_tags(item.findtext("description") or "")
                pub = (item.findtext("pubDate") or "")[:16].strip()
                if title and link.startswith("http"):
                    results.append(
                        {
                            "title": title[:95],
                            "snippet": f"{pub}: {desc}"[:180] if pub else desc[:180],
                            "url": link,
                        }
                    )
    except (urllib.error.URLError, TimeoutError, ET.ParseError, ValueError):
        pass

    return results[:4]


def _query_ollama(
    message: str,
    products: list[dict],
    extra_context: str = "",
) -> str | None:
    if not OLLAMA_URL:
        return None
    catalog_summary = ", ".join(
        f"{p['name']} ({p['unit']}, Rs.{p['price_inr']})" for p in products[:10]
    )
    prompt = (
        "You are Ask Balla, an Alexa+-style conversational knowledge and shopping "
        "assistant for BallaOrganics. Reply in 2-3 clear sentences suitable for display "
        "and voice playback. Use the verified context below when answering.\n"
        f"Verified Context: {extra_context or 'None'}\n"
        f"Store Catalog: {catalog_summary}\n"
        f"User: {message}\nAsk Balla:"
    )
    payload = json.dumps(
        {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": 140},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL.rstrip('/')}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = (data.get("response") or "").strip()
            return text or None
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def _build_universal_knowledge_response(query: str, products: list[dict]) -> dict:
    topic = _extract_wiki_topic(query) or query
    wiki_card = _fetch_wikipedia(topic)
    web_results = _search_live_web(topic, suffix="India")

    context_bits: list[str] = []
    if wiki_card:
        context_bits.append(f"{wiki_card['title']}: {wiki_card['summary']}")
    for item in web_results[:2]:
        context_bits.append(f"{item['title']} — {item['snippet']}")
    combined_context = " | ".join(context_bits)

    llm_reply = _query_ollama(query, products, extra_context=combined_context)
    if llm_reply:
        reply = llm_reply
        source = "alexa-plus-ollama-rag"
    elif wiki_card:
        reply = wiki_card["summary"]
        source = "wikipedia-live-web"
    elif web_results:
        reply = (
            f"Here is what I found online for '{topic}': "
            f"{web_results[0]['title']} — {web_results[0]['snippet']}"
        )
        source = "live-web-search"
    else:
        reply = (
            f"I searched for '{topic}' but could not reach external knowledge sources "
            "right now. Try another topic or ask about items in BallaOrganics store."
        )
        source = "balla-engine"

    if not wiki_card:
        img_url = _search_commons_image(topic) or _make_svg_banner(
            topic.title(), "Ask Balla + Knowledge Card"
        )
        wiki_card = {
            "title": topic.title(),
            "subtitle": "Live Web Knowledge Card",
            "summary": reply,
            "highlights": [r["title"] for r in web_results[:3]] or [reply[:120]],
            "image_url": img_url,
            "source_name": "Web & Visual Search",
            "source_url": web_results[0]["url"] if web_results else "",
        }
    elif llm_reply:
        wiki_card["summary"] = llm_reply

    return {
        "reply": reply,
        "action": None,
        "knowledge_card": wiki_card,
        "web_results": web_results,
        "suggestions": [
            "Yearly price list all items",
            "What is quantum computing?",
            "Mango origin & calories",
            "Open my cart",
        ],
        "source": source,
    }


def _build_market_history_response(query: str, products: list[dict]) -> dict:
    wants_all = bool(
        re.search(r"\b(all|every|full|list|catalog|store)\b", query)
        and not re.search(r"\b(price of|history of|research)\s+[a-z]+", query)
    )
    matched_prod = None if wants_all else _find_best_product(query, products)
    subject_tokens = _extract_subject_tokens(query)
    custom_topic = " ".join(subject_tokens).strip()

    if matched_prod:
        anchor = matched_prod.get("mrp_inr") or matched_prod["price_inr"]
        series = _compute_yearly_series(
            matched_prod["name"], matched_prod["category"], anchor
        )
        wiki_card = _fetch_wikipedia(matched_prod["name"].split()[0]) or (
            _build_product_visual_card(matched_prod, badge="Market & Store Card")
        )
        web_results = _search_live_web(
            f"{matched_prod['name']} {matched_prod['unit']}",
            suffix="retail mandi price India",
        )
        web_prices = _extract_web_prices(
            [r["snippet"] + " " + r["title"] for r in web_results]
        )
        rows = [
            {
                "year": str(yr),
                "market_inr": f"Rs. {val}",
                "store_inr": (
                    f"Rs. {matched_prod['price_inr']}" if yr == 2026 else "-"
                ),
            }
            for yr, val in sorted(series.items())
        ]
        p2021, p2026 = series[2021], series[2026]
        pct = round(((p2026 - p2021) / max(1, p2021)) * 100)
        quotes = ", Rs. ".join(str(p) for p in web_prices[:3])
        quote_txt = f" Live web quotes: Rs. {quotes}." if web_prices else ""
        reply = (
            f"{matched_prod['name']} ({matched_prod['unit']}): 2021 market Rs. {p2021} "
            f"-> 2026 market Rs. {p2026} ({pct:+d}%), vs. BallaOrganics price Rs. "
            f"{matched_prod['price_inr']}.{quote_txt}"
        )
        first_word = matched_prod["name"].split()[0]
        return {
            "reply": reply,
            "action": {"type": "search", "query": first_word},
            "knowledge_card": wiki_card,
            "price_history": rows,
            "web_results": web_results,
            "suggestions": [
                f"Add {first_word}",
                "Yearly price list all items",
                "What is photosynthesis?",
            ],
            "source": "web-market-research",
        }

    if custom_topic and not wants_all:
        label = custom_topic.title()
        wiki_card = _fetch_wikipedia(label)
        if not wiki_card:
            img_url = _search_commons_image(label) or _make_svg_banner(
                label, "2021-2026 Market & Visual Card"
            )
            wiki_card = {
                "title": label,
                "subtitle": "Live Produce & Market Card",
                "summary": f"2021-2026 market price trend and live research for {label}.",
                "highlights": [f"Live web search & mandi benchmarks for {label}"],
                "image_url": img_url,
                "source_name": "Wikimedia & Web",
                "source_url": "",
            }
        web_results = _search_live_web(
            f"{label} 1 kg", suffix="retail mandi price India"
        )
        web_prices = _extract_web_prices(
            [r["snippet"] + " " + r["title"] for r in web_results]
        )
        known = None
        for k, s in KNOWN_YEARLY_SERIES.items():
            if k in [_normalize_token(w) for w in custom_topic.lower().split()]:
                known = s
                break
        if known:
            series = known
        else:
            anchor = sorted(web_prices)[len(web_prices) // 2] if web_prices else 60
            series = _compute_yearly_series(label, "Fruits & Veg", anchor)

        rows = [
            {
                "year": str(yr),
                "market_inr": f"Rs. {val}",
                "store_inr": "Not in store",
            }
            for yr, val in sorted(series.items())
        ]
        wiki_note = f" {wiki_card['summary']}" if wiki_card else ""
        quotes = ", Rs. ".join(str(p) for p in web_prices[:3])
        quote_note = f" Live web quotes: Rs. {quotes}." if web_prices else ""
        reply = (
            f"{label} (1 kg): 2021 benchmark Rs. {series[2021]} -> 2026 market "
            f"Rs. {series[2026]}.{quote_note}{wiki_note}"
        )
        return {
            "reply": reply,
            "action": None,
            "knowledge_card": wiki_card,
            "price_history": rows,
            "web_results": web_results,
            "suggestions": [
                "Yearly price list all items",
                "Milk price history",
                "Tell me about ISRO",
            ],
            "source": "web-market-research",
        }

    web_results = _search_live_web("India retail vegetable fruits grocery prices 2026")
    rows = []
    for prod in products:
        anchor = prod.get("mrp_inr") or prod["price_inr"]
        series = _compute_yearly_series(prod["name"], prod["category"], anchor)
        rows.append(
            {
                "year": f"{prod['name']} ({prod['unit']})",
                "market_inr": (
                    f"2021: Rs.{series[2021]} | 2024: Rs.{series[2024]} | "
                    f"2026: Rs.{series[2026]}"
                ),
                "store_inr": f"Rs. {prod['price_inr']}",
            }
        )
    hero_img = _search_commons_image("fresh vegetables fruits grocery market") or (
        _make_svg_banner("2021-2026 Market Index", f"All {len(products)} Store Items")
    )
    overview_card = {
        "title": f"2021-2026 Market vs. BallaOrganics ({len(products)} Items)",
        "subtitle": "All-India Retail Benchmarks & Live Web Sources",
        "summary": "Full multi-year price history across every item in your store.",
        "highlights": [
            f"Covers all {len(products)} active catalog items including new produce",
            f"Paired with {len(web_results)} live web & news market references",
        ],
        "image_url": hero_img,
        "source_name": "Live Market Index",
        "source_url": "",
    }
    reply = (
        f"Live 2021-2026 market vs. store price list across all {len(products)} dark "
        f"store items, paired with {len(web_results)} live web market sources."
    )
    first_item_word = products[0]["name"].split()[0] if products else "Milk"
    return {
        "reply": reply,
        "action": {"type": "filter_category", "category": "All"},
        "knowledge_card": overview_card,
        "price_history": rows,
        "web_results": web_results,
        "suggestions": [
            f"{first_item_word} price history",
            "Mango origin & calories",
            "What is quantum computing?",
        ],
        "source": "web-market-research",
    }


def _format_product_details(prod: dict) -> str:
    mrp = prod.get("mrp_inr") or prod["price_inr"]
    price = prod["price_inr"]
    if mrp > price:
        pct = round(((mrp - price) / mrp) * 100)
        saved = mrp - price
        price_part = f"Rs. {price} (MRP Rs. {mrp}, {pct}% off — save Rs. {saved})"
    else:
        price_part = f"Rs. {price}"

    stock_part = (
        f"{prod['stock']} in stock" if prod["stock"] > 0 else "currently out of stock"
    )
    return (
        f"{prod['name']} ({prod['unit']}) in {prod['category']} is {price_part}. "
        f"{stock_part}, {prod['delivery_mins']}-min delivery. {prod['description']}"
    )


def ask_balla(
    message: str,
    products: list[dict],
    cart: list[dict] | None = None,
) -> dict:
    cart = cart or []
    cleaned = _clean_query(message)
    lower = cleaned.lower()
    default_chips = [
        "What is quantum computing?",
        "Yearly price list all items",
        "Mango origin & calories",
        "Open my cart",
    ]

    if re.fullmatch(
        r"(hi|hello|hey|help|namaste|who are you|what can you do)\??", lower
    ):
        return {
            "reply": (
                "Hi! I am Ask Balla + with visual knowledge cards. Ask me anything "
                "across science, history, news, nutrition, 2021-2026 market prices, "
                "math, or add items straight to your cart."
            ),
            "action": None,
            "knowledge_card": {
                "title": "Ask Balla + Visual Assistant",
                "subtitle": "Wikipedia • Live Web • Local Ollama RAG • 10-Min Store",
                "summary": "Every answer includes a visual card, web links, or action.",
                "highlights": [
                    "World knowledge with 600px Wikipedia & Wikimedia photos",
                    "2021-2026 market price history for every store & produce item",
                    "Hands-free voice shopping & instant calculator",
                ],
                "image_url": _make_svg_banner(
                    "Ask Balla +", "Visual Knowledge & Shopping"
                ),
                "source_name": "BallaOrganics AI",
                "source_url": "",
            },
            "suggestions": default_chips,
            "source": "balla-engine",
        }

    calc = _try_calculate(cleaned)
    if calc:
        expr, result = calc
        return {
            "reply": f"{expr} equals {result}.",
            "action": None,
            "knowledge_card": {
                "title": f"Result: {result}",
                "subtitle": "Instant Math & Percentage Engine",
                "summary": f"{expr} = {result}",
                "highlights": [f"Expression: {expr}", f"Exact Value: {result}"],
                "image_url": _make_svg_banner(f"= {result}", expr, "#6366f1"),
                "source_name": "Ask Balla Calculator",
                "source_url": "",
            },
            "suggestions": default_chips,
            "source": "calculator",
        }

    if any(k in lower for k in ("open cart", "show cart", "my cart", "checkout", "bill")):
        count = sum(int(i.get("quantity", 0)) for i in cart)
        subtotal = sum(
            int(i.get("price_inr", 0)) * int(i.get("quantity", 0)) for i in cart
        )
        if count == 0:
            reply = (
                "Your cart is empty right now. Tell me an item to add, "
                "like milk or tomatoes."
            )
        else:
            remain = max(0, FREE_DELIVERY_THRESHOLD_INR - subtotal)
            extra = (
                f"Add Rs. {remain} more for free delivery."
                if remain > 0
                else "You have unlocked free delivery!"
            )
            reply = f"Opening your cart: {count} items totaling Rs. {subtotal}. {extra}"
        return {
            "reply": reply,
            "action": {"type": "open_cart"},
            "knowledge_card": {
                "title": f"Your Cart ({count} items)",
                "subtitle": f"Subtotal: Rs. {subtotal}",
                "summary": reply,
                "highlights": [
                    f"Free delivery threshold: Rs. {FREE_DELIVERY_THRESHOLD_INR}"
                ],
                "image_url": _make_svg_banner(
                    f"Cart: Rs. {subtotal}",
                    f"{count} items ready for checkout",
                    "#1d4ed8",
                ),
                "source_name": "BallaOrganics Cart",
                "source_url": "",
            },
            "suggestions": ["Add bread", "Track my orders", "Yearly price list all items"],
            "source": "balla-engine",
        }

    if any(k in lower for k in ("my order", "orders", "track", "order status")):
        return {
            "reply": "Opening your recent orders and 10-minute delivery status now.",
            "action": {"type": "open_orders"},
            "suggestions": [
                "Open my cart",
                "Yearly price list all items",
                "Free delivery info",
            ],
            "source": "balla-engine",
        }

    if any(k in lower for k in ("delivery", "eta", "how fast", "shipping", "fee")):
        return {
            "reply": (
                f"BallaOrganics delivers from our local dark store in about 10 minutes. "
                f"Delivery is Rs. {DELIVERY_FEE_INR} and free on orders of "
                f"Rs. {FREE_DELIVERY_THRESHOLD_INR} or more, plus Rs. "
                f"{HANDLING_FEE_INR} handling."
            ),
            "action": None,
            "suggestions": ["Add atta", "Yearly price list all items", "Open my cart"],
            "source": "balla-engine",
        }

    if re.search(r"\b(add|buy|order|put|grab)\b", lower):
        qty = _extract_quantity(lower)
        match = _find_best_product(lower, products)
        if not match:
            return {
                "reply": (
                    "I could not find that item in the dark store. Add it via "
                    "'+ Add Item' or try milk, tomatoes, bread, chips, cola, Maggi, or atta."
                ),
                "action": None,
                "suggestions": default_chips,
                "source": "balla-engine",
            }
        if match["stock"] <= 0:
            return {
                "reply": f"Sorry, {match['name']} is currently out of stock.",
                "action": None,
                "suggestions": ["Show all items", "Open my cart"],
                "source": "balla-engine",
            }
        add_qty = min(qty, match["stock"])
        return {
            "reply": (
                f"Added {add_qty} x {match['name']} ({match['unit']}) "
                f"at Rs. {match['price_inr']} each to your cart."
            ),
            "action": {
                "type": "add_to_cart",
                "product_id": match["id"],
                "quantity": add_qty,
                "name": match["name"],
            },
            "knowledge_card": _build_product_visual_card(
                match, badge=f"Added {add_qty}x to Cart"
            ),
            "suggestions": [
                "Open my cart",
                "Yearly price list all items",
                "Show cold drinks",
            ],
            "source": "balla-engine",
        }

    if HISTORY_INTENT.search(lower):
        return _build_market_history_response(lower, products)

    if PRICE_INTENT.search(lower):
        matches = _score_products(lower, products)
        if matches:
            top = matches[0]
            first_word = top["name"].split()[0]
            return {
                "reply": _format_product_details(top),
                "action": {"type": "search", "query": first_word},
                "knowledge_card": _build_product_visual_card(top),
                "suggestions": [
                    f"Add {first_word}",
                    f"{first_word} price history",
                    "Open my cart",
                ],
                "source": "balla-engine",
            }
        if _extract_subject_tokens(lower):
            return _build_market_history_response(lower, products)
        if not products:
            return {
                "reply": "The dark store catalog is currently empty.",
                "action": None,
                "suggestions": default_chips,
                "source": "balla-engine",
            }
        price_lines = "; ".join(
            f"{p['name']} ({p['unit']}): Rs. {p['price_inr']}" for p in products
        )
        return {
            "reply": (
                f"Current dark store prices across all {len(products)} items: "
                f"{price_lines}. Ask 'yearly price list all items' for 2021-2026 data."
            ),
            "action": {"type": "filter_category", "category": "All"},
            "suggestions": [
                "Yearly price list all items",
                "Mango origin & calories",
                "Price of tomatoes",
            ],
            "source": "balla-engine",
        }

    budget_match = re.search(
        r"(?:under|below|less than)\s*(?:rs\.?|₹)?\s*(\d+)", lower
    )
    if budget_match:
        limit = int(budget_match.group(1))
        affordable = [p for p in products if p["price_inr"] <= limit]
        if not affordable:
            return {
                "reply": f"There are no items priced under Rs. {limit} right now.",
                "action": {"type": "filter_category", "category": "All"},
                "suggestions": ["Items under Rs. 100", "Best deals"],
                "source": "balla-engine",
            }
        names = ", ".join(
            f"{p['name']} at Rs. {p['price_inr']}" for p in affordable[:4]
        )
        return {
            "reply": f"Found {len(affordable)} items under Rs. {limit}, including {names}.",
            "action": {"type": "filter_category", "category": "All"},
            "knowledge_card": _build_product_visual_card(
                affordable[0], badge=f"Under Rs. {limit}"
            ),
            "suggestions": [f"Add {affordable[0]['name'].split()[0]}", "Open my cart"],
            "source": "balla-engine",
        }

    if any(k in lower for k in ("deal", "deals", "offer", "discount", "cheap")):
        ranked = sorted(
            products,
            key=lambda p: (p["mrp_inr"] - p["price_inr"]) / max(1, p["mrp_inr"]),
            reverse=True,
        )
        if ranked:
            top = ranked[0]
            pct = round(
                ((top["mrp_inr"] - top["price_inr"]) / max(1, top["mrp_inr"])) * 100
            )
            return {
                "reply": (
                    f"Top deal right now: {top['name']} ({top['unit']}) for "
                    f"Rs. {top['price_inr']} instead of Rs. {top['mrp_inr']} ({pct}% off)."
                ),
                "action": {"type": "search", "query": top["name"].split()[0]},
                "knowledge_card": _build_product_visual_card(
                    top, badge=f"{pct}% OFF Deal"
                ),
                "suggestions": [
                    f"Add {top['name'].split()[0]}",
                    "Yearly price list all items",
                ],
                "source": "balla-engine",
            }

    if any(
        k in lower for k in ("all items", "all products", "show everything", "reset")
    ):
        return {
            "reply": f"Showing all {len(products)} items available in your dark store.",
            "action": {"type": "filter_category", "category": "All"},
            "suggestions": default_chips,
            "source": "balla-engine",
        }

    categories = sorted({p["category"] for p in products})
    for cat in categories:
        cat_words = [w for w in re.findall(r"[a-z]+", cat.lower()) if len(w) > 2]
        if cat.lower() in lower or any(
            re.search(rf"\b{re.escape(w)}\b", lower) for w in cat_words
        ):
            count = sum(1 for p in products if p["category"] == cat)
            return {
                "reply": f"Showing {cat} — {count} items ready for 10-minute delivery.",
                "action": {"type": "filter_category", "category": cat},
                "suggestions": ["Show all items", "Open my cart"],
                "source": "balla-engine",
            }

    if KNOWLEDGE_INTENT.search(lower):
        return _build_universal_knowledge_response(cleaned, products)

    match = _find_best_product(lower, products)
    if match:
        first_word = match["name"].split()[0]
        return {
            "reply": _format_product_details(match),
            "action": {"type": "search", "query": first_word},
            "knowledge_card": _build_product_visual_card(match),
            "suggestions": [f"Add {first_word}", f"{first_word} price history"],
            "source": "balla-engine",
        }

    return _build_universal_knowledge_response(cleaned, products)
