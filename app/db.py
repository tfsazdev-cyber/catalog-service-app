from datetime import datetime, timezone
import json
import os
import sqlite3
import uuid

DEFAULT_DB_PATH = os.getenv("DB_PATH", "/tmp/catalog.db")
_db_path = DEFAULT_DB_PATH

FREE_DELIVERY_THRESHOLD_INR = 199
DELIVERY_FEE_INR = 25
HANDLING_FEE_INR = 5

SEED_PRODUCTS = [
    (
        "DRY-101",
        "Amul Taaza Toned Fresh Milk",
        "Dairy & Bread",
        "500 ml",
        "Pasteurized toned milk sourced fresh every morning.",
        28,
        30,
        45,
        8,
        "dairy",
        "",
    ),
    (
        "VEG-102",
        "Farm Fresh Hybrid Tomatoes",
        "Fruits & Veg",
        "1 kg",
        "Hand-picked firm red tomatoes, cleaned and packed at dark store.",
        42,
        56,
        35,
        10,
        "produce",
        "",
    ),
    (
        "DRY-103",
        "Harvest Gold 100% Atta Bread",
        "Dairy & Bread",
        "400 g",
        "Soft whole-wheat sandwich slices baked daily with zero maida.",
        55,
        60,
        24,
        10,
        "bakery",
        "",
    ),
    (
        "SNK-201",
        "Lay's India's Magic Masala Chips",
        "Munchies",
        "90 g",
        "Crispy potato chips tossed with signature Indian spice blend.",
        45,
        50,
        60,
        9,
        "snack",
        "",
    ),
    (
        "DRK-301",
        "Coca-Cola Zero Sugar Bottle",
        "Cold Drinks",
        "750 ml",
        "Chilled zero-sugar sparkling cola delivered cold from store.",
        38,
        45,
        50,
        10,
        "drink",
        "",
    ),
    (
        "INS-401",
        "Maggi 2-Minute Masala Noodles",
        "Instant Food",
        "Pack of 4 (280 g)",
        "Classic masala instant noodles with tastemaker sachets.",
        56,
        60,
        40,
        10,
        "instant",
        "",
    ),
    (
        "STP-501",
        "Aashirvaad Shudh Chakki Atta",
        "Atta & Rice",
        "5 kg",
        "100% MP Sharbati whole-wheat flour for soft rotis.",
        265,
        310,
        18,
        12,
        "staple",
        "",
    ),
    (
        "HSH-601",
        "Vim Lemon Dishwash Liquid Gel",
        "Household",
        "500 ml",
        "Concentrated lemon gel that cuts tough grease with 1 spoon.",
        109,
        129,
        25,
        11,
        "household",
        "",
    ),
]


def set_db_path(path: str) -> None:
    global _db_path
    _db_path = path


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                unit TEXT NOT NULL DEFAULT '1 pack',
                description TEXT NOT NULL,
                price_inr INTEGER NOT NULL,
                mrp_inr INTEGER NOT NULL,
                stock INTEGER NOT NULL,
                delivery_mins INTEGER NOT NULL DEFAULT 10,
                icon TEXT NOT NULL DEFAULT 'produce',
                image_url TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_name TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                shipping_address TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                items_json TEXT NOT NULL,
                subtotal_inr INTEGER NOT NULL,
                delivery_fee_inr INTEGER NOT NULL DEFAULT 0,
                handling_fee_inr INTEGER NOT NULL DEFAULT 5,
                tax_inr INTEGER NOT NULL,
                total_inr INTEGER NOT NULL,
                eta_mins INTEGER NOT NULL DEFAULT 10,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            conn.executemany(
                """
                INSERT INTO products (
                    sku, name, category, unit, description,
                    price_inr, mrp_inr, stock, delivery_mins, icon, image_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_PRODUCTS,
            )


def _format_product(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["currency"] = "INR"
    return item


def list_products(
    search: str | None = None,
    category: str | None = None,
) -> list[dict]:
    query = "SELECT * FROM products WHERE 1=1"
    params: list[str] = []
    if category and category.lower() != "all":
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category)
    if search:
        pattern = f"%{search.strip()}%"
        query += " AND (name LIKE ? OR description LIKE ? OR sku LIKE ? OR category LIKE ?)"
        params.extend([pattern, pattern, pattern, pattern])
    query += " ORDER BY id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_format_product(row) for row in rows]


def get_product(product_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
    return _format_product(row) if row else None


def create_product(
    sku: str,
    name: str,
    category: str,
    unit: str,
    description: str,
    price_inr: int,
    mrp_inr: int | None,
    stock: int,
    delivery_mins: int = 10,
    icon: str = "produce",
    image_url: str = "",
) -> dict:
    effective_mrp = mrp_inr if (mrp_inr and mrp_inr >= price_inr) else price_inr
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO products (
                    sku, name, category, unit, description,
                    price_inr, mrp_inr, stock, delivery_mins, icon, image_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sku.upper(),
                    name,
                    category,
                    unit,
                    description,
                    price_inr,
                    effective_mrp,
                    stock,
                    delivery_mins,
                    icon,
                    image_url,
                ),
            )
            new_id = cursor.lastrowid
            row = conn.execute(
                "SELECT * FROM products WHERE id = ?", (new_id,)
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"SKU '{sku.upper()}' already exists") from exc
    return _format_product(row)


def update_product(
    product_id: int,
    sku: str,
    name: str,
    category: str,
    unit: str,
    description: str,
    price_inr: int,
    mrp_inr: int | None,
    stock: int,
    delivery_mins: int = 10,
    icon: str = "produce",
    image_url: str = "",
) -> dict | None:
    effective_mrp = mrp_inr if (mrp_inr and mrp_inr >= price_inr) else price_inr
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE products
                SET sku = ?, name = ?, category = ?, unit = ?, description = ?,
                    price_inr = ?, mrp_inr = ?, stock = ?, delivery_mins = ?,
                    icon = ?, image_url = ?
                WHERE id = ?
                """,
                (
                    sku.upper(),
                    name,
                    category,
                    unit,
                    description,
                    price_inr,
                    effective_mrp,
                    stock,
                    delivery_mins,
                    icon,
                    image_url,
                    product_id,
                ),
            )
            if cursor.rowcount == 0:
                return None
            row = conn.execute(
                "SELECT * FROM products WHERE id = ?", (product_id,)
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"SKU '{sku.upper()}' already exists") from exc
    return _format_product(row)


def delete_product(product_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    return cursor.rowcount > 0


def create_order(
    customer_name: str,
    customer_email: str,
    shipping_address: str,
    payment_method: str,
    items: list[dict],
) -> dict:
    merged_qty: dict[int, int] = {}
    for entry in items:
        pid = int(entry["product_id"])
        qty = int(entry["quantity"])
        merged_qty[pid] = merged_qty.get(pid, 0) + qty

    with get_connection() as conn:
        resolved_items: list[dict] = []
        subtotal_inr = 0
        eta_mins = 10

        for pid, qty in merged_qty.items():
            row = conn.execute(
                "SELECT * FROM products WHERE id = ?", (pid,)
            ).fetchone()
            if row is None:
                raise KeyError(f"Product {pid} not found")
            if row["stock"] < qty:
                raise ValueError(
                    f"Only {row['stock']} left for {row['name']}"
                )
            line_total = row["price_inr"] * qty
            subtotal_inr += line_total
            eta_mins = max(eta_mins, int(row["delivery_mins"]))
            resolved_items.append(
                {
                    "product_id": pid,
                    "sku": row["sku"],
                    "name": row["name"],
                    "unit": row["unit"],
                    "unit_price_inr": row["price_inr"],
                    "quantity": qty,
                    "line_total_inr": line_total,
                }
            )

        for pid, qty in merged_qty.items():
            conn.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?", (qty, pid)
            )

        delivery_fee_inr = (
            0 if subtotal_inr >= FREE_DELIVERY_THRESHOLD_INR else DELIVERY_FEE_INR
        )
        handling_fee_inr = HANDLING_FEE_INR
        tax_inr = round(subtotal_inr * 0.05)
        total_inr = subtotal_inr + delivery_fee_inr + handling_fee_inr + tax_inr
        order_id = f"BLK-{uuid.uuid4().hex[:8].upper()}"
        created_at = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """
            INSERT INTO orders (
                order_id, customer_name, customer_email, shipping_address,
                payment_method, items_json, subtotal_inr, delivery_fee_inr,
                handling_fee_inr, tax_inr, total_inr, eta_mins, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                customer_name,
                customer_email,
                shipping_address,
                payment_method,
                json.dumps(resolved_items),
                subtotal_inr,
                delivery_fee_inr,
                handling_fee_inr,
                tax_inr,
                total_inr,
                eta_mins,
                "CONFIRMED",
                created_at,
            ),
        )

    return {
        "order_id": order_id,
        "customer_name": customer_name,
        "customer_email": customer_email,
        "shipping_address": shipping_address,
        "payment_method": payment_method,
        "items": resolved_items,
        "subtotal_inr": subtotal_inr,
        "delivery_fee_inr": delivery_fee_inr,
        "handling_fee_inr": handling_fee_inr,
        "tax_inr": tax_inr,
        "total_inr": total_inr,
        "eta_mins": eta_mins,
        "currency": "INR",
        "status": "CONFIRMED",
        "created_at": created_at,
    }


def list_orders() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM orders ORDER BY created_at DESC"
        ).fetchall()
    orders = []
    for row in rows:
        item = dict(row)
        item["items"] = json.loads(item.pop("items_json"))
        item["currency"] = "INR"
        orders.append(item)
    return orders
