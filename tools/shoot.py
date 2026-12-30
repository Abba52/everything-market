"""Headless QA + screenshot pass for Everything Market.

Usage: python3 tools/shoot.py [base_url]
Requires Playwright + chromium-headless-shell (see README "Screenshots").
Saves the 5 deliverable screenshots to /workspace/downloads/ and QA shots to .run/shots/.
"""
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOWNLOADS = "/workspace/downloads"
QA_DIR = os.path.join(ROOT, ".run", "shots")
os.makedirs(QA_DIR, exist_ok=True)
os.makedirs(DOWNLOADS, exist_ok=True)

DATE = "2026-12-30"
errors = []
requests_failed = []


def settle(page, extra=350):
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(extra)


def clean(page):
    """Remove any toast so screenshots stay clean, then let layout settle."""
    page.evaluate("() => { const t = document.getElementById('toast-root'); if (t) t.innerHTML = ''; }")
    page.wait_for_timeout(180)


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="en-GB")
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: requests_failed.append(f"{r.method} {r.url} :: {r.failure}"))

        def shot(filename, qa=None, full=False):
            if filename:
                page.screenshot(path=os.path.join(DOWNLOADS, filename), full_page=full)
            if qa:
                page.screenshot(path=os.path.join(QA_DIR, qa), full_page=full)

        # 1. Home
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_selector(".hero h1")
        settle(page)
        shot(f"everything-market-home-{DATE}.png", qa="home.png")
        page.screenshot(path=os.path.join(QA_DIR, "home-full.png"), full_page=True)

        # 2. Cars department
        page.goto(BASE + "/department/cars", wait_until="networkidle")
        page.wait_for_selector(".dept-hero h1")
        settle(page)
        shot(f"everything-market-cars-{DATE}.png", qa="cars.png")

        # 3. Clothes & Shoes department
        page.goto(BASE + "/department/clothes-shoes", wait_until="networkidle")
        page.wait_for_selector(".dept-hero h1")
        settle(page)
        shot(f"everything-market-clothes-shoes-{DATE}.png", qa="clothes-shoes.png")

        # 4. Item detail — Camry (reserve deposit, specs, seller card)
        page.goto(BASE + "/item/toyota-camry-2019", wait_until="networkidle")
        page.wait_for_selector(".item-info h1")
        settle(page)
        clean(page)
        shot("", qa="item-camry.png")
        page.screenshot(path=os.path.join(QA_DIR, "item-camry-full.png"), full_page=True)

        # Contact seller modal (QA)
        page.click("[data-contact-seller]")
        page.wait_for_selector("#inquiry-form")
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(QA_DIR, "contact-modal.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)

        # Reserve the Camry with a deposit (adds a reservation-deposit cart line)
        page.click('[data-add-mode="deposit"]')
        page.wait_for_selector(".cart-layer.open")
        page.wait_for_timeout(450)
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)

        # 5. Log in as demo customer (prefills checkout + enables reviews)
        page.goto(BASE + "/login", wait_until="networkidle")
        page.click("#fill-demo")
        page.click("#login-form button[type=submit]")
        page.wait_for_timeout(1000)
        settle(page)

        # 6. Sneakers — choose size 42, add to cart → drawer (QA)
        page.goto(BASE + "/item/city-runner-sneakers", wait_until="networkidle")
        page.wait_for_selector(".item-info h1")
        page.click('[data-opt-group="Size"][data-opt-label="42"]')
        page.click('[data-add-mode="standard"]')
        page.wait_for_selector(".cart-layer.open")
        page.wait_for_timeout(500)
        page.screenshot(path=os.path.join(QA_DIR, "cart-drawer.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)

        # Persisted review as demo customer
        page.fill('#review-form textarea[name="body"]', "True to size and very light — arrived in two days, seller checked in before dispatch.")
        page.fill('#review-form input[name="title"]', "Comfortable out of the box")
        page.click('#review-form button[type="submit"]')
        page.wait_for_timeout(1100)

        # 7. Checkout — 2 cart lines, WELCOME10 applied, prefilled demo customer
        page.goto(BASE + "/checkout", wait_until="networkidle")
        page.wait_for_selector("#checkout-form")
        settle(page)
        page.fill("#promo-input", "WELCOME10")
        page.click('#promo-form button[type="submit"]')
        page.wait_for_timeout(900)
        settle(page)
        page.fill("#co-address", "12 Admiralty Way")
        page.fill("#co-city", "Lekki")
        page.fill("#co-state", "Lagos")
        page.fill("#co-phone", "+234 803 555 0101")
        page.locator("#co-phone").blur()
        clean(page)
        shot("", qa="checkout.png")
        page.screenshot(path=os.path.join(QA_DIR, "checkout-full.png"), full_page=True)

        # Place the test order → confirmation
        page.click("#place-order-btn")
        page.wait_for_selector(".confirm .tracking-code", timeout=15000)
        page.wait_for_timeout(500)
        clean(page)
        page.screenshot(path=os.path.join(QA_DIR, "confirmation.png"))
        tracking = page.inner_text(".confirm .tracking-code").strip()
        print("order placed:", tracking)

        # 8. Track page
        page.click(".confirm-actions a.btn-primary")
        page.wait_for_selector(".timeline", timeout=10000)
        settle(page)
        clean(page)
        page.screenshot(path=os.path.join(QA_DIR, "track.png"))

        # Demo (pre-seeded, shipped) order track view for QA
        page.goto(BASE + "/track?code=EM-10011&email=demo@everythingmarket.test", wait_until="networkidle")
        page.wait_for_selector(".timeline")
        page.wait_for_timeout(400)
        clean(page)
        page.screenshot(path=os.path.join(QA_DIR, "track-demo-shipped.png"))

        # 9. Account page (orders + inquiries)
        page.goto(BASE + "/account", wait_until="networkidle")
        page.wait_for_timeout(600)
        clean(page)
        page.screenshot(path=os.path.join(QA_DIR, "account.png"))
        page.screenshot(path=os.path.join(QA_DIR, "account-full.png"), full_page=True)

        # 10. Admin — logout demo, login admin
        page.click("#logout-btn")
        page.wait_for_timeout(800)
        page.goto(BASE + "/login?next=/admin", wait_until="networkidle")
        page.fill("#login-email", "admin@everythingmarket.test")
        page.fill("#login-password", "Admin1234!")
        page.click("#login-form button[type=submit]")
        page.wait_for_selector(".kpi-grid", timeout=15000)
        settle(page, 500)
        clean(page)
        page.screenshot(path=os.path.join(DOWNLOADS, f"everything-market-admin-{DATE}.png"))
        page.screenshot(path=os.path.join(QA_DIR, "admin-overview-full.png"), full_page=True)

        # QA: admin tabs
        for tab, sel in (("departments", "#add-dept-btn"), ("listings", "#add-listing-btn"),
                         ("orders", "[data-order-status]"), ("inquiries", ".inq-card")):
            page.goto(BASE + f"/admin?tab={tab}", wait_until="networkidle")
            page.wait_for_selector(sel)
            page.wait_for_timeout(400)
            clean(page)
            page.screenshot(path=os.path.join(QA_DIR, f"admin-{tab}.png"))

        # mobile spot-check (QA only)
        m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, locale="en-GB")
        mp = m.new_page()
        mp.goto(BASE + "/", wait_until="networkidle")
        mp.wait_for_timeout(600)
        mp.screenshot(path=os.path.join(QA_DIR, "mobile-home.png"))
        mp.goto(BASE + "/department/cars", wait_until="networkidle")
        mp.wait_for_timeout(600)
        mp.screenshot(path=os.path.join(QA_DIR, "mobile-cars.png"))
        mp.goto(BASE + "/item/city-runner-sneakers", wait_until="networkidle")
        mp.wait_for_timeout(600)
        mp.screenshot(path=os.path.join(QA_DIR, "mobile-item.png"), full_page=False)
        m.close()

        browser.close()

    # ---- composite: item detail + checkout stacked into one image ----
    item_path = os.path.join(QA_DIR, "item-camry.png")
    checkout_path = os.path.join(QA_DIR, "checkout.png")
    if os.path.exists(item_path) and os.path.exists(checkout_path):
        a = Image.open(item_path).convert("RGB")
        b = Image.open(checkout_path).convert("RGB")
        gap = 14
        canvas = Image.new("RGB", (max(a.width, b.width), a.height + gap + b.height), (11, 18, 32))
        canvas.paste(a, (0, 0))
        canvas.paste(b, (0, a.height + gap))
        out = os.path.join(DOWNLOADS, f"everything-market-item-checkout-{DATE}.png")
        canvas.save(out, "PNG", optimize=True)
        print("composite saved:", out)

    print("errors:", len(errors))
    for e in errors[:20]:
        print("  ", e)
    print("failed requests:", len(requests_failed))
    for e in requests_failed[:20]:
        print("  ", e)


if __name__ == "__main__":
    run()
