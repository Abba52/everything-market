"""SQLite connection helper + schema for Everything Market."""
import os
import sqlite3
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "everything_market.db")


def db_path():
    """Database file path (override with EVERYTHING_MARKET_DB for tests/deploys)."""
    return os.environ.get("EVERYTHING_MARKET_DB", DEFAULT_DB_PATH)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path=None):
    conn = sqlite3.connect(path or db_path(), timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


USERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'buyer', 'vendor', 'admin')),
    created_at TEXT NOT NULL
);
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
""" + USERS_TABLE_SQL + """
CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    tagline TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    icon TEXT NOT NULL DEFAULT 'tag',
    accent TEXT NOT NULL DEFAULT '#2563eb',
    hero_image TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vendor_stores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    store_name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    accent TEXT NOT NULL DEFAULT '#2563eb',
    plan TEXT NOT NULL DEFAULT 'starter' CHECK (plan IN ('starter', 'pro')),
    monthly_fee_ngn INTEGER NOT NULL DEFAULT 5000,
    monthly_fee_usd INTEGER NOT NULL DEFAULT 4,
    subscription_status TEXT NOT NULL DEFAULT 'active'
        CHECK (subscription_status IN ('active', 'trial', 'past_due', 'suspended')),
    next_billing_date TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id INTEGER NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    vendor_id INTEGER REFERENCES vendor_stores(id) ON DELETE SET NULL,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    tagline TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
    compare_at_cents INTEGER,
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    badge TEXT,
    featured INTEGER NOT NULL DEFAULT 0,
    seller_name TEXT NOT NULL DEFAULT '',
    seller_contact TEXT NOT NULL DEFAULT '',
    image TEXT NOT NULL,
    subcategory TEXT,
    deposit_cents INTEGER,
    attrs_json TEXT NOT NULL DEFAULT '{}',
    options_json TEXT NOT NULL DEFAULT '[]',
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    author_name TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS carts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token TEXT NOT NULL UNIQUE,
    promo_code TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cart_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cart_id INTEGER NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    choices_json TEXT NOT NULL DEFAULT '[]',
    mode TEXT NOT NULL DEFAULT 'standard' CHECK (mode IN ('standard', 'deposit')),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TEXT NOT NULL,
    UNIQUE (cart_id, product_id, choices_json, mode)
);

CREATE TABLE IF NOT EXISTS promo_codes (
    code TEXT PRIMARY KEY,
    percent_off INTEGER NOT NULL,
    min_subtotal_cents INTEGER NOT NULL DEFAULT 0,
    description TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_code TEXT NOT NULL UNIQUE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    email TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL DEFAULT '',
    country TEXT NOT NULL DEFAULT 'Nigeria',
    delivery_method TEXT NOT NULL DEFAULT 'standard',
    payment_method TEXT NOT NULL DEFAULT 'paystack_test',
    promo_code TEXT,
    subtotal_cents INTEGER NOT NULL,
    discount_cents INTEGER NOT NULL DEFAULT 0,
    shipping_cents INTEGER NOT NULL DEFAULT 0,
    tax_cents INTEGER NOT NULL DEFAULT 0,
    total_cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'placed'
        CHECK (status IN ('placed', 'packed', 'shipped', 'delivered')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    department_id INTEGER REFERENCES departments(id) ON DELETE SET NULL,
    vendor_id INTEGER REFERENCES vendor_stores(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    department_name TEXT NOT NULL DEFAULT '',
    image TEXT NOT NULL DEFAULT '',
    variant TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT 'standard',
    unit_price_cents INTEGER NOT NULL,
    quantity INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS order_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seller_inquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    vendor_id INTEGER REFERENCES vendor_stores(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'answered')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inquiry_replies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inquiry_id INTEGER NOT NULL REFERENCES seller_inquiries(id) ON DELETE CASCADE,
    sender TEXT NOT NULL DEFAULT 'seller',
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subscription_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor_id INTEGER NOT NULL REFERENCES vendor_stores(id) ON DELETE CASCADE,
    plan TEXT NOT NULL,
    amount_ngn INTEGER NOT NULL,
    amount_usd INTEGER NOT NULL,
    method TEXT NOT NULL DEFAULT 'paystack_test',
    reference TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'paid',
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_products_department ON products(department_id);
CREATE INDEX IF NOT EXISTS idx_reviews_product ON reviews(product_id);
CREATE INDEX IF NOT EXISTS idx_cart_items_cart ON cart_items(cart_id);
CREATE INDEX IF NOT EXISTS idx_orders_email ON orders(email);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_inquiries_product ON seller_inquiries(product_id);
"""

# Indexes that touch vendor columns are created in migrate() AFTER the vendor_id
# columns are guaranteed to exist (fresh DBs get them from SCHEMA, older DBs via ALTER TABLE).
VENDOR_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_products_vendor ON products(vendor_id);
CREATE INDEX IF NOT EXISTS idx_order_items_vendor ON order_items(vendor_id);
CREATE INDEX IF NOT EXISTS idx_inquiries_vendor ON seller_inquiries(vendor_id);
CREATE INDEX IF NOT EXISTS idx_subpay_vendor ON subscription_payments(vendor_id);
CREATE INDEX IF NOT EXISTS idx_vendor_stores_slug ON vendor_stores(slug);
"""


def _column_names(conn, table):
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}


def migrate(conn):
    """Bring an existing SQLite database up to the multi-vendor schema (idempotent)."""
    # 1) Widen users.role CHECK to include 'vendor' (+ 'buyer' alias) by rebuilding the table.
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'users'").fetchone()
    if row and "'vendor'" not in (row["sql"] or ""):
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("PRAGMA legacy_alter_table = ON")
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("ALTER TABLE users RENAME TO users__old")
            conn.execute(USERS_TABLE_SQL)
            conn.execute(
                "INSERT INTO users (id, name, email, password_hash, role, created_at) "
                "SELECT id, name, email, password_hash, role, created_at FROM users__old")
            conn.execute("DROP TABLE users__old")
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.execute("PRAGMA legacy_alter_table = OFF")
            conn.execute("PRAGMA foreign_keys = ON")

    # 2) Add vendor attribution columns to pre-existing tables.
    for table in ("products", "order_items", "seller_inquiries"):
        if "vendor_id" not in _column_names(conn, table):
            conn.execute(f"ALTER TABLE {table} ADD COLUMN vendor_id INTEGER REFERENCES vendor_stores(id) ON DELETE SET NULL")

    # 3) Vendor indexes (columns now exist on both fresh and migrated databases).
    conn.executescript(VENDOR_INDEXES)


def init_db(reset=False):
    """Create schema, migrate older databases and seed on first boot. Returns True when the DB was fresh."""
    path = db_path()
    if reset:
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(path + suffix)
            except FileNotFoundError:
                pass
    fresh = not os.path.exists(path)
    conn = connect(path)
    try:
        conn.executescript(SCHEMA)
        migrate(conn)
        row = conn.execute("SELECT value FROM meta WHERE key = 'seeded'").fetchone()
        if not row:
            from seed import seed_all, seed_vendors
            conn.execute("BEGIN IMMEDIATE")
            try:
                seed_all(conn)
                seed_vendors(conn)
                conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('seeded', '1')")
                conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('vendors_seeded', '1')")
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        else:
            vendor_row = conn.execute("SELECT value FROM meta WHERE key = 'vendors_seeded'").fetchone()
            if not vendor_row:
                from seed import seed_vendors
                conn.execute("BEGIN IMMEDIATE")
                try:
                    seed_vendors(conn)
                    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('vendors_seeded', '1')")
                    conn.execute("COMMIT")
                except Exception:
                    conn.execute("ROLLBACK")
                    raise
    finally:
        conn.close()
    return fresh
