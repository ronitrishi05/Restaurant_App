"""
app.py
Production-ready Flask application for Restaurant Management System.
Features:
- Fast REST APIs for POS order entry, menu management, reports, Excel sync
- Duplicate prevention via client_order_id UUIDs
- Snapshot pricing on all historical orders
- Excel synchronization preserving existing monthly sheets and formulas
- Automated database backups and manual restore
- Offline PWA support with IndexedDB auto-sync
"""
import os
import sys
import sqlite3
import socket
import shutil
import threading
import uuid
from datetime import datetime, date, timedelta
from flask import Flask, request, jsonify, render_template, send_from_directory, send_file, abort, session, g
from werkzeug.security import check_password_hash

import database
from database import get_db, DB_PATH
import excel_manager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
STATIC_DIR = os.path.join(PUBLIC_DIR, "static")

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path="/static", template_folder=PUBLIC_DIR)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "restaurant-puri-offline-secret-key-2026")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB max upload
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = database.IS_VERCEL
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)

PUBLIC_API_PATHS = {
    "/api/health",
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/me",
}

BACKUP_DIR = os.path.join(database.RUNTIME_DIR, "backups")
os.makedirs(BACKUP_DIR, exist_ok=True)

_INIT_LOCK = threading.Lock()
_INITIALIZED = False


def ensure_initialized():
    """Ensures DB tables exist and menu is seeded (safe for Vercel serverless cold starts)."""
    global _INITIALIZED
    if _INITIALIZED:
        return
    with _INIT_LOCK:
        if _INITIALIZED:
            return
        database.init_db()
        database.seed_menu_from_excel()
        _INITIALIZED = True


def get_current_user():
    """Validates and returns the currently logged-in user from the signed session."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, phone_number, is_active FROM users WHERE id = ?",
            (user_id,),
        )
        row = cursor.fetchone()
        if not row or row["is_active"] != 1:
            session.clear()
            return None
        return {
            "id": row["id"],
            "username": row["username"],
            "phone_number": row["phone_number"],
        }
    finally:
        conn.close()


@app.before_request
def _init_before_request():
    if request.path.startswith("/api/") or request.path in ("/", "/login"):
        ensure_initialized()

    if request.path.startswith("/api/") and request.path not in PUBLIC_API_PATHS:
        user = get_current_user()
        if not user:
            return jsonify({
                "success": False,
                "error": "Authentication required. Please log in.",
                "auth_required": True,
            }), 401
        g.current_user = user

def get_local_ip():
    """Detects the computer's local Wi-Fi / LAN IP address."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Doesn't need internet, just finds which local interface routes to external
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        try:
            IP = socket.gethostbyname(socket.gethostname())
        except Exception:
            IP = "127.0.0.1"
    finally:
        s.close()
    return IP

def get_tailscale_ip():
    """Detects Tailscale 100.x.y.z IP if Tailscale is running on this machine."""
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            parts = ip.split(".")
            if len(parts) == 4 and parts[0] == "100" and 64 <= int(parts[1]) <= 127:
                return ip
    except Exception:
        pass

    # Windows ipconfig fallback
    try:
        import subprocess, re
        out = subprocess.check_output("ipconfig", text=True, stderr=subprocess.DEVNULL)
        m = re.search(r'Tailscale.*?IPv4 Address[.\s]+:\s*([\d.]+)', out, re.DOTALL | re.IGNORECASE)
        if m:
            return m.group(1).strip()
    except Exception:
        pass
    return None

def perform_auto_backup():
    """Creates a timestamped backup of restaurant.db (local SQLite mode only)."""
    if database.USE_POSTGRES or database.IS_VERCEL:
        return
    if os.path.exists(DB_PATH):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(BACKUP_DIR, f"restaurant_auto_backup_{stamp}.db")
        try:
            # Safe SQLite backup
            src_conn = sqlite3.connect(DB_PATH)
            dst_conn = sqlite3.connect(backup_file)
            with dst_conn:
                src_conn.backup(dst_conn)
            dst_conn.close()
            src_conn.close()
            print(f"[Backup] Database auto-backup created at: {backup_file}")
            
            # Keep only last 15 backups to save disk space
            backups = sorted([os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR) if f.endswith(".db")])
            if len(backups) > 15:
                for b in backups[:-15]:
                    try:
                        os.remove(b)
                    except Exception:
                        pass
        except Exception as e:
            print(f"[Backup Error] Could not create backup: {e}")

# ==================== STATIC & PWA ROUTES ====================

@app.route("/")
def index():
    return send_from_directory(PUBLIC_DIR, "index.html")

@app.route("/login")
def login_page():
    return send_from_directory(PUBLIC_DIR, "login.html")

@app.route("/favicon.ico")
def favicon():
    return send_from_directory(PUBLIC_DIR, "favicon.ico", mimetype="image/x-icon")

@app.route("/manifest.json")
def manifest():
    return send_from_directory(PUBLIC_DIR, "manifest.json", mimetype="application/manifest+json")

@app.route("/sw.js")
def service_worker():
    return send_from_directory(PUBLIC_DIR, "sw.js", mimetype="application/javascript")

# ==================== AUTHENTICATION APIS ====================

@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(silent=True) or {}
    raw_phone = str(data.get("phone_number") or data.get("phone") or "").strip()
    phone_number = raw_phone.replace(" ", "").replace("-", "")
    password = str(data.get("password") or "")

    if not phone_number or not password:
        return jsonify({"success": False, "error": "Phone number and password are required."}), 400

    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, phone_number, password_hash, is_active FROM users WHERE phone_number = ?",
            (phone_number,),
        )
        user_row = cursor.fetchone()
    finally:
        conn.close()

    if not user_row or user_row["is_active"] != 1 or not check_password_hash(user_row["password_hash"], password):
        return jsonify({"success": False, "error": "Invalid phone number or password."}), 401

    session.clear()
    session.permanent = True
    session["user_id"] = user_row["id"]
    session["username"] = user_row["username"]
    session["phone_number"] = user_row["phone_number"]

    return jsonify({
        "success": True,
        "user": {
            "id": user_row["id"],
            "username": user_row["username"],
            "phone_number": user_row["phone_number"],
        },
    })

@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.clear()
    return jsonify({"success": True, "message": "Logged out successfully."})

@app.route("/api/auth/me", methods=["GET"])
def auth_me():
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "authenticated": False, "error": "Not authenticated."}), 401
    return jsonify({"success": True, "authenticated": True, "user": user})

# ==================== SYSTEM & HEALTH APIS ====================

@app.route("/api/health", methods=["GET"])
def health():
    user = get_current_user()
    payload = {
        "status": "online",
        "timestamp": datetime.now().isoformat(),
        "authenticated": bool(user),
    }
    if user:
        payload["server_ip"] = get_local_ip()
        payload["port"] = 5000
    return jsonify(payload)

@app.route("/api/system-info", methods=["GET"])
def system_info():
    local_ip = get_local_ip()
    ts_ip = get_tailscale_ip()
    db_size_kb = 0
    if not database.USE_POSTGRES and os.path.exists(DB_PATH):
        db_size_kb = round(os.path.getsize(DB_PATH) / 1024, 2)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM orders")
    total_orders = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM menu_items WHERE is_active = 1")
    active_items = cursor.fetchone()[0]
    conn.close()

    return jsonify({
        "server_ip": local_ip,
        "server_port": 5000,
        "access_url": f"http://{local_ip}:5000",
        "tailscale_ip": ts_ip,
        "tailscale_url": f"http://{ts_ip}:5000" if ts_ip else None,
        "total_orders": total_orders,
        "active_menu_items": active_items,
        "database_size_kb": db_size_kb,
        "database_backend": "postgresql" if database.USE_POSTGRES else "sqlite",
        "deployment_mode": "vercel" if database.IS_VERCEL else "local",
        "backup_directory": BACKUP_DIR,
        "server_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })

# ==================== MENU & CATEGORIES APIS ====================

@app.route("/api/categories", methods=["GET"])
def get_categories():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, sort_order, is_active FROM categories WHERE is_active = 1 ORDER BY sort_order ASC, name ASC")
    categories = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify({"success": True, "categories": categories})

@app.route("/api/menu", methods=["GET"])
def get_menu():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT m.id, m.category_id, c.name as category_name, m.name, 
               m.cost_price, m.selling_price, m.is_active
        FROM menu_items m
        JOIN categories c ON m.category_id = c.id
        ORDER BY c.sort_order ASC, m.name ASC
    """)
    items = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify({"success": True, "items": items})

@app.route("/api/menu", methods=["POST"])
def add_menu_item():
    data = request.get_json() or {}
    category_id = data.get("category_id")
    name = (data.get("name") or "").strip()
    try:
        cost_price = float(data.get("cost_price", 0.0))
        selling_price = float(data.get("selling_price", 0.0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid price or cost amount"}), 400

    if not name or not category_id:
        return jsonify({"success": False, "error": "Name and category are required"}), 400

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO menu_items (category_id, name, cost_price, selling_price, is_active)
            VALUES (?, ?, ?, ?, 1)
        """, (category_id, name, cost_price, selling_price))
        new_id = cursor.lastrowid
        conn.commit()
    finally:
        conn.close()

    return jsonify({"success": True, "id": new_id, "message": "Dish added successfully!"})

@app.route("/api/menu/<int:item_id>", methods=["PUT"])
def update_menu_item(item_id):
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    category_id = data.get("category_id")
    cost_price = data.get("cost_price")
    selling_price = data.get("selling_price")
    is_active = data.get("is_active", 1)

    if not name or category_id is None:
        return jsonify({"success": False, "error": "Name and Category are required"}), 400

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE menu_items 
            SET name = ?, category_id = ?, cost_price = ?, selling_price = ?, is_active = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (name, category_id, float(cost_price), float(selling_price), int(is_active), item_id))
        conn.commit()
    finally:
        conn.close()

    return jsonify({"success": True, "message": "Menu item updated successfully!"})

@app.route("/api/menu/<int:item_id>", methods=["DELETE"])
def delete_menu_item(item_id):
    # Soft delete / toggle active
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE menu_items SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (item_id,))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"success": True, "message": "Menu item deactivated successfully!"})

# ==================== ORDERS & POS APIS ====================

def generate_order_number(conn, order_date_str):
    """Generates unique sequential order number for the day: ORD-YYYYMMDD-0001"""
    compact_date = order_date_str.replace("-", "")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT COUNT(*) FROM orders WHERE order_date = ?
    """, (order_date_str,))
    count = cursor.fetchone()[0] + 1
    return f"ORD-{compact_date}-{count:04d}"

def process_single_order(conn, order_data, current_user=None):
    """
    Inserts a single order inside an active transaction.
    Protects against duplicate submission via client_order_id.
    Automatically records the logged-in user who created the order.
    """
    cursor = conn.cursor()
    client_order_id = order_data.get("client_order_id") or str(uuid.uuid4())

    # Check for duplicate order
    cursor.execute(
        "SELECT id, order_number, created_by_username, created_by_phone FROM orders WHERE client_order_id = ?",
        (client_order_id,),
    )
    existing = cursor.fetchone()
    if existing:
        return {
            "status": "already_exists",
            "order_id": existing["id"],
            "order_number": existing["order_number"],
            "created_by_username": existing["created_by_username"],
            "created_by_phone": existing["created_by_phone"],
            "message": "Order already recorded."
        }

    creator = current_user if current_user is not None else getattr(g, "current_user", None)
    created_by_user_id = creator["id"] if creator else None
    created_by_username = creator["username"] if creator else None
    created_by_phone = creator["phone_number"] if creator else None

    now = datetime.now()
    order_date = order_data.get("order_date") or now.strftime("%Y-%m-%d")
    order_time = order_data.get("order_time") or now.strftime("%H:%M:%S")
    order_number = order_data.get("order_number") or generate_order_number(conn, order_date)
    payment_method = order_data.get("payment_method") or "Cash"
    notes = order_data.get("notes") or ""

    items = order_data.get("items", [])
    if not items:
        raise ValueError("Cannot place an empty order. Please select at least one item.")

    total_sale = 0.0
    total_cost = 0.0

    prepared_items = []
    for it in items:
        item_name = str(it.get("item_name") or "").strip()
        cat_name = str(it.get("category_name") or "GENERAL").strip()
        qty = int(it.get("quantity") or 1)
        if qty <= 0:
            continue
        unit_sale = float(it.get("unit_sale_price") or 0.0)
        unit_cost = float(it.get("unit_cost_price") or 0.0)
        line_sale = round(unit_sale * qty, 2)
        line_cost = round(unit_cost * qty, 2)

        total_sale += line_sale
        total_cost += line_cost

        prepared_items.append((
            it.get("menu_item_id"),
            item_name,
            cat_name,
            qty,
            unit_sale,
            unit_cost,
            line_sale,
            line_cost
        ))

    total_sale = round(total_sale, 2)
    total_cost = round(total_cost, 2)
    gross_profit = round(total_sale - total_cost, 2)

    cursor.execute("""
        INSERT INTO orders (
            client_order_id, order_number, order_date, order_time,
            total_sale, total_cost, gross_profit, payment_method,
            status, notes, created_by_user_id, created_by_username, created_by_phone,
            synced_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'COMPLETED', ?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (
        client_order_id, order_number, order_date, order_time,
        total_sale, total_cost, gross_profit, payment_method,
        notes, created_by_user_id, created_by_username, created_by_phone
    ))

    order_id = cursor.lastrowid

    for it_tuple in prepared_items:
        cursor.execute("""
            INSERT INTO order_items (
                order_id, menu_item_id, item_name, category_name,
                quantity, unit_sale_price, unit_cost_price,
                line_sale_total, line_cost_total
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (order_id, *it_tuple))

    return {
        "status": "created",
        "order_id": order_id,
        "order_number": order_number,
        "total_sale": total_sale,
        "total_cost": total_cost,
        "gross_profit": gross_profit,
        "payment_method": payment_method,
        "created_by_username": created_by_username,
        "created_by_phone": created_by_phone
    }

@app.route("/api/orders", methods=["POST"])
def create_order():
    """
    Accepts a single order OR batch of offline-queued orders.
    Guarantees idempotency and deduplication.
    """
    payload = request.get_json() or {}
    current_user = getattr(g, "current_user", None)
    conn = get_db()

    # Check if batch synchronization
    if "orders" in payload and isinstance(payload["orders"], list):
        results = []
        try:
            with conn:
                for single_ord in payload["orders"]:
                    try:
                        res = process_single_order(conn, single_ord, current_user=current_user)
                        results.append({"client_order_id": single_ord.get("client_order_id"), "result": res})
                    except Exception as sub_e:
                        results.append({"client_order_id": single_ord.get("client_order_id"), "error": str(sub_e)})
            return jsonify({"success": True, "batch": True, "results": results})
        finally:
            conn.close()

    # Single order
    try:
        with conn:
            res = process_single_order(conn, payload, current_user=current_user)
        return jsonify({"success": True, "order": res})
    except ValueError as ve:
        return jsonify({"success": False, "error": str(ve)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to save order: {e}"}), 500
    finally:
        conn.close()

@app.route("/api/orders", methods=["GET"])
def get_orders():
    order_date = request.args.get("date")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    status = request.args.get("status")
    limit = int(request.args.get("limit", 100))

    query = """
        SELECT id, client_order_id, order_number, order_date, order_time,
               total_sale, total_cost, gross_profit, payment_method,
               status, cancel_reason, notes,
               created_by_user_id, created_by_username, created_by_phone,
               created_at
        FROM orders
        WHERE 1=1
    """
    params = []
    if order_date:
        query += " AND order_date = ?"
        params.append(order_date)
    if date_from:
        query += " AND order_date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND order_date <= ?"
        params.append(date_to)
    if status:
        query += " AND status = ?"
        params.append(status)

    query += " ORDER BY order_date DESC, order_time DESC LIMIT ?"
    params.append(limit)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(query, params)
    orders = [dict(row) for row in cursor.fetchall()]

    # Fetch items for these orders
    for ord_dict in orders:
        cursor.execute("""
            SELECT id, item_name, category_name, quantity,
                   unit_sale_price, unit_cost_price, line_sale_total, line_cost_total
            FROM order_items
            WHERE order_id = ?
        """, (ord_dict["id"],))
        ord_dict["items"] = [dict(it) for it in cursor.fetchall()]

    conn.close()
    return jsonify({"success": True, "orders": orders})

@app.route("/api/orders/<int:order_id>", methods=["GET"])
def get_order_details(order_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
    order_row = cursor.fetchone()
    if not order_row:
        conn.close()
        return jsonify({"success": False, "error": "Order not found"}), 404

    order = dict(order_row)
    cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
    order["items"] = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify({"success": True, "order": order})

@app.route("/api/orders/<int:order_id>/cancel", methods=["PUT"])
def cancel_order(order_id):
    data = request.get_json() or {}
    reason = (data.get("reason") or "Customer requested cancellation").strip()

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT status FROM orders WHERE id = ?", (order_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False, "error": "Order not found"}), 404
        if row["status"] == "CANCELLED":
            return jsonify({"success": False, "error": "Order is already cancelled"}), 400

        cursor.execute("""
            UPDATE orders 
            SET status = 'CANCELLED', cancel_reason = ? 
            WHERE id = ?
        """, (reason, order_id))
        conn.commit()
    finally:
        conn.close()

    return jsonify({"success": True, "message": "Order cancelled successfully."})

# ==================== DASHBOARD & REPORTS APIS ====================

@app.route("/api/reports/dashboard", methods=["GET"])
def dashboard_stats():
    today_str = date.today().isoformat()
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            COUNT(id) as today_orders,
            COALESCE(SUM(total_sale), 0) as today_sale,
            COALESCE(SUM(total_cost), 0) as today_cost,
            COALESCE(SUM(gross_profit), 0) as today_profit,
            COALESCE(SUM(CASE WHEN payment_method = 'Cash' THEN total_sale ELSE 0 END), 0) as cash_sale,
            COALESCE(SUM(CASE WHEN payment_method = 'UPI' THEN total_sale ELSE 0 END), 0) as upi_sale,
            COALESCE(SUM(CASE WHEN payment_method = 'Credit' THEN total_sale ELSE 0 END), 0) as credit_sale,
            COALESCE(SUM(CASE WHEN payment_method = 'Other' THEN total_sale ELSE 0 END), 0) as other_sale
        FROM orders
        WHERE order_date = ? AND status = 'COMPLETED'
    """, (today_str,))
    stats = dict(cursor.fetchone())

    # Calculate Food Cost %
    stats["cost_percentage"] = round((stats["today_cost"] / stats["today_sale"] * 100), 2) if stats["today_sale"] > 0 else 0.0

    # Recent 5 orders today
    cursor.execute("""
        SELECT id, order_number, order_time, total_sale, total_cost, gross_profit,
               payment_method, status, created_by_username, created_by_phone
        FROM orders
        WHERE order_date = ?
        ORDER BY id DESC
        LIMIT 5
    """, (today_str,))
    recent_orders = [dict(r) for r in cursor.fetchall()]

    conn.close()
    return jsonify({
        "success": True,
        "today_date": today_str,
        "stats": stats,
        "recent_orders": recent_orders
    })

@app.route("/api/reports/sales", methods=["GET"])
def sales_report():
    date_from = request.args.get("date_from") or date.today().replace(day=1).isoformat()
    date_to = request.args.get("date_to") or date.today().isoformat()

    conn = get_db()
    cursor = conn.cursor()

    # Daily breakdown
    cursor.execute("""
        SELECT order_date,
               COUNT(id) as orders_count,
               COALESCE(SUM(total_sale), 0) as total_sale,
               COALESCE(SUM(total_cost), 0) as total_cost,
               COALESCE(SUM(gross_profit), 0) as gross_profit,
               COALESCE(SUM(CASE WHEN payment_method='Cash' THEN total_sale ELSE 0 END), 0) as cash_sale,
               COALESCE(SUM(CASE WHEN payment_method='UPI' THEN total_sale ELSE 0 END), 0) as upi_sale,
               COALESCE(SUM(CASE WHEN payment_method='Credit' THEN total_sale ELSE 0 END), 0) as credit_sale,
               COALESCE(SUM(CASE WHEN payment_method='Other' THEN total_sale ELSE 0 END), 0) as other_sale
        FROM orders
        WHERE order_date >= ? AND order_date <= ? AND status = 'COMPLETED'
        GROUP BY order_date
        ORDER BY order_date DESC
    """, (date_from, date_to))
    daily_records = [dict(r) for r in cursor.fetchall()]

    # Totals across entire range
    cursor.execute("""
        SELECT 
            COUNT(id) as total_orders,
            COALESCE(SUM(total_sale), 0) as range_sale,
            COALESCE(SUM(total_cost), 0) as range_cost,
            COALESCE(SUM(gross_profit), 0) as range_profit,
            COALESCE(SUM(CASE WHEN payment_method='Cash' THEN total_sale ELSE 0 END), 0) as cash_total,
            COALESCE(SUM(CASE WHEN payment_method='UPI' THEN total_sale ELSE 0 END), 0) as upi_total,
            COALESCE(SUM(CASE WHEN payment_method='Credit' THEN total_sale ELSE 0 END), 0) as credit_total,
            COALESCE(SUM(CASE WHEN payment_method='Other' THEN total_sale ELSE 0 END), 0) as other_total
        FROM orders
        WHERE order_date >= ? AND order_date <= ? AND status = 'COMPLETED'
    """, (date_from, date_to))
    totals = dict(cursor.fetchone())

    # Top selling items
    cursor.execute("""
        SELECT oi.item_name, oi.category_name,
               SUM(oi.quantity) as total_qty,
               SUM(oi.line_sale_total) as total_revenue,
               SUM(oi.line_cost_total) as total_cost,
               SUM(oi.line_sale_total - oi.line_cost_total) as gross_profit
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        WHERE o.order_date >= ? AND o.order_date <= ? AND o.status = 'COMPLETED'
        GROUP BY oi.item_name, oi.category_name
        ORDER BY total_qty DESC
        LIMIT 15
    """, (date_from, date_to))
    top_items = [dict(r) for r in cursor.fetchall()]

    # Category breakdown
    cursor.execute("""
        SELECT oi.category_name,
               SUM(oi.quantity) as total_qty,
               SUM(oi.line_sale_total) as total_revenue,
               SUM(oi.line_cost_total) as total_cost,
               SUM(oi.line_sale_total - oi.line_cost_total) as gross_profit
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        WHERE o.order_date >= ? AND o.order_date <= ? AND o.status = 'COMPLETED'
        GROUP BY oi.category_name
        ORDER BY total_revenue DESC
    """, (date_from, date_to))
    categories_breakdown = [dict(r) for r in cursor.fetchall()]

    conn.close()
    return jsonify({
        "success": True,
        "date_from": date_from,
        "date_to": date_to,
        "totals": totals,
        "daily_records": daily_records,
        "top_items": top_items,
        "categories_breakdown": categories_breakdown
    })

# ==================== EXCEL SYNC & EXPORTS ====================

@app.route("/api/excel/sync", methods=["POST"])
def sync_excel():
    """Syncs SQLite daily sales and food costs into INDIAN RESTAURANT.xlsx safely."""
    try:
        res = excel_manager.sync_orders_to_excel()
        return jsonify({
            "success": True,
            "message": "Successfully synchronized sales and costs with INDIAN RESTAURANT.xlsx!",
            "details": res
        })
    except Exception as e:
        return jsonify({"success": False, "error": f"Excel synchronization failed: {e}"}), 500

@app.route("/api/excel/download-accounts", methods=["GET"])
def download_accounts_excel():
    excel_path = excel_manager.ACCOUNTS_EXCEL_PATH
    if not os.path.exists(excel_path):
        excel_manager.sync_orders_to_excel()
    return send_file(excel_path, as_attachment=True, download_name="INDIAN_RESTAURANT_ACCOUNTS.xlsx")

@app.route("/api/excel/export-report", methods=["GET"])
def download_sales_report():
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    try:
        filepath, filename = excel_manager.generate_downloadable_export(date_from, date_to)
        return send_file(filepath, as_attachment=True, download_name=filename)
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to generate report export: {e}"}), 500

# ==================== OPTIONAL EXPENSES APIS ====================

@app.route("/api/expenses", methods=["GET"])
def get_expenses():
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    conn = get_db()
    cursor = conn.cursor()
    query = "SELECT * FROM expenses WHERE 1=1"
    params = []
    if date_from:
        query += " AND date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND date <= ?"
        params.append(date_to)
    query += " ORDER BY date DESC, id DESC"
    cursor.execute(query, params)
    expenses = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify({"success": True, "expenses": expenses})

@app.route("/api/expenses", methods=["POST"])
def add_expense():
    data = request.get_json() or {}
    exp_date = data.get("date") or date.today().isoformat()
    category = data.get("category")
    try:
        amount = float(data.get("amount") or 0.0)
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid expense amount"}), 400

    if not category or amount <= 0:
        return jsonify({"success": False, "error": "Category and valid amount are required"}), 400

    description = (data.get("description") or "").strip()
    staff_name = (data.get("staff_name") or "").strip()

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO expenses (date, category, amount, description, staff_name)
            VALUES (?, ?, ?, ?, ?)
        """, (exp_date, category, amount, description, staff_name))
        conn.commit()
    finally:
        conn.close()

    return jsonify({"success": True, "message": "Expense recorded successfully!"})

@app.route("/api/expenses/<int:exp_id>", methods=["DELETE"])
def delete_expense(exp_id):
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM expenses WHERE id = ?", (exp_id,))
        conn.commit()
    finally:
        conn.close()
    return jsonify({"success": True, "message": "Expense removed successfully."})

# ==================== BACKUP & RESTORE APIS ====================

@app.route("/api/backup/download", methods=["GET"])
def download_database_backup():
    """Generates an instant safe SQLite backup and streams it for download."""
    if database.USE_POSTGRES:
        return jsonify({"success": False, "error": "SQLite .db backup is only available in local SQLite mode. Cloud data is managed in PostgreSQL."}), 400

    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"restaurant_backup_{stamp}.db"
    backup_filepath = os.path.join(BACKUP_DIR, backup_filename)

    src_conn = sqlite3.connect(DB_PATH)
    dst_conn = sqlite3.connect(backup_filepath)
    with dst_conn:
        src_conn.backup(dst_conn)
    dst_conn.close()
    src_conn.close()

    return send_file(backup_filepath, as_attachment=True, download_name=backup_filename)

@app.route("/api/backup/restore", methods=["POST"])
def restore_database():
    """Restores database from an uploaded .db file with pre-backup verification."""
    if database.USE_POSTGRES:
        return jsonify({"success": False, "error": "SQLite .db restore is not supported when using PostgreSQL."}), 400

    os.makedirs(BACKUP_DIR, exist_ok=True)
    if "backup_file" not in request.files:
        return jsonify({"success": False, "error": "No backup file uploaded"}), 400

    file = request.files["backup_file"]
    if not file.filename.endswith(".db"):
        return jsonify({"success": False, "error": "Invalid file format. Must be a .db file"}), 400

    temp_path = os.path.join(BACKUP_DIR, "temp_restore.db")
    file.save(temp_path)

    # Validate uploaded file is a valid SQLite database with correct schema
    try:
        test_conn = sqlite3.connect(temp_path)
        test_cursor = test_conn.cursor()
        test_cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {r[0] for r in test_cursor.fetchall()}
        test_conn.close()
        
        required_tables = {"orders", "order_items", "menu_items", "categories"}
        if not required_tables.issubset(tables):
            os.remove(temp_path)
            return jsonify({"success": False, "error": "Uploaded file is missing critical restaurant tables"}), 400

    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        return jsonify({"success": False, "error": f"Invalid database file: {e}"}), 400

    # Create safety backup of current db first!
    perform_auto_backup()

    # Replace current db safely
    try:
        shutil.copy2(temp_path, DB_PATH)
        os.remove(temp_path)
        return jsonify({"success": True, "message": "Database restored successfully!"})
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to restore database: {e}"}), 500

if __name__ == "__main__":
    database.init_db()
    database.seed_menu_from_excel()
    perform_auto_backup()
    ip = get_local_ip()
    print("=" * 65)
    print("  RESTAURANT MANAGEMENT APPLICATION SERVER")
    print(f"  Local Access:   http://localhost:5000")
    print(f"  Wi-Fi Access:   http://{ip}:5000 (Use this on Android phones)")
    print("=" * 65)
    app.run(host="0.0.0.0", port=5000, debug=False)
