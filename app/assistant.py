import json
import os
import re
import urllib.error
import urllib.request

from app.db import DELIVERY_FEE_INR, FREE_DELIVERY_THRESHOLD_INR, HANDLING_FEE_INR

OLLAMA_URL = os.getenv("OLLAMA_URL", "").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b").strip()
WAKE_PREFIX = re.compile(
    r"^(hey|hi|hello|ok|okay|ask)\s+balla[\s,!.:-]*|^balla[\s,!.:-]+",
    re.IGNORECASE,
)
PRICE_INTENT = re.compile(
    r"\b(price|prices|pricing|cost|costs|rate|rates|how much|mrp|detail|details|info)\b",
    re.IGNORECASE,
)
ALIASES = {
    "coke": "coca cola",
    "cola": "coca cola",
    "noodle": "maggi",
    "noodles": "maggi",
    "dishwash": "vim",
    "soap": "vim",
    "flour": "atta",
    "veggies": "tomatoes",
}


def _clean_query(text: str) -> str:
    cleaned = WAKE_PREFIX.sub("", text.strip()).strip()
    return cleaned or text.strip()


def _normalize_token(tok: str) -> str:
    tok = ALIASES.get(tok, tok)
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


def _score_products(query: str, products: list[dict]) -> list[dict]:
    stop = {
        "add", "buy", "order", "get", "put", "cart", "to", "my", "the", "a",
        "an", "of", "some", "please", "me", "in", "price", "prices", "pricing",
        "cost", "costs", "rate", "rates", "much", "how", "is", "are", "do",
        "you", "have", "any", "for", "show", "find", "list", "all", "item",
        "items", "product", "products", "detail", "details", "info", "about",
        "tell", "what", "mrp", "pack", "packs", "kg", "ml", "one", "two",
        "three", "four", "five",
    }
    raw_tokens = [
        tok for tok in re.findall(r"[a-z0-9]+", query.lower())
        if tok not in stop and not tok.isdigit() and len(tok) > 1
    ]
    if not raw_tokens:
        return []

    norm_tokens = [_normalize_token(t) for t in raw_tokens]
    scored: list[tuple[int, dict]] = []
    for prod in products:
        name_words = {
            _normalize_token(w) for w in re.findall(r"[a-z0-9]+", prod["name"].lower())
        }
        hay_words = name_words | {
            _normalize_token(w)
            for w in re.findall(
                r"[a-z0-9]+",
                f"{prod['category']} {prod['sku']} {prod['description']}".lower(),
            )
        }
        score = 0
        for tok in norm_tokens:
            if tok in name_words or any(tok in nw for nw in name_words if len(tok) >= 3):
                score += 3
            elif tok in hay_words:
                score += 1
        if score > 0:
            scored.append((score, prod))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [prod for _, prod in scored]


def _find_best_product(query: str, products: list[dict]) -> dict | None:
    matches = _score_products(query, products)
    return matches[0] if matches else None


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


def _query_ollama(message: str, products: list[dict]) -> str | None:
    if not OLLAMA_URL:
        return None
    catalog_summary = ", ".join(
        f"{p['name']} ({p['unit']}, Rs.{p['price_inr']})" for p in products[:12]
    )
    prompt = (
        "You are Ask Balla, a friendly 10-minute quick-commerce voice assistant "
        "for BallaBlink store. Reply in 1-2 crisp sentences suitable for speaking aloud. "
        f"Available store items: {catalog_summary}.\n"
        f"Customer: {message}\nAsk Balla:"
    )
    payload = json.dumps(
        {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": 90},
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


def ask_balla(
    message: str,
    products: list[dict],
    cart: list[dict] | None = None,
) -> dict:
    cart = cart or []
    cleaned = _clean_query(message)
    lower = cleaned.lower()
    default_chips = [
        "Price of milk",
        "Add 2 milk",
        "Items under Rs. 50",
        "Open my cart",
    ]

    # 1. Greetings & capabilities
    if re.fullmatch(
        r"(hi|hello|hey|help|namaste|who are you|what can you do)\??", lower
    ):
        return {
            "reply": (
                "Hi! I am Ask Balla, your 10-minute shopping assistant. "
                "Ask me 'price of milk', 'details of tomatoes', 'add 2 bread', "
                "'items under 50 rupees', or 'open my cart'."
            ),
            "action": None,
            "suggestions": default_chips,
            "source": "balla-engine",
        }

    # 2. Cart & checkout queries
    if any(k in lower for k in ("open cart", "show cart", "my cart", "checkout", "bill")):
        count = sum(int(i.get("quantity", 0)) for i in cart)
        subtotal = sum(
            int(i.get("price_inr", 0)) * int(i.get("quantity", 0)) for i in cart
        )
        if count == 0:
            reply = "Your cart is empty right now. Tell me an item to add, like milk or tomatoes."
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
            "suggestions": ["Add bread", "Track my orders", "Items under Rs. 50"],
            "source": "balla-engine",
        }

    # 3. Orders & tracking
    if any(k in lower for k in ("my order", "orders", "track", "order status")):
        return {
            "reply": "Opening your recent orders and 10-minute delivery status now.",
            "action": {"type": "open_orders"},
            "suggestions": ["Open my cart", "Show all items", "Free delivery info"],
            "source": "balla-engine",
        }

    # 4. Delivery & pricing policy
    if any(k in lower for k in ("delivery", "eta", "how fast", "shipping", "fee")):
        return {
            "reply": (
                f"BallaBlink delivers from our local dark store in about 10 minutes. "
                f"Delivery is Rs. {DELIVERY_FEE_INR} and free on orders of "
                f"Rs. {FREE_DELIVERY_THRESHOLD_INR} or more, plus Rs. {HANDLING_FEE_INR} handling."
            ),
            "action": None,
            "suggestions": ["Add atta", "Items under Rs. 50", "Open my cart"],
            "source": "balla-engine",
        }

    # 5. Add item to cart
    if re.search(r"\b(add|buy|order|put|grab)\b", lower):
        qty = _extract_quantity(lower)
        match = _find_best_product(lower, products)
        if not match:
            return {
                "reply": (
                    "I could not find that item in the dark store. "
                    "Try milk, tomatoes, bread, chips, cola, Maggi, or atta."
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
            "suggestions": ["Open my cart", "Add chips", "Show cold drinks"],
            "source": "balla-engine",
        }

    # 6. Explicit price & product details (runs BEFORE category filter)
    if PRICE_INTENT.search(lower):
        matches = _score_products(lower, products)
        if matches:
            top = matches[0]
            first_word = top["name"].split()[0]
            return {
                "reply": _format_product_details(top),
                "action": {"type": "search", "query": first_word},
                "suggestions": [f"Add {first_word}", f"Add 2 {first_word}", "Open my cart"],
                "source": "balla-engine",
            }
        if not products:
            return {
                "reply": "The dark store catalog is currently empty.",
                "action": None,
                "suggestions": default_chips,
                "source": "balla-engine",
            }
        price_lines = "; ".join(
            f"{p['name']} ({p['unit']}): Rs. {p['price_inr']}" for p in products[:6]
        )
        return {
            "reply": (
                f"Here are current dark store prices ({len(products)} items): "
                f"{price_lines}. Ask for any item by name for full MRP and stock details."
            ),
            "action": {"type": "filter_category", "category": "All"},
            "suggestions": ["Price of milk", "Price of tomatoes", "Price of atta"],
            "source": "balla-engine",
        }

    # 7. Budget / under Rs. X / best deals
    budget_match = re.search(r"(?:under|below|less than)\s*(?:rs\.?|₹)?\s*(\d+)", lower)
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
            f"{p['name']} at Rs. {p['price_inr']}" for p in affordable[:3]
        )
        return {
            "reply": f"Found {len(affordable)} items under Rs. {limit}, including {names}.",
            "action": {"type": "filter_category", "category": "All"},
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
            pct = round(((top["mrp_inr"] - top["price_inr"]) / max(1, top["mrp_inr"])) * 100)
            return {
                "reply": (
                    f"Top deal right now: {top['name']} ({top['unit']}) for "
                    f"Rs. {top['price_inr']} instead of Rs. {top['mrp_inr']} ({pct}% off)."
                ),
                "action": {"type": "search", "query": top["name"].split()[0]},
                "suggestions": [f"Add {top['name'].split()[0]}", "Items under Rs. 50"],
                "source": "balla-engine",
            }

    # 8. Category filtering
    if any(k in lower for k in ("all items", "all products", "show everything", "reset")):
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

    # 9. Direct product name inquiry (without the word "price")
    match = _find_best_product(lower, products)
    if match:
        first_word = match["name"].split()[0]
        return {
            "reply": _format_product_details(match),
            "action": {"type": "search", "query": first_word},
            "suggestions": [f"Add {first_word}", "Open my cart"],
            "source": "balla-engine",
        }

    # 10. Optional local Ollama fallback
    llm_reply = _query_ollama(cleaned, products)
    if llm_reply:
        return {
            "reply": llm_reply,
            "action": None,
            "suggestions": default_chips,
            "source": "ollama",
        }

    return {
        "reply": (
            "I did not quite catch that. Try asking 'price of milk', "
            "'add 2 tomatoes', 'show cold drinks', or 'open my cart'."
        ),
        "action": None,
        "suggestions": default_chips,
        "source": "balla-engine",
    }
