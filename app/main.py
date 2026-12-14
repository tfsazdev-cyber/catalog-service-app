from contextlib import asynccontextmanager
import os
from pathlib import Path
import random

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import HTMLResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from pydantic import BaseModel, Field

from app import db
from app.assistant import ask_balla

APP_VERSION = os.getenv("APP_VERSION", "dev-local")
ENVIRONMENT = os.getenv("ENVIRONMENT", "local")
SIMULATED_ERROR_RATE = float(os.getenv("SIMULATED_ERROR_RATE", "0.0"))
STATIC_INDEX = Path(__file__).parent / "static" / "index.html"
STATIC_ASK_BALLA = Path(__file__).parent / "static" / "ask-balla.js"

REQUEST_COUNT = Counter(
    "catalog_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status", "version"],
)
ORDERS_TOTAL = Counter(
    "catalog_orders_total",
    "Total confirmed purchase orders",
    ["payment_method", "version"],
)
REVENUE_INR_TOTAL = Counter(
    "catalog_revenue_inr_total",
    "Total gross revenue in INR",
    ["version"],
)
ASK_BALLA_TOTAL = Counter(
    "catalog_ask_balla_queries_total",
    "Total Ask Balla voice and chat queries",
    ["source", "version"],
)


class ProductPayload(BaseModel):
    sku: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=60)
    unit: str = Field(default="1 pack", min_length=1, max_length=40)
    description: str = Field(min_length=4, max_length=400)
    price_inr: int = Field(gt=0, le=10000000)
    mrp_inr: int | None = Field(default=None, gt=0, le=10000000)
    stock: int = Field(ge=0, le=100000)
    delivery_mins: int = Field(default=10, ge=5, le=60)
    icon: str = Field(default="produce", max_length=30)
    image_url: str = Field(default="", max_length=500)


class CartItem(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=50)


class OrderRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_email: str = Field(min_length=5, max_length=150)
    shipping_address: str = Field(min_length=5, max_length=300)
    payment_method: str = Field(default="UPI", pattern="^(UPI|CARD|COD)$")
    items: list[CartItem] = Field(min_length=1)


class AskBallaRequest(BaseModel):
    message: str = Field(min_length=1, max_length=400)
    cart: list[dict] = Field(default_factory=list)


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="BallaOrganics 10-Min Store", lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
def storefront():
    REQUEST_COUNT.labels("GET", "/", "200", APP_VERSION).inc()
    page = STATIC_INDEX.read_text(encoding="utf-8").replace(
        "/ask-balla.js", f"/ask-balla.js?v={APP_VERSION}"
    )
    return HTMLResponse(content=page, headers={"Cache-Control": "no-store"})


@app.get("/ask-balla.js")
def ask_balla_widget():
    REQUEST_COUNT.labels("GET", "/ask-balla.js", "200", APP_VERSION).inc()
    return Response(
        content=STATIC_ASK_BALLA.read_text(encoding="utf-8"),
        media_type="application/javascript",
    )


@app.get("/healthz")
def healthz():
    return {"status": "ok", "version": APP_VERSION, "env": ENVIRONMENT}


@app.get("/version")
def version():
    REQUEST_COUNT.labels("GET", "/version", "200", APP_VERSION).inc()
    return {"service": "catalog-service", "version": APP_VERSION, "env": ENVIRONMENT}


@app.get("/items")
def get_items():
    if SIMULATED_ERROR_RATE > 0 and random.random() < SIMULATED_ERROR_RATE:
        REQUEST_COUNT.labels("GET", "/items", "500", APP_VERSION).inc()
        raise HTTPException(status_code=500, detail="Simulated canary failure")
    REQUEST_COUNT.labels("GET", "/items", "200", APP_VERSION).inc()
    return {"version": APP_VERSION, "items": db.list_products()}


@app.get("/api/products")
def get_products(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
):
    if SIMULATED_ERROR_RATE > 0 and random.random() < SIMULATED_ERROR_RATE:
        REQUEST_COUNT.labels("GET", "/api/products", "500", APP_VERSION).inc()
        raise HTTPException(status_code=500, detail="Simulated canary failure")
    REQUEST_COUNT.labels("GET", "/api/products", "200", APP_VERSION).inc()
    return {
        "version": APP_VERSION,
        "env": ENVIRONMENT,
        "products": db.list_products(search=q, category=category),
    }


@app.get("/api/products/{product_id}")
def get_product_detail(product_id: int):
    product = db.get_product(product_id)
    if product is None:
        REQUEST_COUNT.labels("GET", "/api/products/{id}", "404", APP_VERSION).inc()
        raise HTTPException(status_code=404, detail="Product not found")
    REQUEST_COUNT.labels("GET", "/api/products/{id}", "200", APP_VERSION).inc()
    return product


@app.post("/api/products", status_code=201)
def add_product(payload: ProductPayload):
    try:
        product = db.create_product(
            sku=payload.sku.strip(),
            name=payload.name.strip(),
            category=payload.category.strip(),
            unit=payload.unit.strip(),
            description=payload.description.strip(),
            price_inr=payload.price_inr,
            mrp_inr=payload.mrp_inr,
            stock=payload.stock,
            delivery_mins=payload.delivery_mins,
            icon=payload.icon.strip() or "produce",
            image_url=payload.image_url.strip(),
        )
    except ValueError as exc:
        REQUEST_COUNT.labels("POST", "/api/products", "400", APP_VERSION).inc()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    REQUEST_COUNT.labels("POST", "/api/products", "201", APP_VERSION).inc()
    return product


@app.put("/api/products/{product_id}")
def edit_product(product_id: int, payload: ProductPayload):
    try:
        product = db.update_product(
            product_id=product_id,
            sku=payload.sku.strip(),
            name=payload.name.strip(),
            category=payload.category.strip(),
            unit=payload.unit.strip(),
            description=payload.description.strip(),
            price_inr=payload.price_inr,
            mrp_inr=payload.mrp_inr,
            stock=payload.stock,
            delivery_mins=payload.delivery_mins,
            icon=payload.icon.strip() or "produce",
            image_url=payload.image_url.strip(),
        )
    except ValueError as exc:
        REQUEST_COUNT.labels("PUT", "/api/products/{id}", "400", APP_VERSION).inc()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if product is None:
        REQUEST_COUNT.labels("PUT", "/api/products/{id}", "404", APP_VERSION).inc()
        raise HTTPException(status_code=404, detail="Product not found")

    REQUEST_COUNT.labels("PUT", "/api/products/{id}", "200", APP_VERSION).inc()
    return product


@app.delete("/api/products/{product_id}")
def remove_product(product_id: int):
    deleted = db.delete_product(product_id)
    if not deleted:
        REQUEST_COUNT.labels("DELETE", "/api/products/{id}", "404", APP_VERSION).inc()
        raise HTTPException(status_code=404, detail="Product not found")
    REQUEST_COUNT.labels("DELETE", "/api/products/{id}", "200", APP_VERSION).inc()
    return {"status": "deleted", "product_id": product_id}


@app.post("/api/orders", status_code=201)
def place_order(payload: OrderRequest):
    try:
        order = db.create_order(
            customer_name=payload.customer_name.strip(),
            customer_email=payload.customer_email.strip(),
            shipping_address=payload.shipping_address.strip(),
            payment_method=payload.payment_method,
            items=[item.model_dump() for item in payload.items],
        )
    except KeyError as exc:
        REQUEST_COUNT.labels("POST", "/api/orders", "404", APP_VERSION).inc()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        REQUEST_COUNT.labels("POST", "/api/orders", "400", APP_VERSION).inc()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    REQUEST_COUNT.labels("POST", "/api/orders", "201", APP_VERSION).inc()
    ORDERS_TOTAL.labels(order["payment_method"], APP_VERSION).inc()
    REVENUE_INR_TOTAL.labels(APP_VERSION).inc(order["total_inr"])
    return order


@app.get("/api/orders")
def get_orders():
    REQUEST_COUNT.labels("GET", "/api/orders", "200", APP_VERSION).inc()
    return {"orders": db.list_orders()}


@app.post("/api/ask-balla")
def ask_balla_endpoint(payload: AskBallaRequest):
    result = ask_balla(
        message=payload.message,
        products=db.list_products(),
        cart=payload.cart,
    )
    REQUEST_COUNT.labels("POST", "/api/ask-balla", "200", APP_VERSION).inc()
    ASK_BALLA_TOTAL.labels(result["source"], APP_VERSION).inc()
    return result


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
