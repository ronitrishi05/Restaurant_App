"""
database.py
Database management, schema initialization, and menu seeder.
Supports local SQLite (default) and PostgreSQL via DATABASE_URL / POSTGRES_URL
for persistent cloud deployments (e.g. Vercel).
"""
import sqlite3
import os
import re
import openpyxl

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
RUNTIME_DIR = os.path.join("/tmp", "restaurant_pos") if IS_VERCEL else BASE_DIR
if IS_VERCEL:
    os.makedirs(RUNTIME_DIR, exist_ok=True)

DB_PATH = os.path.join(RUNTIME_DIR, "restaurant.db")
DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or ""
USE_POSTGRES = DATABASE_URL.startswith(("postgres://", "postgresql://"))

# Predefined authorized accounts: (username, phone_number, salted pbkdf2:sha256 hash)
# Plaintext passwords are never stored in source control, the database, or frontend code.
AUTHORIZED_USERS = [
    ("Rishi", "7657094157", "pbkdf2:sha256:600000$Kyf12Jc311kDdAoW$cba3b5d7c8d847cb77f99a6ac53aea93dd3cdb9f2b178f66e7f58d7b871647ee"),
    ("Tiki", "9040174173", "pbkdf2:sha256:600000$BKMV7VGn7CWAuaMY$822abee956d0abec89b6b92a6c7f966119835ffa066828bb89e98227b5484d99"),
    ("Rubi", "8249077977", "pbkdf2:sha256:600000$uqZeHTiku0haP9D6$36ba9ffbc8b7d53b49dadf280a9f3ab8ab57c1191fa00af94d70f0bbefe966a4"),
    ("Kuna", "7853805011", "pbkdf2:sha256:600000$TPW7qnyQ7c1i78X7$fe99f8ab40c7940ad85dae42145489a33eac951d1f4e03a6b9bd7824ba2e9fe7"),
    ("Tester", "9876543210", "pbkdf2:sha256:600000$MK3qq9Q0oab6dize$366f420c22ec5bbffae7e0bdb2c837ed9b62fddc51ba44ed6c2a84828e1b1d14"),
]


def _translate_qmark_to_pyformat(sql):
    """Replaces SQLite '?' placeholders with '%s' outside single-quoted string literals."""
    out = []
    in_single = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_single and i + 1 < len(sql) and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_single = not in_single
        elif ch == "?" and not in_single:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class PgCursorWrapper:
    """Wraps a psycopg2 DictCursor to match sqlite3 cursor semantics."""

    def __init__(self, raw_cursor):
        self._cur = raw_cursor
        self.lastrowid = None

    def execute(self, sql, params=None):
        pg_sql = _translate_qmark_to_pyformat(sql).strip()
        is_insert = bool(re.match(r"^\s*INSERT\s+INTO\s+", pg_sql, re.IGNORECASE))
        has_returning = bool(re.search(r"\bRETURNING\b", pg_sql, re.IGNORECASE))
        has_on_conflict = bool(re.search(r"\bON\s+CONFLICT\b", pg_sql, re.IGNORECASE))

        if is_insert and not has_returning and not has_on_conflict:
            pg_sql = pg_sql.rstrip(";") + " RETURNING id"
            self._cur.execute(pg_sql, tuple(params) if params is not None else None)
            row = self._cur.fetchone()
            self.lastrowid = row[0] if row else None
        else:
            self._cur.execute(pg_sql, tuple(params) if params is not None else None)
            self.lastrowid = None
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def close(self):
        self._cur.close()


class PgConnectionWrapper:
    """Wraps a psycopg2 connection so 'with conn:' and cursor() behave like sqlite3."""

    def __init__(self, raw_conn):
        self._conn = raw_conn

    def cursor(self):
        import psycopg2.extras
        return PgCursorWrapper(self._conn.cursor(cursor_factory=psycopg2.extras.DictCursor))

    def execute(self, sql, params=None):
        cur = self.cursor()
        return cur.execute(sql, params)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self._conn.rollback()
        else:
            self._conn.commit()
        return False


def get_db():
    if USE_POSTGRES:
        import psycopg2
        conn_url = DATABASE_URL
        if conn_url.startswith("postgres://"):
            conn_url = "postgresql://" + conn_url[len("postgres://"):]
        raw_conn = psycopg2.connect(conn_url)
        return PgConnectionWrapper(raw_conn)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def sync_authorized_users(conn=None, users=None):
    """Ensures only the predefined authorized accounts exist and are active."""
    user_list = AUTHORIZED_USERS if users is None else users
    owns_conn = conn is None
    if owns_conn:
        conn = get_db()

    cursor = conn.cursor()
    allowed_phones = []
    for username, phone_number, password_hash in user_list:
        allowed_phones.append(phone_number)
        cursor.execute("""
            INSERT INTO users (username, phone_number, password_hash, is_active)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(phone_number) DO UPDATE SET
                username = excluded.username,
                password_hash = excluded.password_hash,
                is_active = 1
        """, (username, phone_number, password_hash))

    if allowed_phones:
        placeholders = ", ".join(["?"] * len(allowed_phones))
        cursor.execute(
            f"UPDATE users SET is_active = 0 WHERE phone_number NOT IN ({placeholders})",
            tuple(allowed_phones),
        )
    else:
        cursor.execute("UPDATE users SET is_active = 0")

    if owns_conn:
        conn.commit()
        conn.close()


def init_db():
    """Initializes tables, safe schema migrations, indexes, and authorized users."""
    conn = get_db()
    if USE_POSTGRES:
        statements = [
            """CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username TEXT NOT NULL,
                phone_number TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE IF NOT EXISTS categories (
                id SERIAL PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                sort_order INTEGER DEFAULT 0,
                is_active INTEGER DEFAULT 1
            )""",
            """CREATE TABLE IF NOT EXISTS menu_items (
                id SERIAL PRIMARY KEY,
                category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
                name TEXT NOT NULL,
                cost_price DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                selling_price DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                client_order_id TEXT UNIQUE NOT NULL,
                order_number TEXT UNIQUE NOT NULL,
                order_date TEXT NOT NULL,
                order_time TEXT NOT NULL,
                total_sale DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                total_cost DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                gross_profit DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                payment_method TEXT NOT NULL CHECK(payment_method IN ('Cash', 'UPI', 'Credit', 'Other')),
                status TEXT NOT NULL DEFAULT 'COMPLETED' CHECK(status IN ('COMPLETED', 'CANCELLED')),
                cancel_reason TEXT DEFAULT NULL,
                notes TEXT DEFAULT NULL,
                created_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                created_by_username TEXT DEFAULT NULL,
                created_by_phone TEXT DEFAULT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                synced_at TEXT DEFAULT CURRENT_TIMESTAMP
            )""",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS created_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS created_by_username TEXT DEFAULT NULL",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS created_by_phone TEXT DEFAULT NULL",
            """CREATE TABLE IF NOT EXISTS order_items (
                id SERIAL PRIMARY KEY,
                order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                menu_item_id INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
                item_name TEXT NOT NULL,
                category_name TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                unit_sale_price DOUBLE PRECISION NOT NULL,
                unit_cost_price DOUBLE PRECISION NOT NULL,
                line_sale_total DOUBLE PRECISION NOT NULL,
                line_cost_total DOUBLE PRECISION NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS expenses (
                id SERIAL PRIMARY KEY,
                date TEXT NOT NULL,
                category TEXT NOT NULL CHECK(category IN ('GROCERY', 'STAFF ADVANCE', 'ASSET EXP', 'GAS', 'OTHER')),
                amount DOUBLE PRECISION NOT NULL,
                description TEXT DEFAULT NULL,
                staff_name TEXT DEFAULT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX IF NOT EXISTS idx_users_phone ON users(phone_number)",
            "CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date)",
            "CREATE INDEX IF NOT EXISTS idx_orders_client_id ON orders(client_order_id)",
            "CREATE INDEX IF NOT EXISTS idx_orders_created_by ON orders(created_by_user_id)",
            "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id)",
            "CREATE INDEX IF NOT EXISTS idx_menu_items_category ON menu_items(category_id)"
        ]
        with conn:
            cur = conn.cursor()
            for stmt in statements:
                cur.execute(stmt)
            sync_authorized_users(conn)
        conn.close()
        return

    with conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            phone_number TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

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
            created_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_by_username TEXT DEFAULT NULL,
            created_by_phone TEXT DEFAULT NULL,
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
        """)

        existing_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(orders)").fetchall()
        }
        if "created_by_user_id" not in existing_cols:
            conn.execute("ALTER TABLE orders ADD COLUMN created_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL")
        if "created_by_username" not in existing_cols:
            conn.execute("ALTER TABLE orders ADD COLUMN created_by_username TEXT DEFAULT NULL")
        if "created_by_phone" not in existing_cols:
            conn.execute("ALTER TABLE orders ADD COLUMN created_by_phone TEXT DEFAULT NULL")

        conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_users_phone ON users(phone_number);
        CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date);
        CREATE INDEX IF NOT EXISTS idx_orders_client_id ON orders(client_order_id);
        CREATE INDEX IF NOT EXISTS idx_orders_created_by ON orders(created_by_user_id);
        CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);
        CREATE INDEX IF NOT EXISTS idx_menu_items_category ON menu_items(category_id);
        """)
        sync_authorized_users(conn)
    conn.close()


def seed_menu_from_excel(excel_path=None):
    """Reads menu items from the Excel file and seeds categories and menu_items tables."""
    if not excel_path:
        excel_path = os.path.join(BASE_DIR, "INDIAN RESTAURANT MENU-2.xlsx")
    elif not os.path.isabs(excel_path):
        candidate = os.path.join(BASE_DIR, excel_path)
        if os.path.exists(candidate):
            excel_path = candidate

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
                cursor.execute("INSERT INTO categories (name, sort_order) VALUES (?, ?) ON CONFLICT(name) DO NOTHING", ("GENERAL", category_order))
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
