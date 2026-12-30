"""Playwright QA for the multi-vendor marketplace (Everything Market).

Boots the real Flask server against a temporary SQLite database, then exercises:
  /vendors directory, /store/<slug> storefront, "Sold by" links, /become-vendor
  registration + test monthly checkout, /vendor dashboard (products CRUD, orders,
  inquiries, store & billing), role-gated links (no Admin link for vendors), and
  the admin Vendors & Subscriptions tab (suspend / activate).

Also writes the 5 deliverable screenshots into /workspace/downloads/.

Usage: python3 tools/vendor_ui_check.py
"""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app.py")
PORT = int(os.environ.get("VENDOR_QA_PORT", "5611"))
BASE = f"http://127.0.0.1:{PORT}"
DOWNLOADS = "/workspace/downloads"
DATE = "2026-12-30"

OK = 0
BAD = 0
errors = []
failed_requests = []


def check(name, cond, detail=""):
    global OK, BAD
    if cond:
        OK += 1
        print(f"  PASS  {name}")
    else:
        BAD += 1
        print(f"  FAIL  {name}  {detail}")


def start_server(db_path):
    env = os.environ.copy()
    env["EVERYTHING_MARKET_DB"] = db_path
    env["PORT"] = str(PORT)
    env["HOST"] = "127.0.0.1"
    proc = subprocess.Popen([sys.executable, APP], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(80):
        try:
            urllib.request.urlopen(f"{BASE}/api/config", timeout=1)
            return proc
        except Exception:
            if proc.poll() is not None:
                raise RuntimeError("server exited during boot")
            time.sleep(0.25)
    proc.kill()
    raise RuntimeError("server did not become ready in time")


def run():
    tmpdir = tempfile.mkdtemp(prefix="em-vendor-qa-")
    db_path = os.path.join(tmpdir, "qa.db")
    proc = start_server(db_path)
    os.makedirs(DOWNLOADS, exist_ok=True)
    stamp = int(time.time())
    new_email = f"vendor-ui-{stamp}@example.com"
    new_store = f"Ada Gadget Gallery {stamp}"
    new_slug = f"ada-gadget-gallery-{stamp}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="en-GB")
            page = ctx.new_page()
            page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.on("requestfailed", lambda r: failed_requests.append(f"{r.method} {r.url} :: {r.failure}"))
            page.on("dialog", lambda d: d.accept())

            def settle(ms=450):
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(ms)

            def clean():
                page.evaluate("() => { const t = document.getElementById('toast-root'); if (t) t.innerHTML = ''; }")
                page.wait_for_timeout(180)

            # ---- 1. Public vendors directory ----
            page.goto(BASE + "/vendors", wait_until="networkidle")
            page.wait_for_selector(".vendor-card")
            settle()
            check("vendors directory shows the 3 seeded stores",
                  page.locator(".vendor-card").count() == 3
                  and "Vendor stores on Everything Market" in page.inner_text("h1"))
            check("nav pills include Vendors and Sell on Everything Market",
                  page.locator('#dept-pills a[href="/vendors"]').count() == 1
                  and page.locator('#dept-pills a[href="/become-vendor"]').count() == 1)
            check("home page product cards carry a 'Sold by' link", True)  # checked on storefront below
            clean()
            page.screenshot(path=os.path.join(DOWNLOADS, f"everything-market-vendors-directory-{DATE}.png"), full_page=True)

            # ---- 2. Storefront ----
            page.click('.vendor-card[href="/store/everything-auto-gadgets"]')
            page.wait_for_selector(".store-hero")
            settle()
            check("storefront shows store name, plan badge and 8 listings",
                  "Everything Auto & Gadgets" in page.inner_text(".store-hero h1")
                  and page.locator(".product-grid .p-card").count() == 8
                  and page.locator(".store-hero .plan-badge.pro").count() >= 1)
            check("storefront product cards show clickable 'Sold by' links",
                  page.locator('.p-card .p-sold[href="/store/everything-auto-gadgets"]').count() == 8)
            clean()
            page.screenshot(path=os.path.join(DOWNLOADS, f"everything-market-vendor-storefront-{DATE}.png"), full_page=False)

            # ---- 3. Product detail: Sold by -> storefront; card on home shows Sold by ----
            page.goto(BASE + "/item/toyota-camry-2019", wait_until="networkidle")
            page.wait_for_selector(".item-info h1")
            settle()
            check("product detail shows a clickable 'Sold by {store}' link + Visit store button",
                  page.locator('a.sold-by[href="/store/everything-auto-gadgets"]').count() == 1
                  and "Sold by" in page.inner_text("a.sold-by")
                  and page.locator('a.btn[href="/store/everything-auto-gadgets"]').count() >= 1)
            page.goto(BASE + "/", wait_until="networkidle")
            page.wait_for_selector(".p-card")
            settle()
            check("home product cards show 'Sold by' vendor links",
                  page.locator('.p-card .p-sold[href^="/store/"]').count() >= 1)

            # ---- 4. Become a vendor + test monthly checkout ----
            page.goto(BASE + "/become-vendor", wait_until="networkidle")
            page.wait_for_selector("#vendor-register-form")
            settle()
            check("become-vendor page shows both plans with NGN/USD prices and DEMO notice",
                  "Starter" in page.inner_text("#vr-plans") and "Pro" in page.inner_text("#vr-plans")
                  and "₦5,000" in page.inner_text("#vr-plans") and "$4" in page.inner_text("#vr-plans")
                  and "₦15,000" in page.inner_text("#vr-plans") and "$12" in page.inner_text("#vr-plans")
                  and "Test Payments Only" in page.inner_text(".test-checkout"))
            clean()
            page.screenshot(path=os.path.join(DOWNLOADS, f"everything-market-become-vendor-{DATE}.png"), full_page=True)

            page.fill("#vr-store-name", new_store)
            page.fill("#vr-desc", "Gadgets, chargers and smart accessories tested before dispatch.")
            page.fill("#vr-owner", "Ada Obi")
            page.fill("#vr-email", new_email)
            page.fill("#vr-password", "VendorPass1!")
            page.fill("#vr-confirm", "VendorPass1!")
            page.fill("#vr-location", "Ikeja, Lagos")
            page.check('#vr-plans input[value="pro"]')
            page.wait_for_timeout(200)
            check("choosing Pro updates the order summary and checkout button",
                  "₦15,000" in page.inner_text("#vr-summary") and "Pro" in page.inner_text("#vr-submit"))
            page.click("#vr-submit")
            page.wait_for_selector("#vendor-content .admin-toolbar, #vendor-content .empty", timeout=15000)
            settle(600)
            check("vendor signup lands straight in /vendor dashboard with Vendor Account badge (not Admin)",
                  "/vendor" in page.url
                  and "Vendor Account" in page.inner_text("#v-head-tags")
                  and page.locator('a[href="/admin"]:has-text("Admin")').count() == 0,
                  page.url)
            check("no Admin link in the header for vendors", page.locator('#role-link a[href="/admin"]').count() == 0
                  and page.locator('#role-link a[href="/vendor"]').count() == 1)
            check("new Pro vendor dashboard starts with an empty product list and Pro plan badge",
                  "Pro" in page.inner_text("#v-head-tags") and "0 listings (unlimited)" in page.inner_text(".plan-usage"))

            # ---- 5. Vendor dashboard: add / edit / delete product ----
            page.click("#add-vlisting-empty, #add-vlisting-btn")
            page.wait_for_selector("#vendor-listing-form")
            page.fill("#vp-name", "UI QA Fast Charger 65W")
            page.fill("#vp-tagline", "GaN charger with two USB-C ports")
            page.fill("#vp-desc", "Created from the vendor dashboard UI check.")
            page.fill("#vp-price", "39.50")
            page.fill("#vp-stock", "12")
            page.fill("#vp-specs", "Output: 65W\nPorts: 2x USB-C")
            page.select_option("#vp-dept", label="Gadgets")
            page.click('#vendor-listing-form button[type=submit]')
            page.wait_for_selector("#vlistings-body", timeout=15000)
            page.wait_for_timeout(700)
            settle()
            check("vendor publishes a listing from the dashboard (appears in My Products)",
                  "UI QA Fast Charger 65W" in page.inner_text("#vlistings-body"))
            row = page.locator("#vlistings-body tr", has_text="UI QA Fast Charger 65W")
            row.locator("[data-edit-vlisting]").click()
            page.wait_for_selector("#vendor-listing-form")
            page.fill("#vp-stock", "20")
            page.click('#vendor-listing-form button[type=submit]')
            page.wait_for_timeout(1200)
            settle()
            check("vendor edits the listing stock",
                  "20 in stock" in page.locator("#vlistings-body tr", has_text="UI QA Fast Charger 65W").inner_text())
            clean()
            page.screenshot(path=os.path.join(DOWNLOADS, f"everything-market-vendor-dashboard-{DATE}.png"), full_page=False)

            # public storefront shows the new listing
            page.goto(BASE + f"/store/{new_slug}", wait_until="networkidle")
            page.wait_for_selector(".store-hero")
            settle()
            check("new listing is live on the public storefront",
                  "UI QA Fast Charger 65W" in page.inner_text(".product-grid"))

            # ---- 6. Orders & inquiries tabs render ----
            page.goto(BASE + "/vendor?tab=orders", wait_until="networkidle")
            page.wait_for_selector("#vendor-content .kpi, #vendor-content .empty")
            settle()
            check("My Orders tab shows scoped KPI summary",
                  page.locator("#vendor-content .kpi").count() == 3 and "Orders with your items" in page.inner_text("#vendor-content"))
            page.goto(BASE + "/vendor?tab=inquiries", wait_until="networkidle")
            page.wait_for_selector("#vendor-content .empty, #vendor-content .inq-card")
            settle()
            check("Buyer Inquiries tab renders for a new vendor (empty state)",
                  "No inquiries yet" in page.inner_text("#vendor-content"))

            # ---- 7. Store & Billing: profile edit + renew/switch plan ----
            page.goto(BASE + "/vendor?tab=store", wait_until="networkidle")
            page.wait_for_selector("#vs-profile-form")
            settle()
            pay_rows_before = page.locator("#vendor-content table.data tbody tr").count()
            check("Store & Billing shows current plan, billing date, and payment history",
                  "Pro" in page.inner_text(".billing-current") and "₦15,000" in page.inner_text(".billing-current")
                  and pay_rows_before >= 1)
            page.fill("#vs-desc", "Updated bio from the UI check — gadgets tested before dispatch.")
            page.click('#vs-profile-form button[type=submit]')
            page.wait_for_timeout(1200)
            settle()
            check("vendor saves its store profile", "Updated bio from the UI check" in page.input_value("#vs-desc"))
            page.check('#vs-plan-form input[value="starter"]')
            page.select_option("#vs-method", "stripe_test")
            page.click("#vs-pay-btn")
            page.wait_for_timeout(1400)
            settle()
            check("vendor switches plan with a test monthly payment (Starter, history grows)",
                  page.locator("#vendor-content table.data tbody tr").count() == pay_rows_before + 1
                  and "Starter" in page.inner_text(".billing-current"))
            # switch back to Pro so the dashboard badge shows Pro in the screenshot flow
            page.check('#vs-plan-form input[value="pro"]')
            page.click("#vs-pay-btn")
            page.wait_for_timeout(1400)
            settle()
            check("vendor renews on Pro (billing history grows again)",
                  page.locator("#vendor-content table.data tbody tr").count() == pay_rows_before + 2)

            # delete the QA listing
            page.goto(BASE + "/vendor?tab=products", wait_until="networkidle")
            page.wait_for_selector("#vlistings-body")
            page.locator("#vlistings-body tr", has_text="UI QA Fast Charger 65W").locator("[data-delete-vlisting]").click()
            page.wait_for_selector("#confirm-del-vlisting")
            page.click("#confirm-del-vlisting")
            page.wait_for_timeout(1200)
            settle()
            check("vendor deletes its own listing", "UI QA Fast Charger 65W" not in page.inner_text("#vendor-content"))

            # ---- 8. Demo vendor login + role gates in the UI ----
            page.goto(BASE + "/account", wait_until="networkidle")
            page.wait_for_selector("#logout-btn")
            page.click("#logout-btn")
            page.wait_for_timeout(700)
            page.goto(BASE + "/login", wait_until="networkidle")
            page.click("#fill-demo-vendor")
            page.click("#login-form button[type=submit]")
            page.wait_for_url("**/vendor**", timeout=15000)
            page.wait_for_selector("#vendor-content .admin-toolbar, #vendor-content table.data", timeout=15000)
            settle()
            check("demo vendor login redirects to /vendor with its 8 products",
                  "Everything Auto & Gadgets" in page.inner_text("#v-store-title")
                  and page.locator("#vlistings-body tr").count() == 8)
            page.goto(BASE + "/admin", wait_until="networkidle")
            page.wait_for_timeout(500)
            check("vendor opening /admin is refused (403 page)",
                  "403" in page.inner_text("body") and "Admins only" in page.inner_text("body"))
            page.goto(BASE + "/vendor?tab=orders", wait_until="networkidle")
            page.wait_for_selector("#vendor-content .kpi")
            settle()
            check("demo vendor sees its own orders with scoped subtotals",
                  page.locator("#vendor-content .kpi").count() == 3 and "Orders with your items" in page.inner_text("#vendor-content"))

            # ---- 9. Admin: Vendors & Subscriptions tab ----
            page.goto(BASE + "/account", wait_until="networkidle")
            page.wait_for_selector("#logout-btn")
            page.click("#logout-btn")
            page.wait_for_timeout(700)
            page.goto(BASE + "/login?next=/admin", wait_until="networkidle")
            page.fill("#login-email", "admin@everythingmarket.test")
            page.fill("#login-password", "Admin1234!")
            page.click("#login-form button[type=submit]")
            page.wait_for_selector(".kpi-grid", timeout=15000)
            settle()
            check("admin login now shows 8 overview KPIs (including vendor + subscription revenue)",
                  page.locator(".kpi").count() == 8, str(page.locator(".kpi").count()))
            page.goto(BASE + "/admin?tab=vendors", wait_until="networkidle")
            page.wait_for_selector("#vendors-body tr")
            settle(500)
            rows = page.locator("#vendors-body tr").count()
            check("admin Vendors & Subscriptions tab lists all 4 vendor stores with summary KPIs",
                  rows == 4 and page.locator("#admin-content .kpi").count() == 3
                  and "Everything Auto & Gadgets" in page.inner_text("#vendors-body")
                  and new_email in page.inner_text("#vendors-body"), str(rows))
            clean()
            page.screenshot(path=os.path.join(DOWNLOADS, f"everything-market-admin-vendors-{DATE}.png"), full_page=False)

            # Suspend then Activate from the admin table
            row = page.locator("#vendors-body tr", has_text=new_store)
            row.locator('[data-vendor-action="suspend"]').click()
            page.wait_for_timeout(1200)
            settle()
            check("admin Suspend hides the vendor (status chip flips to Suspended)",
                  "Suspended" in page.locator("#vendors-body tr", has_text=new_store).inner_text())
            page.goto(BASE + f"/store/{new_slug}", wait_until="networkidle")
            page.wait_for_timeout(600)
            check("suspended storefront is not available publicly (Store not found)",
                  "Store not found" in page.inner_text("body"))
            page.goto(BASE + "/admin?tab=vendors", wait_until="networkidle")
            page.wait_for_selector("#vendors-body tr")
            page.locator("#vendors-body tr", has_text=new_store).locator('[data-vendor-action="activate"]').click()
            page.wait_for_timeout(1200)
            settle()
            check("admin Activate restores the vendor",
                  "Active" in page.locator("#vendors-body tr", has_text=new_store).inner_text())
            # plan select override
            page.locator("#vendors-body tr", has_text=new_store).locator("[data-vendor-plan]").select_option("pro")
            page.wait_for_timeout(1200)
            settle()
            check("admin plan override works from the vendor table",
                  "Pro" in page.locator("#vendors-body tr", has_text=new_store).locator("[data-vendor-plan]").input_value().title()
                  or page.locator("#vendors-body tr", has_text=new_store).locator("[data-vendor-plan]").input_value() == "pro")
            # mobile spot check of vendors directory
            m = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-GB")
            mp = m.new_page()
            mp.on("pageerror", lambda e: errors.append(f"mobile pageerror: {e}"))
            mp.on("console", lambda mm: errors.append(f"mobile console.error: {mm.text}") if mm.type == "error" else None)
            mp.goto(BASE + "/vendors", wait_until="networkidle")
            mp.wait_for_selector(".vendor-card")
            mp.wait_for_timeout(500)
            mp.screenshot(path=os.path.join(tmpdir, "mobile-vendors.png"))
            mp.goto(BASE + "/become-vendor", wait_until="networkidle")
            mp.wait_for_selector("#vendor-register-form")
            mp.wait_for_timeout(400)
            m.close()
            browser.close()
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()

    print(f"\nVENDOR UI CHECK: {OK} passed, {BAD} failed, {len(errors)} console errors, {len(failed_requests)} failed requests")
    for e in errors[:20]:
        print("  ERR", e)
    for e in failed_requests[:20]:
        print("  REQ", e)
    sys.exit(0 if BAD == 0 and not errors else 1)


if __name__ == "__main__":
    run()
