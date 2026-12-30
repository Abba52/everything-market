"""Seed data for Everything Market: departments, listings, demo accounts, vendors, orders, inquiries."""
import json
import secrets
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

NGN_RATE = 1550  # Indicative display rate: 1 USD -> NGN
TAX_RATE = 0.075  # 7.5% VAT
FREE_SHIPPING_CENTS = 20000
SHIPPING_CENTS = {"standard": 790, "express": 1690}

LOW_STOCK_THRESHOLD = 5
DIGITAL_DEPARTMENT_SLUG = "digital"

DEMO_CUSTOMER = {"name": "Mohammad Lawal", "email": "demo@everythingmarket.test", "password": "Demo1234!"}
DEMO_ADMIN = {"name": "Mohammad Lawal", "email": "admin@everythingmarket.test", "password": "Admin1234!"}
DEMO_VENDOR = {"name": "Mohammad Lawal", "email": "vendor@everythingmarket.test", "password": "Vendor1234!"}

VENDOR_PLANS = {
    "starter": {"name": "Starter", "fee_ngn": 5000, "fee_usd": 4, "listing_limit": 10},
    "pro": {"name": "Pro", "fee_ngn": 15000, "fee_usd": 12, "listing_limit": None},
}

# Demo vendor stores (idempotent — see seed_vendors). Each owns the seeded products
# of the departments listed in "depts". The first is the documented demo vendor login.
DEMO_VENDORS = [
    {
        "store_name": "Everything Auto & Gadgets", "slug": "everything-auto-gadgets",
        "description": "Inspected cars, phones, audio and smart gadgets — every unit checked before it goes live, with deposit reservations on our Lekki lot.",
        "phone": "+234 806 611 8474", "location": "Lekki, Lagos", "accent": "#2563eb",
        "plan": "pro", "depts": ["cars", "gadgets"], "created_days_ago": 18,
        "owner": DEMO_VENDOR,
    },
    {
        "store_name": "Lagos Style & Pantry", "slug": "lagos-style-pantry",
        "description": "Kitchen favourites, hand-stitched fashion and warm home pieces — sourced from makers and kitchens across Lagos.",
        "phone": "+234 806 611 8474", "location": "Yaba, Lagos", "accent": "#c2410c",
        "plan": "pro", "depts": ["food", "clothes-shoes", "home-living"], "created_days_ago": 9,
        "owner": {"name": "Amara Okafor", "email": "amara@lagosstylepantry.test", "password": None},
        "email": "hello@lagosstylepantry.test",
    },
    {
        "store_name": "Everything Digital Studio", "slug": "everything-digital-studio",
        "description": "Ready-to-use digital kits — the ecommerce starter kit, content calendars, contract packs and lead-capture templates.",
        "phone": "+234 806 611 8474", "location": "Remote · Nigeria", "accent": "#0ea5e9",
        "plan": "starter", "depts": ["digital"], "created_days_ago": 4,
        "owner": {"name": "Tobi Adewale", "email": "tobi@everythingdigital.test", "password": None},
        "email": "hello@everythingdigital.test",
    },
]

ICON_KEYS = ["car", "food", "clothes", "gadgets", "home", "digital", "tag", "box", "star", "spark"]

DEPARTMENTS = [
    {
        "name": "Cars", "slug": "cars", "icon": "car", "accent": "#e35d2b",
        "tagline": "Verified vehicles, honest specs",
        "description": "Inspected cars from trusted sellers across Nigeria — full specs up front, contact the seller directly or reserve with a refundable deposit.",
    },
    {
        "name": "Food", "slug": "food", "icon": "food", "accent": "#1e9e5a",
        "tagline": "Fresh meals & groceries, fast",
        "description": "Chef-made meals and farm-fresh groceries with clear prep times, dietary tags and portion sizes for every table.",
    },
    {
        "name": "Clothes & Shoes", "slug": "clothes-shoes", "icon": "clothes", "accent": "#b23a8b",
        "tagline": "Wardrobe and footwear, one aisle",
        "description": "Everyday clothing and footwear in one department — filter by Clothing or Shoes, pick your size and colour, and check out in seconds.",
    },
    {
        "name": "Gadgets", "slug": "gadgets", "icon": "gadgets", "accent": "#2563eb",
        "tagline": "Phones, laptops, audio & wearables",
        "description": "New and certified pre-owned electronics with storage, memory, battery health and warranty listed on every card.",
    },
    {
        "name": "Home & Living", "slug": "home-living", "icon": "home", "accent": "#0e8f8a",
        "tagline": "Furniture, kitchen & smart home",
        "description": "Considered pieces for every room — lighting, kitchenware, smart-home essentials and statement furniture.",
    },
    {
        "name": "Digital", "slug": "digital", "icon": "digital", "accent": "#6d4aff",
        "tagline": "Templates & kits, instant download",
        "description": "Ready-to-use digital kits, templates and tools delivered to your inbox the moment your test payment clears.",
    },
]

# ---------------------------------------------------------------------------
# 24 listings — 4 per department (2 clothing + 2 shoes under Clothes & Shoes)
# "art" describes the local Pillow artwork rendered by art.py
# ---------------------------------------------------------------------------
PRODUCTS = [
    # ------------------------------- CARS -------------------------------
    {
        "dept": "cars", "slug": "toyota-camry-2019", "name": "2019 Toyota Camry SE",
        "subcategory": None, "tagline": "Foreign-used sedan · 62k miles · Lekki pickup",
        "description": "A clean, accident-free Camry SE with service history, reverse camera and fresh Lagos registration. "
                       "Inspected and verified by the Everything Market cars team before listing. Reserve with a deposit "
                       "or contact Ada Motors to book an inspection.",
        "price": 14800, "compare_at": 16200, "stock": 1, "badge": "Verified", "featured": True,
        "seller_name": "Ada Motors", "seller_contact": "+234 806 611 8474", "deposit": 500,
        "attrs": {"Year": "2019", "Mileage": "62,400 mi", "Transmission": "Automatic", "Fuel": "Petrol",
                  "Condition": "Foreign used", "Location": "Lekki, Lagos", "Colour": "Celestial Silver"},
        "options": [],
        "art": {"kind": "car", "style": "sedan", "body": "#c9d1db", "accent": "#e35d2b"},
    },
    {
        "dept": "cars", "slug": "honda-accord-2021", "name": "2021 Honda Accord EX-L",
        "subcategory": None, "tagline": "Low-mileage executive sedan · Wuse, Abuja",
        "description": "Barely run-in Accord EX-L with leather interior, sunroof and full Honda service records. "
                       "Single owner, garage kept, and verified by our Abuja inspection partner.",
        "price": 19500, "compare_at": None, "stock": 1, "badge": "Low mileage", "featured": True,
        "seller_name": "Ada Motors", "seller_contact": "+234 806 611 8474", "deposit": 700,
        "attrs": {"Year": "2021", "Mileage": "38,200 mi", "Transmission": "Automatic", "Fuel": "Petrol",
                  "Condition": "Foreign used", "Location": "Wuse, Abuja", "Colour": "Platinum Pearl"},
        "options": [],
        "art": {"kind": "car", "style": "sedan", "body": "#e7e4dc", "accent": "#e35d2b"},
    },
    {
        "dept": "cars", "slug": "lexus-rx350-2017", "name": "2017 Lexus RX 350",
        "subcategory": None, "tagline": "Family SUV · 88k miles · Ikeja",
        "description": "Roomy, smooth-riding RX 350 with a recent full service, new tyres and clean interior. "
                       "Locally used and priced to move this month.",
        "price": 22900, "compare_at": 24500, "stock": 1, "badge": "Price drop", "featured": False,
        "seller_name": "Ada Motors", "seller_contact": "+234 806 611 8474", "deposit": 800,
        "attrs": {"Year": "2017", "Mileage": "88,100 mi", "Transmission": "Automatic", "Fuel": "Petrol",
                  "Condition": "Locally used", "Location": "Ikeja, Lagos", "Colour": "Obsidian Black"},
        "options": [],
        "art": {"kind": "car", "style": "suv", "body": "#3b4454", "accent": "#e35d2b"},
    },
    {
        "dept": "cars", "slug": "kia-rio-2018", "name": "2018 Kia Rio EX",
        "subcategory": None, "tagline": "Fuel-sipping hatchback · manual · Ibadan",
        "description": "Economical, easy to park and cheap to run. The Rio EX has air conditioning that blows cold, "
                       "a recent oil change, and clean bodywork all round.",
        "price": 8900, "compare_at": None, "stock": 1, "badge": "Great value", "featured": False,
        "seller_name": "Ada Motors", "seller_contact": "+234 806 611 8474", "deposit": 300,
        "attrs": {"Year": "2018", "Mileage": "71,500 mi", "Transmission": "Manual", "Fuel": "Petrol",
                  "Condition": "Locally used", "Location": "Ibadan, Oyo", "Colour": "Sporty Blue"},
        "options": [],
        "art": {"kind": "car", "style": "hatch", "body": "#3b78d8", "accent": "#e35d2b"},
    },
    # ------------------------------- FOOD -------------------------------
    {
        "dept": "food", "slug": "jollof-rice-party-pack", "name": "Jollof Rice Party Pack",
        "subcategory": None, "tagline": "Smoky party jollof, fried plantain & grilled chicken",
        "description": "Our signature smoky jollof cooked fresh to order, packed hot with fried plantain, coleslaw and "
                       "your choice of grilled chicken or beef. Serves a crowd — ideal for weekends and small events.",
        "price": 14.90, "compare_at": None, "stock": 40, "badge": "Bestseller", "featured": True,
        "seller_name": "Mama Tope Kitchen", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Prep time": "45 min", "Dietary": ["Spicy", "Halal"], "Kitchen": "Surulere, Lagos"},
        "options": [{"name": "Portion", "choices": [
            {"label": "Serves 4", "delta": 0}, {"label": "Serves 6", "delta": 700},
            {"label": "Serves 10", "delta": 1800}]}],
        "art": {"kind": "plate", "accent": "#1e9e5a"},
    },
    {
        "dept": "food", "slug": "grilled-suya-skewers-10", "name": "Grilled Suya Skewers (10 pcs)",
        "subcategory": None, "tagline": "Yaji-spiced beef skewers, grilled hot",
        "description": "Tender beef skewers coated in our house yaji spice, chargrilled to order and packed with "
                       "sliced onions, tomatoes and extra yaji. Ready in under half an hour.",
        "price": 12.00, "compare_at": None, "stock": 60, "badge": None, "featured": False,
        "seller_name": "Suya Republic", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Prep time": "25 min", "Dietary": ["Spicy", "High protein"], "Kitchen": "Yaba, Lagos"},
        "options": [{"name": "Portion", "choices": [
            {"label": "10 pcs", "delta": 0}, {"label": "20 pcs", "delta": 1000}]}],
        "art": {"kind": "skewers", "accent": "#1e9e5a"},
    },
    {
        "dept": "food", "slug": "farm-fresh-basket", "name": "Farm Fresh Basket",
        "subcategory": None, "tagline": "Tomatoes, tatashe, onions & peppers — picked this morning",
        "description": "A hand-picked basket of cooking staples from Kano markets, dispatched same day. Every basket is "
                       "weighed, sorted and packed the morning it ships.",
        "price": 8.50, "compare_at": None, "stock": 35, "badge": "Fresh daily", "featured": False,
        "seller_name": "Lagos Pantry Co.", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Prep time": "Same-day dispatch", "Dietary": ["Vegan", "Fresh"], "Origin": "Kano → Lagos"},
        "options": [{"name": "Size", "choices": [
            {"label": "Starter (3 kg)", "delta": 0}, {"label": "Family (6 kg)", "delta": 700}]}],
        "art": {"kind": "basket", "accent": "#1e9e5a"},
    },
    {
        "dept": "food", "slug": "weekend-meal-prep-box", "name": "Weekend Meal-Prep Box (5 meals)",
        "subcategory": None, "tagline": "Chef-made, portioned and ready for the week",
        "description": "Five balanced meals cooked by our in-house chef, chilled, labelled and delivered in one box. "
                       "Swap between jollof, stir-fry and grilled protein — reheat in minutes.",
        "price": 38.00, "compare_at": None, "stock": 25, "badge": "New", "featured": True,
        "seller_name": "Lagos Pantry Co.", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Prep time": "60 min", "Dietary": ["High protein", "Chef-made"], "Delivery": "Chilled box"},
        "options": [{"name": "Portion", "choices": [
            {"label": "5 meals", "delta": 0}, {"label": "10 meals", "delta": 3400}]}],
        "art": {"kind": "bento", "accent": "#1e9e5a"},
    },
    # -------------------------- CLOTHES & SHOES --------------------------
    {
        "dept": "clothes-shoes", "slug": "linen-overshirt", "name": "Linen Overshirt",
        "subcategory": "clothing", "tagline": "Breathable linen-blend overshirt for harmattan evenings",
        "description": "A relaxed, mid-weight overshirt cut from a breathable linen-cotton blend. Layer it over a tee "
                       "or button it up — it softens with every wash.",
        "price": 46.00, "compare_at": 58.00, "stock": 28, "badge": "Bestseller", "featured": True,
        "seller_name": "Stitch & Thread", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Material": "55% linen, 45% cotton", "Fit": "Relaxed", "Care": "Machine wash cold"},
        "options": [
            {"name": "Size", "choices": [{"label": "S"}, {"label": "M"}, {"label": "L"}, {"label": "XL"}]},
            {"name": "Colour", "choices": [
                {"label": "Sand", "hex": "#cbb693"}, {"label": "Olive", "hex": "#6b7a4f"},
                {"label": "Ink", "hex": "#1d2330"}]},
        ],
        "art": {"kind": "shirt", "accent": "#b23a8b"},
    },
    {
        "dept": "clothes-shoes", "slug": "everyday-heavyweight-tee", "name": "Everyday Heavyweight Tee",
        "subcategory": "clothing", "tagline": "240gsm combed cotton tee that keeps its shape",
        "description": "Dense 240gsm combed cotton with a ribbed collar that won't sag. Pre-shrunk, boxy and made to be "
                       "worn on repeat.",
        "price": 19.00, "compare_at": None, "stock": 120, "badge": None, "featured": False,
        "seller_name": "Stitch & Thread", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Material": "100% combed cotton · 240gsm", "Fit": "Regular", "Care": "Machine wash 30°"},
        "options": [
            {"name": "Size", "choices": [{"label": "S"}, {"label": "M"}, {"label": "L"},
                                         {"label": "XL"}, {"label": "XXL"}]},
            {"name": "Colour", "choices": [
                {"label": "White", "hex": "#f1efe9"}, {"label": "Black", "hex": "#14171c"},
                {"label": "Forest", "hex": "#2f5240"}]},
        ],
        "art": {"kind": "tee", "accent": "#b23a8b"},
    },
    {
        "dept": "clothes-shoes", "slug": "city-runner-sneakers", "name": "City Runner Sneakers",
        "subcategory": "shoes", "tagline": "Lightweight knit runners with cushioned sole",
        "description": "A breathable engineered-knit upper on a cushioned EVA foam sole with a rubber outsole for grip. "
                       "Light enough for daily commutes, stable enough for weekend runs.",
        "price": 74.00, "compare_at": 89.00, "stock": 32, "badge": "Top rated", "featured": True,
        "seller_name": "Sole Studio", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Upper": "Engineered knit", "Sole": "EVA foam + rubber outsole", "Drop": "8 mm",
                  "Fit": "True to size"},
        "options": [
            {"name": "Size", "choices": [{"label": "40"}, {"label": "41"}, {"label": "42"},
                                         {"label": "43"}, {"label": "44"}, {"label": "45"}]},
            {"name": "Colour", "choices": [
                {"label": "Cloud White", "hex": "#ecebe6"}, {"label": "Graphite", "hex": "#3a3f47"}]},
        ],
        "art": {"kind": "sneaker", "body": "#eeede8", "accent": "#b23a8b"},
    },
    {
        "dept": "clothes-shoes", "slug": "handmade-leather-loafers", "name": "Handmade Leather Loafers",
        "subcategory": "shoes", "tagline": "Full-grain leather loafers, hand-stitched in Aba",
        "description": "Cut from full-grain leather and hand-stitched by Aba craftsmen, with a leather-lined interior "
                       "and rubber heel for everyday wear. They mould to your foot within a week.",
        "price": 89.00, "compare_at": None, "stock": 18, "badge": "Artisan", "featured": False,
        "seller_name": "Sole Studio", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Upper": "Full-grain leather", "Sole": "Leather + rubber heel", "Made in": "Aba, Nigeria",
                  "Fit": "True to size"},
        "options": [
            {"name": "Size", "choices": [{"label": "40"}, {"label": "41"}, {"label": "42"}, {"label": "43"},
                                         {"label": "44"}, {"label": "45"}, {"label": "46"}]},
            {"name": "Colour", "choices": [
                {"label": "Tan", "hex": "#b07a45"}, {"label": "Espresso", "hex": "#3e2a1f"}]},
        ],
        "art": {"kind": "loafer", "body": "#a26a3b", "accent": "#b23a8b"},
    },
    # ------------------------------ GADGETS ------------------------------
    {
        "dept": "gadgets", "slug": "iphone-14-pro-256gb", "name": "iPhone 14 Pro · 256GB",
        "subcategory": "phones", "tagline": "Certified pre-owned · 98% battery · 3-month warranty",
        "description": "Fully tested, unlocked iPhone 14 Pro with 98% battery health, original-grade display and no "
                       "repairs. Comes with a 3-month seller warranty and 7-day return window.",
        "price": 820.00, "compare_at": 899.00, "stock": 5, "badge": "Certified", "featured": True,
        "seller_name": "TechHub NG", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Storage": "256 GB", "RAM": "6 GB", "Warranty": "3-month seller warranty",
                  "Condition": "Certified pre-owned — Grade A", "Battery health": "98%", "Network": "Unlocked"},
        "options": [{"name": "Colour", "choices": [
            {"label": "Deep Purple", "hex": "#5b4a78"}, {"label": "Space Black", "hex": "#23252b"}]}],
        "art": {"kind": "phone", "body": "#5b4a78", "accent": "#2563eb"},
    },
    {
        "dept": "gadgets", "slug": "dell-xps-13-2022", "name": "Dell XPS 13 (2022) · 16GB / 512GB",
        "subcategory": "laptops", "tagline": "Refurbished Grade A ultrabook · 6-month warranty",
        "description": "A featherweight 13-inch ultrabook with a stunning FHD+ display, 16GB LPDDR5 memory and a fast "
                       "512GB NVMe SSD. Professionally refurbished, battery serviced and tested end-to-end.",
        "price": 760.00, "compare_at": None, "stock": 3, "badge": "Low stock", "featured": True,
        "seller_name": "TechHub NG", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Storage": "512 GB NVMe SSD", "RAM": "16 GB LPDDR5", "Warranty": "6-month seller warranty",
                  "Condition": "Refurbished — Grade A", "Display": "13.4\" FHD+", "Battery": "~8 hrs"},
        "options": [],
        "art": {"kind": "laptop", "body": "#aeb6c2", "accent": "#2563eb"},
    },
    {
        "dept": "gadgets", "slug": "soundpro-anc-headphones", "name": "SoundPro ANC Headphones",
        "subcategory": "audio", "tagline": "Active noise cancelling over-ear, 40-hour battery",
        "description": "Hybrid active noise cancellation, plush memory-foam cups and 40 hours of playtime on a single "
                       "charge. Pairs with two devices at once over Bluetooth 5.3 or USB-C.",
        "price": 96.00, "compare_at": 119.00, "stock": 22, "badge": "Bestseller", "featured": False,
        "seller_name": "Volt Electronics", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Battery": "40 hours", "Warranty": "1-year warranty", "Condition": "Brand new",
                  "Connectivity": "Bluetooth 5.3 · USB-C"},
        "options": [{"name": "Colour", "choices": [
            {"label": "Black", "hex": "#1b1d22"}, {"label": "Cream", "hex": "#e9e2d3"}]}],
        "art": {"kind": "headphones", "body": "#23262d", "accent": "#2563eb"},
    },
    {
        "dept": "gadgets", "slug": "fitpulse-smartwatch-s2", "name": "FitPulse Smartwatch S2",
        "subcategory": "wearables", "tagline": "AMOLED fitness watch with SpO₂ and 10-day battery",
        "description": "A bright 1.43-inch AMOLED fitness watch with heart-rate, SpO₂ and sleep tracking, 5 ATM water "
                       "resistance and up to 10 days of battery. Works with Android and iPhone.",
        "price": 58.00, "compare_at": None, "stock": 16, "badge": "New", "featured": False,
        "seller_name": "Volt Electronics", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Display": "1.43\" AMOLED", "Warranty": "6-month warranty", "Condition": "Brand new",
                  "Battery": "10 days typical", "Water resistance": "5 ATM"},
        "options": [
            {"name": "Case", "choices": [{"label": "44 mm"}, {"label": "40 mm"}]},
            {"name": "Colour", "choices": [
                {"label": "Black", "hex": "#1c1e24"}, {"label": "Silver", "hex": "#cfd4da"}]},
        ],
        "art": {"kind": "watch", "body": "#1c1e24", "accent": "#2563eb"},
    },
    # --------------------------- HOME & LIVING ---------------------------
    {
        "dept": "home-living", "slug": "nordic-floor-lamp", "name": "Nordic Floor Lamp",
        "subcategory": "lighting", "tagline": "Ash-wood stem with warm linen shade",
        "description": "A slim solid-ash stem topped with a hand-sewn linen shade that throws warm, even light. "
                       "Includes a dimmable LED bulb and a weighted base that won't tip.",
        "price": 68.00, "compare_at": None, "stock": 14, "badge": None, "featured": True,
        "seller_name": "Nordic Home NG", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Material": "Ash wood & linen", "Dimensions": "150 cm tall", "Room": "Living room",
                  "Bulb": "E27 · LED included"},
        "options": [{"name": "Colour", "choices": [
            {"label": "Natural", "hex": "#d9b98a"}, {"label": "Walnut", "hex": "#6b4a32"}]}],
        "art": {"kind": "lamp", "accent": "#0e8f8a"},
    },
    {
        "dept": "home-living", "slug": "stoneware-dinner-set-16", "name": "Stoneware Dinner Set · 16 pcs",
        "subcategory": "kitchen", "tagline": "Glazed stoneware service for four, dishwasher-safe",
        "description": "A 16-piece glazed stoneware set for four — dinner plates, side plates, bowls and mugs — "
                       "fired for everyday toughness. Dishwasher and microwave safe.",
        "price": 54.00, "compare_at": 66.00, "stock": 20, "badge": "Bestseller", "featured": False,
        "seller_name": "Nordic Home NG", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Material": "Glazed stoneware", "Dimensions": "16 pieces · service for 4", "Room": "Dining",
                  "Care": "Dishwasher & microwave safe"},
        "options": [{"name": "Colour", "choices": [
            {"label": "Speckled White", "hex": "#e8e4da"}, {"label": "Slate", "hex": "#58616b"}]}],
        "art": {"kind": "dinnerware", "accent": "#0e8f8a"},
    },
    {
        "dept": "home-living", "slug": "smart-air-purifier-mini", "name": "Smart Air Purifier Mini",
        "subcategory": "smart home", "tagline": "HEPA H13 purifier for bedrooms, app & voice control",
        "description": "A compact purifier that clears dust, pollen and smoke from rooms up to 35 m². Quiet 24 dB sleep "
                       "mode, app scheduling and a filter-change indicator.",
        "price": 89.00, "compare_at": None, "stock": 9, "badge": None, "featured": False,
        "seller_name": "Lumen Living", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Coverage": "35 m²", "Filter": "HEPA H13 + activated carbon", "Room": "Bedroom",
                  "Noise": "24 dB sleep mode", "Warranty": "1-year"},
        "options": [],
        "art": {"kind": "purifier", "accent": "#0e8f8a"},
    },
    {
        "dept": "home-living", "slug": "handwoven-accent-chair", "name": "Handwoven Accent Chair",
        "subcategory": "furniture", "tagline": "Rattan shell on an oak frame, woven in Ilorin",
        "description": "A statement reading chair with a handwoven rattan shell on a solid oak frame. Each chair takes "
                       "our Ilorin weavers two days to complete — no two are identical.",
        "price": 145.00, "compare_at": None, "stock": 4, "badge": "Low stock", "featured": True,
        "seller_name": "Lumen Living", "seller_contact": "+234 806 611 8474", "deposit": None,
        "attrs": {"Material": "Rattan & solid oak", "Dimensions": "74 × 70 × 78 cm", "Room": "Living room",
                  "Assembly": "No assembly needed"},
        "options": [{"name": "Colour", "choices": [
            {"label": "Natural", "hex": "#d3b384"}, {"label": "Honey", "hex": "#b98748"}]}],
        "art": {"kind": "chair", "accent": "#0e8f8a"},
    },
    # ------------------------------ DIGITAL ------------------------------
    {
        "dept": "digital", "slug": "ecommerce-starter-kit", "name": "E-Commerce Starter Kit (HTML + JS)",
        "subcategory": "Templates", "tagline": "A clean storefront starter with cart, checkout and admin",
        "description": "Everything you need to launch a small online store: storefront pages, cart drawer, checkout, "
                       "order tracking and an admin dashboard — clean, commented HTML, CSS and vanilla JS.",
        "price": 19.00, "compare_at": 29.00, "stock": 999, "badge": "Bestseller", "featured": True,
        "seller_name": "Everything Digital", "seller_contact": "hello@everythingdigital.test", "deposit": None,
        "attrs": {"Format": "ZIP · HTML, CSS, JS", "Delivery": "Instant download link by email",
                  "License": "Single project", "Files": "42 files"},
        "options": [], "art": {"kind": "browser", "accent": "#6d4aff"},
    },
    {
        "dept": "digital", "slug": "lead-capture-kit", "name": "Lead Capture Kit",
        "subcategory": "Templates", "tagline": "Forms, landing page and Notion tracker to turn visitors into leads",
        "description": "A ready-to-ship lead capture system: a high-converting landing page, three form templates and a "
                       "Notion lead tracker that keeps every enquiry in one place.",
        "price": 14.00, "compare_at": None, "stock": 999, "badge": None, "featured": False,
        "seller_name": "Everything Digital", "seller_contact": "hello@everythingdigital.test", "deposit": None,
        "attrs": {"Format": "Notion + HTML", "Delivery": "Instant download", "License": "Personal & client use",
                  "Files": "18 files"},
        "options": [], "art": {"kind": "notion", "accent": "#6d4aff"},
    },
    {
        "dept": "digital", "slug": "freelancer-contract-pack", "name": "Freelancer Contract & Invoice Pack",
        "subcategory": "Templates", "tagline": "Plain-English contracts, proposals and invoice templates",
        "description": "Contract, proposal, scope-of-work and invoice templates written in plain English — fill in the "
                       "blanks, send, and get paid. Editable in Word, Google Docs and PDF.",
        "price": 12.00, "compare_at": None, "stock": 999, "badge": None, "featured": False,
        "seller_name": "Everything Digital", "seller_contact": "hello@everythingdigital.test", "deposit": None,
        "attrs": {"Format": "DOCX + PDF", "Delivery": "Instant download", "License": "Commercial use",
                  "Files": "12 templates"},
        "options": [], "art": {"kind": "docstack", "accent": "#6d4aff"},
    },
    {
        "dept": "digital", "slug": "30-day-content-calendar", "name": "30-Day Content Calendar",
        "subcategory": "Templates", "tagline": "A plug-and-play posting calendar for founders and creators",
        "description": "Thirty days of prompts, formats and posting slots laid out in a calendar you can copy and "
                       "start using today. Includes a Notion version and a Google Sheets version.",
        "price": 9.00, "compare_at": None, "stock": 999, "badge": "New", "featured": False,
        "seller_name": "Everything Digital", "seller_contact": "hello@everythingdigital.test", "deposit": None,
        "attrs": {"Format": "Google Sheets + Notion", "Delivery": "Instant download", "License": "Personal",
                  "Files": "2 templates"},
        "options": [], "art": {"kind": "calendar", "accent": "#6d4aff"},
    },
]

PROMO_CODES = [
    ("WELCOME10", 10, 0, "10% off your first order"),
    ("SAVE15", 15, 15000, "15% off orders over $150"),
]

REVIEW_NAMES = [
    "Tunde B.", "Chiamaka E.", "Ibrahim S.", "Ngozi O.", "Femi A.", "Aisha M.", "Kelechi U.",
    "Yemi D.", "Hauwa R.", "Emeka N.", "Bola T.", "Zainab K.", "Seyi L.", "Amaka I.",
]

# (rating, title, body) templates per department — rotated across products
REVIEW_POOL = {
    "cars": [
        (5, "Exactly as described", "Inspected it on Saturday — every detail on the listing matched the car. Paperwork was clean and the seller was upfront."),
        (5, "Smooth from deposit to keys", "Paid the deposit through the site, met at the lot two days later and drove it home. No hidden charges."),
        (4, "Great car, tiny scratch", "There is a small scratch on the rear bumper not obvious in the photos, but the seller pointed it out before I paid. Happy overall."),
        (5, "Fair price for the spec", "Compared four listings across Lagos and this was the most honest about mileage and condition."),
    ],
    "food": [
        (5, "Still hot on arrival", "Arrived warm and packed properly. The portion was bigger than I expected — fed my whole flat."),
        (4, "Very tasty, a bit spicy", "Loved it. Next time I'll ask for mild — the yaji is no joke."),
        (5, "Ordered again the next weekend", "Consistent quality and the delivery rider was on time both times."),
        (5, "Tastes homemade", "Fresh, well seasoned and not oily. This is my new Friday order."),
    ],
    "clothes-shoes": [
        (5, "Perfect fit", "True to size and the material feels much better than the price suggests. Shipping took two days."),
        (4, "Good quality, size up", "Quality is solid. I'd advise going one size up if you're between sizes."),
        (5, "Colour matches the photos", "No surprises — the colour on the website is exactly what arrived."),
        (5, "Second one I've bought", "Bought one for myself and came back for another as a gift. Still my favourite."),
    ],
    "gadgets": [
        (5, "Battery health as promised", "Checked everything on delivery — the condition matched the listing exactly and the warranty card was in the box."),
        (4, "Works great, packaging basic", "Device is flawless, box was a bit plain. For the price, I'm not complaining."),
        (5, "Fast delivery and tested on arrival", "The seller called to confirm the order before dispatch. Very professional."),
        (5, "Worth every naira", "Better than buying from a random shop — you know exactly what you're getting."),
    ],
    "home-living": [
        (5, "Looks more expensive than it is", "Guests keep asking where I bought it. Solid build and it arrived well packed."),
        (4, "Lovely piece, heavy box", "Very happy with it. Delivery took an extra day because the box is heavy."),
        (5, "Transformed the room", "Exactly the tone I wanted. Photos don't do it justice."),
        (5, "Great quality for the price", "Well finished and easy to set up. Would buy from this seller again."),
    ],
    "digital": [
        (5, "Download link arrived instantly", "Email came within a minute of paying. Files are clean, documented and easy to customise."),
        (5, "Saved me a weekend of work", "Clear structure and sensible defaults. I had it deployed and customised the same afternoon."),
        (4, "Good templates, wish there were more", "Very usable. Would love to see a few more colour variations in the next version."),
        (5, "Exactly what it says on the tin", "No fluff — files were complete and the instructions were straightforward."),
    ],
}


def _now_dt():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def seed_all(conn):
    """Insert seed rows. Must run inside an open transaction."""
    now = _now_dt()
    now_s = _iso(now)

    # ---- Users -----------------------------------------------------------
    user_ids = {}
    for spec, role in ((DEMO_CUSTOMER, "customer"), (DEMO_ADMIN, "admin")):
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (spec["name"], spec["email"], generate_password_hash(spec["password"]), role, now_s),
        )
        user_ids[role] = cur.lastrowid

    # ---- Departments -----------------------------------------------------
    dept_ids = {}
    for i, d in enumerate(DEPARTMENTS):
        cur = conn.execute(
            "INSERT INTO departments (name, slug, tagline, description, icon, accent, hero_image, sort_order, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (d["name"], d["slug"], d["tagline"], d["description"], d["icon"], d["accent"],
             f"/static/img/departments/{d['slug']}.png", i, now_s),
        )
        dept_ids[d["slug"]] = cur.lastrowid

    # ---- Products + seeded reviews --------------------------------------
    product_ids = {}
    product_rows = {}
    for i, p in enumerate(PRODUCTS):
        price_cents = int(round(p["price"] * 100))
        compare_cents = int(round(p["compare_at"] * 100)) if p.get("compare_at") else None
        deposit_cents = int(round(p["deposit"] * 100)) if p.get("deposit") else None
        cur = conn.execute(
            "INSERT INTO products (department_id, slug, name, tagline, description, price_cents, compare_at_cents, "
            "stock, badge, featured, seller_name, seller_contact, image, subcategory, deposit_cents, attrs_json, "
            "options_json, active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (dept_ids[p["dept"]], p["slug"], p["name"], p["tagline"], p["description"], price_cents, compare_cents,
             p["stock"], p.get("badge"), 1 if p.get("featured") else 0, p["seller_name"], p["seller_contact"],
             f"/static/img/products/{p['slug']}.png", p.get("subcategory"), deposit_cents,
             json.dumps(p.get("attrs", {})), json.dumps(p.get("options", [])), now_s),
        )
        pid = cur.lastrowid
        product_ids[p["slug"]] = pid
        product_rows[p["slug"]] = {
            "id": pid, "name": p["name"], "price_cents": price_cents,
            "deposit_cents": deposit_cents,
            "image": f"/static/img/products/{p['slug']}.png",
            "dept_slug": p["dept"], "dept_name": next(d["name"] for d in DEPARTMENTS if d["slug"] == p["dept"]),
            "dept_id": dept_ids[p["dept"]],
        }
        # 2-3 seeded reviews per product
        pool = REVIEW_POOL[p["dept"]]
        n_reviews = 2 + (i % 2)
        for j in range(n_reviews):
            rating, title, body = pool[(i + j) % len(pool)]
            author = REVIEW_NAMES[(i * 3 + j * 5) % len(REVIEW_NAMES)]
            created = _iso(now - timedelta(days=3 + ((i * 7 + j * 11) % 26), hours=j * 5 + 1))
            conn.execute(
                "INSERT INTO reviews (product_id, user_id, author_name, rating, title, body, created_at) "
                "VALUES (?, NULL, ?, ?, ?, ?, ?)",
                (pid, author, rating, title, body, created),
            )

    # ---- Promo codes -----------------------------------------------------
    for code, pct, minimum, desc in PROMO_CODES:
        conn.execute(
            "INSERT INTO promo_codes (code, percent_off, min_subtotal_cents, description, active) VALUES (?, ?, ?, ?, 1)",
            (code, pct, minimum, desc),
        )

    # ---- Seeded orders (last 12 days) -----------------------------------
    # item tuples: (slug, qty, variant_label)
    order_specs = [
        {"d": 11, "status": "delivered", "email": "tunde.b@example.com", "name": "Tunde Bakare",
         "items": [("everyday-heavyweight-tee", 2, "Size: L · Colour: Black")]},
        {"d": 10, "status": "delivered", "email": "ngozi.o@example.com", "name": "Ngozi Okafor",
         "items": [("stoneware-dinner-set-16", 1, "Colour: Speckled White"), ("nordic-floor-lamp", 1, "Colour: Natural")]},
        {"d": 8, "status": "delivered", "email": "ibrahim.s@example.com", "name": "Ibrahim Sani",
         "items": [("grilled-suya-skewers-10", 2, "Portion: 20 pcs"), ("farm-fresh-basket", 1, "Size: Starter (3 kg)")]},
        {"d": 7, "status": "delivered", "email": "aisha.m@example.com", "name": "Aisha Mohammed",
         "items": [("ecommerce-starter-kit", 1, ""), ("30-day-content-calendar", 1, "")]},
        {"d": 6, "status": "shipped", "email": "femi.a@example.com", "name": "Femi Adeyemi",
         "items": [("soundpro-anc-headphones", 1, "Colour: Black")]},
        {"d": 5, "status": "shipped", "email": "kelechi.u@example.com", "name": "Kelechi Umeh",
         "items": [("handmade-leather-loafers", 1, "Size: 43 · Colour: Tan"), ("linen-overshirt", 1, "Size: M · Colour: Olive")]},
        {"d": 4, "status": "packed", "email": "zainab.k@example.com", "name": "Zainab Kabir",
         "items": [("fitpulse-smartwatch-s2", 1, "Case: 44 mm · Colour: Black")]},
        {"d": 3, "status": "packed", "email": "emeka.n@example.com", "name": "Emeka Nwosu",
         "items": [("jollof-rice-party-pack", 2, "Portion: Serves 6")]},
        {"d": 2, "status": "shipped", "email": "yemi.d@example.com", "name": "Yemi Durojaiye",
         "items": [("iphone-14-pro-256gb", 1, "Colour: Deep Purple")]},
        {"d": 1, "status": "placed", "email": "bola.t@example.com", "name": "Bola Tinubu-Ade",
         "items": [("smart-air-purifier-mini", 1, ""), ("lead-capture-kit", 1, "")]},
        # Demo customer's order — used as the /track demo hint (EM-10011)
        {"d": 1, "status": "shipped", "email": DEMO_CUSTOMER["email"], "name": DEMO_CUSTOMER["name"],
         "user_role": "customer",
         "items": [("city-runner-sneakers", 1, "Size: 42 · Colour: Cloud White"),
                   ("everyday-heavyweight-tee", 1, "Size: M · Colour: White")]},
        # Car sold via reservation deposit (shows the deposit flow in the revenue chart)
        {"d": 9, "status": "delivered", "email": "seyi.l@example.com", "name": "Seyi Lawal",
         "items": [("lexus-rx350-2017", 1, "Reservation deposit", "deposit")]},
    ]

    status_flow = ["placed", "packed", "shipped", "delivered"]
    status_notes = {
        "placed": "Order placed — test payment approved (simulated)",
        "packed": "Picked, packed and quality-checked",
        "shipped": "Handed to dispatch rider / carrier",
        "delivered": "Delivered to the recipient",
    }
    tracking_seq = 10001
    for spec in order_specs:
        created = now - timedelta(days=spec["d"], hours=3 + (tracking_seq % 5), minutes=(tracking_seq * 7) % 50)
        subtotal = 0
        items = []
        all_digital = True
        for entry in spec["items"]:
            slug, qty, variant = entry[0], entry[1], entry[2]
            mode = entry[3] if len(entry) > 3 else "standard"
            row = product_rows[slug]
            unit = row["deposit_cents"] if mode == "deposit" else row["price_cents"]
            line = unit * qty
            subtotal += line
            if row["dept_slug"] != DIGITAL_DEPARTMENT_SLUG:
                all_digital = False
            items.append((row, qty, variant, unit, mode))
        shipping = 0 if (all_digital or subtotal >= FREE_SHIPPING_CENTS) else SHIPPING_CENTS["standard"]
        tax = round(subtotal * TAX_RATE)
        total = subtotal + shipping + tax
        code = f"EM-{tracking_seq}"
        cur = conn.execute(
            "INSERT INTO orders (tracking_code, user_id, email, customer_name, phone, address, city, state, country, "
            "delivery_method, payment_method, promo_code, subtotal_cents, discount_cents, shipping_cents, tax_cents, "
            "total_cents, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, 0, ?, ?, ?, ?, ?, ?)",
            (code, user_ids.get(spec.get("user_role")), spec["email"], spec["name"], "+234 806 611 8474",
             "12 Example Street", "Lagos", "Lagos", "Nigeria", "standard",
             "paystack_test" if tracking_seq % 2 else "stripe_test",
             subtotal, shipping, tax, total, spec["status"], _iso(created), _iso(created)),
        )
        oid = cur.lastrowid
        for row, qty, variant, unit, mode in items:
            conn.execute(
                "INSERT INTO order_items (order_id, product_id, department_id, name, department_name, image, variant, "
                "mode, unit_price_cents, quantity) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (oid, row["id"], row["dept_id"], row["name"], row["dept_name"], row["image"], variant,
                 mode, unit, qty),
            )
        target_idx = status_flow.index(spec["status"])
        for k, st in enumerate(status_flow[: target_idx + 1]):
            ev_time = created + timedelta(hours=k * 9 + 1)
            if ev_time > now:
                ev_time = now
            conn.execute(
                "INSERT INTO order_events (order_id, status, note, created_at) VALUES (?, ?, ?, ?)",
                (oid, st, status_notes[st], _iso(ev_time)),
            )
        tracking_seq += 1

    # ---- Seller inquiries + one reply ------------------------------------
    inquiries = [
        {
            "slug": "toyota-camry-2019", "user_role": "customer", "name": DEMO_CUSTOMER["name"],
            "email": DEMO_CUSTOMER["email"],
            "message": "Is the 2019 Camry still available? Can I inspect it this weekend in Lekki?",
            "reply": "Yes, still available. Inspection slots run Saturday 10am–2pm at our Lekki lot — reply here to book one.",
            "days": 2,
        },
        {
            "slug": "iphone-14-pro-256gb", "user_role": None, "name": "Tunde Bakare",
            "email": "tunde.b@example.com",
            "message": "Does the 256GB come with the original box and charger?",
            "reply": None, "days": 1,
        },
        {
            "slug": "ecommerce-starter-kit", "user_role": None, "name": "Chiamaka Eze",
            "email": "chiamaka.e@example.com",
            "message": "Is the license valid for client projects, or personal use only?",
            "reply": None, "days": 0,
        },
    ]
    for inq in inquiries:
        row = product_rows[inq["slug"]]
        created = now - timedelta(days=inq["days"], hours=6)
        cur = conn.execute(
            "INSERT INTO seller_inquiries (product_id, user_id, name, email, message, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (row["id"], user_ids.get(inq["user_role"]) if inq["user_role"] else None, inq["name"], inq["email"],
             inq["message"], "answered" if inq["reply"] else "open", _iso(created)),
        )
        if inq["reply"]:
            conn.execute(
                "INSERT INTO inquiry_replies (inquiry_id, sender, body, created_at) VALUES (?, 'seller', ?, ?)",
                (cur.lastrowid, inq["reply"], _iso(created + timedelta(hours=5))),
            )


def seed_vendors(conn):
    """Create the demo vendor accounts/stores and attribute products, orders and inquiries.

    Idempotent: safe to run on a fresh database (after seed_all) and on an existing
    database being upgraded to the multi-vendor schema.
    """
    now = _now_dt()
    now_s = _iso(now)

    for spec_index, spec in enumerate(DEMO_VENDORS):
        owner = spec["owner"]
        urow = conn.execute("SELECT id FROM users WHERE email = ?", (owner["email"],)).fetchone()
        if urow:
            user_id = urow["id"]
            conn.execute("UPDATE users SET role = 'vendor' WHERE id = ? AND role != 'admin'", (user_id,))
        else:
            pw = owner.get("password") or secrets.token_urlsafe(18)
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, 'vendor', ?)",
                (owner["name"], owner["email"], generate_password_hash(pw), now_s),
            )
            user_id = cur.lastrowid

        vrow = conn.execute("SELECT * FROM vendor_stores WHERE user_id = ? OR slug = ?",
                            (user_id, spec["slug"])).fetchone()
        plan = VENDOR_PLANS[spec["plan"]]
        created = now - timedelta(days=spec["created_days_ago"])
        period_end = created + timedelta(days=30)
        store_email = spec.get("email") or owner["email"]
        if not vrow:
            cur = conn.execute(
                "INSERT INTO vendor_stores (user_id, store_name, slug, description, phone, email, location, accent, plan, "
                "monthly_fee_ngn, monthly_fee_usd, subscription_status, next_billing_date, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)",
                (user_id, spec["store_name"], spec["slug"], spec["description"], spec["phone"], store_email,
                 spec["location"], spec["accent"], spec["plan"], plan["fee_ngn"], plan["fee_usd"],
                 period_end.strftime("%Y-%m-%d"), _iso(created)),
            )
            store_id = cur.lastrowid
        else:
            store_id = vrow["id"]

        # One paid test-mode subscription payment covering the store's current period.
        has_pay = conn.execute("SELECT COUNT(*) FROM subscription_payments WHERE vendor_id = ?",
                               (store_id,)).fetchone()[0]
        if not has_pay:
            ref = f"SUB-TEST-SEED-{spec['slug'][:8].upper().replace('-', '')}-{spec_index + 1:02d}"
            conn.execute(
                "INSERT INTO subscription_payments (vendor_id, plan, amount_ngn, amount_usd, method, reference, status, "
                "period_start, period_end, created_at) VALUES (?, ?, ?, ?, 'paystack_test', ?, 'paid', ?, ?, ?)",
                (store_id, spec["plan"], plan["fee_ngn"], plan["fee_usd"], ref,
                 _iso(created), _iso(period_end), _iso(created)),
            )

        # Attribute any still-unowned seeded products of this store's departments.
        placeholders = ",".join("?" for _ in spec["depts"])
        conn.execute(
            f"UPDATE products SET vendor_id = ? WHERE vendor_id IS NULL AND department_id IN "
            f"(SELECT id FROM departments WHERE slug IN ({placeholders}))",
            [store_id] + list(spec["depts"]),
        )

    # Backfill order items and inquiries that predate vendor attribution.
    conn.execute(
        "UPDATE order_items SET vendor_id = (SELECT p.vendor_id FROM products p WHERE p.id = order_items.product_id) "
        "WHERE vendor_id IS NULL AND product_id IS NOT NULL")
    conn.execute(
        "UPDATE seller_inquiries SET vendor_id = (SELECT p.vendor_id FROM products p WHERE p.id = seller_inquiries.product_id) "
        "WHERE vendor_id IS NULL AND product_id IS NOT NULL")
