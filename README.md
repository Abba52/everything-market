# Everything Market — flagship full-stack e-commerce demo

**Everything. One Market.** A production-style, zero-bloat e-commerce web application built for Abba's portfolio:
**Python 3 + Flask + SQLite + vanilla-JS SPA + locally generated Pillow artwork** — no build step, no paid services, no external image or font URLs.

> **DEMO STORE · Test payments only.** Paystack and Stripe checkouts are *simulated*. No card details are ever collected and no real money moves. Every order, payment and status update is stored in a local SQLite database for demonstration.

![home](docs/screenshot-home.png)

## Quick start (one command)

```bash
cd ecommerce-app
python3 -m pip install -r requirements.txt   # Flask, Pillow, numpy (only needed to re-generate artwork)
python3 app.py                               # boots on http://127.0.0.1:5000, auto-creates & seeds everything_market.db
```

- First boot creates `everything_market.db` and seeds **6 departments, 24 listings, 12 demo orders, reviews, inquiries, 3 demo vendor stores and demo accounts**.
- `python3 app.py --reset` wipes and re-seeds the database.
- Environment variables: `HOST` (default `127.0.0.1`), `PORT` (default `5000`), `EVERYTHING_MARKET_DB` (DB path), `SECRET_KEY` (session signing key — auto-generated into `data/secret_key` if unset), `COOKIE_SECURE=1` (HTTPS-only cookie for production).

### Seeded demo accounts (documented demo logins — demo only)

| Role | Email | Password | What you can do |
|---|---|---|---|
| Customer | `demo@everythingmarket.test` | `Demo1234!` | Order history, reviews, **My Seller Inquiries**, track the seeded demo order `EM-10011` |
| Vendor | `vendor@everythingmarket.test` | `Vendor1234!` | `/vendor` — own storefront **Everything Auto & Gadgets** (`/store/everything-auto-gadgets`, Pro plan): My Products CRUD, My Orders (own line items only), Buyer Inquiries, Store & Billing (test monthly payments). **No admin access** |
| Admin | `admin@everythingmarket.test` | `Admin1234!` | `/admin` — KPIs + SVG revenue-by-department chart, Departments CRUD, Listings CRUD, Orders status manager, Seller Inquiries inbox/replies, **Vendors & Subscriptions** (suspend / activate / plan override) |

Seeded vendor stores: **Everything Auto & Gadgets** (`/store/everything-auto-gadgets`, Pro — cars + gadgets), **Lagos Style & Pantry** (`/store/lagos-style-pantry`, Pro — food + clothes + home), **Everything Digital Studio** (`/store/everything-digital-studio`, Starter — digital kits). Monthly plans (DEMO test payments only): **Starter ₦5,000 / $4 per month (up to 10 listings)** and **Pro ₦15,000 / $12 per month (unlimited listings)**.

Promo codes: **`WELCOME10`** (10% off), `SAVE15` (15% off orders over $150).

Demo order for `/track`: code **`EM-10011`** + email **`demo@everythingmarket.test`** (status: Shipped, 3-step timeline).

## What's inside

| # | Feature | Where |
|---|---|---|
| 1 | **Storefront**: hero, 6 clickable department cards, trending grid, trust strip, global live search, USD / ₦ currency toggle, department pills | `/` |
| 2 | **Dynamic departments** — table-driven, admin can add / edit / delete departments at any time; they appear immediately in the navbar, homepage, footer, filters and admin | `/admin?tab=departments` |
| 3 | **Dedicated department pages** with department-specific sub-filters, sort (Featured / Price Low–High / Price High–Low / Top Rated / Newest) and scoped search: **Cars** (transmission, fuel, condition, year), **Food** (dietary tags), **Clothes & Shoes** (All / Clothing / Shoes), **Gadgets**, **Home & Living**, **Digital** | `/department/<slug>` |
| 4 | **Listing detail**: large artwork, spec chips + full specs table, stock badge, variant selectors (size / colour / portion / case), price deltas, **Add to Cart** or **Reserve deposit / Buy in full** for cars, **Contact Seller** modal (saved to SQLite → admin inbox), customer reviews (logged-in users post/update real persisted reviews) | `/item/<slug>` |
| 5 | **Cart slide-over drawer + checkout**: qty updates, remove, free-shipping progress, promo codes, VAT 7.5%, standard/express delivery (digital orders ship free), **Test-mode payment selector** (Paystack (Test) / Stripe Card (Test)) with a **DEMO STORE · TEST PAYMENTS ONLY** ribbon, transactional order + order-items creation, stock decrement, `EM-100XX` tracking code | drawer + `/checkout` |
| 6 | **Order tracking**: tracking code + email → live 4-step timeline (Placed → Packed → Shipped → Delivered) fed by admin updates | `/track` |
| 7 | **Auth & account**: Werkzeug password hashing, `HttpOnly` + `SameSite=Lax` session cookies, customer Order History + **My Seller Inquiries** (shows admin/seller replies) | `/login`, `/register`, `/account` |
| 8 | **Admin dashboard** (role-gated, 401/403 otherwise): KPI cards (Revenue, Orders, Active Listings, Departments, Open Seller Inquiries, Low Stock, Vendor Stores, Subscription Revenue), inline **SVG Revenue by department chart**, Order pipeline + Low-stock alerts, **Departments CRUD**, **Listings CRUD** (specs as `Key: Value` lines), **Orders Manager** (forward-only status flow, live event timeline), **Seller Inquiries inbox** with replies, **Vendors & Subscriptions** (plan override, Suspend / Activate, subscription revenue summary) | `/admin` |
| 9 | **Multi-vendor marketplace**: public **Vendors directory** (`/vendors`) and per-vendor **storefronts** (`/store/<slug>`), clickable “Sold by {store}” on product cards + detail pages, **Become a vendor** signup with Starter/Pro plan choice and simulated monthly checkout (`/become-vendor`), strictly scoped **Vendor Dashboard** (`/vendor`: My Products, My Orders, Buyer Inquiries, Store & Billing). Vendor accounts never see or reach `/admin` (403) and cannot touch other vendors' listings (403) | `/vendors`, `/store/<slug>`, `/become-vendor`, `/vendor` |

Everything is wired to the REST API and persisted in SQLite.

## Tech stack & architecture

- **Backend**: Python 3.12 · Flask 3 · `sqlite3` (WAL, foreign keys, parameterised SQL everywhere) · Werkzeug security (`scrypt` password hashes)
- **Frontend**: zero-build ES-module SPA (vanilla JS + History-API router) served from Flask; hand-written design system in CSS with self-hosted fonts (`static/fonts/`) — no CDNs, no broken external URLs
- **Artwork**: all 24 product images, 7 department banners and the placeholder are generated locally by `art.py` (Pillow + numpy): tinted studio backdrops, vector-style product illustrations, soft shadows. Re-run with `python3 art.py`.

```
ecommerce-app/
├── app.py                  # Flask app: REST API, admin gates (401/403), SPA hosting, WSGI entry `application`
├── db.py                   # SQLite connection helper + full schema (departments, products, reviews, carts, orders, inquiries…)
├── seed.py                 # Seed data: 6 departments, 24 listings, demo accounts, demo orders, inquiries
├── art.py                  # Local Pillow/numpy artwork generator → static/img/
├── requirements.txt
├── Procfile                # gunicorn app:application (for Render/Railway/Fly.io)
├── static/
│   ├── index.html          # App shell
│   ├── favicon.svg
│   ├── css/styles.css      # Design tokens + responsive layout
│   ├── fonts/              # Self-hosted EM Sans / EM Serif (Liberation Sans / FreeSerif)
│   ├── img/products/       # 24 product PNGs + placeholder (generated by art.py)
│   ├── img/departments/    # 6 department banners + default fallback
│   └── js/
│       ├── api.js          # REST client
│       ├── store.js        # Client state, USD/₦ formatting
│       ├── router.js       # History-API router
│       ├── ui.js           # Icons, header/footer, cart drawer, modal, toasts, cards
│       ├── pages.js        # Home, department, item, checkout, track, auth, account, 404
│       ├── admin.js        # Admin dashboard tabs (overview, departments, listings, orders, inquiries, vendors)
│       ├── vendor.js       # Vendors directory, storefront, become-vendor signup, vendor dashboard
│       └── main.js         # Boot + global event delegation
├── tests/smoke_test.py     # End-to-end smoke test (stdlib only, 139 checks)
├── tools/shoot.py          # Headless Playwright QA + screenshot pass
├── tools/vendor_ui_check.py# Playwright QA for the multi-vendor flows + vendor screenshots
└── everything_market.db    # Created on first boot (git-ignored)
```

### Database schema (SQLite)

`users` (roles: `customer` (buyer, default), `vendor`, `admin`) · `departments` · `vendor_stores` (store name, unique slug, bio, contact, plan `starter`/`pro`, monthly fee NGN/USD, subscription status `active`/`trial`/`past_due`/`suspended`, next billing date) · `subscription_payments` (test-mode monthly payments: plan, amounts, method `paystack_test`/`stripe_test`, unique `SUB-TEST-…` reference, period, status) · `products` (with `vendor_id`, `attrs_json`, `options_json`, `subcategory`, `deposit_cents`, `active`) · `reviews` · `carts` · `cart_items` (variant choices, `mode`: standard/deposit) · `promo_codes` · `orders` · `order_items` (snapshot of name/variant/price, department + `vendor_id` attribution) · `order_events` (timeline) · `seller_inquiries` (with `vendor_id`) · `inquiry_replies`.

Existing databases are migrated automatically on boot (`db.migrate`): the `users.role` CHECK is widened to allow `vendor`, `vendor_id` columns are added and indexed, and `seed.seed_vendors` backfills the demo stores, product attribution, order-item/inquiry attribution and seeded subscription payments (idempotent).

Product attributes are JSON (`attrs_json`) so admins can attach any department-specific specs (year, mileage, transmission, fuel, condition, location, storage, RAM, warranty, prep time, dietary tags, material…), while option groups (`options_json`) define variants with optional price deltas and colour swatches.

## API reference

All endpoints return JSON. Mutating calls require `Content-Type: application/json` (CSRF-safe with `SameSite=Lax` cookies). Errors are `{"error": "..."}` with proper status codes.

### Public

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/config` | Store config: NGN rate, shipping fees, VAT rate, free-shipping threshold, demo flag |
| GET | `/api/departments` | All departments with active listing counts |
| GET | `/api/departments/<slug>` | Department + facets (subcategories, tags, scalar facets) |
| GET | `/api/products` | List/search/filter: `department, q, subcategory, tag, transmission, fuel, condition, year, year_min, min_price, max_price, featured, in_stock, sort (featured\|price_asc\|price_desc\|rating\|newest), limit, offset` |
| GET | `/api/products/<slug>` | Listing + reviews + related listings |
| GET | `/api/cart?delivery=standard\|express` | Current cart with totals (promo, shipping, VAT) |
| POST | `/api/cart/items` | Add item `{product_id, choices:[{group,label}], mode:"standard"\|"deposit", quantity}` |
| PATCH | `/api/cart/items/<id>` | Update quantity `{quantity}` |
| DELETE | `/api/cart/items/<id>` | Remove item |
| POST | `/api/cart/promo` | Apply promo `{code}` |
| DELETE | `/api/cart/promo` | Remove promo |
| POST | `/api/inquiries` | Contact Seller `{product_id, name, email, message}` |
| POST | `/api/checkout` | Create order `{name, email, phone, address, city, state, country, delivery_method, payment_method}` → `{order}` with `tracking_code` |
| GET | `/api/orders/track?code=&email=` | Order + timeline events |
| POST | `/api/auth/register` | `{name, email, password}` → session cookie (buyer / `customer`) |
| POST | `/api/auth/register-vendor` | `{name, email, password, store_name, slug?, description, phone, location, plan: starter\|pro, payment_method}` → creates the vendor user (role `vendor`), `vendor_stores` row, records the first **test-mode** monthly payment and signs in |
| POST | `/api/auth/login` | `{email, password}` → session cookie |
| POST | `/api/auth/logout` | Clear session |
| GET | `/api/auth/me` | Current user or `null` (vendors include their store summary + plan) |
| GET | `/api/vendors` | Public directory of non-suspended vendor stores with active product counts + the two monthly plans |
| GET | `/api/vendors/<slug>` | Public storefront: store info + that store's active listings (404 when missing or suspended) |

### Customer (session required)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/products/<slug>/reviews` | Create/update own review `{rating 1–5, title, body}` |
| GET | `/api/account/orders` | Order history for the signed-in user (matches user id or email) |
| GET | `/api/account/inquiries` | My Seller Inquiries with replies |

### Vendor (`role = vendor` only; 401 unauthenticated / 403 buyer or admin) — always scoped to the signed-in vendor's own store

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/vendor/store` | Own store + dashboard stats (products, orders, units, revenue, inquiries) + plans |
| PUT | `/api/vendor/store` | Update own store name, bio, phone, location |
| GET | `/api/vendor/products` | Own listings (all, including hidden) + plan usage `{count, limit}` |
| POST | `/api/vendor/products` | Create listing in own store (Starter capped at 10 listings → 403 with upgrade hint; never featured) |
| PUT | `/api/vendor/products/<id>` | Update own listing — **403 for another vendor's listing** |
| DELETE | `/api/vendor/products/<id>` | Delete own listing — **403 for another vendor's listing** |
| GET | `/api/vendor/assets` | Local preset artwork list for the vendor artwork picker |
| GET | `/api/vendor/orders` | Orders containing own line items only, each with `items`, `vendor_subtotal_cents`, `vendor_units` + summary |
| GET | `/api/vendor/inquiries` | Buyer inquiries sent to own listings only |
| POST | `/api/vendor/inquiries/<id>/replies` | Reply to own inquiry (`answered`, visible in buyer's account) — 403 for another vendor's inquiry |
| GET | `/api/vendor/subscription` | Current plan, next billing date, plan catalogue, usage, payment history |
| POST | `/api/vendor/subscription/pay` | Simulate a monthly **test** payment / switch plan `{plan?, method?}` → records `subscription_payments` row, moves next billing +30 days (403 while suspended) |

### Admin (`role = admin`; 401 unauthenticated / 403 non-admin)

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/admin/stats` | KPIs, revenue by department, status counts, recent orders, low-stock products |
| GET | `/api/admin/products` | All listings (including hidden) |
| POST | `/api/admin/products` | Create listing |
| PUT | `/api/admin/products/<id>` | Update listing (price, stock, specs, artwork, active…) |
| DELETE | `/api/admin/products/<id>` | Delete listing |
| GET | `/api/admin/assets` | Local artwork list for the artwork picker |
| POST | `/api/admin/departments` | Create department `{name, slug?, tagline, description, icon, accent, sort_order}` |
| PUT | `/api/admin/departments/<id>` | Update department |
| DELETE | `/api/admin/departments/<id>` | Delete department (409 if it still has listings) |
| GET | `/api/admin/orders` | All orders with items and events |
| PATCH | `/api/admin/orders/<id>/status` | Advance status `{status: placed\|packed\|shipped\|delivered}` (forward-only) |
| GET | `/api/admin/inquiries` | Seller inquiries inbox |
| POST | `/api/admin/inquiries/<id>/replies` | Save seller reply `{body}` → inquiry becomes `answered`, visible in buyer's `/account` |
| GET | `/api/admin/vendors` | All vendor stores with owner, plan, status, billing date, product/order counts, own-item revenue, paid subscription totals + revenue summary |
| PUT | `/api/admin/vendors/<id>` | `{action: suspend\|activate, plan?, subscription_status?, next_billing_date?}` — suspended stores and their products are hidden from public browsing and buying |

Server-rendered gates: `GET /admin` returns **401** when signed out and **403** for non-admin accounts (vendors included); `GET /vendor` returns **401** when signed out and **403** for buyers/admins; on success each returns the SPA shell. Every `/api/admin/*` call from a vendor is **403** and every `/api/vendor/*` call from a buyer or admin is **403**.

## Security notes

- **Parameterised SQL** everywhere (no string-built queries; LIKE wildcards escaped; JSON paths from a fixed whitelist).
- **Passwords**: hashed with Werkzeug (`scrypt` by default), verified with constant-time comparison.
- **Sessions**: signed Flask cookie, `HttpOnly`, `SameSite=Lax`, `Secure` when `COOKIE_SECURE=1`; secret key from `SECRET_KEY` env or a random 256-bit key persisted to `data/secret_key` (never committed).
- **CSRF**: mutating API endpoints accept JSON only (non-JSON returns 415) + `SameSite=Lax` cookies.
- **Server-side validation** on every write (types, ranges, lengths, emails, hex colours, slugs, stock availability, forward-only order status, deposit requires `deposit_cents`, option choices validated against the product).
- **Transactional checkout**: `BEGIN IMMEDIATE` → stock check → guarded `UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?` → order + items + event → clear cart → `COMMIT`, rollback on any failure.
- Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), no-store on API responses, 1 MB body cap.
- **Test payments only** — no payment SDK, no card fields, no external calls; orders and vendor subscription payments are labelled simulated in UI and receipt.
- **Vendor isolation** — every `/api/vendor/*` route requires `role == 'vendor'`, resolves the store from the session (`vendor_stores.user_id = g.user.id`), and filters products, order line items, inquiries and billing by that store id. Cross-vendor product edits/deletes and inquiry replies return **403**. Suspended vendor stores/products disappear from public browsing/search and cannot be bought.
- Production TODOs (intentionally out of scope): rate limiting on login/register, email verification, real payment gateway integration, HTTPS termination, backups.

## Tests

```bash
# 139-check end-to-end smoke test (boots the real server against a temp SQLite DB, restarts it mid-test)
python3 tests/smoke_test.py
```

Covers everything below, plus the multi-vendor marketplace: seeded stores / public directory / storefronts, product “Sold by” attribution, vendor signup + first test monthly payment (₦5,000/$4 Starter or ₦15,000/$12 Pro), duplicate email/slug rejection (409), vendor store edit, vendor product CRUD, **403 when a vendor calls any `/api/admin/*` route**, **403 when a vendor edits/deletes another vendor's product**, buyer checkout of a new vendor's listing → **the order appears in that vendor's orders with only its own line items + subtotal and NOT in another vendor's**, inquiry isolation + replies, Starter 10-listing cap → upgrade to Pro via test payment, admin vendor list/summary/plan override/suspend/activate, and suspended stores/products hidden publicly (404).

Covers: clean boot + seed (6 departments / 24 listings / local images on disk), list/search/facet/subcategory/sort/price filters, SQL-injection-style inputs, register/login/logout/duplicate/415 CSRF guard, hashed password storage, persisted reviews (create + update), Contact Seller inquiry + admin reply visible to buyer, promo `WELCOME10` + totals (VAT, shipping), checkout → order + tracking code + stock decrement + cart cleared, `/api/orders/track` (+404 on wrong email, seeded `EM-10011` timeline), admin order status update **persisting across a server restart**, forward-only status rule, `/admin` + `/api/admin/*` returning 401/403 for guests/customers, **admin creating a brand-new department** that immediately appears in the public API, listing CRUD inside it, 409 delete-protection, and cleanup back to 6 departments.

### Screenshots (headless Chromium via Playwright)

Deliverable screenshots are saved in `/workspace/downloads/` (generated on 2026-12-30):

- `everything-market-home-2026-12-30.png` — storefront hero + department pills
- `everything-market-cars-2026-12-30.png` — Cars department with transmission/fuel/condition/year filters
- `everything-market-clothes-shoes-2026-12-30.png` — Clothes & Shoes with All / Clothing / Shoes sub-filter chips
- `everything-market-item-checkout-2026-12-30.png` — listing detail (reserve deposit + Contact Seller) stacked above checkout (WELCOME10, test-mode payments)
- `everything-market-admin-2026-12-30.png` — admin overview: KPIs, order pipeline, SVG Revenue by department chart
- `everything-market-vendors-directory-2026-12-30.png` — public Vendors directory with the 3 seeded stores + monthly plans
- `everything-market-vendor-storefront-2026-12-30.png` — vendor storefront (`/store/everything-auto-gadgets`) with its own listings
- `everything-market-become-vendor-2026-12-30.png` — vendor signup with Starter/Pro plans and test monthly checkout
- `everything-market-vendor-dashboard-2026-12-30.png` — vendor dashboard (My Products / My Orders / Buyer Inquiries / Store & Billing)
- `everything-market-admin-vendors-2026-12-30.png` — admin Vendors & Subscriptions tab

The `tools/shoot.py` script drives the whole UI flow (login, variant selection, cart drawer, review, promo, checkout, tracking, admin tabs, mobile spot-checks) and also asserts zero console errors. `tools/vendor_ui_check.py` does the same for the vendor flows. Both need Playwright + Chromium (`pip install playwright && python3 -m playwright install chromium-headless-shell` — not required to run the app).

### Render free-tier caveat

The live demo runs on Render's free web service with an **ephemeral SQLite file**: every restart or redeploy resets the database to the seed (so new vendor signups, listings, orders and test subscription payments added on the live site disappear on the next deploy). A real marketplace would need a managed Postgres database and real Paystack Subscriptions / Stripe Billing instead of the test-mode payments here.

## Free deploy checklist (Render / Railway / Fly.io + custom `.com`)

The app is a single stateless Flask process with one SQLite file. `Procfile` is ready: `web: gunicorn app:application` (add `gunicorn` to your host's build command or `requirements.txt`).

**Common settings**

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements.txt && pip install gunicorn` |
| Start command | `gunicorn app:application --bind 0.0.0.0:$PORT --workers 1 --threads 4` (1 worker keeps SQLite writes simple) |
| Env vars | `SECRET_KEY=<long random hex>` · `HOST=0.0.0.0` · `COOKIE_SECURE=1` · `EVERYTHING_MARKET_DB=/data/everything_market.db` |
| Persistent disk | Mount a volume at `/data` (1 GB is plenty) and point `EVERYTHING_MARKET_DB` at it — otherwise the DB resets on each deploy |
| Health check | `GET /api/config` → 200 |

**Render (free/Starter)**: New → Web Service → connect the repo → runtime Python 3 → settings above → add a Disk at `/data` → Deploy. Free instances sleep after inactivity; the disk keeps the DB.

**Railway**: New Project → Deploy from repo → add a Volume at `/data` → set env vars → generate domain.

**Fly.io**: `fly launch --no-deploy` (it reads the `Procfile`; or set `[processes] app = "gunicorn app:application --bind 0.0.0.0:8080"`) → `fly volumes create em_data --size 1` → add `[[mounts]] source="em_data" destination="/data"` and env vars in `fly.toml` → `fly deploy`.

**Custom `.com` domain**: buy/register the domain (Namecheap/Cloudflare/Porkbun) → in the host's dashboard add the custom domain (e.g. `shop.yourbrand.com`) → add the DNS record the host shows (`CNAME` to the host target, or `ALIAS`/`A` apex record for the root domain) → wait for DNS + auto-TLS certificate (Let's Encrypt) → set `COOKIE_SECURE=1` → verify `https://yourdomain.com`, `/admin`, and a test checkout end-to-end.

**Before sharing publicly**: replace the demo passwords/accounts, add rate limiting, keep the "DEMO STORE · Test payments only" notices until a real payment gateway is integrated.

## Troubleshooting

- **Port already in use** — `PORT=5001 python3 app.py`.
- **Start fresh** — `python3 app.py --reset` (also works: delete `everything_market.db`).
- **Re-create artwork** — `python3 art.py` (deterministic, no network).
- **Screenshots on a fresh machine** — install Playwright per above, start the server, run `python3 tools/shoot.py`.

---

Built by **Mohammad Lawal (Abba)** — [YouTube · Everything](https://www.youtube.com/@All-In-OnePlace) · [abba52.github.io](https://abba52.github.io) · [GitHub @Abba52](https://github.com/Abba52).
Demo store — test payments only; no real money, cards or deliveries.
