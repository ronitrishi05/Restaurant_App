"""
test_backend.py
Comprehensive automated test suite for backend APIs, Excel export, and offline sync.
"""
import pytest
import json
import uuid
from app import app
from database import get_db

@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client

def test_frontend_and_static_routes(client):
    for path in (
        "/",
        "/manifest.json",
        "/sw.js",
        "/static/css/style.css",
        "/static/js/db.js",
        "/static/js/app.js",
        "/static/icons/icon-192x192.png",
    ):
        res = client.get(path)
        assert res.status_code == 200, f"Expected 200 for {path}, got {res.status_code}"

def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "online"
    assert "server_ip" in data

def test_system_info(client):
    res = client.get("/api/system-info")
    assert res.status_code == 200
    data = res.get_json()
    assert data["active_menu_items"] > 0
    assert "access_url" in data

def test_get_categories_and_menu(client):
    res = client.get("/api/categories")
    assert res.status_code == 200
    cats = res.get_json()["categories"]
    assert len(cats) >= 14

    res2 = client.get("/api/menu")
    assert res2.status_code == 200
    items = res2.get_json()["items"]
    assert len(items) >= 90
    first_item = items[0]
    assert "cost_price" in first_item
    assert "selling_price" in first_item

def test_create_and_deduplicate_order(client):
    client_uuid = str(uuid.uuid4())
    order_payload = {
        "client_order_id": client_uuid,
        "payment_method": "UPI",
        "items": [
            {
                "menu_item_id": 1,
                "item_name": "Puri Sabji",
                "category_name": "VEG CURRY",
                "quantity": 2,
                "unit_sale_price": 60.0,
                "unit_cost_price": 15.0
            },
            {
                "menu_item_id": 2,
                "item_name": "Paneer Butter Masala",
                "category_name": "VEG CURRY",
                "quantity": 1,
                "unit_sale_price": 200.0,
                "unit_cost_price": 72.9
            }
        ]
    }

    # 1. First submission
    res1 = client.post("/api/orders", json=order_payload)
    assert res1.status_code == 200
    d1 = res1.get_json()
    assert d1["success"] is True
    assert d1["order"]["status"] == "created"
    assert d1["order"]["total_sale"] == 320.0  # (60*2) + 200
    assert d1["order"]["total_cost"] == 102.9  # (15*2) + 72.9
    assert round(d1["order"]["gross_profit"], 2) == 217.1

    # 2. Duplicate submission test (same client_order_id, like offline retry)
    res2 = client.post("/api/orders", json=order_payload)
    assert res2.status_code == 200
    d2 = res2.get_json()
    assert d2["success"] is True
    assert d2["order"]["status"] == "already_exists"
    assert d2["order"]["order_id"] == d1["order"]["order_id"]

def test_batch_offline_sync(client):
    batch_payload = {
        "orders": [
            {
                "client_order_id": str(uuid.uuid4()),
                "order_date": "2026-11-24",
                "order_time": "14:30:00",
                "payment_method": "Cash",
                "items": [
                    {
                        "menu_item_id": 3,
                        "item_name": "Chicken Biryani",
                        "category_name": "BIRYANI",
                        "quantity": 3,
                        "unit_sale_price": 220.0,
                        "unit_cost_price": 63.24
                    }
                ]
            },
            {
                "client_order_id": str(uuid.uuid4()),
                "order_date": "2026-11-24",
                "order_time": "14:45:00",
                "payment_method": "Credit",
                "items": [
                    {
                        "menu_item_id": 4,
                        "item_name": "Masala Dosa",
                        "category_name": "SOUTH INDIAN (DOSA)",
                        "quantity": 2,
                        "unit_sale_price": 60.0,
                        "unit_cost_price": 12.0
                    }
                ]
            }
        ]
    }
    res = client.post("/api/orders", json=batch_payload)
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert len(data["results"]) == 2

def test_dashboard_and_reports(client):
    res_dash = client.get("/api/reports/dashboard")
    assert res_dash.status_code == 200
    dash_data = res_dash.get_json()
    assert dash_data["success"] is True
    assert dash_data["stats"]["today_sale"] > 0
    assert dash_data["stats"]["cash_sale"] >= 0
    assert dash_data["stats"]["upi_sale"] >= 0

    res_rep = client.get("/api/reports/sales?date_from=2026-11-01&date_to=2026-11-30")
    assert res_rep.status_code == 200
    rep_data = res_rep.get_json()
    assert rep_data["success"] is True
    assert len(rep_data["daily_records"]) > 0

def test_excel_sync(client):
    res = client.post("/api/excel/sync")
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert data["details"]["total_order_lines_exported"] > 0

def test_excel_download(client):
    res = client.get("/api/excel/download-accounts")
    assert res.status_code == 200
    assert res.content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
