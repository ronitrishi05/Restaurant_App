"""
test_integration.py
Full end-to-end integration and verification test suite.
"""
import os
import shutil
import sqlite3
import pytest
import uuid
import openpyxl
from werkzeug.security import generate_password_hash
import app as app_module
from app import app
import database
import excel_manager

TEST_USER = ("IntegrationTester", "3333333333", "integration-test-pass")


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "integration_restaurant.db")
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

    test_users = [(TEST_USER[0], TEST_USER[1], generate_password_hash(TEST_USER[2]))]
    monkeypatch.setattr(database, "AUTHORIZED_USERS", test_users)

    app.config["TESTING"] = True
    database.init_db()
    database.seed_menu_from_excel()
    app_module._INITIALIZED = True

    with app.test_client() as client:
        login_res = client.post("/api/auth/login", json={
            "phone_number": TEST_USER[1],
            "password": TEST_USER[2],
        })
        assert login_res.status_code == 200
        yield client

def test_full_order_lifecycle_and_pricing_snapshot(client):
    """
    Verifies that:
    1. An order is created with multiple dishes.
    2. Changing a dish price afterwards in the menu DOES NOT alter historical order totals!
    """
    # 1. Fetch menu item for 'Puri Sabji'
    res = client.get("/api/menu")
    items = res.get_json()["items"]
    puri_sabji = next(i for i in items if i["name"].strip() == "Puri Sabji")
    orig_sale = puri_sabji["selling_price"]
    orig_cost = puri_sabji["cost_price"]

    # 2. Place order with 3 plates of Puri Sabji
    order_uuid = str(uuid.uuid4())
    order_data = {
        "client_order_id": order_uuid,
        "order_date": "2026-11-24",
        "order_time": "12:00:00",
        "payment_method": "Cash",
        "items": [
            {
                "menu_item_id": puri_sabji["id"],
                "item_name": puri_sabji["name"],
                "category_name": puri_sabji["category_name"],
                "quantity": 3,
                "unit_sale_price": orig_sale,
                "unit_cost_price": orig_cost
            }
        ]
    }
    create_res = client.post("/api/orders", json=order_data)
    ord_id = create_res.get_json()["order"]["order_id"]
    expected_total = round(3 * orig_sale, 2)
    expected_cost = round(3 * orig_cost, 2)
    assert create_res.get_json()["order"]["total_sale"] == expected_total
    assert create_res.get_json()["order"]["total_cost"] == expected_cost
    assert create_res.get_json()["order"]["gross_profit"] == round(expected_total - expected_cost, 2)

    # 3. Now change Puri Sabji price in the menu to something different
    new_price = orig_sale + 50.0
    update_res = client.put(f"/api/menu/{puri_sabji['id']}", json={
        "name": puri_sabji["name"],
        "category_id": puri_sabji["category_id"],
        "cost_price": orig_cost + 10.0,
        "selling_price": new_price,
        "is_active": 1
    })
    assert update_res.status_code == 200

    # 4. Verify historical order remains UNCHANGED (Snapshot Pricing)
    ord_check = client.get(f"/api/orders/{ord_id}").get_json()["order"]
    assert ord_check["total_sale"] == expected_total
    assert ord_check["total_cost"] == expected_cost
    assert ord_check["items"][0]["unit_sale_price"] == orig_sale
    assert ord_check["items"][0]["unit_cost_price"] == orig_cost

    # Reset back to original
    client.put(f"/api/menu/{puri_sabji['id']}", json={
        "name": puri_sabji["name"],
        "category_id": puri_sabji["category_id"],
        "cost_price": 15.0,
        "selling_price": 60.0,
        "is_active": 1
    })

def test_all_payment_methods_and_reports(client):
    """
    Tests placing orders across Cash, UPI, Credit, and Other,
    and verifying dashboard breakdown.
    """
    from datetime import date
    today_str = date.today().isoformat()
    methods = ["Cash", "UPI", "Credit", "Other"]
    for idx, m in enumerate(methods, start=1):
        payload = {
            "client_order_id": str(uuid.uuid4()),
            "order_date": today_str,
            "order_time": f"13:0{idx}:00",
            "payment_method": m,
            "items": [
                {
                    "menu_item_id": 1,
                    "item_name": "Tawa Roti",
                    "category_name": "ROTI & NAAN",
                    "quantity": 10,
                    "unit_sale_price": 10.0,
                    "unit_cost_price": 2.5
                }
            ]
        }
        res = client.post("/api/orders", json=payload)
        assert res.status_code == 200

    # Verify dashboard report
    dash = client.get("/api/reports/dashboard").get_json()
    stats = dash["stats"]
    assert stats["cash_sale"] >= 100.0
    assert stats["upi_sale"] >= 100.0
    assert stats["credit_sale"] >= 100.0
    assert stats["other_sale"] >= 100.0

def test_excel_preservation_and_detailed_order_sheet(client):
    """
    Crucial verification:
    1. Creates an order as authenticated user.
    2. Runs Excel sync.
    3. Inspects INDIAN RESTAURANT.xlsx with openpyxl.
    4. Confirms that existing November and October monthly sheets exist.
    5. Confirms that salary sections and existing manual grocery entries are intact.
    6. Confirms that the ORDER_DETAILS tab exists with formatted order columns including Created By.
    """
    client.post("/api/orders", json={
        "client_order_id": str(uuid.uuid4()),
        "order_date": "2026-11-24",
        "order_time": "16:00:00",
        "payment_method": "Cash",
        "items": [
            {
                "menu_item_id": 1,
                "item_name": "Puri Sabji",
                "category_name": "VEG CURRY",
                "quantity": 1,
                "unit_sale_price": 60.0,
                "unit_cost_price": 15.0
            }
        ]
    })

    sync_res = client.post("/api/excel/sync")
    assert sync_res.status_code == 200
    assert sync_res.get_json()["success"] is True

    excel_path = excel_manager.ACCOUNTS_EXCEL_PATH
    assert os.path.exists(excel_path)

    wb = openpyxl.load_workbook(excel_path, data_only=False)
    sheet_names = wb.sheetnames

    # Check monthly sheets preserved
    assert "OCTOBER-2026" in sheet_names
    assert "NOVEMBER-2026" in sheet_names
    assert "DECEMBER-2026" in sheet_names
    assert "ORDER_DETAILS" in sheet_names

    # Check November 2026 sheet
    ws_nov = wb["NOVEMBER-2026"]
    assert ws_nov["B1"].value == "COST REPORT MONTH OF NOVEMBER-2026"
    assert ws_nov["L1"].value == "SALARY DETAILS MONTH OF NOVEMBER-2026"

    # Check salary staff headers preserved
    expected_staff = ["GENDU", "BABULI", "ALOK", "RAHUL", "SOMYA", "AMMA", "KAMABALI"]
    for col_idx, staff in enumerate(expected_staff, start=13):
        assert ws_nov.cell(row=2, column=col_idx).value == staff

    # Check that 2026-11-09 Grocery value (10000) was preserved
    grocery_found = False
    for r in range(3, 35):
        if str(ws_nov.cell(row=r, column=2).value).startswith("2026-11-09"):
            assert ws_nov.cell(row=r, column=5).value == 10000
            grocery_found = True
            break
    assert grocery_found is True

    # Check ORDER_DETAILS sheet headers
    ws_orders = wb["ORDER_DETAILS"]
    assert ws_orders.cell(row=1, column=1).value == "Order No"
    assert ws_orders.cell(row=1, column=4).value == "Food Item"
    assert ws_orders.cell(row=1, column=11).value == "Gross Profit (Rs)"
    assert ws_orders.cell(row=1, column=14).value == "Created By"
    assert ws_orders.max_row > 1  # Contains order lines
    assert ws_orders.cell(row=2, column=14).value == f"{TEST_USER[0]} ({TEST_USER[1]})"

def test_order_cancellation_audit(client):
    """
    Cancelling an order sets status to CANCELLED and retains reason for audit.
    """
    # Create order
    payload = {
        "client_order_id": str(uuid.uuid4()),
        "order_date": "2026-11-24",
        "order_time": "15:00:00",
        "payment_method": "Cash",
        "items": [
            {
                "menu_item_id": 1,
                "item_name": "Chicken Curry",
                "category_name": "CHICKEN",
                "quantity": 1,
                "unit_sale_price": 190.0,
                "unit_cost_price": 54.0
            }
        ]
    }
    ord_res = client.post("/api/orders", json=payload).get_json()["order"]
    order_id = ord_res["order_id"]

    # Cancel it
    cancel_res = client.put(f"/api/orders/{order_id}/cancel", json={
        "reason": "Customer changed mind before preparation"
    })
    assert cancel_res.status_code == 200

    # Verify audit in order details
    details = client.get(f"/api/orders/{order_id}").get_json()["order"]
    assert details["status"] == "CANCELLED"
    assert details["cancel_reason"] == "Customer changed mind before preparation"

def test_database_backup_download(client):
    """
    Tests downloading the database backup file.
    """
    res = client.get("/api/backup/download")
    assert res.status_code == 200
    assert "restaurant_backup_" in res.headers.get("Content-Disposition", "")
