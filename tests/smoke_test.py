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
