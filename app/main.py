import os
import random
from fastapi import FastAPI, HTTPException, Response
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

app = FastAPI(title="Catalog Microservice")

APP_VERSION = os.getenv("APP_VERSION", "dev-local")
ENVIRONMENT = os.getenv("ENVIRONMENT", "local")
# Set > 0 in a canary release to simulate a buggy deploy and trigger Prometheus rollback
SIMULATED_ERROR_RATE = float(os.getenv("SIMULATED_ERROR_RATE", "0.0"))

REQUEST_COUNT = Counter(
    "catalog_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status", "version"],
)

ITEMS = [
    {"id": 1, "name": "Industrial Sensor Node", "price_inr": 4500, "currency": "INR"},
    {"id": 2, "name": "Edge Gateway Controller v2", "price_inr": 12900, "currency": "INR"},
]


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
    return {"version": APP_VERSION, "items": ITEMS}


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
