"""
database.py
SQLite database management, schema initialization, and menu seeder.
"""
import sqlite3
import os
import openpyxl
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "restaurant.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    """Initializes tables and indexes."""
    conn = get_db()
    with conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            sort_order INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
            name TEXT NOT NULL,
            cost_price REAL NOT NULL DEFAULT 0.0,
            selling_price REAL NOT NULL DEFAULT 0.0,
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_order_id TEXT UNIQUE NOT NULL,
            order_number TEXT UNIQUE NOT NULL,
            order_date TEXT NOT NULL,
            order_time TEXT NOT NULL,
            total_sale REAL NOT NULL DEFAULT 0.0,
            total_cost REAL NOT NULL DEFAULT 0.0,
            gross_profit REAL NOT NULL DEFAULT 0.0,
            payment_method TEXT NOT NULL CHECK(payment_method IN ('Cash', 'UPI', 'Credit', 'Other')),
            status TEXT NOT NULL DEFAULT 'COMPLETED' CHECK(status IN ('COMPLETED', 'CANCELLED')),
            cancel_reason TEXT DEFAULT NULL,
            notes TEXT DEFAULT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            synced_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
            menu_item_id INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
            item_name TEXT NOT NULL,
            category_name TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            unit_sale_price REAL NOT NULL,
            unit_cost_price REAL NOT NULL,
            line_sale_total REAL NOT NULL,
            line_cost_total REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('GROCERY', 'STAFF ADVANCE', 'ASSET EXP', 'GAS', 'OTHER')),
            amount REAL NOT NULL,
            description TEXT DEFAULT NULL,
            staff_name TEXT DEFAULT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date);
        CREATE INDEX IF NOT EXISTS idx_orders_client_id ON orders(client_order_id);
        CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);
        CREATE INDEX IF NOT EXISTS idx_menu_items_category ON menu_items(category_id);
        """)
    conn.close()

def seed_menu_from_excel(excel_path="INDIAN RESTAURANT MENU-2.xlsx"):
    """Reads menu items from the Excel file and seeds categories and menu_items tables."""
    if not os.path.exists(excel_path):
        print(f"Warning: Menu file {excel_path} not found for seeding.")
        return False

    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws = wb.active

    conn = get_db()
    cursor = conn.cursor()

    # Check if menu_items already populated
    cursor.execute("SELECT COUNT(*) FROM menu_items")
    if cursor.fetchone()[0] > 0:
        print("Menu items already present in database. Skipping seed.")
        conn.close()
        return True

    current_category_id = None
    category_order = 0

    # Row 3 onwards contains data
    for row in range(3, ws.max_row + 1):
        name_cell = ws.cell(row=row, column=2).value
        cost_cell = ws.cell(row=row, column=3).value
        curr_price_cell = ws.cell(row=row, column=4).value

        if not name_cell:
            continue

        item_name = str(name_cell).strip()
        if not item_name:
            continue

        # Check if it's a category header (cost and price are None or empty)
        if cost_cell is None and curr_price_cell is None:
            category_order += 10
            cursor.execute("""
                INSERT INTO categories (name, sort_order) 
                VALUES (?, ?)
                ON CONFLICT(name) DO UPDATE SET sort_order=excluded.sort_order
            """, (item_name, category_order))
            cursor.execute("SELECT id FROM categories WHERE name = ?", (item_name,))
            current_category_id = cursor.fetchone()[0]
        else:
            if current_category_id is None:
                # Default category if none specified yet
                category_order += 10
                cursor.execute("INSERT OR IGNORE INTO categories (name, sort_order) VALUES (?, ?)", ("GENERAL", category_order))
                cursor.execute("SELECT id FROM categories WHERE name = 'GENERAL'")
                current_category_id = cursor.fetchone()[0]

            try:
                cost_price = float(cost_cell) if cost_cell is not None and str(cost_cell).strip() != '' else 0.0
            except (ValueError, TypeError):
                cost_price = 0.0

            try:
                selling_price = float(curr_price_cell) if curr_price_cell is not None and str(curr_price_cell).strip() != '' else 0.0
            except (ValueError, TypeError):
                selling_price = 0.0

            cursor.execute("""
                INSERT INTO menu_items (category_id, name, cost_price, selling_price, is_active)
                VALUES (?, ?, ?, ?, 1)
            """, (current_category_id, item_name, cost_price, selling_price))

    conn.commit()
    conn.close()
    print("Menu successfully seeded into database.")
    return True

if __name__ == "__main__":
    init_db()
    seed_menu_from_excel()
