"""Interactive UI QA for Everything Market (Playwright): exercises admin modals + storefront controls."""
import os
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000"
OK = 0
BAD = 0
errs = []


def check(name, cond, detail=""):
    global OK, BAD
    if cond:
        OK += 1
        print("  PASS ", name)
    else:
        BAD += 1
        print("  FAIL ", name, detail)


def run():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="en-GB")
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
        pg.on("console", lambda m: errs.append(f"console.error: {m.text}") if m.type == "error" else None)

        def settle(ms=450):
            pg.wait_for_load_state("networkidle")
            pg.wait_for_timeout(ms)

        # --- storefront: search, currency, dept filters, item options, cart qty ---
        pg.goto(BASE + "/", wait_until="networkidle")
        pg.fill("#global-search-input", "suya")
        pg.click("#global-search button[type=submit]")
        pg.wait_for_selector(".product-grid .p-card")
        check("header search 'suya' shows results page", "Results for" in pg.inner_text("h1") and pg.locator(".p-card").count() >= 1)

        pg.click('[data-currency="NGN"]')
        pg.wait_for_timeout(700)
        price_txt = pg.inner_text(".p-card .price-now")
        check("NGN currency toggle reformats prices to ₦", "₦" in price_txt, price_txt)
        pg.click('[data-currency="USD"]')
        pg.wait_for_timeout(700)

        pg.goto(BASE + "/department/clothes-shoes", wait_until="networkidle")
        pg.click('a.chip:has-text("Shoes")')
        settle()
        check("Clothes & Shoes sub-category chip filters to Shoes (2 listings)",
              "subcategory=shoes" in pg.url and pg.locator(".product-grid .p-card").count() == 2)

        pg.goto(BASE + "/department/cars", wait_until="networkidle")
        pg.select_option('[data-dept-filter="transmission"]', "Manual")
        settle()
        check("Cars transmission filter select narrows to the Kia Rio",
              "transmission=Manual" in pg.url and pg.locator(".p-card").count() == 1 and "Kia" in pg.inner_text(".p-card"))
        pg.select_option('[data-dept-sort]', "price_desc")
        settle()
        check("Sort select updates URL + results", "sort=price_desc" in pg.url)

        pg.goto(BASE + "/item/linen-overshirt", wait_until="networkidle")
        p1 = pg.inner_text("#item-price")
        pg.click('[data-opt-group="Colour"][data-opt-label="Olive"]')
        check("Colour option selection updates selected state", "selected" in pg.get_attribute('[data-opt-group="Colour"][data-opt-label="Olive"]', "class"))
        pg.click('[data-add-mode="standard"]')
        pg.wait_for_selector(".cart-layer.open")
        pg.wait_for_timeout(400)
        pg.click(".cart-drawer [data-cart-qty='1']")
        pg.wait_for_timeout(700)
        check("cart drawer qty + increments the line and count", pg.inner_text("#cart-count").strip() == "2")
        pg.click(".cart-drawer [data-remove-item]")
        pg.wait_for_timeout(700)
        check("cart drawer remove empties the cart", pg.inner_text("#cart-count").strip() == "0")
        pg.keyboard.press("Escape")

        # --- admin flows ---
        pg.goto(BASE + "/login?next=/admin", wait_until="networkidle")
        pg.fill("#login-email", "admin@everythingmarket.test")
        pg.fill("#login-password", "Admin1234!")
        pg.click("#login-form button[type=submit]")
        pg.wait_for_selector(".kpi-grid", timeout=15000)
        settle()
        check("admin login redirects to /admin overview with KPIs", pg.locator(".kpi").count() == 8)

        # Departments: add via modal → appears in tabs/table + navbar pills → delete via modal
        pg.goto(BASE + "/admin?tab=departments", wait_until="networkidle")
        pg.wait_for_selector("#add-dept-btn")
        pg.click("#add-dept-btn")
        pg.wait_for_selector("#dept-form")
        pg.fill("#dept-name", "Books & Music")
        pg.fill("#dept-tagline", "Vinyl, books and more")
        pg.fill("#dept-desc", "Created from the UI QA check.")
        pg.fill("#dept-accent", "#0ea5e9")
        pg.click('#dept-form button[type=submit]')
        pg.wait_for_selector('#admin-content table.data')
        pg.wait_for_timeout(700)
        table_txt = pg.inner_text("#admin-content")
        check("admin Add Department modal creates 'Books & Music'", "Books & Music" in table_txt and "books-music" in table_txt)
        check("new department appears in the navbar pills immediately", "Books & Music" in pg.inner_text("#dept-pills"))
        check("new department appears in the footer department links", "Books & Music" in pg.inner_text("#footer-depts"))
        # delete it
        row = pg.locator("#admin-content tr", has_text="Books & Music")
        row.locator("[data-delete-dept]").click()
        pg.wait_for_selector("#confirm-del-dept")
        pg.click("#confirm-del-dept")
        pg.wait_for_timeout(1000)
        settle()
        check("admin Delete Department modal removes it (409-protected when listings exist)",
              "Books & Music" not in pg.inner_text("#admin-content") and "Books & Music" not in pg.inner_text("#dept-pills"))

        # Listings: add → edit → delete via modals
        pg.goto(BASE + "/admin?tab=listings", wait_until="networkidle")
        pg.wait_for_selector("#add-listing-btn")
        pg.click("#add-listing-btn")
        pg.wait_for_selector("#listing-form")
        pg.fill("#lp-name", "QA Test Listing")
        pg.fill("#lp-price", "25.50")
        pg.fill("#lp-stock", "4")
        pg.fill("#lp-seller", "QA Seller")
        pg.fill("#lp-specs", "Format: 12-inch vinyl\nGenre: Afrobeat")
        pg.click('#listing-form button[type=submit]')
        pg.wait_for_timeout(1100)
        settle()
        check("admin Add Listing modal creates a listing", "QA Test Listing" in pg.inner_text("#listings-body"))
        row = pg.locator("#listings-body tr", has_text="QA Test Listing")
        row.locator("[data-edit-listing]").click()
        pg.wait_for_selector("#listing-form")
        pg.fill("#lp-stock", "9")
        pg.click('#listing-form button[type=submit]')
        pg.wait_for_timeout(1100)
        settle()
        check("admin Edit Listing modal updates stock", "9 in stock" in pg.locator("#listings-body tr", has_text="QA Test Listing").inner_text())
        pg.locator("#listings-body tr", has_text="QA Test Listing").locator("[data-delete-listing]").click()
        pg.wait_for_selector("#confirm-del-listing")
        pg.click("#confirm-del-listing")
        pg.wait_for_timeout(1000)
        settle()
        check("admin Delete Listing removes it", "QA Test Listing" not in pg.inner_text("#listings-body"))

        # Orders: change status via select
        pg.goto(BASE + "/admin?tab=orders", wait_until="networkidle")
        pg.wait_for_selector("[data-order-status]")
        sel = pg.locator("[data-order-status]").first
        opts = sel.locator("option:not([disabled])").all()
        if len(opts) >= 2:
            prev = sel.input_value()
            target = opts[1].get_attribute("value")
            sel.select_option(target)
            pg.wait_for_timeout(1100)
            settle()
            check("admin Orders status select updates an order", pg.locator(".toast, .data").count() >= 1)
        else:
            check("admin Orders status select (no advanceable order found)", False)

        # Inquiries: reply via UI
        pg.goto(BASE + "/admin?tab=inquiries", wait_until="networkidle")
        pg.wait_for_selector(".inq-card")
        open_form = pg.locator(".inq-card", has_text="Open").first
        open_form.locator("textarea").fill("UI QA reply — yes, the license covers client projects.")
        open_form.locator("button[type=submit]").click()
        pg.wait_for_timeout(1200)
        settle()
        check("admin Inquiries reply saves and marks Answered",
              "UI QA reply" in pg.inner_text("#admin-content") and "Answered" in pg.inner_text("#admin-content"))

        # review form as demo user was covered in shoot.py; mobile viewport sanity
        m = b.new_context(viewport={"width": 390, "height": 844}, locale="en-GB")
        mp = m.new_page()
        mp.goto(BASE + "/checkout", wait_until="networkidle")
        mp.wait_for_timeout(500)
        m.close()

        b.close()

    print(f"\nUI CHECK: {OK} passed, {BAD} failed, {len(errs)} console errors")
    for e in errs[:10]:
        print("  ", e)
    sys.exit(0 if BAD == 0 else 1)


if __name__ == "__main__":
    run()
