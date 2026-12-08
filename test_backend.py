"""
test_backend.py
Comprehensive automated test suite for backend APIs, Excel export, and offline sync.
"""
import os
import shutil
import pytest
import json
import uuid
from werkzeug.security import generate_password_hash
import app as app_module
from app import app
import database
import excel_manager

TEST_USER_A = ("TestUserA", "1111111111", "test-pass-alpha-1")
TEST_USER_B = ("TestUserB", "2222222222", "test-pass-beta-2")


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_restaurant.db")
    backup_dir = str(tmp_path / "backups")
    export_dir = str(tmp_path / "exports")
    excel_copy = str(tmp_path / "INDIAN RESTAURANT.xlsx")
    shutil.copy2(excel_manager.TEMPLATE_ACCOUNTS_EXCEL_PATH, excel_copy)

    monkeypatch.setattr(database, "DB_PATH", db_file)
    monkeypatch.setattr(app_module, "DB_PATH", db_file)
    monkeypatch.setattr(app_module, "BACKUP_DIR", backup_dir)
    monkeypatch.setattr(excel_manager, "ACCOUNTS_EXCEL_PATH", excel_copy)
    monkeypatch.setattr(excel_manager, "BACKUP_DIR", backup_dir)
    monkeypatch.setattr(excel_manager, "EXPORT_DIR", export_dir)
    monkeypatch.setattr(app_module, "_INITIALIZED", False)

    database.init_db()
    database.seed_menu_from_excel()
    app_module._INITIALIZED = True
    return tmp_path


@pytest.fixture
def unauth_client(isolated_env):
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def client(isolated_env, monkeypatch):
    app.config["TESTING"] = True
    test_users = [
        (TEST_USER_A[0], TEST_USER_A[1], generate_password_hash(TEST_USER_A[2])),
        (TEST_USER_B[0], TEST_USER_B[1], generate_password_hash(TEST_USER_B[2])),
    ]
    monkeypatch.setattr(database, "AUTHORIZED_USERS", test_users)
    database.sync_authorized_users(users=test_users)

    with app.test_client() as client:
        login_res = client.post("/api/auth/login", json={
            "phone_number": TEST_USER_A[1],
            "password": TEST_USER_A[2],
        })
        assert login_res.status_code == 200
        yield client

def test_frontend_and_static_routes(unauth_client):
    for path in (
        "/",
        "/login",
        "/favicon.ico",
        "/manifest.json",
        "/sw.js",
        "/static/css/style.css",
        "/static/js/db.js",
        "/static/js/app.js",
        "/static/icons/logo.png",
        "/static/icons/favicon-32x32.png",
        "/static/icons/icon-192x192.png",
    ):
        res = unauth_client.get(path)
        assert res.status_code == 200, f"Expected 200 for {path}, got {res.status_code}"

def test_predefined_five_users_seeded_and_hashed(unauth_client):
    conn = database.get_db()
    rows = conn.execute(
        "SELECT username, phone_number, password_hash, is_active FROM users ORDER BY id ASC"
    ).fetchall()
    conn.close()
    phones = {(r["username"], r["phone_number"]) for r in rows if r["is_active"] == 1}
    assert phones == {
        ("Rishi", "7657094157"),
        ("Tiki", "9040174173"),
        ("Rubi", "8249077977"),
        ("Kuna", "7853805011"),
        ("Tester", "9876543210"),
    }
    for r in rows:
        assert r["password_hash"].startswith("pbkdf2:sha256:")

def test_unauthenticated_api_protection(unauth_client):
    res_health = unauth_client.get("/api/health")
    assert res_health.status_code == 200
    health_data = res_health.get_json()
    assert health_data["status"] == "online"
    assert health_data["authenticated"] is False
    assert "server_ip" not in health_data

    assert unauth_client.get("/api/auth/me").status_code == 401

    protected = [
        ("GET", "/api/system-info"),
        ("GET", "/api/categories"),
        ("GET", "/api/menu"),
        ("GET", "/api/orders"),
        ("POST", "/api/orders"),
        ("GET", "/api/reports/dashboard"),
        ("GET", "/api/reports/sales"),
        ("POST", "/api/excel/sync"),
        ("GET", "/api/excel/download-accounts"),
        ("GET", "/api/excel/export-report"),
        ("GET", "/api/expenses"),
        ("GET", "/api/backup/download"),
    ]
    for method, path in protected:
        res = unauth_client.open(path, method=method, json={})
        assert res.status_code == 401, f"Expected 401 for {method} {path}, got {res.status_code}"

def test_login_logout_and_invalid_credentials(client):
    # Already logged in as User A
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["user"]["username"] == TEST_USER_A[0]
    assert me_res.get_json()["user"]["phone_number"] == TEST_USER_A[1]

    # Logout clears session
    out_res = client.post("/api/auth/logout")
    assert out_res.status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/orders").status_code == 401

    # Wrong password rejected
    bad_pw = client.post("/api/auth/login", json={
        "phone_number": TEST_USER_A[1],
        "password": "wrong-password",
    })
    assert bad_pw.status_code == 401

    # Unauthorized number rejected
    bad_phone = client.post("/api/auth/login", json={
        "phone_number": "9999999999",
        "password": TEST_USER_A[2],
    })
    assert bad_phone.status_code == 401

def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "online"
    assert data["authenticated"] is True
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
    assert d1["order"]["created_by_username"] == TEST_USER_A[0]
    assert d1["order"]["created_by_phone"] == TEST_USER_A[1]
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

def test_shared_orders_visible_across_users(client):
    # User A creates an order
    order_uuid = str(uuid.uuid4())
    res_create = client.post("/api/orders", json={
        "client_order_id": order_uuid,
        "payment_method": "Cash",
        "items": [
            {
                "menu_item_id": 1,
                "item_name": "Puri Sabji",
                "category_name": "VEG CURRY",
                "quantity": 2,
                "unit_sale_price": 60.0,
                "unit_cost_price": 15.0
            }
        ]
    })
    assert res_create.status_code == 200
    created = res_create.get_json()["order"]
    assert created["created_by_username"] == TEST_USER_A[0]
    assert created["created_by_phone"] == TEST_USER_A[1]

    # Logout User A and log in as User B
    assert client.post("/api/auth/logout").status_code == 200
    res_login_b = client.post("/api/auth/login", json={
        "phone_number": TEST_USER_B[1],
        "password": TEST_USER_B[2],
    })
    assert res_login_b.status_code == 200

    # User B fetches all orders and sees User A's order with creator metadata
    orders_res = client.get("/api/orders")
    assert orders_res.status_code == 200
    orders = orders_res.get_json()["orders"]
    found = next((o for o in orders if o["client_order_id"] == order_uuid), None)
    assert found is not None
    assert found["created_by_username"] == TEST_USER_A[0]
    assert found["created_by_phone"] == TEST_USER_A[1]

    # User B views dashboard recent orders and sees User A's order
    dash_res = client.get("/api/reports/dashboard")
    assert dash_res.status_code == 200
    recent = dash_res.get_json()["recent_orders"]
    assert any(
        r["order_number"] == created["order_number"] and r["created_by_username"] == TEST_USER_A[0]
        for r in recent
    )

def test_dashboard_and_reports(client):
    # Seed one order today and one in Nov 2026 so dashboard & range reports both have data
    client.post("/api/orders", json={
        "client_order_id": str(uuid.uuid4()),
        "payment_method": "Cash",
        "items": [{"menu_item_id": 1, "item_name": "Puri Sabji", "category_name": "VEG CURRY", "quantity": 1, "unit_sale_price": 60.0, "unit_cost_price": 15.0}]
    })
    client.post("/api/orders", json={
        "client_order_id": str(uuid.uuid4()),
        "order_date": "2026-11-24",
        "order_time": "14:00:00",
        "payment_method": "UPI",
        "items": [{"menu_item_id": 1, "item_name": "Puri Sabji", "category_name": "VEG CURRY", "quantity": 1, "unit_sale_price": 60.0, "unit_cost_price": 15.0}]
    })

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
    client.post("/api/orders", json={
        "client_order_id": str(uuid.uuid4()),
        "payment_method": "Cash",
        "items": [{"menu_item_id": 1, "item_name": "Puri Sabji", "category_name": "VEG CURRY", "quantity": 1, "unit_sale_price": 60.0, "unit_cost_price": 15.0}]
    })
    res = client.post("/api/excel/sync")
    assert res.status_code == 200
    data = res.get_json()
    assert data["success"] is True
    assert data["details"]["total_order_lines_exported"] > 0

def test_excel_download(client):
    res = client.get("/api/excel/download-accounts")
    assert res.status_code == 200
    assert res.content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
