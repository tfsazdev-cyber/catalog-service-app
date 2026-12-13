from datetime import datetime, timezone
import json
import os
import sqlite3
import uuid

DEFAULT_DB_PATH = os.getenv("DB_PATH", "/tmp/catalog.db")
_db_path = DEFAULT_DB_PATH

SEED_PRODUCTS = [
    (
        "SNS-101",
        "Industrial Sensor Node",
        "Sensors",
        "IP67 LoRaWAN temperature, vibration, and pressure telemetry node.",
        4500,
        5499,
        18,
        "sensor",
        "",
    ),
    (
        "GTW-204",
        "Edge Gateway Controller",
        "Gateways",
        "Dual-WAN industrial gateway with MQTT bridge and TLS hardware enclave.",
        12900,
        14999,
        10,
        "gateway",
        "",
    ),
    (
        "EDG-310",
        "AI Vision Edge Box",
        "Electronics",
        "Fanless inference box for real-time defect detection on factory lines.",
        24500,
        27999,
        6,
        "compute",
        "",
    ),
    (
        "SNS-118",
        "Optical Fluid Analyzer",
        "Sensors",
        "Compact inline optical absorbance sensor for lab and process telemetry.",
        8200,
        9600,
        14,
        "sensor",
        "",
    ),
    (
        "ACC-402",
        "DIN-Rail PoE+ Switch (8-Port)",
        "Accessories",
        "Rugged 8-port managed gigabit switch rated from -40C to 75C.",
        6400,
        7500,
        22,
        "accessory",
        "",
    ),
    (
        "ACC-415",
        "Solar Telemetry Power Kit",
        "Accessories",
        "24V LiFePO4 battery pack and MPPT charge controller for remote nodes.",
        5300,
        6200,
        12,
        "accessory",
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
                description TEXT NOT NULL,
                price_inr INTEGER NOT NULL,
                mrp_inr INTEGER NOT NULL,
                stock INTEGER NOT NULL,
                icon TEXT NOT NULL DEFAULT 'product',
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
                tax_inr INTEGER NOT NULL,
                total_inr INTEGER NOT NULL,
                neucoins_earned INTEGER NOT NULL DEFAULT 0,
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
                    sku, name, category, description,
                    price_inr, mrp_inr, stock, icon, image_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_PRODUCTS,
            )


def _format_product(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["currency"] = "INR"
    item["neucoins"] = max(1, round(item["price_inr"] * 0.05))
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
        query += " AND (name LIKE ? OR description LIKE ? OR sku LIKE ?)"
        params.extend([pattern, pattern, pattern])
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
    description: str,
    price_inr: int,
    mrp_inr: int | None,
    stock: int,
    icon: str = "product",
    image_url: str = "",
) -> dict:
    effective_mrp = mrp_inr if (mrp_inr and mrp_inr >= price_inr) else price_inr
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO products (
                    sku, name, category, description,
                    price_inr, mrp_inr, stock, icon, image_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sku.upper(),
                    name,
                    category,
                    description,
                    price_inr,
                    effective_mrp,
                    stock,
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
    description: str,
    price_inr: int,
    mrp_inr: int | None,
    stock: int,
    icon: str = "product",
    image_url: str = "",
) -> dict | None:
    effective_mrp = mrp_inr if (mrp_inr and mrp_inr >= price_inr) else price_inr
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE products
                SET sku = ?, name = ?, category = ?, description = ?,
                    price_inr = ?, mrp_inr = ?, stock = ?, icon = ?, image_url = ?
                WHERE id = ?
                """,
                (
                    sku.upper(),
                    name,
                    category,
                    description,
                    price_inr,
                    effective_mrp,
                    stock,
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

        for pid, qty in merged_qty.items():
            row = conn.execute(
                "SELECT * FROM products WHERE id = ?", (pid,)
            ).fetchone()
            if row is None:
                raise KeyError(f"Product {pid} not found")
            if row["stock"] < qty:
                raise ValueError(
                    f"Insufficient stock for {row['name']}: only {row['stock']} left"
                )
            line_total = row["price_inr"] * qty
            subtotal_inr += line_total
            resolved_items.append(
                {
                    "product_id": pid,
                    "sku": row["sku"],
                    "name": row["name"],
                    "unit_price_inr": row["price_inr"],
                    "quantity": qty,
                    "line_total_inr": line_total,
                }
            )

        for pid, qty in merged_qty.items():
            conn.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?", (qty, pid)
            )

        tax_inr = round(subtotal_inr * 0.18)
        total_inr = subtotal_inr + tax_inr
        neucoins_earned = max(1, round(subtotal_inr * 0.05))
        order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        created_at = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """
            INSERT INTO orders (
                order_id, customer_name, customer_email, shipping_address,
                payment_method, items_json, subtotal_inr, tax_inr,
                total_inr, neucoins_earned, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                customer_name,
                customer_email,
                shipping_address,
                payment_method,
                json.dumps(resolved_items),
                subtotal_inr,
                tax_inr,
                total_inr,
                neucoins_earned,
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
        "tax_inr": tax_inr,
        "total_inr": total_inr,
        "neucoins_earned": neucoins_earned,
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
