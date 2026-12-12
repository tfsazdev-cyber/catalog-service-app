from fastapi.testclient import TestClient
import app.main as main_mod

client = TestClient(main_mod.app)


def test_healthz():
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_version():
    res = client.get("/version")
    assert res.status_code == 200
    assert res.json()["service"] == "catalog-service"


def test_items_success():
    main_mod.SIMULATED_ERROR_RATE = 0.0
    res = client.get("/items")
    assert res.status_code == 200
    assert len(res.json()["items"]) == 2


def test_items_simulated_failure():
    main_mod.SIMULATED_ERROR_RATE = 1.0
    res = client.get("/items")
    assert res.status_code == 500
    main_mod.SIMULATED_ERROR_RATE = 0.0


def test_metrics_endpoint():
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "catalog_http_requests_total" in res.text
