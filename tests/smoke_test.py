"""End-to-end smoke test for Everything Market (stdlib only: no extra pip installs).

Runs the real server against a temporary SQLite database and exercises:
  clean DB boot + seed, listing/search/filter API, auth (register/login), reviews,
  Contact Seller inquiry + admin reply, promo WELCOME10 + checkout (order + stock decrement),
  order tracking, admin order status persistence across a server restart,
  admin department CRUD (create → appears in storefront API → cleanup),
  admin listing CRUD, and unauthorized /admin + /api/admin gates (401/403).

Usage:  python3 tests/smoke_test.py
Exit code 0 = all checks passed.
"""
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app.py")
PORT = int(os.environ.get("SMOKE_PORT", "5599"))
BASE = f"http://127.0.0.1:{PORT}"

PASS = 0
FAIL = 0
FAILURES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        FAILURES.append(name)
        print(f"  FAIL  {name}  {detail}")


class Client:
    """Tiny HTTP client with its own cookie jar (one session per client)."""

    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def request(self, method, path, body=None, content_type="application/json"):
        url = BASE + path
        data = None
        headers = {}
        if body is not None:
            if isinstance(body, (dict, list)):
                data = json.dumps(body).encode()
                headers["Content-Type"] = content_type
            else:
                data = body.encode() if isinstance(body, str) else body
                if content_type:
                    headers["Content-Type"] = content_type
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=15) as res:
                raw = res.read().decode("utf-8", "replace")
                status = res.status
                ctype = res.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            status = e.code
            ctype = e.headers.get("Content-Type", "")
        parsed = None
        if "application/json" in ctype:
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = None
        return status, parsed, raw

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, body=None):
        return self.request("POST", path, {} if body is None else body)

    def put(self, path, body):
        return self.request("PUT", path, body)

    def patch(self, path, body):
        return self.request("PATCH", path, body)

    def delete(self, path):
        return self.request("DELETE", path)


def start_server(db_path, port):
    env = os.environ.copy()
    env["EVERYTHING_MARKET_DB"] = db_path
    env["PORT"] = str(port)
    env["HOST"] = "127.0.0.1"
    proc = subprocess.Popen([sys.executable, APP], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(80):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/config", timeout=1)
            return proc
        except Exception:
            if proc.poll() is not None:
                raise RuntimeError("server exited during boot")
            time.sleep(0.25)
    proc.kill()
    raise RuntimeError("server did not become ready in time")


def stop_server(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def main():
    global BASE
    base_override = os.environ.get("SMOKE_BASE")
    if base_override:
        BASE = base_override
    tmpdir = tempfile.mkdtemp(prefix="em-smoke-")
    db_path = os.path.join(tmpdir, "smoke.db")
    proc = None

    print("== 1. Clean DB boot + seeding ==")
    try:
        proc = start_server(db_path, PORT)
        check("server starts cleanly on a fresh database", True)
    except Exception as e:
        check("server starts cleanly on a fresh database", False, str(e))
        print("Aborting: server failed to boot")
        sys.exit(1)

    try:
        guest = Client()
        st, cfg, _ = guest.get("/api/config")
        check("GET /api/config returns config (USD config + NGN rate)",
              st == 200 and cfg.get("store_name") == "Everything Market" and cfg.get("ngn_rate", 0) > 0)
        check("fresh DB file was created on disk", os.path.exists(db_path))

        st, depts, _ = guest.get("/api/departments")
        dept_list = depts.get("departments", [])
        slugs = [d["slug"] for d in dept_list]
        check("6 flagship departments seeded: cars, food, clothes-shoes, gadgets, home-living, digital",
              st == 200 and slugs == ["cars", "food", "clothes-shoes", "gadgets", "home-living", "digital"], str(slugs))
        check("each seeded department has 4 listings",
              all(d["product_count"] == 4 for d in dept_list), str([(d["slug"], d["product_count"]) for d in dept_list]))

        st, prods, _ = guest.get("/api/products?limit=100")
        all_products = prods.get("products", [])
        check("24 listings seeded across departments", st == 200 and prods.get("total") == 24, str(prods.get("total")))
        check("all 24 listings have local artwork paths and ratings",
              all(p["image"].startswith("/static/img/products/") and p["rating_count"] >= 2 for p in all_products))
        img_ok = all(os.path.isfile(os.path.join(ROOT, p["image"].lstrip("/"))) for p in all_products)
        check("every product image file exists on disk (no broken/external images)", img_ok)

        print("== 2. Listing API: search / filter / sort ==")
        st, r, _ = guest.get("/api/products?q=jollof")
        jollof_slugs = [p["slug"] for p in r["products"]]
        check("search q=jollof ranks/finds the Jollof Rice Party Pack",
              st == 200 and "jollof-rice-party-pack" in jollof_slugs and len(jollof_slugs) >= 1, str(jollof_slugs))
        st, r, _ = guest.get("/api/products?department=cars&transmission=Manual")
        check("cars facet filter transmission=Manual returns only the Kia Rio",
              st == 200 and r["total"] == 1 and r["products"][0]["slug"] == "kia-rio-2018")
        st, r, _ = guest.get("/api/products?department=food&tag=Spicy")
        check("food dietary tag filter (Spicy) returns 2 listings", st == 200 and r["total"] == 2, str(r.get("total")))
        st, r, _ = guest.get("/api/products?department=clothes-shoes&subcategory=clothing")
        sub_clothing = r["products"]
        st2, r2, _ = guest.get("/api/products?department=clothes-shoes&subcategory=shoes")
        sub_shoes = r2["products"]
        check("clothes-shoes sub-category filter: Clothing=2, Shoes=2",
              len(sub_clothing) == 2 and len(sub_shoes) == 2
              and all(p["subcategory"] == "clothing" for p in sub_clothing)
              and all(p["subcategory"] == "shoes" for p in sub_shoes))
        st, r, _ = guest.get("/api/products?sort=price_asc&limit=100")
        prices = [p["price_cents"] for p in r["products"]]
        check("sort=price_asc returns ascending prices", prices == sorted(prices))
        st, r, _ = guest.get("/api/products?max_price=20&limit=100")
        check("max_price=20 filter only returns listings at $20 or less",
              r["total"] > 0 and all(p["price_cents"] <= 2000 for p in r["products"]))
        st, r, _ = guest.get("/api/products?q=" + urllib.parse.quote("' OR 1=1 --"))
        check("SQL-injection-style search returns empty (parameterised queries)",
              st == 200 and r["total"] == 0)
        st, d, _ = guest.get("/api/departments/clothes-shoes")
        check("department endpoint exposes facets (subcategories + scalar)",
              st == 200 and set(d["department"]["facets"]["subcategories"]) == {"clothing", "shoes"})
        st, pdata, _ = guest.get("/api/products/toyota-camry-2019")
        check("product detail returns reviews, related items and car specs",
              st == 200 and len(pdata["reviews"]) >= 2 and len(pdata["related"]) >= 1
              and pdata["product"]["attrs"].get("Mileage"))
        check("SPA routes serve the app shell (/ and /track and /department/cars)",
              guest.get("/")[0] == 200 and guest.get("/track")[0] == 200 and guest.get("/department/cars")[0] == 200)

        print("== 3. Auth: register / login / logout ==")
        buyer = Client()
        email = f"smoke-{int(time.time())}@example.com"
        st, r, _ = buyer.post("/api/auth/register", {"name": "Smoke Tester", "email": email, "password": "TestPass123!"})
        check("POST /api/auth/register creates an account and signs in (201)",
              st == 201 and r["user"]["email"] == email and r["user"]["role"] == "customer")
        st, r, _ = buyer.get("/api/auth/me")
        check("GET /api/auth/me returns the signed-in user", st == 200 and r["user"]["email"] == email)
        st, r, _ = buyer.post("/api/auth/logout")
        check("logout clears the session", st == 200 and buyer.get("/api/auth/me")[1]["user"] is None)
        st, r, _ = buyer.post("/api/auth/login", {"email": email, "password": "WrongPassword1"})
        check("login with wrong password returns 401", st == 401)
        st, r, _ = buyer.post("/api/auth/login", {"email": email, "password": "TestPass123!"})
        check("login with correct password returns 200", st == 200 and r["user"]["email"] == email)
        st, r, _ = buyer.post("/api/auth/register", {"name": "Dup", "email": email, "password": "TestPass123!"})
        check("duplicate email registration is rejected (409)", st == 409)
        st, r, _ = buyer.request("POST", "/api/auth/login", "email=a&password=b", content_type="application/x-www-form-urlencoded")
        check("non-JSON POST to the API is refused (415, CSRF-safe JSON-only)", st == 415)
        # login SQL injection attempt
        inj = Client()
        st, r, _ = inj.post("/api/auth/login", {"email": "' OR 1=1 --", "password": "x"})
        check("SQL-injection-style login returns 401", st == 401)

        # password stored hashed (not plaintext) — inspect DB directly
        import sqlite3
        con = sqlite3.connect(db_path)
        row = con.execute("SELECT password_hash FROM users WHERE email = ?", (email,)).fetchone()
        con.close()
        check("passwords stored hashed (Werkzeug hash, not plaintext)",
              row and row[0] != "TestPass123!" and row[0].startswith(("scrypt:", "pbkdf2:")))

        print("== 4. Reviews (persisted, login required) ==")
        st, r, _ = guest.post("/api/products/linen-overshirt/reviews", {"rating": 5, "title": "x", "body": "should fail"})
        check("posting a review without sign-in returns 401", st == 401)
        st, r, _ = buyer.post("/api/products/linen-overshirt/reviews",
                              {"rating": 5, "title": "Great overshirt", "body": "Fits well and the colour is exactly like the photo."})
        check("logged-in customer can post a review (201)", st == 201)
        st, pd, _ = guest.get("/api/products/linen-overshirt")
        own = [rv for rv in pd["reviews"] if rv["author_name"] == "Smoke Tester"]
        check("review is persisted and returned from SQLite with updated rating",
              len(own) == 1 and own[0]["rating"] == 5 and pd["product"]["rating_count"] >= 1)
        st, r, _ = buyer.post("/api/products/linen-overshirt/reviews", {"rating": 1, "title": "Edit", "body": "Changed my mind."})
        st2, pd2, _ = guest.get("/api/products/linen-overshirt")
        mine = [rv for rv in pd2["reviews"] if rv["author_name"] == "Smoke Tester"]
        check("second review submission updates the same user's review (no duplicates)",
              len(mine) == 1 and mine[0]["rating"] == 1)

        print("== 5. Contact Seller inquiry + Admin reply ==")
        st, r, _ = guest.post("/api/inquiries", {"product_id": 1, "name": "Smoke Tester", "email": email,
                                                  "message": "Is the Camry available for inspection this weekend?"})
        check("guest/contact-seller inquiry is created (201)", st == 201 and r.get("id"))
        inq_id = r["id"]
        st, r, _ = guest.post("/api/inquiries", {"product_id": 1, "name": "x", "email": "not-an-email", "message": "hello"})
        check("inquiry with invalid email is rejected (400)", st == 400)

        print("== 6. Unauthorized /admin gates ==")
        st, _, raw = guest.get("/admin")
        check("GET /admin without sign-in returns 401", st == 401, str(st))
        st, _, _ = buyer.get("/admin")
        check("GET /admin as a customer returns 403", st == 403, str(st))
        st, _, _ = guest.get("/api/admin/stats")
        check("GET /api/admin/stats without sign-in returns 401", st == 401)
        st, _, _ = buyer.get("/api/admin/stats")
        check("GET /api/admin/stats as a customer returns 403", st == 403)

        print("== 7. Cart + promo WELCOME10 + checkout (transactional stock) ==")
        shop = Client()
        # stock before
        _, pd, _ = shop.get("/api/products/city-runner-sneakers")
        sneakers = pd["product"]
        stock_before = sneakers["stock"]
        choice_payload = [{"group": "Size", "label": "42"}, {"group": "Colour", "label": "Cloud White"}]
        st, r, _ = shop.post("/api/cart/items", {"product_id": sneakers["id"], "choices": choice_payload, "quantity": 2})
        check("add to cart with size/colour choices (201)", st == 201 and r["cart"]["count"] == 2)
        cart = r["cart"]
        expected_subtotal = (sneakers["price_cents"]) * 2
        check("cart subtotal matches price x qty", cart["subtotal_cents"] == expected_subtotal)
        # invalid choice rejected
        st, r, _ = shop.post("/api/cart/items", {"product_id": sneakers["id"], "choices": [{"group": "Size", "label": "99"}], "quantity": 1})
        check("invalid variant choice is rejected (400)", st == 400)
        # out-of-stock cap
        st, r, _ = shop.post("/api/cart/items", {"product_id": 1, "choices": [], "quantity": 5})
        check("adding more than available stock is rejected (409)", st == 409)
        # promo
        st, r, _ = shop.post("/api/cart/promo", {"code": "WELCOME10"})
        cart = r["cart"]
        check("WELCOME10 applies a 10% discount",
              st == 200 and cart["promo"]["code"] == "WELCOME10"
              and cart["discount_cents"] == round(expected_subtotal * 0.10))
        check("totals include VAT 7.5% and shipping",
              cart["tax_cents"] == round((cart["subtotal_cents"] - cart["discount_cents"]) * 0.075))
        st, r, _ = shop.post("/api/cart/promo", {"code": "NOPE123"})
        check("invalid promo code is rejected (400)", st == 400)

        st, r, _ = shop.post("/api/checkout", {
            "name": "Smoke Tester", "email": email, "phone": "+234 800 000 0000",
            "address": "1 Test Street", "city": "Lagos", "state": "Lagos", "country": "Nigeria",
            "delivery_method": "standard", "payment_method": "paystack_test",
        })
        order = r.get("order") if r else None
        check("POST /api/checkout creates an order with a tracking code EM-#####",
              st == 201 and order and re.match(r"^EM-\d{5}$", order["tracking_code"]), str(st) + " " + str(r)[:200])
        check("order items snapshot name, variant, price and quantity",
              order and len(order["items"]) == 1 and order["items"][0]["quantity"] == 2
              and order["items"][0]["unit_price_cents"] == sneakers["price_cents"]
              and "Size: 42" in order["items"][0]["variant"])
        check("order total = subtotal - discount + shipping + tax",
              order and order["total_cents"] == order["subtotal_cents"] - order["discount_cents"]
              + order["shipping_cents"] + order["tax_cents"])
        check("payment method recorded as paystack_test (simulated)",
              order and order["payment_method"] == "paystack_test")
        _, pd2, _ = shop.get("/api/products/city-runner-sneakers")
        check("product stock decremented by the ordered quantity (transactional)",
              pd2["product"]["stock"] == stock_before - 2, f"{stock_before} -> {pd2['product']['stock']}")
        _, cart_after, _ = shop.get("/api/cart")
        check("cart is emptied after checkout", cart_after["cart"]["count"] == 0)
        st, r, _ = shop.post("/api/checkout", {
            "name": "X", "email": email, "address": "1 St", "city": "Lagos", "state": "Lagos"})
        check("checkout with an empty cart is rejected (400)", st == 400)

        print("== 8. Order tracking ==")
        st, r, _ = guest.get("/api/orders/track?" + urllib.parse.urlencode({"code": order["tracking_code"], "email": email}))
        check("track lookup with code + email returns the order",
              st == 200 and r["order"]["tracking_code"] == order["tracking_code"] and r["order"]["status"] == "placed")
        check("new order has a 'placed' event in its timeline",
              any(ev["status"] == "placed" for ev in r["order"]["events"]))
        st, r, _ = guest.get("/api/orders/track?" + urllib.parse.urlencode({"code": order["tracking_code"], "email": "wrong@example.com"}))
        check("track lookup with wrong email returns 404", st == 404)
        st, r, _ = guest.get("/api/orders/track?code=EM-10011&email=demo@everythingmarket.test")
        check("seeded demo order EM-10011 tracks as shipped with 3 timeline events",
              st == 200 and r["order"]["status"] == "shipped" and len(r["order"]["events"]) == 3)

        print("== 9. Admin login + status update persists across restart ==")
        admin = Client()
        st, r, _ = admin.post("/api/auth/login", {"email": "admin@everythingmarket.test", "password": "Admin1234!"})
        check("demo admin can sign in", st == 200 and r["user"]["role"] == "admin")
        st, _, _ = admin.get("/admin")
        check("GET /admin as admin returns 200 (app shell)", st == 200)
        st, stats, _ = admin.get("/api/admin/stats")
        check("admin stats include KPIs and revenue-by-department",
              st == 200 and stats["orders"] >= 12 and len(stats["revenue_by_department"]) >= 5
              and stats["active_products"] == 24)
        st, all_orders, _ = admin.get("/api/admin/orders")
        my_order = next((o for o in all_orders["orders"] if o["tracking_code"] == order["tracking_code"]), None)
        check("new order appears in the admin orders list", my_order is not None)
        oid = my_order["id"]
        st, r, _ = admin.patch(f"/api/admin/orders/{oid}/status", {"status": "shipped"})
        check("admin can move order status forward (placed -> shipped) and events fill in",
              st == 200 and r["order"]["status"] == "shipped"
              and [e["status"] for e in r["order"]["events"]] == ["placed", "packed", "shipped"])
        st, r, _ = admin.patch(f"/api/admin/orders/{oid}/status", {"status": "packed"})
        check("moving status backwards is rejected (400)", st == 400)
        st, r, _ = admin.patch(f"/api/admin/orders/{oid}/status", {"status": "bogus"})
        check("invalid status value is rejected (400)", st == 400)

        # ---- RESTART the server against the same DB ------------------------
        stop_server(proc)
        proc = start_server(db_path, PORT)
        admin2 = Client()
        st, r, _ = admin2.post("/api/auth/login", {"email": "admin@everythingmarket.test", "password": "Admin1234!"})
        check("server restarts cleanly against the existing DB (no re-seed)", st == 200)
        st, all_orders2, _ = admin2.get("/api/admin/orders")
        persisted = next((o for o in all_orders2["orders"] if o["tracking_code"] == order["tracking_code"]), None)
        check("admin status update persisted across restart (still 'shipped')",
              persisted and persisted["status"] == "shipped")
        st, r, _ = guest.get("/api/orders/track?" + urllib.parse.urlencode({"code": order["tracking_code"], "email": email}))
        check("customer-facing track endpoint shows the new status after restart",
              st == 200 and r["order"]["status"] == "shipped")

        print("== 10. Admin inquiries inbox + reply visible to buyer ==")
        st, inq, _ = admin2.get("/api/admin/inquiries")
        check("admin inquiries inbox includes the new buyer message",
              st == 200 and any(i["id"] == inq_id for i in inq["inquiries"]))
        reply_text = "Yes — Saturday 10am–2pm works. Reply here to confirm your slot."
        st, r, _ = admin2.post(f"/api/admin/inquiries/{inq_id}/replies", {"body": reply_text})
        check("admin reply is saved to SQLite and inquiry becomes answered",
              st == 201 and r["status"] == "answered" and r["replies"][-1]["body"] == reply_text)
        st, acct, _ = buyer.get("/api/account/inquiries")
        mine_inq = next((i for i in acct["inquiries"] if i["id"] == inq_id), None)
        check("buyer's /account inquiries list shows the admin reply",
              st == 200 and mine_inq and mine_inq["status"] == "answered"
              and mine_inq["replies"][-1]["body"] == reply_text)

        print("== 11. Admin department CRUD (new department appears in storefront API) ==")
        st, r, _ = admin2.post("/api/admin/departments", {
            "name": "Books & Music", "slug": "books-music", "tagline": "Paperbacks, vinyl & sheet music",
            "description": "Smoke-test department.", "icon": "tag", "accent": "#0ea5e9", "sort_order": 99})
        check("admin creates a brand-new department (201)", st == 201 and r["department"]["slug"] == "books-music")
        new_dept_id = r["department"]["id"]
        st, depts2, _ = guest.get("/api/departments")
        check("new department appears immediately in the public departments API (navbar/homepage source)",
              any(d["slug"] == "books-music" for d in depts2["departments"]))
        st, r, _ = guest.get("/api/departments/books-music")
        check("new department has its own dedicated endpoint/page data",
              st == 200 and r["department"]["name"] == "Books & Music")
        st, r, _ = admin2.post("/api/admin/departments", {"name": "Dup Dept", "slug": "books-music", "accent": "#112233"})
        check("duplicate department slug is rejected (400)", st == 400)
        st, r, _ = admin2.post("/api/admin/departments", {"name": "Bad Colour", "accent": "blue"})
        check("invalid accent colour is rejected (400)", st == 400)
        # listing CRUD in the new department
        st, r, _ = admin2.post("/api/admin/products", {
            "name": "Smoke Test Vinyl", "slug": "smoke-test-vinyl", "department_id": new_dept_id,
            "tagline": "Test listing", "description": "Created by the smoke test.",
            "price_cents": 2500, "stock": 3, "seller_name": "Smoke Seller", "seller_contact": "smoke@example.com",
            "attrs": {"Format": "12-inch vinyl", "Genre": "Afrobeat"},
            "image": "/static/img/products/placeholder.png", "active": True})
        check("admin adds a listing to the new department (201)", st == 201 and r["product"]["slug"] == "smoke-test-vinyl")
        new_prod_id = r["product"]["id"]
        st, r, _ = admin2.put(f"/api/admin/products/{new_prod_id}", {"price_cents": 3000, "stock": 7})
        check("admin edits listing price & stock", st == 200 and r["product"]["price_cents"] == 3000 and r["product"]["stock"] == 7)
        st, r, _ = admin2.delete(f"/api/admin/departments/{new_dept_id}")
        check("deleting a department that still has listings is refused (409)", st == 409)
        st, r, _ = admin2.delete(f"/api/admin/products/{new_prod_id}")
        check("admin deletes the listing (200)", st == 200)
        st, r, _ = admin2.delete(f"/api/admin/departments/{new_dept_id}")
        check("admin deletes the now-empty department (200)", st == 200)
        st, depts3, _ = guest.get("/api/departments")
        check("cleaned-up test department is gone from the storefront",
              not any(d["slug"] == "books-music" for d in depts3["departments"]) and len(depts3["departments"]) == 6)

        print("== 12. Account order history ==")
        st, acct_orders, _ = buyer.get("/api/account/orders")
        check("customer order history includes the new order (matched by email)",
              st == 200 and any(o["tracking_code"] == order["tracking_code"] for o in acct_orders["orders"]))

        print("== 13. Multi-vendor: seeded stores, public directory & storefronts ==")
        st, vres, _ = guest.get("/api/vendors")
        vendor_list = vres.get("vendors", [])
        v_slugs = [v["slug"] for v in vendor_list]
        check("GET /api/vendors lists the 3 seeded demo stores with product counts",
              st == 200 and {"everything-auto-gadgets", "lagos-style-pantry", "everything-digital-studio"} <= set(v_slugs)
              and all(v["product_count"] > 0 for v in vendor_list), str(v_slugs))
        check("vendors directory includes the two monthly plans (Starter ₦5,000/$4, Pro ₦15,000/$12)",
              [(p["id"], p["fee_ngn"], p["fee_usd"]) for p in vres.get("plans", [])]
              == [("starter", 5000, 4), ("pro", 15000, 12)])
        st, sf, _ = guest.get("/api/vendors/everything-auto-gadgets")
        check("GET /api/vendors/<slug> returns store info and its own active products",
              st == 200 and sf["store"]["store_name"] == "Everything Auto & Gadgets"
              and sf["store"]["plan"] == "pro" and len(sf["products"]) == 8
              and all(p["vendor"]["slug"] == "everything-auto-gadgets" for p in sf["products"]))
        st, pdv, _ = guest.get("/api/products/toyota-camry-2019")
        check("product detail is attributed to its vendor store (Sold by link source)",
              st == 200 and pdv["product"]["vendor"]["store_name"] == "Everything Auto & Gadgets"
              and pdv["product"]["vendor"]["slug"] == "everything-auto-gadgets")
        check("SPA routes serve the app shell for /vendors, /become-vendor and /store/<slug>",
              guest.get("/vendors")[0] == 200 and guest.get("/become-vendor")[0] == 200
              and guest.get("/store/everything-auto-gadgets")[0] == 200)
        st, dcfg, _ = guest.get("/api/config")
        check("config exposes the vendor plans",
              st == 200 and len(dcfg.get("vendor_plans", [])) == 2)

        print("== 14. Vendor auth & strict role gates ==")
        vendor = Client()
        st, r, _ = vendor.post("/api/auth/login", {"email": "vendor@everythingmarket.test", "password": "Vendor1234!"})
        check("demo vendor signs in with role 'vendor' and its store attached",
              st == 200 and r["user"]["role"] == "vendor"
              and r["user"]["vendor"]["slug"] == "everything-auto-gadgets")
        check("GET /vendor gate: guest 401, buyer 403, vendor 200",
              guest.get("/vendor")[0] == 401 and buyer.get("/vendor")[0] == 403 and vendor.get("/vendor")[0] == 200)
        check("vendor is blocked (403) from /admin and every /api/admin/* endpoint",
              vendor.get("/admin")[0] == 403
              and vendor.get("/api/admin/stats")[0] == 403
              and vendor.get("/api/admin/vendors")[0] == 403
              and vendor.get("/api/admin/products")[0] == 403
              and vendor.get("/api/admin/orders")[0] == 403
              and vendor.get("/api/admin/inquiries")[0] == 403
              and vendor.post("/api/admin/products", {"name": "Hack", "department_id": 1, "price_cents": 100})[0] == 403
              and vendor.put("/api/admin/products/1", {"price_cents": 1})[0] == 403
              and vendor.delete("/api/admin/products/1")[0] == 403
              and vendor.put("/api/admin/vendors/1", {"action": "activate"})[0] == 403)
        check("buyer and admin are blocked (403) from the vendor-only API; guest gets 401",
              buyer.get("/api/vendor/store")[0] == 403 and admin2.get("/api/vendor/store")[0] == 403
              and buyer.get("/api/vendor/orders")[0] == 403 and buyer.post("/api/vendor/products", {})[0] == 403
              and guest.get("/api/vendor/orders")[0] == 401 and guest.get("/api/vendor/subscription")[0] == 401)

        print("== 15. Vendor registration + test monthly subscription ==")
        st, depts_v, _ = guest.get("/api/departments")
        dept_ids = {d["slug"]: d["id"] for d in depts_v["departments"]}
        stamp = int(time.time())
        v1_email = f"vendor-smoke-{stamp}@example.com"
        store_slug = f"smoke-test-shop-{stamp}"
        store_name = f"Smoke Test Shop {stamp}"
        v1 = Client()
        st, r, _ = v1.post("/api/auth/register-vendor", {
            "name": "Smoke Vendor One", "email": v1_email, "password": "VendorPass1!",
            "store_name": store_name, "slug": store_slug, "description": "Automated smoke-test store.",
            "phone": "+234 806 611 8474", "location": "Ikeja, Lagos", "plan": "starter",
            "payment_method": "paystack_test"})
        check("POST /api/auth/register-vendor creates vendor account + store + signs in (201)",
              st == 201 and r["user"]["role"] == "vendor" and r["user"]["vendor"]["slug"] == store_slug
              and r["store"]["subscription_status"] == "active" and r["store"]["plan"] == "starter",
              str(st) + " " + str(r)[:200])
        check("first test monthly payment recorded (₦5,000 / $4, paystack_test, SUB-TEST ref, paid)",
              r["payment"]["amount_ngn"] == 5000 and r["payment"]["amount_usd"] == 4
              and r["payment"]["method"] == "paystack_test" and r["payment"]["status"] == "paid"
              and r["payment"]["reference"].startswith("SUB-TEST-"))
        days_left = (datetime.strptime(r["store"]["next_billing_date"], "%Y-%m-%d").date()
                     - datetime.now(timezone.utc).date()).days
        check("next billing date is set ~30 days ahead", 28 <= days_left <= 30, str(r["store"]["next_billing_date"]))
        st, rdup, _ = guest.post("/api/auth/register-vendor", {
            "name": "Dup", "email": v1_email, "password": "VendorPass1!", "store_name": "Another Store", "plan": "starter"})
        check("vendor signup rejects duplicate email (409)", st == 409)
        st, rdup, _ = guest.post("/api/auth/register-vendor", {
            "name": "Dup", "email": f"vendor-dup-{stamp}@example.com", "password": "VendorPass1!",
            "store_name": "Another Store", "slug": store_slug, "plan": "starter"})
        check("vendor signup rejects duplicate store slug (409)", st == 409)
        st, rdup, _ = guest.post("/api/auth/register-vendor", {
            "name": "Bad Plan", "email": f"vendor-bad-{stamp}@example.com", "password": "VendorPass1!",
            "store_name": "Bad Plan Store", "slug": f"bad-plan-{stamp}", "plan": "platinum"})
        check("vendor signup rejects an unknown plan (400)", st == 400)
        st, rdup, _ = guest.post("/api/auth/register-vendor", {
            "name": "Short Pw", "email": f"vendor-short-{stamp}@example.com", "password": "short",
            "store_name": "Short Pw Store", "slug": f"short-pw-{stamp}", "plan": "starter"})
        check("vendor signup rejects a short password (400)", st == 400)

        print("== 16. Vendor store profile, own product CRUD, cross-vendor isolation ==")
        st, r, _ = v1.put("/api/vendor/store", {"store_name": store_name, "description": "Updated bio.",
                                                  "phone": "+234 806 611 8474", "location": "Yaba, Lagos"})
        check("vendor updates its own store bio / location",
              st == 200 and r["store"]["description"] == "Updated bio." and r["store"]["location"] == "Yaba, Lagos")
        st, r, _ = v1.post("/api/vendor/products", {
            "name": "Smoke Test Torch", "department_id": dept_ids["gadgets"], "tagline": "Bright test torch",
            "description": "Created by the vendor smoke test.", "price_cents": 3500, "stock": 6,
            "image": "/static/img/products/placeholder.png"})
        check("vendor creates a listing in its own store (201, never featured)",
              st == 201 and r["product"]["vendor"]["slug"] == store_slug
              and r["product"]["seller_name"] == store_name and r["product"]["featured"] is False,
              str(st) + " " + str(r)[:200])
        p1 = r["product"]
        st, r, _ = v1.put(f"/api/vendor/products/{p1['id']}", {"price_cents": 4200, "stock": 9})
        check("vendor edits its own listing price & stock",
              st == 200 and r["product"]["price_cents"] == 4200 and r["product"]["stock"] == 9)
        st, sf1, _ = guest.get(f"/api/vendors/{store_slug}")
        check("new store + listing are live for public browsing",
              st == 200 and sf1["store"]["store_name"] == store_name
              and any(p["slug"] == p1["slug"] for p in sf1["products"]))
        st, q, _ = guest.get("/api/products?q=Smoke+Test+Torch")
        check("new vendor listing appears in public search",
              st == 200 and any(p["slug"] == p1["slug"] for p in q["products"]))
        st, auto_store, _ = guest.get("/api/vendors/everything-auto-gadgets")
        auto_prod = next(p for p in auto_store["products"] if p["slug"] == "dell-xps-13-2022")
        st1, _, _ = v1.put(f"/api/vendor/products/{auto_prod['id']}", {"price_cents": 1})
        st2, _, _ = v1.delete(f"/api/vendor/products/{auto_prod['id']}")
        check("vendor is blocked (403) from editing or deleting another vendor's listing",
              st1 == 403 and st2 == 403, f"{st1} {st2}")
        st3, _, _ = vendor.put(f"/api/vendor/products/{p1['id']}", {"price_cents": 1})
        st4, _, _ = vendor.delete(f"/api/vendor/products/{p1['id']}")
        check("demo vendor is blocked (403) from editing or deleting the new vendor's listing",
              st3 == 403 and st4 == 403, f"{st3} {st4}")
        st, pd1, _ = guest.get(f"/api/products/{p1['slug']}")
        check("blocked cross-vendor attempts left the listing untouched",
              st == 200 and pd1["product"]["price_cents"] == 4200 and pd1["product"]["stock"] == 9)

        print("== 17. Buyer buys a new vendor's product; per-vendor order isolation ==")
        shop2 = Client()
        st, r, _ = shop2.post("/api/cart/items", {"product_id": p1["id"], "choices": [], "quantity": 2})
        check("buyer adds the new vendor's listing to cart (201)", st == 201)
        st, r, _ = shop2.post("/api/cart/items", {"product_id": auto_prod["id"], "choices": [], "quantity": 1})
        check("buyer adds a demo vendor's listing to the same cart (201)", st == 201)
        vbuyer_email = f"vendor-buyer-{stamp}@example.com"
        st, r, _ = shop2.post("/api/checkout", {
            "name": "Vendor Buyer", "email": vbuyer_email, "phone": "+234 800 111 2222",
            "address": "4 Market Road", "city": "Lagos", "state": "Lagos", "country": "Nigeria",
            "delivery_method": "standard", "payment_method": "paystack_test"})
        order2 = r.get("order") if r else None
        check("buyer checks out a mixed-vendor cart (201, EM-#####)",
              st == 201 and order2 and re.match(r"^EM-\d{5}$", order2["tracking_code"])
              and len(order2["items"]) == 2, str(st) + " " + str(r)[:200])
        st, vo, _ = v1.get("/api/vendor/orders")
        mine = next((o for o in (vo.get("orders") or []) if o["tracking_code"] == order2["tracking_code"]), None)
        check("selling vendor sees the order with ONLY its own line items + its own subtotal",
              st == 200 and mine and len(mine["items"]) == 1 and mine["items"][0]["quantity"] == 2
              and mine["vendor_subtotal_cents"] == 8400 and mine["vendor_units"] == 2
              and mine["items"][0]["name"] != auto_prod["name"], str(mine)[:200])
        st, auto_orders, _ = vendor.get("/api/vendor/orders")
        auto_mine = next((o for o in auto_orders["orders"] if o["tracking_code"] == order2["tracking_code"]), None)
        check("the other vendor sees the same order with ONLY its own item + subtotal (no cross-vendor leakage)",
              st == 200 and auto_mine and len(auto_mine["items"]) == 1
              and auto_mine["items"][0]["name"] == auto_prod["name"]
              and auto_mine["vendor_subtotal_cents"] == auto_prod["price_cents"], str(auto_mine)[:200])
        st, dash, _ = v1.get("/api/vendor/store")
        check("vendor dashboard stats reflect only its sale (1 order, 2 units, 8400 cents)",
              st == 200 and dash["stats"]["orders"] == 1 and dash["stats"]["units_sold"] == 2
              and dash["stats"]["revenue_cents"] == 8400, str(dash.get("stats")))

        print("== 18. Vendor inquiry isolation + replies ==")
        st, r, _ = buyer.post("/api/inquiries", {"product_id": p1["id"], "name": "Smoke Tester", "email": email,
                                                    "message": "Is the smoke test torch water resistant?"})
        inq2 = r.get("id") if r else None
        check("buyer inquiry on the new vendor's listing is created (201)", st == 201 and inq2)
        st, vi, _ = v1.get("/api/vendor/inquiries")
        check("vendor sees the inquiry sent to its own listing",
              st == 200 and any(i["id"] == inq2 for i in vi["inquiries"]))
        st, auto_i, _ = vendor.get("/api/vendor/inquiries")
        check("the other vendor does NOT see that inquiry (isolation)",
              st == 200 and not any(i["id"] == inq2 for i in auto_i["inquiries"]))
        st, _, _ = vendor.post(f"/api/vendor/inquiries/{inq2}/replies", {"body": "Not your inquiry."})
        check("vendor cannot reply to another vendor's inquiry (403)", st == 403)
        st, r, _ = v1.post(f"/api/vendor/inquiries/{inq2}/replies", {"body": "Yes — IP67 water resistant."})
        check("vendor replies to its own inquiry (201, marked answered)", st == 201 and r["status"] == "answered")
        st, acct_inq, _ = buyer.get("/api/account/inquiries")
        mine_inq2 = next((i for i in acct_inq["inquiries"] if i["id"] == inq2), None)
        check("buyer sees the vendor reply in their account inquiries",
              st == 200 and mine_inq2 and mine_inq2["replies"][-1]["body"] == "Yes — IP67 water resistant.")

        print("== 19. Plan limits + test subscription billing ==")
        st, sub, _ = v1.get("/api/vendor/subscription")
        check("vendor subscription shows plan, billing date, both plans and payment history",
              st == 200 and sub["store"]["plan"] == "starter" and sub["usage"]["limit"] == 10
              and len(sub["plans"]) == 2 and len(sub["payments"]) >= 1)
        created = 1
        cap_ok = True
        for i in range(9):
            st, r, _ = v1.post("/api/vendor/products", {
                "name": f"Smoke Cap Item {i + 1}", "department_id": dept_ids["gadgets"],
                "price_cents": 1000 + i, "stock": 3, "image": "/static/img/products/placeholder.png"})
            if st == 201:
                created += 1
            else:
                cap_ok = False
                break
        check("Starter plan allows up to 10 listings", cap_ok and created == 10, str(created))
        st, r, _ = v1.post("/api/vendor/products", {
            "name": "Smoke Over Cap", "department_id": dept_ids["gadgets"], "price_cents": 999, "stock": 1})
        check("11th listing on Starter is refused (403) with an upgrade hint",
              st == 403 and "Pro" in (r.get("error") or ""), str(st) + " " + str(r)[:120])
        st, r, _ = v1.post("/api/vendor/subscription/pay", {"plan": "pro", "method": "stripe_test"})
        check("vendor switches to Pro with a test monthly payment (₦15,000 / $12, stripe_test)",
              st == 200 and r["store"]["plan"] == "pro" and r["payment"]["amount_ngn"] == 15000
              and r["payment"]["amount_usd"] == 12 and r["payment"]["method"] == "stripe_test"
              and r["payment"]["reference"].startswith("SUB-TEST-"))
        st, r, _ = v1.post("/api/vendor/products", {
            "name": "Smoke Over Cap Now Allowed", "department_id": dept_ids["gadgets"], "price_cents": 999, "stock": 1})
        check("after upgrading to Pro, the 11th listing is accepted (201)", st == 201)
        st, sub2, _ = v1.get("/api/vendor/subscription")
        check("billing history now holds 2 payments and the plan is Pro",
              st == 200 and len(sub2["payments"]) == 2 and sub2["store"]["plan"] == "pro")
        st, r, _ = v1.post("/api/vendor/subscription/pay", {"plan": "platinum"})
        check("invalid plan switch is rejected (400)", st == 400)

        print("== 20. Admin vendors management + suspension hides the store publicly ==")
        st, av, _ = admin2.get("/api/admin/vendors")
        check("admin lists all vendor stores with owner, plan, status, counts and revenue summary",
              st == 200 and len(av["vendors"]) >= 4 and av["summary"]["total"] == len(av["vendors"])
              and av["summary"]["payments"] >= 5 and av["summary"]["revenue_ngn"] >= 40000
              and any(v["slug"] == store_slug for v in av["vendors"]), str(av.get("summary")))
        st, stats2, _ = admin2.get("/api/admin/stats")
        check("admin stats include vendor count and subscription revenue",
              st == 200 and stats2["vendors"] >= 4 and stats2["subscription_revenue_ngn"] >= 40000
              and stats2["active_vendors"] >= 3)
        auto_v = next(v for v in av["vendors"] if v["slug"] == "everything-auto-gadgets")
        st, r, _ = admin2.put(f"/api/admin/vendors/{auto_v['id']}", {"action": "suspend"})
        check("admin suspends the demo vendor store", st == 200 and r["vendor"]["subscription_status"] == "suspended")
        st, vres2, _ = guest.get("/api/vendors")
        check("suspended store disappears from the public vendors directory",
              st == 200 and not any(v["slug"] == "everything-auto-gadgets" for v in vres2["vendors"]))
        st, _, _ = guest.get("/api/vendors/everything-auto-gadgets")
        check("suspended storefront returns 404 publicly", st == 404)
        st, _, _ = guest.get("/api/products/toyota-camry-2019")
        check("suspended vendor's product detail is hidden (404)", st == 404)
        st, plist, _ = guest.get("/api/products?q=camry")
        check("suspended vendor's products are excluded from search/listing",
              st == 200 and not any(p["slug"] == "toyota-camry-2019" for p in plist["products"]))
        st, _, _ = vendor.post("/api/vendor/products", {
            "name": "Suspended Product", "department_id": dept_ids["cars"], "price_cents": 100, "stock": 1})
        check("suspended vendor cannot add listings (403)", st == 403)
        st, _, _ = vendor.post("/api/vendor/subscription/pay", {"plan": "pro"})
        check("suspended vendor cannot self-reactivate by 'paying' (403)", st == 403)
        st, r, _ = admin2.put(f"/api/admin/vendors/{auto_v['id']}", {"action": "activate"})
        check("admin reactivates the store", st == 200 and r["vendor"]["subscription_status"] == "active")
        check("after reactivation the storefront + products are public again",
              guest.get("/api/vendors/everything-auto-gadgets")[0] == 200
              and guest.get("/api/products/toyota-camry-2019")[0] == 200)
        st, r, _ = admin2.put(f"/api/admin/vendors/{auto_v['id']}", {"plan": "starter"})
        check("admin overrides a vendor's plan (pro -> starter, fees updated to ₦5,000/$4)",
              st == 200 and r["vendor"]["plan"] == "starter" and r["vendor"]["monthly_fee_ngn"] == 5000
              and r["vendor"]["monthly_fee_usd"] == 4)
        st, r, _ = admin2.put(f"/api/admin/vendors/{auto_v['id']}", {"plan": "pro"})
        check("admin restores the Pro plan (₦15,000 / $12)",
              st == 200 and r["vendor"]["plan"] == "pro" and r["vendor"]["monthly_fee_ngn"] == 15000)
        st, r, _ = admin2.put(f"/api/admin/vendors/{auto_v['id']}", {"action": "explode"})
        check("unknown admin vendor action is rejected (400)", st == 400)
        st, _, _ = admin2.put("/api/admin/vendors/99999", {"action": "suspend"})
        check("unknown vendor id returns 404", st == 404)

    finally:
        stop_server(proc)

    print()
    print(f"RESULT: {PASS} passed, {FAIL} failed")
    if FAILURES:
        print("Failed checks:")
        for f in FAILURES:
            print("  -", f)
    try:
        for f in os.listdir(tmpdir):
            os.remove(os.path.join(tmpdir, f))
        os.rmdir(tmpdir)
    except OSError:
        pass
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
