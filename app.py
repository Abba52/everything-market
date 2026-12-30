"""Everything Market — Flask + SQLite flagship demo store.

Run:  python3 app.py            (first boot creates & seeds everything_market.db)
      python3 app.py --reset    (wipe & re-seed the database)
"""
import json
import os
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import (Flask, g, jsonify, redirect, request, send_from_directory, session)
from werkzeug.security import check_password_hash, generate_password_hash

import db as database
from seed import (DIGITAL_DEPARTMENT_SLUG, FREE_SHIPPING_CENTS, ICON_KEYS, LOW_STOCK_THRESHOLD,
                  NGN_RATE, SHIPPING_CENTS, TAX_RATE)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

ORDER_STATUSES = ["placed", "packed", "shipped", "delivered"]
PAYMENT_METHODS = ["paystack_test", "stripe_test"]
DELIVERY_METHODS = ["standard", "express"]
CURRENCY_RATE = NGN_RATE

# Department attrs that can be used as facets on department pages
FACET_KEYS = ["Transmission", "Fuel", "Condition", "Year"]
TAG_KEY = "Dietary"
LOW_STOCK = LOW_STOCK_THRESHOLD


# --------------------------------------------------------------------------
# App factory
# --------------------------------------------------------------------------
def _secret_key():
    env = os.environ.get("SECRET_KEY")
    if env:
        return env
    data_dir = os.path.join(BASE_DIR, "data")
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, "secret_key")
    if os.path.exists(path):
        with open(path) as fh:
            return fh.read().strip()
    key = secrets.token_hex(32)
    with open(path, "w") as fh:
        fh.write(key)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return key


def create_app():
    database.init_db()
    app = Flask(__name__, static_folder=STATIC_DIR, static_url_path="/static")
    app.config.update(
        SECRET_KEY=_secret_key(),
        SESSION_COOKIE_NAME="em_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),
        MAX_CONTENT_LENGTH=1024 * 1024,
        JSON_SORT_KEYS=False,
    )

    # ---- request lifecycle helpers --------------------------------------
    @app.before_request
    def _before():
        g.db = database.connect()
        g.user = None
        uid = session.get("user_id")
        if uid:
            row = g.db.execute("SELECT id, name, email, role, created_at FROM users WHERE id = ?",
                               (uid,)).fetchone()
            if row:
                g.user = dict(row)
            else:
                session.pop("user_id", None)

        # Mutating API calls must be JSON (blocks cross-site form CSRF together with SameSite=Lax)
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if request.content_length and not request.is_json:
                return err("Content-Type must be application/json", 415)

    @app.teardown_request
    def _teardown(exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.after_request
    def _headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # ======================================================================
    # Helpers
    # ======================================================================
    def err(message, status=400, **extra):
        payload = {"error": message}
        payload.update(extra)
        return jsonify(payload), status

    def ok(payload=None, status=200):
        return jsonify(payload if payload is not None else {"ok": True}), status

    def slugify(text):
        s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
        return re.sub(r"-{2,}", "-", s)[:80]

    def like_pattern(q):
        q = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return f"%{q}%"

    def parse_int(value, field, minimum=None, maximum=None):
        try:
            iv = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{field} must be a whole number")
        if minimum is not None and iv < minimum:
            raise ValueError(f"{field} must be at least {minimum}")
        if maximum is not None and iv > maximum:
            raise ValueError(f"{field} must be at most {maximum}")
        return iv

    def parse_bool(value):
        return bool(value) and value not in ("0", "false", "False", 0)

    def clean_str(value, field, max_len=200, required=False, minimum=1):
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ValueError(f"{field} must be text")
        value = value.strip()
        if required and len(value) < minimum:
            raise ValueError(f"{field} is required")
        if len(value) > max_len:
            raise ValueError(f"{field} must be under {max_len} characters")
        return value

    def validate_email(email):
        email = (email or "").strip().lower()
        if not EMAIL_RE.match(email) or len(email) > 120:
            raise ValueError("Enter a valid email address")
        return email

    # ---- cart token / cart ------------------------------------------------
    def get_cart(create=True):
        token = session.get("cart_token")
        row = None
        if token:
            row = g.db.execute("SELECT * FROM carts WHERE token = ?", (token,)).fetchone()
        if row:
            return dict(row)
        if not create:
            return None
        token = token or secrets.token_urlsafe(24)
        session["cart_token"] = token
        session.permanent = True
        now = database.now_iso()
        cur = g.db.execute("INSERT INTO carts (token, promo_code, created_at, updated_at) VALUES (?, NULL, ?, ?)",
                           (token, now, now))
        return {"id": cur.lastrowid, "token": token, "promo_code": None}

    def option_lookup(options):
        lookup = {}
        for grp in options or []:
            gname = grp.get("name")
            for ch in grp.get("choices", []) or []:
                lookup[(gname, ch.get("label"))] = ch.get("delta", 0) or 0
        return lookup

    def normalize_choices(product, raw_choices):
        """Validate the chosen options against the product's option groups."""
        options = product["options"]
        raw_choices = raw_choices or []
        if not isinstance(raw_choices, list):
            raise ValueError("choices must be a list")
        picked = {}
        for ch in raw_choices:
            if not isinstance(ch, dict):
                raise ValueError("Invalid choice")
            picked[(ch.get("group"), ch.get("label"))] = True
        normalized = []
        for grp in options:
            gname = grp["name"]
            labels = [c["label"] for c in grp.get("choices", [])]
            chosen = [lbl for (gn, lbl) in picked if gn == gname]
            if not chosen:
                if len(labels) == 1:
                    chosen = [labels[0]]
                else:
                    raise ValueError(f"Please choose a {gname}")
            if len(chosen) > 1:
                raise ValueError(f"Choose only one {gname}")
            if chosen[0] not in labels:
                raise ValueError(f"'{chosen[0]}' is not an available {gname}")
            # preserve the option group's declared order for canonical storage
            normalized.append({"group": gname, "label": chosen[0]})
        # reject choices that reference unknown groups
        known_groups = {grp["name"] for grp in options}
        for ch in raw_choices:
            if ch.get("group") not in known_groups:
                raise ValueError("Invalid option group")
        normalized.sort(key=lambda c: c["group"])
        return normalized

    def unit_price_for(product, choices, mode):
        if mode == "deposit":
            if not product["deposit_cents"]:
                raise ValueError("This listing does not accept a deposit")
            return product["deposit_cents"]
        lookup = option_lookup(product["options"])
        price = product["price_cents"]
        for ch in choices:
            price += lookup.get((ch["group"], ch["label"]), 0)
        return price

    def variant_label(choices, mode):
        parts = [f"{c['group']}: {c['label']}" for c in choices]
        label = " · ".join(parts)
        if mode == "deposit":
            return ("Reservation deposit" + (" · " + label if label else ""))
        return label

    # ---- product serialization -------------------------------------------
    PRODUCT_SELECT = """
        SELECT p.*, d.name AS dept_name, d.slug AS dept_slug, d.icon AS dept_icon, d.accent AS dept_accent,
               COALESCE((SELECT ROUND(AVG(r.rating), 2) FROM reviews r WHERE r.product_id = p.id), 0) AS rating_avg,
               (SELECT COUNT(*) FROM reviews r WHERE r.product_id = p.id) AS rating_count
        FROM products p JOIN departments d ON d.id = p.department_id
    """

    def product_dict(row):
        return {
            "id": row["id"], "slug": row["slug"], "name": row["name"], "tagline": row["tagline"],
            "description": row["description"], "price_cents": row["price_cents"],
            "compare_at_cents": row["compare_at_cents"], "stock": row["stock"], "badge": row["badge"],
            "featured": bool(row["featured"]), "seller_name": row["seller_name"],
            "seller_contact": row["seller_contact"], "image": row["image"],
            "subcategory": row["subcategory"], "deposit_cents": row["deposit_cents"],
            "attrs": json.loads(row["attrs_json"] or "{}"), "options": json.loads(row["options_json"] or "[]"),
            "active": bool(row["active"]), "created_at": row["created_at"],
            "rating_avg": round(float(row["rating_avg"] or 0), 1),
            "rating_count": int(row["rating_count"] or 0),
            "department": {"id": row["department_id"], "name": row["dept_name"], "slug": row["dept_slug"],
                           "icon": row["dept_icon"], "accent": row["dept_accent"]},
        }

    def fetch_product_by_slug(slug, include_inactive=False):
        row = g.db.execute(PRODUCT_SELECT + " WHERE p.slug = ?", (slug,)).fetchone()
        if not row or (not include_inactive and not row["active"]):
            return None
        return product_dict(row)

    def fetch_department_by_slug(slug):
        row = g.db.execute(
            "SELECT d.*, (SELECT COUNT(*) FROM products p WHERE p.department_id = d.id AND p.active = 1) AS product_count "
            "FROM departments d WHERE d.slug = ?", (slug,)).fetchone()
        return row

    def department_dict(row, count=None):
        return {
            "id": row["id"], "name": row["name"], "slug": row["slug"], "tagline": row["tagline"],
            "description": row["description"], "icon": row["icon"], "accent": row["accent"],
            "hero_image": row["hero_image"], "sort_order": row["sort_order"],
            "product_count": int(count if count is not None else (row["product_count"] if "product_count" in row.keys() else 0)),
        }

    def user_public(row):
        return {"id": row["id"], "name": row["name"], "email": row["email"], "role": row["role"],
                "created_at": row["created_at"]}

    # ---- cart computation -------------------------------------------------
    def compute_cart(cart_row, delivery_method="standard"):
        if delivery_method not in DELIVERY_METHODS:
            delivery_method = "standard"
        rows = g.db.execute(
            "SELECT ci.id, ci.product_id, ci.choices_json, ci.mode, ci.quantity, "
            "p.slug, p.name, p.image, p.price_cents, p.compare_at_cents, p.stock, p.options_json, p.deposit_cents, "
            "p.active, p.subcategory, d.slug AS dept_slug, d.name AS dept_name, d.accent AS dept_accent "
            "FROM cart_items ci JOIN products p ON p.id = ci.product_id JOIN departments d ON d.id = p.department_id "
            "WHERE ci.cart_id = ? ORDER BY ci.id", (cart_row["id"],)).fetchall()
        items = []
        subtotal = 0
        all_digital = True
        count = 0
        for r in rows:
            if not r["active"]:
                continue
            choices = json.loads(r["choices_json"] or "[]")
            options = json.loads(r["options_json"] or "[]")
            product = {"price_cents": r["price_cents"], "deposit_cents": r["deposit_cents"], "options": options}
            unit = unit_price_for(product, choices, r["mode"])
            line_total = unit * r["quantity"]
            subtotal += line_total
            count += r["quantity"]
            digital = r["dept_slug"] == DIGITAL_DEPARTMENT_SLUG
            if not digital:
                all_digital = False
            items.append({
                "id": r["id"], "product_id": r["product_id"], "slug": r["slug"], "name": r["name"],
                "image": r["image"], "department_slug": r["dept_slug"], "department_name": r["dept_name"],
                "accent": r["dept_accent"], "choices": choices, "variant": variant_label(choices, r["mode"]),
                "mode": r["mode"], "unit_price_cents": unit, "quantity": r["quantity"],
                "line_total_cents": line_total, "stock": r["stock"], "digital": digital,
                "price_cents": r["price_cents"], "compare_at_cents": r["compare_at_cents"],
            })
        # promo
        promo = None
        promo_error = None
        discount = 0
        if cart_row.get("promo_code"):
            pr = g.db.execute("SELECT * FROM promo_codes WHERE code = ? AND active = 1",
                              (cart_row["promo_code"],)).fetchone()
            if not pr:
                promo_error = "That promo code is no longer valid."
            elif subtotal < pr["min_subtotal_cents"]:
                promo_error = (f"Use {pr['code']} on orders of ${pr['min_subtotal_cents'] / 100:,.2f} or more.")
            else:
                promo = {"code": pr["code"], "percent_off": pr["percent_off"], "description": pr["description"],
                         "min_subtotal_cents": pr["min_subtotal_cents"]}
                discount = round(subtotal * pr["percent_off"] / 100)
        taxable = max(subtotal - discount, 0)
        if not items:
            shipping = 0
        elif all_digital or taxable >= FREE_SHIPPING_CENTS:
            shipping = 0
        else:
            shipping = SHIPPING_CENTS[delivery_method]
        tax = round(taxable * TAX_RATE)
        total = taxable + shipping + tax
        return {
            "items": items, "count": count, "subtotal_cents": subtotal, "discount_cents": discount,
            "shipping_cents": shipping, "shipping_method": delivery_method, "tax_cents": tax,
            "total_cents": total, "promo": promo, "promo_code": cart_row.get("promo_code"),
            "promo_error": promo_error, "all_digital": all_digital and bool(items),
            "free_shipping_threshold_cents": FREE_SHIPPING_CENTS,
            "free_shipping_reached": bool(items) and (all_digital or taxable >= FREE_SHIPPING_CENTS),
        }

    def cart_payload(cart_row=None, delivery_method="standard"):
        cart_row = cart_row or get_cart(create=True)
        payload = compute_cart(cart_row, delivery_method)
        payload["shipping_options"] = SHIPPING_CENTS
        return payload

    # ---- order serialization ----------------------------------------------
    def order_dict(order_row, with_items=True):
        d = {
            "id": order_row["id"], "tracking_code": order_row["tracking_code"], "user_id": order_row["user_id"],
            "email": order_row["email"], "customer_name": order_row["customer_name"], "phone": order_row["phone"],
            "address": order_row["address"], "city": order_row["city"], "state": order_row["state"],
            "country": order_row["country"], "delivery_method": order_row["delivery_method"],
            "payment_method": order_row["payment_method"], "promo_code": order_row["promo_code"],
            "subtotal_cents": order_row["subtotal_cents"], "discount_cents": order_row["discount_cents"],
            "shipping_cents": order_row["shipping_cents"], "tax_cents": order_row["tax_cents"],
            "total_cents": order_row["total_cents"], "status": order_row["status"],
            "created_at": order_row["created_at"], "updated_at": order_row["updated_at"],
            "items": [], "events": [],
        }
        if with_items:
            d["items"] = [{
                "id": r["id"], "product_id": r["product_id"], "name": r["name"],
                "department_name": r["department_name"], "image": r["image"], "variant": r["variant"],
                "mode": r["mode"], "unit_price_cents": r["unit_price_cents"], "quantity": r["quantity"],
            } for r in g.db.execute("SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (order_row["id"],))]
            d["events"] = [{
                "status": r["status"], "note": r["note"], "created_at": r["created_at"]
            } for r in g.db.execute("SELECT * FROM order_events WHERE order_id = ? ORDER BY id", (order_row["id"],))]
        return d

    # ---- auth decorators ---------------------------------------------------
    def login_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not g.user:
                return err("Authentication required. Please sign in.", 401)
            return fn(*args, **kwargs)
        return wrapper

    def admin_required(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not g.user:
                return err("Authentication required. Please sign in.", 401)
            if g.user["role"] != "admin":
                return err("Admin access required.", 403)
            return fn(*args, **kwargs)
        return wrapper

    # ======================================================================
    # Public config & auth
    # ======================================================================
    @app.get("/api/config")
    def api_config():
        return ok({
            "store_name": "Everything Market",
            "tagline": "Everything. One Market.",
            "ngn_rate": CURRENCY_RATE,
            "free_shipping_threshold_cents": FREE_SHIPPING_CENTS,
            "shipping": SHIPPING_CENTS,
            "tax_rate": TAX_RATE,
            "low_stock_threshold": LOW_STOCK,
            "demo_mode": True,
        })

    @app.post("/api/auth/register")
    def api_register():
        data = request.get_json(silent=True) or {}
        try:
            name = clean_str(data.get("name"), "Name", 80, required=True, minimum=2)
            email = validate_email(data.get("email"))
            password = data.get("password") or ""
            if not isinstance(password, str) or len(password) < 8:
                raise ValueError("Password must be at least 8 characters")
            if len(password) > 200:
                raise ValueError("Password is too long")
        except ValueError as e:
            return err(str(e), 400)
        existing = g.db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return err("An account with that email already exists.", 409)
        cur = g.db.execute(
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, 'customer', ?)",
            (name, email, generate_password_hash(password), database.now_iso()))
        cart_tok = session.get("cart_token")
        session.clear()
        if cart_tok:
            session["cart_token"] = cart_tok
        session["user_id"] = cur.lastrowid
        session.permanent = True
        row = g.db.execute("SELECT id, name, email, role, created_at FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return ok({"user": user_public(row)}, 201)

    @app.post("/api/auth/login")
    def api_login():
        data = request.get_json(silent=True) or {}
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        row = g.db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row or not isinstance(password, str) or not check_password_hash(row["password_hash"], password):
            return err("Incorrect email or password.", 401)
        cart_tok = session.get("cart_token")
        session.clear()
        if cart_tok:
            session["cart_token"] = cart_tok
        session["user_id"] = row["id"]
        session.permanent = True
        return ok({"user": user_public(row)})

    @app.post("/api/auth/logout")
    def api_logout():
        session.pop("user_id", None)
        return ok({"ok": True})

    @app.get("/api/auth/me")
    def api_me():
        return ok({"user": user_public(g.user) if g.user else None})

    # ======================================================================
    # Departments & products
    # ======================================================================
    @app.get("/api/departments")
    def api_departments():
        rows = g.db.execute(
            "SELECT d.*, (SELECT COUNT(*) FROM products p WHERE p.department_id = d.id AND p.active = 1) AS product_count "
            "FROM departments d ORDER BY d.sort_order ASC, d.id ASC").fetchall()
        return ok({"departments": [department_dict(r) for r in rows]})

    def _department_facets(dept_id):
        rows = g.db.execute("SELECT subcategory, attrs_json FROM products WHERE department_id = ? AND active = 1",
                            (dept_id,)).fetchall()
        subcategories = sorted({r["subcategory"] for r in rows if r["subcategory"]})
        tags = set()
        facets = {k: set() for k in FACET_KEYS}
        for r in rows:
            attrs = json.loads(r["attrs_json"] or "{}")
            dietary = attrs.get(TAG_KEY)
            if isinstance(dietary, list):
                tags.update(str(t) for t in dietary if t)
            elif isinstance(dietary, str) and dietary:
                tags.add(dietary)
            for k in FACET_KEYS:
                v = attrs.get(k)
                if v not in (None, ""):
                    facets[k].add(str(v))
        return {
            "subcategories": subcategories,
            "tags": sorted(tags),
            "scalar": {k: sorted(v, reverse=(k == "Year")) for k, v in facets.items() if v},
        }

    @app.get("/api/departments/<slug>")
    def api_department(slug):
        row = fetch_department_by_slug(slug)
        if not row:
            return err("Department not found.", 404)
        dept = department_dict(row)
        dept["facets"] = _department_facets(row["id"])
        return ok({"department": dept})

    @app.get("/api/products")
    def api_products():
        args = request.args
        where = ["p.active = 1"]
        params = []

        dept_slug = (args.get("department") or "").strip()
        if dept_slug:
            where.append("d.slug = ?")
            params.append(dept_slug)

        q = (args.get("q") or args.get("search") or "").strip()
        if q:
            pat = like_pattern(q.lower())
            where.append("(lower(p.name) LIKE ? ESCAPE '\\' OR lower(p.tagline) LIKE ? ESCAPE '\\' OR "
                         "lower(p.description) LIKE ? ESCAPE '\\' OR lower(p.seller_name) LIKE ? ESCAPE '\\' OR "
                         "lower(p.attrs_json) LIKE ? ESCAPE '\\' OR lower(COALESCE(p.subcategory,'')) LIKE ? ESCAPE '\\')")
            params.extend([pat] * 6)

        sub = (args.get("subcategory") or "").strip()
        if sub:
            where.append("lower(COALESCE(p.subcategory,'')) = lower(?)")
            params.append(sub)

        tag = (args.get("tag") or "").strip()
        if tag:
            where.append("EXISTS (SELECT 1 FROM json_each(p.attrs_json, '$.\"Dietary\"') WHERE json_each.value = ?)")
            params.append(tag)

        for key in FACET_KEYS:
            val = (args.get(key.lower()) or "").strip()
            if val:
                where.append(f"json_extract(p.attrs_json, '$.\"{key}\"') = ?")
                params.append(val)

        year_min = (args.get("year_min") or "").strip()
        if year_min:
            try:
                where.append("CAST(json_extract(p.attrs_json, '$.\"Year\"') AS INTEGER) >= ?")
                params.append(int(year_min))
            except ValueError:
                pass

        for key in ("min_price", "max_price"):
            val = (args.get(key) or "").strip()
            if val:
                try:
                    dollars = float(val)
                except ValueError:
                    continue
                where.append("p.price_cents >= ?" if key == "min_price" else "p.price_cents <= ?")
                params.append(int(round(dollars * 100)))

        if (args.get("featured") or "") in ("1", "true"):
            where.append("p.featured = 1")
        if (args.get("in_stock") or "") in ("1", "true"):
            where.append("p.stock > 0")

        sort = (args.get("sort") or "featured").strip()
        order_by = {
            "featured": "p.featured DESC, rating_avg DESC, p.id ASC",
            "price_asc": "p.price_cents ASC, p.id ASC",
            "price_desc": "p.price_cents DESC, p.id ASC",
            "rating": "rating_avg DESC, rating_count DESC, p.id ASC",
            "newest": "p.created_at DESC, p.id DESC",
        }.get(sort, "p.featured DESC, rating_avg DESC, p.id ASC")

        limit = 100
        offset = 0
        try:
            if args.get("limit"):
                limit = max(1, min(100, int(args.get("limit"))))
            if args.get("offset"):
                offset = max(0, int(args.get("offset")))
        except ValueError:
            pass

        sql = PRODUCT_SELECT + " WHERE " + " AND ".join(where) + " ORDER BY " + order_by + " LIMIT ? OFFSET ?"
        rows = g.db.execute(sql, params + [limit, offset]).fetchall()
        total = g.db.execute(
            "SELECT COUNT(*) FROM products p JOIN departments d ON d.id = p.department_id WHERE " + " AND ".join(where),
            params).fetchone()[0]
        return ok({"products": [product_dict(r) for r in rows], "total": total})

    @app.get("/api/products/<slug>")
    def api_product(slug):
        product = fetch_product_by_slug(slug)
        if not product:
            return err("Listing not found.", 404)
        reviews = [{
            "id": r["id"], "author_name": r["author_name"], "rating": r["rating"], "title": r["title"],
            "body": r["body"], "created_at": r["created_at"],
            "is_own": bool(g.user and r["user_id"] == g.user["id"]),
        } for r in g.db.execute(
            "SELECT * FROM reviews WHERE product_id = ? ORDER BY created_at DESC, id DESC", (product["id"],))]
        related_rows = g.db.execute(
            PRODUCT_SELECT + " WHERE p.department_id = ? AND p.id != ? AND p.active = 1 "
            "ORDER BY p.featured DESC, rating_avg DESC LIMIT 4",
            (product["department"]["id"], product["id"])).fetchall()
        return ok({"product": product, "reviews": reviews,
                   "related": [product_dict(r) for r in related_rows]})

    @app.post("/api/products/<slug>/reviews")
    @login_required
    def api_post_review(slug):
        product = fetch_product_by_slug(slug)
        if not product:
            return err("Listing not found.", 404)
        data = request.get_json(silent=True) or {}
        try:
            rating = parse_int(data.get("rating"), "Rating", 1, 5)
            title = clean_str(data.get("title"), "Title", 120)
            body = clean_str(data.get("body"), "Review", 2000, required=True, minimum=4)
        except ValueError as e:
            return err(str(e), 400)
        now = database.now_iso()
        existing = g.db.execute("SELECT id FROM reviews WHERE product_id = ? AND user_id = ?",
                                (product["id"], g.user["id"])).fetchone()
        if existing:
            g.db.execute("UPDATE reviews SET rating = ?, title = ?, body = ?, author_name = ?, created_at = ? WHERE id = ?",
                         (rating, title, body, g.user["name"], now, existing["id"]))
        else:
            g.db.execute("INSERT INTO reviews (product_id, user_id, author_name, rating, title, body, created_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (product["id"], g.user["id"], g.user["name"], rating, title, body, now))
        row = g.db.execute(
            "SELECT COALESCE(ROUND(AVG(rating), 2), 0) AS avg, COUNT(*) AS cnt FROM reviews WHERE product_id = ?",
            (product["id"],)).fetchone()
        return ok({"ok": True, "rating_avg": round(float(row["avg"]), 1), "rating_count": row["cnt"]}, 201)

    # ======================================================================
    # Cart
    # ======================================================================
    @app.get("/api/cart")
    def api_cart():
        method = request.args.get("delivery") or "standard"
        return ok({"cart": cart_payload(delivery_method=method)})

    @app.post("/api/cart/items")
    def api_cart_add():
        data = request.get_json(silent=True) or {}
        try:
            product_id = parse_int(data.get("product_id"), "product_id", 1)
            quantity = parse_int(data.get("quantity", 1), "Quantity", 1, 99)
            mode = data.get("mode") or "standard"
            if mode not in ("standard", "deposit"):
                raise ValueError("Invalid purchase mode")
        except ValueError as e:
            return err(str(e), 400)
        row = g.db.execute(PRODUCT_SELECT + " WHERE p.id = ?", (product_id,)).fetchone()
        if not row or not row["active"]:
            return err("Listing not found.", 404)
        product = product_dict(row)
        try:
            choices = normalize_choices(product, data.get("choices"))
            unit_price_for(product, choices, mode)
        except ValueError as e:
            return err(str(e), 400)
        cart = get_cart(create=True)
        choices_json = json.dumps(choices, separators=(",", ":"), sort_keys=True)
        existing = g.db.execute(
            "SELECT * FROM cart_items WHERE cart_id = ? AND product_id = ? AND choices_json = ? AND mode = ?",
            (cart["id"], product_id, choices_json, mode)).fetchone()
        new_qty = quantity + (existing["quantity"] if existing else 0)
        if mode == "standard" and new_qty > max(product["stock"], 0):
            return err(f"Only {product['stock']} left in stock for this listing.", 409)
        if mode == "deposit" and product["stock"] <= 0:
            return err("This listing is already reserved.", 409)
        now = database.now_iso()
        if existing:
            g.db.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (new_qty, existing["id"]))
        else:
            g.db.execute(
                "INSERT INTO cart_items (cart_id, product_id, choices_json, mode, quantity, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)", (cart["id"], product_id, choices_json, mode, quantity, now))
        g.db.execute("UPDATE carts SET updated_at = ? WHERE id = ?", (now, cart["id"]))
        return ok({"cart": cart_payload(cart)}, 201)

    @app.patch("/api/cart/items/<int:item_id>")
    def api_cart_update(item_id):
        cart = get_cart(create=False)
        if not cart:
            return err("Cart item not found.", 404)
        item = g.db.execute("SELECT * FROM cart_items WHERE id = ? AND cart_id = ?", (item_id, cart["id"])).fetchone()
        if not item:
            return err("Cart item not found.", 404)
        data = request.get_json(silent=True) or {}
        try:
            quantity = parse_int(data.get("quantity"), "Quantity", 1, 99)
        except ValueError as e:
            return err(str(e), 400)
        prod = g.db.execute("SELECT stock FROM products WHERE id = ?", (item["product_id"],)).fetchone()
        if item["mode"] == "standard" and prod and quantity > prod["stock"]:
            return err(f"Only {prod['stock']} left in stock for this listing.", 409)
        g.db.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (quantity, item_id))
        g.db.execute("UPDATE carts SET updated_at = ? WHERE id = ?", (database.now_iso(), cart["id"]))
        return ok({"cart": cart_payload(cart)})

    @app.delete("/api/cart/items/<int:item_id>")
    def api_cart_remove(item_id):
        cart = get_cart(create=False)
        if not cart:
            return err("Cart item not found.", 404)
        g.db.execute("DELETE FROM cart_items WHERE id = ? AND cart_id = ?", (item_id, cart["id"]))
        g.db.execute("UPDATE carts SET updated_at = ? WHERE id = ?", (database.now_iso(), cart["id"]))
        return ok({"cart": cart_payload(cart)})

    @app.post("/api/cart/promo")
    def api_cart_promo():
        cart = get_cart(create=True)
        data = request.get_json(silent=True) or {}
        code = (data.get("code") or "").strip().upper()
        if not code:
            return err("Enter a promo code.", 400)
        pr = g.db.execute("SELECT * FROM promo_codes WHERE code = ? AND active = 1", (code,)).fetchone()
        if not pr:
            return err("That promo code isn't valid.", 400)
        cart_view = compute_cart(cart)
        if cart_view["subtotal_cents"] < pr["min_subtotal_cents"]:
            return err(f"Use {pr['code']} on orders of ${pr['min_subtotal_cents'] / 100:,.2f} or more.", 400)
        g.db.execute("UPDATE carts SET promo_code = ?, updated_at = ? WHERE id = ?",
                     (code, database.now_iso(), cart["id"]))
        cart["promo_code"] = code
        return ok({"cart": cart_payload(cart)})

    @app.delete("/api/cart/promo")
    def api_cart_promo_remove():
        cart = get_cart(create=True)
        g.db.execute("UPDATE carts SET promo_code = NULL, updated_at = ? WHERE id = ?",
                     (database.now_iso(), cart["id"]))
        cart["promo_code"] = None
        return ok({"cart": cart_payload(cart)})

    # ======================================================================
    # Seller inquiries
    # ======================================================================
    @app.post("/api/inquiries")
    def api_create_inquiry():
        data = request.get_json(silent=True) or {}
        try:
            product_id = parse_int(data.get("product_id"), "product_id", 1)
            name = clean_str(data.get("name"), "Name", 80, required=True, minimum=2)
            email = validate_email(data.get("email"))
            message = clean_str(data.get("message"), "Message", 2000, required=True, minimum=5)
        except ValueError as e:
            return err(str(e), 400)
        product = g.db.execute("SELECT id, name FROM products WHERE id = ?", (product_id,)).fetchone()
        if not product:
            return err("Listing not found.", 404)
        cur = g.db.execute(
            "INSERT INTO seller_inquiries (product_id, user_id, name, email, message, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, 'open', ?)",
            (product_id, g.user["id"] if g.user else None, name, email, message, database.now_iso()))
        return ok({"ok": True, "id": cur.lastrowid,
                   "message": "Your message was sent to the seller. You'll see replies in My Seller Inquiries on your account page."}, 201)

    # ======================================================================
    # Checkout, tracking, account
    # ======================================================================
    @app.post("/api/checkout")
    def api_checkout():
        data = request.get_json(silent=True) or {}
        try:
            customer_name = clean_str(data.get("name"), "Full name", 100, required=True, minimum=2)
            email = validate_email(data.get("email"))
            phone = clean_str(data.get("phone"), "Phone", 40)
            address = clean_str(data.get("address"), "Address", 240, required=True, minimum=4)
            city = clean_str(data.get("city"), "City", 80, required=True, minimum=2)
            state = clean_str(data.get("state"), "State", 80, required=True, minimum=2)
            country = clean_str(data.get("country") or "Nigeria", "Country", 80) or "Nigeria"
            delivery_method = data.get("delivery_method") or "standard"
            payment_method = data.get("payment_method") or "paystack_test"
            if delivery_method not in DELIVERY_METHODS:
                raise ValueError("Choose a delivery method")
            if payment_method not in PAYMENT_METHODS:
                raise ValueError("Choose a test payment method")
        except ValueError as e:
            return err(str(e), 400)

        cart = get_cart(create=False)
        if not cart:
            return err("Your cart is empty.", 400)

        conn = g.db
        conn.execute("BEGIN IMMEDIATE")
        try:
            # re-read the cart inside the transaction
            cart = conn.execute("SELECT * FROM carts WHERE id = ?", (cart["id"],)).fetchone()
            cart = dict(cart)
            view = compute_cart(cart, delivery_method)
            if not view["items"]:
                raise ValueError("Your cart is empty.")
            for it in view["items"]:
                prod = conn.execute("SELECT id, name, stock, active FROM products WHERE id = ?",
                                    (it["product_id"],)).fetchone()
                if not prod or not prod["active"]:
                    raise ValueError(f"'{it['name']}' is no longer available.")
                if prod["stock"] < it["quantity"]:
                    raise ValueError(f"Only {prod['stock']} left of '{it['name']}'. Please adjust your cart.")
            # generate the next tracking code (EM-10001 style)
            last = conn.execute("SELECT tracking_code FROM orders ORDER BY id DESC LIMIT 1").fetchone()
            next_num = 10001
            if last:
                m = re.search(r"(\d+)$", last["tracking_code"])
                if m:
                    next_num = int(m.group(1)) + 1
            tracking_code = f"EM-{next_num}"
            now = database.now_iso()
            cur = conn.execute(
                "INSERT INTO orders (tracking_code, user_id, email, customer_name, phone, address, city, state, country, "
                "delivery_method, payment_method, promo_code, subtotal_cents, discount_cents, shipping_cents, tax_cents, "
                "total_cents, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'placed', ?, ?)",
                (tracking_code, g.user["id"] if g.user else None, email, customer_name, phone, address, city,
                 state, country, delivery_method, payment_method, view["promo"]["code"] if view["promo"] else None,
                 view["subtotal_cents"], view["discount_cents"], view["shipping_cents"], view["tax_cents"],
                 view["total_cents"], now, now))
            order_id = cur.lastrowid
            for it in view["items"]:
                # transactional stock decrement, guarded in SQL
                upd = conn.execute("UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
                                   (it["quantity"], it["product_id"], it["quantity"]))
                if upd.rowcount != 1:
                    raise ValueError(f"'{it['name']}' just went out of stock. Please adjust your cart.")
                conn.execute(
                    "INSERT INTO order_items (order_id, product_id, department_id, name, department_name, image, variant, "
                    "mode, unit_price_cents, quantity) VALUES (?, ?, (SELECT department_id FROM products WHERE id = ?), ?, ?, ?, ?, ?, ?, ?)",
                    (order_id, it["product_id"], it["product_id"], it["name"], it["department_name"], it["image"],
                     it["variant"], it["mode"], it["unit_price_cents"], it["quantity"]))
            conn.execute(
                "INSERT INTO order_events (order_id, status, note, created_at) VALUES (?, 'placed', ?, ?)",
                (order_id, "Order placed — test payment approved (simulated)", now))
            conn.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart["id"],))
            conn.execute("UPDATE carts SET promo_code = NULL, updated_at = ? WHERE id = ?", (now, cart["id"]))
            conn.execute("COMMIT")
        except ValueError as e:
            conn.execute("ROLLBACK")
            return err(str(e), 400)
        except Exception:
            conn.execute("ROLLBACK")
            raise

        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return ok({"order": order_dict(row)}, 201)

    @app.get("/api/orders/track")
    def api_track():
        code = (request.args.get("code") or "").strip().upper()
        email = (request.args.get("email") or "").strip().lower()
        if not code or not email:
            return err("Enter both the tracking code and the email used at checkout.", 400)
        row = g.db.execute("SELECT * FROM orders WHERE upper(tracking_code) = ? AND lower(email) = ?",
                           (code, email)).fetchone()
        if not row:
            return err("No order matches that tracking code and email. Check both and try again.", 404)
        return ok({"order": order_dict(row)})

    @app.get("/api/account/orders")
    @login_required
    def api_account_orders():
        rows = g.db.execute(
            "SELECT * FROM orders WHERE user_id = ? OR lower(email) = lower(?) ORDER BY created_at DESC, id DESC",
            (g.user["id"], g.user["email"])).fetchall()
        return ok({"orders": [order_dict(r) for r in rows]})

    @app.get("/api/account/inquiries")
    @login_required
    def api_account_inquiries():
        rows = g.db.execute(
            "SELECT i.*, p.name AS product_name, p.slug AS product_slug, p.image AS product_image, "
            "d.name AS dept_name, d.accent AS dept_accent "
            "FROM seller_inquiries i LEFT JOIN products p ON p.id = i.product_id "
            "LEFT JOIN departments d ON d.id = p.department_id "
            "WHERE i.user_id = ? OR lower(i.email) = lower(?) ORDER BY i.created_at DESC, i.id DESC",
            (g.user["id"], g.user["email"])).fetchall()
        out = []
        for r in rows:
            replies = [{"id": rp["id"], "sender": rp["sender"], "body": rp["body"], "created_at": rp["created_at"]}
                       for rp in g.db.execute("SELECT * FROM inquiry_replies WHERE inquiry_id = ? ORDER BY id", (r["id"],))]
            out.append({
                "id": r["id"], "product_id": r["product_id"], "product_name": r["product_name"],
                "product_slug": r["product_slug"], "product_image": r["product_image"], "dept_name": r["dept_name"],
                "dept_accent": r["dept_accent"], "name": r["name"], "email": r["email"],
                "message": r["message"], "status": r["status"], "created_at": r["created_at"], "replies": replies,
            })
        return ok({"inquiries": out})

    # ======================================================================
    # Admin API
    # ======================================================================
    @app.get("/api/admin/stats")
    @admin_required
    def api_admin_stats():
        total_rev = g.db.execute("SELECT COALESCE(SUM(total_cents), 0) AS s, COUNT(*) AS c FROM orders").fetchone()
        active_products = g.db.execute("SELECT COUNT(*) FROM products WHERE active = 1").fetchone()[0]
        departments = g.db.execute("SELECT COUNT(*) FROM departments").fetchone()[0]
        open_inq = g.db.execute(
            "SELECT COUNT(*) FROM seller_inquiries i WHERE i.status = 'open'").fetchone()[0]
        low_stock = g.db.execute("SELECT COUNT(*) FROM products WHERE active = 1 AND stock <= ?",
                                 (LOW_STOCK,)).fetchone()[0]
        rev_by_dept = g.db.execute(
            "SELECT COALESCE(d.name, oi.department_name, 'Other') AS name, COALESCE(d.accent, '#64748b') AS accent, "
            "COALESCE(d.slug, '') AS slug, SUM(oi.unit_price_cents * oi.quantity) AS revenue_cents, "
            "SUM(oi.quantity) AS units "
            "FROM order_items oi LEFT JOIN departments d ON d.id = oi.department_id "
            "GROUP BY 1, 2 ORDER BY revenue_cents DESC").fetchall()
        status_counts = {s: 0 for s in ORDER_STATUSES}
        for r in g.db.execute("SELECT status, COUNT(*) AS c FROM orders GROUP BY status"):
            if r["status"] in status_counts:
                status_counts[r["status"]] = r["c"]
        recent = g.db.execute("SELECT * FROM orders ORDER BY created_at DESC, id DESC LIMIT 6").fetchall()
        low_products = g.db.execute(
            "SELECT p.id, p.slug, p.name, p.stock, p.image, d.name AS dept_name, d.accent AS dept_accent "
            "FROM products p JOIN departments d ON d.id = p.department_id "
            "WHERE p.active = 1 AND p.stock <= ? ORDER BY p.stock ASC, p.id ASC LIMIT 6", (LOW_STOCK,)).fetchall()
        return ok({
            "revenue_cents": total_rev["s"], "orders": total_rev["c"],
            "avg_order_cents": round(total_rev["s"] / total_rev["c"]) if total_rev["c"] else 0,
            "active_products": active_products, "departments": departments,
            "open_inquiries": open_inq, "low_stock": low_stock,
            "revenue_by_department": [{
                "name": r["name"], "accent": r["accent"], "slug": r["slug"],
                "revenue_cents": r["revenue_cents"], "units": r["units"]} for r in rev_by_dept],
            "status_counts": status_counts,
            "recent_orders": [order_dict(r, with_items=False) | {
                "items": [{"name": it["name"], "quantity": it["quantity"]} for it in g.db.execute(
                    "SELECT name, quantity FROM order_items WHERE order_id = ?", (r["id"],))]
            } for r in recent],
            "low_stock_products": [{
                "id": r["id"], "slug": r["slug"], "name": r["name"], "stock": r["stock"], "image": r["image"],
                "department_name": r["dept_name"], "accent": r["dept_accent"]} for r in low_products],
        })

    # ---- admin products CRUD ---------------------------------------------
    @app.get("/api/admin/products")
    @admin_required
    def api_admin_products():
        rows = g.db.execute(PRODUCT_SELECT + " ORDER BY p.department_id ASC, p.id ASC").fetchall()
        return ok({"products": [product_dict(r) for r in rows]})

    @app.get("/api/admin/assets")
    @admin_required
    def api_admin_assets():
        products_dir = os.path.join(STATIC_DIR, "img", "products")
        files = sorted(f for f in os.listdir(products_dir) if f.endswith(".png")) if os.path.isdir(products_dir) else []
        assets = [f"/static/img/products/{f}" for f in files]
        assets.sort(key=lambda a: ("placeholder" in a, a))
        return ok({"assets": assets})

    def _product_payload(data, existing_id=None):
        if not isinstance(data, dict):
            raise ValueError("Invalid request body")
        name = clean_str(data.get("name"), "Name", 120, required=True, minimum=2)
        slug = clean_str(data.get("slug"), "Slug", 80) or slugify(name)
        if not SLUG_RE.match(slug):
            raise ValueError("Slug may only contain lowercase letters, numbers and dashes")
        dup = g.db.execute("SELECT id FROM products WHERE slug = ?", (slug,)).fetchone()
        if dup and dup["id"] != existing_id:
            raise ValueError("Another listing already uses that slug")
        try:
            department_id = parse_int(data.get("department_id"), "department", 1)
        except ValueError:
            raise ValueError("Choose a department")
        dept = g.db.execute("SELECT id FROM departments WHERE id = ?", (department_id,)).fetchone()
        if not dept:
            raise ValueError("Choose a valid department")
        if "price_cents" in data:
            price_cents = parse_int(data.get("price_cents"), "Price", 0, 100_000_000)
        else:
            try:
                price_cents = int(round(float(data.get("price", 0)) * 100))
            except (TypeError, ValueError):
                raise ValueError("Enter a valid price")
            if price_cents < 0:
                raise ValueError("Price cannot be negative")
        compare_at_cents = None
        if data.get("compare_at_cents") not in (None, "", 0):
            compare_at_cents = parse_int(data.get("compare_at_cents"), "Compare-at price", 0, 100_000_000)
        elif data.get("compare_at") not in (None, "", 0):
            try:
                compare_at_cents = int(round(float(data.get("compare_at")) * 100))
            except (TypeError, ValueError):
                raise ValueError("Enter a valid compare-at price")
        stock = parse_int(data.get("stock", 0), "Stock", 0, 1_000_000)
        image = clean_str(data.get("image"), "Image", 200) or "/static/img/products/placeholder.png"
        if not image.startswith("/static/"):
            image = "/static/img/products/placeholder.png"
        deposit_cents = None
        if data.get("deposit_cents") not in (None, "", 0):
            deposit_cents = parse_int(data.get("deposit_cents"), "Deposit", 0, 100_000_000)
        attrs = data.get("attrs") or {}
        if not isinstance(attrs, dict):
            raise ValueError("Specs must be a key/value object")
        options = data.get("options") or []
        if not isinstance(options, list):
            raise ValueError("Options must be a list")
        for grp in options:
            if not isinstance(grp, dict) or not grp.get("name") or not isinstance(grp.get("choices"), list):
                raise ValueError("Each option group needs a name and choices")
            for ch in grp["choices"]:
                if not isinstance(ch, dict) or not ch.get("label"):
                    raise ValueError("Each option choice needs a label")
        return {
            "department_id": department_id, "slug": slug, "name": name,
            "tagline": clean_str(data.get("tagline"), "Tagline", 200),
            "description": clean_str(data.get("description"), "Description", 5000),
            "price_cents": price_cents, "compare_at_cents": compare_at_cents, "stock": stock,
            "badge": clean_str(data.get("badge"), "Badge", 40) or None,
            "featured": 1 if parse_bool(data.get("featured")) else 0,
            "seller_name": clean_str(data.get("seller_name"), "Seller name", 80),
            "seller_contact": clean_str(data.get("seller_contact"), "Seller contact", 120),
            "image": image, "subcategory": clean_str(data.get("subcategory"), "Subcategory", 60) or None,
            "deposit_cents": deposit_cents, "attrs_json": json.dumps(attrs),
            "options_json": json.dumps(options), "active": 0 if data.get("active") is False else 1,
        }

    @app.post("/api/admin/products")
    @admin_required
    def api_admin_product_create():
        try:
            p = _product_payload(request.get_json(silent=True))
        except ValueError as e:
            return err(str(e), 400)
        cur = g.db.execute(
            "INSERT INTO products (department_id, slug, name, tagline, description, price_cents, compare_at_cents, "
            "stock, badge, featured, seller_name, seller_contact, image, subcategory, deposit_cents, attrs_json, "
            "options_json, active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (p["department_id"], p["slug"], p["name"], p["tagline"], p["description"], p["price_cents"],
             p["compare_at_cents"], p["stock"], p["badge"], p["featured"], p["seller_name"], p["seller_contact"],
             p["image"], p["subcategory"], p["deposit_cents"], p["attrs_json"], p["options_json"], p["active"],
             database.now_iso()))
        row = g.db.execute(PRODUCT_SELECT + " WHERE p.id = ?", (cur.lastrowid,)).fetchone()
        return ok({"product": product_dict(row)}, 201)

    @app.put("/api/admin/products/<int:product_id>")
    @admin_required
    def api_admin_product_update(product_id):
        existing = g.db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not existing:
            return err("Listing not found.", 404)
        data = request.get_json(silent=True) or {}
        merged = {
            "name": existing["name"], "slug": existing["slug"], "department_id": existing["department_id"],
            "tagline": existing["tagline"], "description": existing["description"],
            "price_cents": existing["price_cents"], "compare_at_cents": existing["compare_at_cents"],
            "stock": existing["stock"], "badge": existing["badge"], "featured": bool(existing["featured"]),
            "seller_name": existing["seller_name"], "seller_contact": existing["seller_contact"],
            "image": existing["image"], "subcategory": existing["subcategory"],
            "deposit_cents": existing["deposit_cents"],
            "attrs": json.loads(existing["attrs_json"] or "{}"),
            "options": json.loads(existing["options_json"] or "[]"),
            "active": bool(existing["active"]),
        }
        merged.update(data)
        try:
            p = _product_payload(merged, existing_id=product_id)
        except ValueError as e:
            return err(str(e), 400)
        g.db.execute(
            "UPDATE products SET department_id = ?, slug = ?, name = ?, tagline = ?, description = ?, price_cents = ?, "
            "compare_at_cents = ?, stock = ?, badge = ?, featured = ?, seller_name = ?, seller_contact = ?, image = ?, "
            "subcategory = ?, deposit_cents = ?, attrs_json = ?, options_json = ?, active = ? WHERE id = ?",
            (p["department_id"], p["slug"], p["name"], p["tagline"], p["description"], p["price_cents"],
             p["compare_at_cents"], p["stock"], p["badge"], p["featured"], p["seller_name"], p["seller_contact"],
             p["image"], p["subcategory"], p["deposit_cents"], p["attrs_json"], p["options_json"], p["active"],
             product_id))
        row = g.db.execute(PRODUCT_SELECT + " WHERE p.id = ?", (product_id,)).fetchone()
        return ok({"product": product_dict(row)})

    @app.delete("/api/admin/products/<int:product_id>")
    @admin_required
    def api_admin_product_delete(product_id):
        existing = g.db.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
        if not existing:
            return err("Listing not found.", 404)
        g.db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return ok({"ok": True})

    # ---- admin departments CRUD ------------------------------------------
    def _department_payload(data, existing_id=None):
        if not isinstance(data, dict):
            raise ValueError("Invalid request body")
        name = clean_str(data.get("name"), "Name", 60, required=True, minimum=2)
        slug = clean_str(data.get("slug"), "Slug", 60) or slugify(name)
        if not SLUG_RE.match(slug):
            raise ValueError("Slug may only contain lowercase letters, numbers and dashes")
        dup = g.db.execute("SELECT id FROM departments WHERE slug = ?", (slug,)).fetchone()
        if dup and dup["id"] != existing_id:
            raise ValueError("Another department already uses that slug")
        icon = clean_str(data.get("icon"), "Icon", 30) or "tag"
        if icon not in ICON_KEYS:
            icon = "tag"
        accent = clean_str(data.get("accent"), "Accent colour", 7) or "#2563eb"
        if not HEX_RE.match(accent):
            raise ValueError("Accent colour must be a hex value like #e35d2b")
        try:
            sort_order = int(data.get("sort_order") or 0)
        except (TypeError, ValueError):
            sort_order = 0
        hero = f"/static/img/departments/{slug}.png"
        hero_image = hero if os.path.isfile(os.path.join(STATIC_DIR, "img", "departments", f"{slug}.png")) else None
        return {
            "name": name, "slug": slug, "icon": icon, "accent": accent,
            "tagline": clean_str(data.get("tagline"), "Tagline", 160),
            "description": clean_str(data.get("description"), "Description", 2000),
            "sort_order": sort_order, "hero_image": hero_image,
        }

    @app.post("/api/admin/departments")
    @admin_required
    def api_admin_department_create():
        try:
            d = _department_payload(request.get_json(silent=True))
        except ValueError as e:
            return err(str(e), 400)
        cur = g.db.execute(
            "INSERT INTO departments (name, slug, tagline, description, icon, accent, hero_image, sort_order, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (d["name"], d["slug"], d["tagline"], d["description"], d["icon"], d["accent"], d["hero_image"],
             d["sort_order"], database.now_iso()))
        row = fetch_department_by_slug(d["slug"])
        return ok({"department": department_dict(row)}, 201)

    @app.put("/api/admin/departments/<int:dept_id>")
    @admin_required
    def api_admin_department_update(dept_id):
        existing = g.db.execute("SELECT * FROM departments WHERE id = ?", (dept_id,)).fetchone()
        if not existing:
            return err("Department not found.", 404)
        merged = dict(existing)
        merged.update(request.get_json(silent=True) or {})
        try:
            d = _department_payload(merged, existing_id=dept_id)
        except ValueError as e:
            return err(str(e), 400)
        g.db.execute(
            "UPDATE departments SET name = ?, slug = ?, tagline = ?, description = ?, icon = ?, accent = ?, "
            "hero_image = ?, sort_order = ? WHERE id = ?",
            (d["name"], d["slug"], d["tagline"], d["description"], d["icon"], d["accent"], d["hero_image"],
             d["sort_order"], dept_id))
        row = fetch_department_by_slug(d["slug"])
        return ok({"department": department_dict(row)})

    @app.delete("/api/admin/departments/<int:dept_id>")
    @admin_required
    def api_admin_department_delete(dept_id):
        existing = g.db.execute("SELECT id, name FROM departments WHERE id = ?", (dept_id,)).fetchone()
        if not existing:
            return err("Department not found.", 404)
        count = g.db.execute("SELECT COUNT(*) FROM products WHERE department_id = ?", (dept_id,)).fetchone()[0]
        if count:
            return err(f"{existing['name']} still has {count} listing(s). Move or delete them first.", 409)
        g.db.execute("DELETE FROM departments WHERE id = ?", (dept_id,))
        return ok({"ok": True})

    # ---- admin orders -----------------------------------------------------
    @app.get("/api/admin/orders")
    @admin_required
    def api_admin_orders():
        rows = g.db.execute("SELECT * FROM orders ORDER BY created_at DESC, id DESC").fetchall()
        return ok({"orders": [order_dict(r) for r in rows]})

    @app.patch("/api/admin/orders/<int:order_id>/status")
    @admin_required
    def api_admin_order_status(order_id):
        existing = g.db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not existing:
            return err("Order not found.", 404)
        data = request.get_json(silent=True) or {}
        status = (data.get("status") or "").strip().lower()
        if status not in ORDER_STATUSES:
            return err("Status must be one of: " + ", ".join(ORDER_STATUSES), 400)
        cur_idx = ORDER_STATUSES.index(existing["status"])
        new_idx = ORDER_STATUSES.index(status)
        if new_idx < cur_idx:
            return err("Orders can't move backwards through the timeline.", 400)
        if new_idx == cur_idx:
            return ok({"order": order_dict(existing)})
        now = database.now_iso()
        notes = {
            "placed": "Order placed — test payment approved (simulated)",
            "packed": "Picked, packed and quality-checked",
            "shipped": "Handed to dispatch rider / carrier",
            "delivered": "Delivered to the recipient",
        }
        g.db.execute("BEGIN IMMEDIATE")
        try:
            g.db.execute("UPDATE orders SET status = ?, updated_at = ? WHERE id = ?", (status, now, order_id))
            # record an event for each step passed through (usually just the target)
            for st in ORDER_STATUSES[cur_idx + 1:new_idx + 1]:
                g.db.execute("INSERT INTO order_events (order_id, status, note, created_at) VALUES (?, ?, ?, ?)",
                             (order_id, st, notes[st], now if st == status else database.now_iso()))
            g.db.execute("COMMIT")
        except Exception:
            g.db.execute("ROLLBACK")
            raise
        row = g.db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return ok({"order": order_dict(row)})

    # ---- admin inquiries --------------------------------------------------
    @app.get("/api/admin/inquiries")
    @admin_required
    def api_admin_inquiries():
        rows = g.db.execute(
            "SELECT i.*, p.name AS product_name, p.slug AS product_slug, p.image AS product_image, "
            "p.seller_name AS seller_name, d.name AS dept_name, d.accent AS dept_accent "
            "FROM seller_inquiries i LEFT JOIN products p ON p.id = i.product_id "
            "LEFT JOIN departments d ON d.id = p.department_id "
            "ORDER BY (i.status = 'open') DESC, i.created_at DESC, i.id DESC").fetchall()
        out = []
        for r in rows:
            replies = [{"id": rp["id"], "sender": rp["sender"], "body": rp["body"], "created_at": rp["created_at"]}
                       for rp in g.db.execute("SELECT * FROM inquiry_replies WHERE inquiry_id = ? ORDER BY id", (r["id"],))]
            out.append({
                "id": r["id"], "product_id": r["product_id"], "product_name": r["product_name"],
                "product_slug": r["product_slug"], "product_image": r["product_image"],
                "seller_name": r["seller_name"], "department_name": r["dept_name"], "accent": r["dept_accent"],
                "name": r["name"], "email": r["email"], "message": r["message"], "status": r["status"],
                "created_at": r["created_at"], "replies": replies,
            })
        return ok({"inquiries": out})

    @app.post("/api/admin/inquiries/<int:inquiry_id>/replies")
    @admin_required
    def api_admin_inquiry_reply(inquiry_id):
        existing = g.db.execute("SELECT * FROM seller_inquiries WHERE id = ?", (inquiry_id,)).fetchone()
        if not existing:
            return err("Inquiry not found.", 404)
        data = request.get_json(silent=True) or {}
        try:
            body = clean_str(data.get("body"), "Reply", 2000, required=True, minimum=2)
        except ValueError as e:
            return err(str(e), 400)
        now = database.now_iso()
        g.db.execute("BEGIN IMMEDIATE")
        try:
            g.db.execute("INSERT INTO inquiry_replies (inquiry_id, sender, body, created_at) VALUES (?, 'seller', ?, ?)",
                         (inquiry_id, body, now))
            g.db.execute("UPDATE seller_inquiries SET status = 'answered' WHERE id = ?", (inquiry_id,))
            g.db.execute("COMMIT")
        except Exception:
            g.db.execute("ROLLBACK")
            raise
        replies = [{"id": rp["id"], "sender": rp["sender"], "body": rp["body"], "created_at": rp["created_at"]}
                   for rp in g.db.execute("SELECT * FROM inquiry_replies WHERE inquiry_id = ? ORDER BY id", (inquiry_id,))]
        return ok({"ok": True, "status": "answered", "replies": replies}, 201)

    # ======================================================================
    # Pages: gated admin shell + SPA fallback
    # ======================================================================
    def _access_page(code, title, message):
        html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{code} · {title} — Everything Market</title>
<style>body{{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#0b1220;color:#f4f1ea;
display:grid;place-items:center;min-height:100vh;padding:24px}}main{{max-width:480px;text-align:center}}
.badge{{display:inline-block;padding:6px 14px;border-radius:999px;background:#ff5a1f;font-weight:700;font-size:12px;
letter-spacing:.08em}}h1{{font-size:34px;letter-spacing:-.03em;margin:18px 0 8px}}p{{color:#9aa6b8;line-height:1.55}}
a{{display:inline-block;margin:8px 6px 0;padding:12px 20px;border-radius:999px;text-decoration:none;font-weight:600;
background:#f4f1ea;color:#0b1220}}a.ghost{{background:transparent;color:#f4f1ea;border:1px solid #33405a}}</style></head>
<body><main><span class="badge">{code}</span><h1>{title}</h1><p>{message}</p>
<a href="/login?next=/admin">Sign in</a><a class="ghost" href="/">Back to the store</a></main></body></html>"""
        return html

    @app.get("/admin")
    def admin_page():
        if not g.user:
            return _access_page(401, "Sign in required",
                                "The admin dashboard is restricted to store administrators. Sign in with an admin account to continue."), 401
        if g.user["role"] != "admin":
            return _access_page(403, "Admins only",
                                "Your account doesn't have admin access to this dashboard."), 403
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def spa(path):
        if path.startswith("api/") or path == "api":
            return err("Not found.", 404)
        full = os.path.join(STATIC_DIR, path)
        if path and os.path.isfile(full):
            return send_from_directory(STATIC_DIR, path)
        return send_from_directory(STATIC_DIR, "index.html")

    # ---- JSON error handlers for the API --------------------------------
    @app.errorhandler(404)
    def _not_found(e):
        if request.path.startswith("/api/"):
            return err("Not found.", 404)
        return send_from_directory(STATIC_DIR, "index.html"), 404

    @app.errorhandler(405)
    def _method_not_allowed(e):
        if request.path.startswith("/api/"):
            return err("Method not allowed.", 405)
        return e

    @app.errorhandler(413)
    def _too_large(e):
        return err("Request body too large.", 413)

    @app.errorhandler(500)
    def _server_error(e):
        if request.path.startswith("/api/"):
            return err("Something went wrong on our side.", 500)
        return "Internal server error", 500

    return app


# --------------------------------------------------------------------------
# WSGI entry point (e.g. gunicorn app:application on Render/Railway/Fly.io)
application = create_app()

if __name__ == "__main__":
    if "--reset" in sys.argv:
        database.init_db(reset=True)
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    print(f"\n  Everything Market is running at http://{host}:{port}")
    print("  Demo customer:  demo@everythingmarket.test / Demo1234!")
    print("  Demo admin:     admin@everythingmarket.test / Admin1234!\n")
    application.run(host=host, port=port, debug=False, threaded=True)
