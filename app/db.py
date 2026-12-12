from datetime import datetime, timezone
import json
import os
import sqlite3
import uuid

DEFAULT_DB_PATH = os.getenv("DB_PATH", "/tmp/catalog.db")
_db_path = DEFAULT_DB_PATH

SEED_PRODUCTS = [
    (
        1,
        "SNS-101",
        "Industrial Sensor Node",
        "Sensors",
        "IP67 LoRaWAN temperature, vibration, and pressure telemetry node.",
        4500,
        18,
        "sensor",
    ),
    (
        2,
        "GTW-204",
        "Edge Gateway Controller",
        "Gateways",
        "Dual-WAN industrial gateway with MQTT bridge and TLS hardware enclave.",
        12900,
        10,
        "gateway",
    ),
    (
        3,
        "EDG-310",
        "AI Vision Edge Box",
        "Edge Compute",
        "Fanless inference box for real-time defect detection on factory lines.",
        24500,
        6,
        "compute",
    ),
    (
        4,
        "SNS-118",
        "Optical Fluid Analyzer",
        "Sensors",
        "Compact inline optical absorbance sensor for lab and process telemetry.",
        8200,
        14,
        "sensor",
    ),
    (
        5,
        "ACC-402",
        "DIN-Rail PoE+ Switch (8-Port)",
        "Accessories",
        "Rugged 8-port managed gigabit switch rated from -40C to 75C.",
        6400,
        22,
        "accessory",
    ),
    (
        6,
        "ACC-415",
        "Solar Telemetry Power Kit",
        "Accessories",
        "24V LiFePO4 battery pack and MPPT charge controller for remote nodes.",
        5300,
        12,
        "accessory",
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
                id INTEGER PRIMARY KEY,
                sku TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                price_inr INTEGER NOT NULL,
                stock INTEGER NOT NULL,
                icon TEXT NOT NULL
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
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0:
            conn.executemany(
                """
                INSERT INTO products
                (id, sku, name, category, description, price_inr, stock, icon)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                SEED_PRODUCTS,
            )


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
    query += " ORDER BY id ASC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) | {"currency": "INR"} for row in rows]


def get_product(product_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
    return (dict(row) | {"currency": "INR"}) if row else None


def create_order(
    customer_name: str,
    customer_email: str,
    shipping_address: str,
    payment_method: str,
    items: list[dict],
) -> dict:
    # Merge duplicate product IDs so stock validation is atomic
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
        order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        created_at = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """
            INSERT INTO orders (
                order_id, customer_name, customer_email, shipping_address,
                payment_method, items_json, subtotal_inr, tax_inr,
                total_inr, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
