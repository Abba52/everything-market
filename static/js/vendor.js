// Everything Market — multi-vendor marketplace: public vendors directory, storefronts,
// vendor registration (test-mode monthly plans) and the vendor dashboard.
import { api } from './api.js';
import { state, money, fmtDate, fmtDateTime, initials, titleCase } from './store.js';
import { navigate } from './router.js';
import {
  esc, icon, toast, openModal, closeModal, productCard, syncChrome, refreshCart,
} from './ui.js';

const DEFAULT_PLANS = [
  { id: 'starter', name: 'Starter', fee_ngn: 5000, fee_usd: 4, listing_limit: 10, tagline: 'Up to 10 listings',
    features: ['Up to 10 listings', 'Storefront page at /store/<slug>', 'Buyer inquiries inbox with replies', 'Monthly billing — test payments only'] },
  { id: 'pro', name: 'Pro', fee_ngn: 15000, fee_usd: 12, listing_limit: null, tagline: 'Unlimited listings',
    features: ['Unlimited listings', 'Storefront page at /store/<slug>', 'Buyer inquiries inbox with replies', 'Featured placement in the Vendors directory', 'Monthly billing — test payments only'] },
];

const VENDOR_TABS = [
  { id: 'products', label: 'My Products', icon: 'tag' },
  { id: 'orders', label: 'My Orders', icon: 'package' },
  { id: 'inquiries', label: 'Buyer Inquiries', icon: 'inbox' },
  { id: 'store', label: 'Store & Billing', icon: 'card' },
];

function ngn(v) { return '₦' + Number(v || 0).toLocaleString('en-NG'); }
function usd(v) { return '$' + Number(v || 0).toLocaleString('en-US'); }
function planBadge(planId, planName) {
  return `<span class="plan-badge ${planId === 'pro' ? 'pro' : 'starter'}">${esc(planName || (planId === 'pro' ? 'Pro' : 'Starter'))}</span>`;
}
function statusChipVendor(status) {
  const labels = { active: 'Active', trial: 'Trial', past_due: 'Past due', suspended: 'Suspended' };
  return `<span class="v-status" data-status="${esc(status)}">${esc(labels[status] || status)}</span>`;
}
function deniedHtml(code, title, message, href, cta) {
  return `<div class="container page-wrap">
    <div class="empty" style="max-width:620px;margin:36px auto">
      <div class="empty-ic">${icon('shield', 24)}</div>
      <div class="kicker" style="margin-top:10px">${code}</div>
      <h3 style="font-size:26px">${esc(title)}</h3>
      <p>${esc(message)}</p>
      <a class="btn btn-primary" href="${href}" data-link>${esc(cta)}</a>
    </div>
  </div>`;
}
function planSummaryCard(p) {
  return `<div class="plan-card">
    <div class="plan-top"><strong>${esc(p.name)}</strong>${p.id === 'pro' ? '<span class="plan-badge pro">Pro</span>' : '<span class="plan-badge starter">Starter</span>'}</div>
    <div class="plan-price">${ngn(p.fee_ngn)} <span>or ${usd(p.fee_usd)} / month</span></div>
    <div class="plan-tagline">${esc(p.tagline || '')}</div>
    <ul class="plan-features">${(p.features || []).map((f) => `<li>${icon('check', 13)} ${esc(f)}</li>`).join('')}</ul>
  </div>`;
}

/* ====================================================================== */
/*  PUBLIC: VENDORS DIRECTORY (/vendors)                                  */
/* ====================================================================== */
function vendorCardHtml(v) {
  const accent = v.accent || '#2563eb';
  return `<a class="vendor-card" href="/store/${esc(v.slug)}" data-link style="--accent:${esc(accent)}">
    <div class="v-cover"><span class="v-avatar" style="background:${esc(accent)}">${initials(v.store_name)}</span></div>
    <div class="v-body">
      <div class="v-head">
        <h3>${esc(v.store_name)}</h3>
        ${planBadge(v.plan, v.plan_name)}
      </div>
      <p class="v-desc">${esc(v.description || 'No store bio yet.')}</p>
      <div class="v-meta">
        ${v.location ? `<span>${icon('pin', 13)} ${esc(v.location)}</span>` : ''}
        <span>${icon('tag', 13)} ${v.product_count} listing${v.product_count === 1 ? '' : 's'}</span>
      </div>
      <span class="dept-more">Visit store ${icon('arrowRight', 15)}</span>
    </div>
  </a>`;
}

export async function renderVendors(view) {
  const data = await api.vendors();
  const vendors = data.vendors || [];
  const plans = (data.plans && data.plans.length) ? data.plans : (state.config.vendor_plans || DEFAULT_PLANS);
  view.innerHTML = `<div class="container page-wrap fade-up">
    <div class="page-head vendors-head">
      <div>
        <div class="kicker">Marketplace stores</div>
        <h1>Vendor stores on Everything Market</h1>
        <p class="page-sub">Independent stores selling across Cars, Food, Clothes &amp; Shoes, Gadgets, Home &amp; Living and Digital.
          Browse a storefront — or open your own in a few minutes.</p>
      </div>
      <a class="btn btn-primary btn-sm" href="/become-vendor" data-link>${icon('spark', 15)} Sell on Everything Market</a>
    </div>
    ${vendors.length
      ? `<div class="vendor-grid">${vendors.map(vendorCardHtml).join('')}</div>`
      : `<div class="empty"><div class="empty-ic">${icon('home', 24)}</div><h3>No stores yet</h3>
          <p>Be the first vendor on Everything Market.</p>
          <a class="btn btn-primary btn-sm" href="/become-vendor" data-link>Become a vendor</a></div>`}
    <section class="card plan-strip">
      <div class="section-head" style="margin-bottom:14px">
        <div><div class="kicker">Monthly plans</div><h2 style="margin:4px 0 0">Simple pricing for sellers</h2></div>
        <a class="btn btn-ghost btn-sm" href="/become-vendor" data-link>${icon('home', 15)} Open a store</a>
      </div>
      <div class="plan-cards">${plans.map(planSummaryCard).join('')}</div>
      <p class="form-note" style="margin:12px 0 0">${icon('shield', 13)} DEMO STORE · Test Payments Only — no real card is charged. Plans renew every 30 days in test mode.</p>
    </section>
  </div>`;
}

/* ====================================================================== */
/*  PUBLIC: VENDOR STOREFRONT (/store/<slug>)                             */
/* ====================================================================== */
export async function renderStore(view, slug) {
  let data;
  try {
    data = await api.vendorStorefront(slug);
  } catch (e) {
    view.innerHTML = `<div class="container page-wrap">
      <div class="empty" style="max-width:620px;margin:40px auto">
        <div class="empty-ic">${icon('home', 24)}</div>
        <h3 style="font-size:26px">Store not found</h3>
        <p>This vendor store doesn't exist or isn't available right now.</p>
        <a class="btn btn-primary" href="/vendors" data-link>Browse all vendor stores</a>
      </div>
    </div>`;
    return;
  }
  const { store: s, products } = data;
  const accent = s.accent || '#2563eb';
  view.innerHTML = `<div class="container page-wrap fade-up">
    <div class="page-crumbs">
      <a href="/" data-link>Home</a><span>/</span>
      <a href="/vendors" data-link>Vendors</a><span>/</span>
      <span>${esc(s.store_name)}</span>
    </div>
    <div class="store-hero" style="--accent:${esc(accent)}">
      <div class="store-hero-main">
        <span class="store-avatar">${initials(s.store_name)}</span>
        <div style="min-width:0">
          <div class="store-badges">
            ${planBadge(s.plan, s.plan_name)}
            <span class="v-status" data-status="${esc(s.subscription_status)}">${s.subscription_status === 'active' ? 'Active store' : esc(titleCase(s.subscription_status))}</span>
            <span class="store-demo">DEMO STORE · TEST PAYMENTS</span>
          </div>
          <h1>${esc(s.store_name)}</h1>
          <p class="store-bio">${esc(s.description || 'This store has not added a bio yet.')}</p>
          <div class="store-meta">
            ${s.location ? `<span>${icon('pin', 14)} ${esc(s.location)}</span>` : ''}
            ${s.phone ? `<span>${icon('chat', 14)} ${esc(s.phone)}</span>` : ''}
            ${s.email ? `<span>${icon('inbox', 14)} ${esc(s.email)}</span>` : ''}
            <span>${icon('tag', 14)} ${s.product_count} listing${s.product_count === 1 ? '' : 's'}</span>
            <span>${icon('clock', 14)} Selling since ${fmtDate(s.created_at)}</span>
          </div>
        </div>
      </div>
      <div class="store-hero-side">
        <a class="btn btn-ghost btn-sm" href="/vendors" data-link>${icon('arrowLeft', 15)} All stores</a>
      </div>
    </div>

    <div class="section-head" style="margin-top:28px">
      <div>
        <div class="kicker">${esc(s.plan_name)} plan storefront</div>
        <h2>${products.length} listing${products.length === 1 ? '' : 's'} from ${esc(s.store_name)}</h2>
      </div>
    </div>
    ${products.length
      ? `<div class="product-grid">${products.map(productCard).join('')}</div>`
      : `<div class="empty"><div class="empty-ic">${icon('box', 24)}</div><h3>No listings yet</h3>
          <p>This store hasn't published any listings yet — check back soon.</p></div>`}
  </div>`;
}

/* ====================================================================== */
/*  PUBLIC: BECOME A VENDOR (/become-vendor)                              */
/* ====================================================================== */
export async function renderBecomeVendor(view) {
  if (state.user && state.user.role === 'vendor') { navigate('/vendor', { replace: true }); return; }
  let plans = state.config.vendor_plans || DEFAULT_PLANS;
  try {
    const v = await api.vendors();
    if (v.plans && v.plans.length) plans = v.plans;
  } catch (e) { /* fall back to defaults */ }
  let selectedPlan = 'starter';
  const planById = (id) => plans.find((p) => p.id === id) || plans[0];

  view.innerHTML = `<div class="container page-wrap fade-up">
    <div class="page-head">
      <div class="kicker">Sell on Everything Market</div>
      <h1>Open your vendor store</h1>
      <p class="page-sub">Pick a monthly plan, set up your storefront and start listing in minutes. Vendor accounts manage their own
        store only — they never get admin access to the marketplace.</p>
    </div>
    <div class="become-grid">
      <div class="card">
        <form id="vendor-register-form" novalidate>
          <h2 class="card-title">${icon('home', 17)} 1 · Store details</h2>
          <div class="form-grid">
            <div class="field span-2"><label for="vr-store-name">Store name</label>
              <input class="input" id="vr-store-name" name="store_name" required minlength="2" maxlength="80" placeholder="e.g. Ada Gadgets &amp; Parts"></div>
            <div class="field span-2"><label for="vr-slug">Store URL</label>
              <div class="slug-prefix"><span>/store/</span><input class="input" id="vr-slug" name="slug" maxlength="80" placeholder="auto from store name" autocomplete="off"></div></div>
            <div class="field span-2"><label for="vr-desc">Store bio</label>
              <textarea class="input" id="vr-desc" name="description" rows="3" maxlength="1000" placeholder="What do you sell? Where are you based?"></textarea></div>
            <div class="field"><label for="vr-phone">Store phone</label>
              <input class="input" id="vr-phone" name="phone" maxlength="40" value="+234 806 611 8474"></div>
            <div class="field"><label for="vr-location">Location</label>
              <input class="input" id="vr-location" name="location" maxlength="120" placeholder="e.g. Lekki, Lagos"></div>
          </div>

          <h2 class="card-title" style="margin-top:12px">${icon('user', 17)} 2 · Vendor account</h2>
          <div class="form-grid">
            <div class="field"><label for="vr-owner">Owner full name</label>
              <input class="input" id="vr-owner" name="name" required minlength="2" maxlength="80" autocomplete="name" value="${esc(state.user ? state.user.name : '')}"></div>
            <div class="field"><label for="vr-email">Account email</label>
              <input class="input" id="vr-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com"></div>
            <div class="field"><label for="vr-password">Password</label>
              <input class="input" id="vr-password" name="password" type="password" required minlength="8" autocomplete="new-password" placeholder="At least 8 characters"></div>
            <div class="field"><label for="vr-confirm">Confirm password</label>
              <input class="input" id="vr-confirm" name="confirm" type="password" required autocomplete="new-password" placeholder="Repeat your password"></div>
          </div>
          ${state.user ? `<p class="form-note">${icon('info', 13)} You're signed in as <strong>${esc(state.user.name)}</strong> (${esc(state.user.role)}). Creating a vendor store signs
            this browser in to the new vendor account — use an email that isn't already registered.</p>` : ''}

          <h2 class="card-title" style="margin-top:12px">${icon('card', 17)} 3 · Monthly plan</h2>
          <div class="plan-cards" id="vr-plans">
            ${plans.map((p) => `<label class="plan-pick ${p.id === selectedPlan ? 'selected' : ''}" data-plan="${esc(p.id)}">
              <input type="radio" name="plan" value="${esc(p.id)}" ${p.id === selectedPlan ? 'checked' : ''}>
              <div class="plan-pick-body">
                <div class="plan-top"><strong>${esc(p.name)}</strong>${p.id === 'pro' ? '<span class="plan-badge pro">Pro</span>' : '<span class="plan-badge starter">Starter</span>'}</div>
                <div class="plan-price">${ngn(p.fee_ngn)} <span>or ${usd(p.fee_usd)} / month</span></div>
                <div class="plan-tagline">${esc(p.tagline || '')}</div>
                <ul class="plan-features">${(p.features || []).map((f) => `<li>${icon('check', 13)} ${esc(f)}</li>`).join('')}</ul>
              </div>
            </label>`).join('')}
          </div>

          <h2 class="card-title" style="margin-top:22px">${icon('shield', 17)} 4 · Test monthly checkout</h2>
          <div class="test-checkout">
            <div class="test-card-row">
              <label class="radio-card"><input type="radio" name="payment_method" value="paystack_test" checked><span>${icon('card', 17)} Paystack (Test)</span></label>
              <label class="radio-card"><input type="radio" name="payment_method" value="stripe_test"><span>${icon('card', 17)} Stripe Card (Test)</span></label>
            </div>
            <p class="form-note" style="margin:10px 0 12px"><strong>DEMO STORE · Test Payments Only — no real card charged.</strong>
              This is a simulated checkout: no card details are collected and no real payment processor is contacted.</p>
            <div id="vr-error"></div>
            <button class="btn btn-primary btn-block" type="submit" id="vr-submit">Start selling — ${esc(planById(selectedPlan).name)} · ${ngn(planById(selectedPlan).fee_ngn)}/${usd(planById(selectedPlan).fee_usd)} a month</button>
          </div>
        </form>
      </div>
      <aside class="card become-summary" id="vr-summary"></aside>
    </div>
  </div>`;

  const form = document.getElementById('vendor-register-form');
  const errBox = document.getElementById('vr-error');
  const slugInput = document.getElementById('vr-slug');
  const nameInput = document.getElementById('vr-store-name');
  const submitBtn = document.getElementById('vr-submit');
  const summary = document.getElementById('vr-summary');

  const paintSummary = () => {
    const p = planById(selectedPlan);
    summary.innerHTML = `<div class="kicker">Order summary</div>
      <h2 class="card-title" style="margin:8px 0 12px">${esc(p.name)} plan</h2>
      <div class="sum-row"><span>Monthly subscription</span><strong>${ngn(p.fee_ngn)}</strong></div>
      <div class="sum-row"><span>USD equivalent</span><span>${usd(p.fee_usd)} / month</span></div>
      <div class="sum-row"><span>Listings</span><span>${p.listing_limit ? 'Up to ' + p.listing_limit : 'Unlimited'}</span></div>
      <div class="sum-row"><span>Billing period</span><span>30 days, renews monthly</span></div>
      <div class="sum-row total"><span>Due today (test)</span><strong>${ngn(p.fee_ngn)} · ${usd(p.fee_usd)}</strong></div>
      <div class="demo-box" style="margin-top:14px">${icon('shield', 13)} <strong>DEMO STORE · Test Payments Only</strong><br>
        No real card is charged. A test payment record (SUB-TEST-…) is saved to your billing history.</div>
      <ul class="plan-features" style="margin-top:14px">${(p.features || []).map((f) => `<li>${icon('check', 13)} ${esc(f)}</li>`).join('')}</ul>
      <p class="form-note" style="margin-top:12px">Already selling elsewhere? You keep ownership of your storefront at
        <code>/store/&lt;your-slug&gt;</code> and can switch plans any time from Store &amp; Billing.</p>`;
    submitBtn.textContent = `Start selling — ${p.name} · ${ngn(p.fee_ngn)}/${usd(p.fee_usd)} a month`;
  };
  paintSummary();

  form.querySelectorAll('input[name="plan"]').forEach((r) => {
    r.addEventListener('change', () => {
      selectedPlan = r.value;
      form.querySelectorAll('.plan-pick').forEach((el) => el.classList.toggle('selected', el.dataset.plan === selectedPlan));
      paintSummary();
    });
  });
  form.querySelectorAll('input[name="payment_method"]').forEach((r) => {
    r.addEventListener('change', () => {
      form.querySelectorAll('.test-card-row .radio-card').forEach((el) => el.classList.toggle('selected', el.querySelector('input').checked));
    });
  });
  document.querySelector('.test-card-row .radio-card')?.classList.add('selected');

  nameInput.addEventListener('input', () => {
    if (!slugInput.dataset.touched) {
      slugInput.value = nameInput.value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 80);
    }
  });
  slugInput.addEventListener('input', () => { slugInput.dataset.touched = '1'; });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    errBox.innerHTML = '';
    const fd = new FormData(form);
    if ((fd.get('password') || '').length < 8) {
      errBox.innerHTML = '<div class="form-error">Password must be at least 8 characters.</div>';
      return;
    }
    if (fd.get('password') !== fd.get('confirm')) {
      errBox.innerHTML = '<div class="form-error">Passwords do not match.</div>';
      return;
    }
    if (!(fd.get('store_name') || '').trim()) {
      errBox.innerHTML = '<div class="form-error">Enter a store name.</div>';
      return;
    }
    const payload = {
      name: fd.get('name'), email: fd.get('email'), password: fd.get('password'),
      store_name: fd.get('store_name'), slug: (fd.get('slug') || '').trim() || undefined,
      description: fd.get('description') || '', phone: fd.get('phone') || '', location: fd.get('location') || '',
      plan: selectedPlan, payment_method: fd.get('payment_method') || 'paystack_test',
    };
    submitBtn.disabled = true;
    submitBtn.textContent = 'Charging test card…';
    try {
      const res = await api.registerVendor(payload);
      state.user = res.user;
      syncChrome();
      await refreshCart();
      toast(`Store live! ${res.store.store_name} is open for business.`, 'success');
      navigate('/vendor');
    } catch (err) {
      errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
      submitBtn.disabled = false;
      paintSummary();
    }
  });
}

/* ====================================================================== */
/*  VENDOR DASHBOARD (/vendor) — own store only, never admin              */
/* ====================================================================== */
function parseSpecs(text) {
  const out = {};
  String(text || '').split('\n').forEach((line) => {
    const idx = line.indexOf(':');
    if (idx <= 0) return;
    const key = line.slice(0, idx).trim();
    const raw = line.slice(idx + 1).trim();
    if (!key || !raw) return;
    out[key] = raw.includes(' | ') ? raw.split(' | ').map((s) => s.trim()).filter(Boolean) : raw;
  });
  return out;
}
function specsToText(attrs) {
  return Object.entries(attrs || {}).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(' | ') : v}`).join('\n');
}

export async function renderVendorDashboard(view, params) {
  if (!state.user) {
    view.innerHTML = deniedHtml(401, 'Sign in required', 'The vendor dashboard is for registered vendor stores. Sign in with your vendor account to continue.', '/login?next=/vendor', 'Sign in');
    return;
  }
  if (state.user.role !== 'vendor') {
    const isAdmin = state.user.role === 'admin';
    view.innerHTML = deniedHtml(403, 'Vendors only', isAdmin
      ? 'This is the vendor dashboard — vendor accounts only. As an admin, use the Admin dashboard instead.'
      : "This dashboard is for vendor accounts only. Open a vendor store from “Sell on Everything Market”.",
      isAdmin ? '/admin' : '/become-vendor', isAdmin ? 'Go to Admin dashboard' : 'Become a vendor');
    return;
  }

  const requested = params.get('tab') || 'products';
  const tab = VENDOR_TABS.some((t) => t.id === requested) ? requested : 'products';

  view.innerHTML = `<div class="container page-wrap">
    <div class="admin-head">
      <div>
        <div class="kicker">Vendor dashboard</div>
        <h1 style="margin:6px 0 6px" id="v-store-title">${esc(state.user.vendor ? state.user.vendor.store_name : 'Your store')}</h1>
        <div class="vendor-head-tags" id="v-head-tags"></div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <a class="btn btn-ghost btn-sm" href="/" data-link>${icon('arrowLeft', 15)} View store</a>
        <span class="demo-pill" style="color:#b45309;background:#fff7ed;border-color:#fdba74"><span class="dot" style="background:#ea580c"></span> TEST MODE</span>
      </div>
    </div>
    <div class="admin-tabs" id="vendor-tabs"></div>
    <div id="vendor-content"><div class="spinner"></div></div>
  </div>`;

  const content = document.getElementById('vendor-content');
  const tabsEl = document.getElementById('vendor-tabs');
  const headTags = document.getElementById('v-head-tags');
  let storeInfo = state.user.vendor;
  let openInquiries = 0;

  const paintHeader = () => {
    if (!storeInfo) return;
    document.getElementById('v-store-title').textContent = storeInfo.store_name;
    headTags.innerHTML = `<span class="vendor-badge">${icon('tag', 12)} Vendor Account</span>
      ${planBadge(storeInfo.plan, storeInfo.plan_name)}
      ${statusChipVendor(storeInfo.subscription_status)}
      <a class="btn btn-ghost btn-xs" href="/store/${esc(storeInfo.slug)}" data-link>${icon('home', 13)} View my storefront</a>`;
    if (state.user) state.user.vendor = { ...(state.user.vendor || {}), ...storeInfo };
  };
  const paintTabs = () => {
    tabsEl.innerHTML = VENDOR_TABS.map((t) => `<a class="tab ${t.id === tab ? 'active' : ''}" href="/vendor?tab=${t.id}" data-link>${icon(t.icon, 15)} ${t.label}${t.id === 'inquiries' && openInquiries ? `<span class="n">${openInquiries}</span>` : ''}</a>`).join('');
  };

  let load = async () => {};
  const reload = async () => { await load(); };

  try {
    const res = await api.vendor.store();
    storeInfo = res.store;
    paintHeader();
  } catch (e) { /* header keeps session data */ }
  paintTabs();

  /* --------------------------------------------------------- PRODUCTS --- */
  const openProductModal = async (product) => {
    const isEdit = !!product;
    let assets = [];
    try { assets = (await api.vendor.assets()).assets; } catch (e) { assets = []; }
    const imgList = assets.length ? assets : ['/static/img/products/placeholder.png'];
    if (product && product.image && !imgList.includes(product.image)) imgList.unshift(product.image);
    const depts = state.departments;
    const selDept = product ? product.department.id : (depts[0] ? depts[0].id : '');
    const dollars = (cents) => (cents === null || cents === undefined ? '' : (cents / 100).toFixed(2));
    const curImg = product ? product.image : imgList[0];

    openModal(`
      <div class="modal-head"><h3>${isEdit ? 'Edit listing' : 'New listing'}</h3><button class="icon-btn" type="button" data-modal-close aria-label="Close">${icon('close', 18)}</button></div>
      <p class="modal-sub">Listings go live immediately in your storefront, its department and search. Sold by <strong>${esc(storeInfo.store_name)}</strong>.</p>
      <form id="vendor-listing-form">
        <div class="form-grid">
          <div class="field span-2"><label for="vp-name">Name</label><input class="input" id="vp-name" name="name" required minlength="2" maxlength="120" value="${esc(product ? product.name : '')}" placeholder="e.g. Anker 20,000 mAh Power Bank"></div>
          <div class="field"><label for="vp-dept">Department</label><select class="input" id="vp-dept" name="department_id" required>
            ${depts.map((d) => `<option value="${d.id}" ${String(d.id) === String(selDept) ? 'selected' : ''}>${esc(d.name)}</option>`).join('')}
          </select></div>
          <div class="field"><label for="vp-sub">Sub-category (optional)</label><input class="input" id="vp-sub" name="subcategory" maxlength="60" value="${esc(product ? product.subcategory || '' : '')}" placeholder="e.g. Phones, Shoes, Lighting"></div>
          <div class="field span-2"><label for="vp-tagline">Tagline</label><input class="input" id="vp-tagline" name="tagline" maxlength="160" value="${esc(product ? product.tagline : '')}" placeholder="One line that sells it"></div>
          <div class="field span-2"><label for="vp-desc">Description</label><textarea class="input" id="vp-desc" name="description" maxlength="5000" rows="3">${esc(product ? product.description : '')}</textarea></div>
          <div class="field"><label for="vp-price">Price (USD $)</label><input class="input" id="vp-price" name="price" type="number" step="0.01" min="0" required value="${esc(dollars(product ? product.price_cents : 0))}"></div>
          <div class="field"><label for="vp-compare">Compare-at price (USD $, optional)</label><input class="input" id="vp-compare" name="compare_at" type="number" step="0.01" min="0" value="${esc(dollars(product ? product.compare_at_cents : null))}"></div>
          <div class="field"><label for="vp-stock">Stock</label><input class="input" id="vp-stock" name="stock" type="number" min="0" required value="${product ? product.stock : 10}"></div>
          <div class="field"><label for="vp-badge">Badge (optional)</label><input class="input" id="vp-badge" name="badge" maxlength="40" value="${esc(product ? product.badge || '' : '')}" placeholder="New, Bestseller…"></div>
          <div class="field span-2"><label for="vp-image">Artwork — choose from the preset art library</label>
            <div class="img-pick">
              <img id="vp-img-preview" class="img-pick-preview" src="${esc(curImg)}" alt="Artwork preview">
              <select class="input" id="vp-image" name="image">
                ${imgList.map((a) => `<option value="${esc(a)}" ${curImg === a ? 'selected' : ''}>${esc(a.split('/').pop())}</option>`).join('')}
              </select>
            </div>
            <div class="img-pick-note">Preset artwork only — no external uploads or hotlinked images.</div>
          </div>
          <div class="field"><label for="vp-deposit">Reservation deposit ($, cars only)</label><input class="input" id="vp-deposit" name="deposit" type="number" step="0.01" min="0" value="${esc(dollars(product ? product.deposit_cents : null))}" placeholder="e.g. 500"></div>
          <div class="field"><label>&nbsp;</label>
            <div style="display:flex;gap:16px;padding-top:10px">
              <label style="display:flex;gap:6px;align-items:center;font-weight:600;font-size:13.5px"><input type="checkbox" name="active" ${!product || product.active ? 'checked' : ''}> Active (visible in store)</label>
            </div>
          </div>
          <div class="field span-2"><label for="vp-specs">Specs — one per line as <code>Key: Value</code> (e.g. <code>Capacity: 20,000 mAh</code>)</label>
            <textarea class="input" id="vp-specs" name="specs" rows="4" style="font-family:var(--mono);font-size:12.5px" placeholder="Capacity: 20,000 mAh&#10;Ports: USB-C, USB-A">${esc(product ? specsToText(product.attrs) : '')}</textarea>
          </div>
        </div>
        <div id="vp-form-error"></div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:6px">
          <button class="btn btn-ghost btn-sm" type="button" data-modal-close>Cancel</button>
          <button class="btn btn-primary btn-sm" type="submit">${isEdit ? 'Save changes' : 'Publish listing'}</button>
        </div>
      </form>`, { wide: true });

    const form = document.getElementById('vendor-listing-form');
    const imgSel = document.getElementById('vp-image');
    const imgPrev = document.getElementById('vp-img-preview');
    imgSel.addEventListener('change', () => { imgPrev.src = imgSel.value; });
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const errBox = document.getElementById('vp-form-error');
      const btn = form.querySelector('button[type=submit]');
      const price = parseFloat(fd.get('price'));
      const compare = fd.get('compare_at') ? parseFloat(fd.get('compare_at')) : null;
      const deposit = fd.get('deposit') ? parseFloat(fd.get('deposit')) : null;
      const stock = parseInt(fd.get('stock') || '0', 10);
      if (Number.isNaN(price) || price < 0) { errBox.innerHTML = '<div class="form-error">Enter a valid price.</div>'; return; }
      if (Number.isNaN(stock) || stock < 0) { errBox.innerHTML = '<div class="form-error">Stock must be a whole number of 0 or more.</div>'; return; }
      const payload = {
        name: fd.get('name'), department_id: Number(fd.get('department_id')),
        subcategory: (fd.get('subcategory') || '').trim() || null,
        tagline: fd.get('tagline') || '', description: fd.get('description') || '',
        price_cents: Math.round(price * 100),
        compare_at_cents: compare !== null && !Number.isNaN(compare) && compare > 0 ? Math.round(compare * 100) : null,
        stock, badge: (fd.get('badge') || '').trim() || null,
        image: fd.get('image'),
        deposit_cents: deposit !== null && !Number.isNaN(deposit) && deposit > 0 ? Math.round(deposit * 100) : null,
        attrs: parseSpecs(fd.get('specs') || ''),
        options: product ? (product.options || []) : [],
        active: fd.get('active') === 'on',
      };
      btn.disabled = true;
      try {
        if (isEdit) await api.vendor.updateProduct(product.id, payload);
        else await api.vendor.createProduct(payload);
        closeModal();
        toast(isEdit ? 'Listing updated' : 'Listing published to your store', 'success');
        await reload();
      } catch (err) {
        errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
        btn.disabled = false;
      }
    });
  };

  const confirmDeleteListing = (p) => {
    openModal(`
      <div class="modal-head"><h3>Delete “${esc(p.name)}”?</h3><button class="icon-btn" type="button" data-modal-close aria-label="Close">${icon('close', 18)}</button></div>
      <p class="modal-sub">This removes the listing from your storefront, search and carts. Past orders keep their item snapshots.</p>
      <div style="display:flex;gap:8px;justify-content:flex-end">
        <button class="btn btn-ghost btn-sm" type="button" data-modal-close>Cancel</button>
        <button class="btn btn-danger btn-sm" type="button" id="confirm-del-vlisting">${icon('trash', 14)} Delete listing</button>
      </div>`);
    document.getElementById('confirm-del-vlisting').addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      btn.textContent = 'Deleting…';
      try {
        await api.vendor.deleteProduct(p.id);
        closeModal();
        toast('Listing deleted', 'success');
        await reload();
      } catch (err) {
        closeModal();
        toast(err.message, 'error');
      }
    });
  };

  const productsTab = async () => {
    await refreshDepartmentsSafe();
    const { products, usage } = await api.vendor.products();
    const cap = usage.limit;
    const usageText = cap ? `${usage.plan_name} plan · ${usage.count} of ${cap} listings used` : `${usage.plan_name} plan · ${usage.count} listings (unlimited)`;
    content.innerHTML = `
      <div class="admin-toolbar">
        <div class="left">
          <span class="plan-usage ${cap && usage.count >= cap ? 'full' : ''}">${icon('tag', 14)} ${esc(usageText)}</span>
          <span class="muted" style="font-size:13px">Only listings that belong to ${esc(storeInfo.store_name)} appear here</span>
        </div>
        <button class="btn btn-primary btn-sm" id="add-vlisting-btn" type="button">${icon('plus', 15)} Add listing</button>
      </div>
      ${products.length ? `<div class="table-wrap fade-up">
        <table class="data">
          <thead><tr><th>Listing</th><th>Department</th><th>Price</th><th>Stock</th><th>Status</th><th style="text-align:right">Actions</th></tr></thead>
          <tbody id="vlistings-body">
            ${products.map((p) => `<tr>
              <td><div class="cell-flex"><img class="thumb" src="${p.image}" alt=""><div><div class="cell-name">${esc(p.name)}</div><div class="cell-sub">${esc(p.slug)}</div></div></div></td>
              <td style="white-space:nowrap"><span class="color-dot" style="background:${esc(p.department.accent)}"></span>${esc(p.department.name)}</td>
              <td><strong>${money(p.price_cents)}</strong>${p.compare_at_cents ? `<div class="cell-sub" style="text-decoration:line-through">${money(p.compare_at_cents)}</div>` : ''}</td>
              <td><span class="stock-tag ${p.stock === 0 ? 'out' : (p.stock <= (state.config.low_stock_threshold || 5) ? 'low' : '')}">${p.stock} in stock</span></td>
              <td>${p.active ? '<span class="status-chip" data-status="delivered">Active</span>' : '<span class="status-chip" data-status="placed">Hidden</span>'}</td>
              <td style="text-align:right;white-space:nowrap">
                <a class="icon-action" href="/item/${esc(p.slug)}" data-link title="View listing" target="_blank">${icon('arrowRight', 15)}</a>
                <button class="icon-action" type="button" data-edit-vlisting="${p.id}" title="Edit listing">${icon('edit', 15)}</button>
                <button class="icon-action danger" type="button" data-delete-vlisting="${p.id}" title="Delete listing">${icon('trash', 15)}</button>
              </td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>` : `<div class="empty" style="padding:46px 20px"><div class="empty-ic">${icon('tag', 24)}</div>
        <h3>No listings yet</h3><p>Add your first listing — it appears on your storefront and in its department right away.</p>
        <button class="btn btn-primary btn-sm" type="button" id="add-vlisting-empty">${icon('plus', 15)} Add your first listing</button></div>`}`;

    const onAddClick = () => {
      if (cap !== null && usage.count >= cap) {
        toast(`${usage.plan_name} plan is full (${cap} listings). Upgrade to Pro in Store & Billing.`, 'error');
        return;
      }
      openProductModal(null);
    };
    document.getElementById('add-vlisting-btn')?.addEventListener('click', onAddClick);
    document.getElementById('add-vlisting-empty')?.addEventListener('click', onAddClick);
    content.querySelectorAll('[data-edit-vlisting]').forEach((b) => {
      b.addEventListener('click', () => openProductModal(products.find((p) => String(p.id) === String(b.dataset.editVlisting))));
    });
    content.querySelectorAll('[data-delete-vlisting]').forEach((b) => {
      b.addEventListener('click', () => confirmDeleteListing(products.find((p) => String(p.id) === String(b.dataset.deleteVlisting))));
    });
  };

  /* ----------------------------------------------------------- ORDERS --- */
  const ordersTab = async () => {
    const { orders, summary } = await api.vendor.orders();
    content.innerHTML = `
      <div class="kpi-grid fade-up">
        <div class="kpi accent"><div class="label">Orders with your items</div><div class="value">${summary.orders}</div><div class="sub">across all departments you sell in</div><span class="kpi-ic">${icon('package', 18)}</span></div>
        <div class="kpi"><div class="label">Units sold</div><div class="value">${summary.units}</div><div class="sub">your line items only</div><span class="kpi-ic">${icon('tag', 18)}</span></div>
        <div class="kpi"><div class="label">Your items subtotal</div><div class="value">${money(summary.revenue_cents)}</div><div class="sub">before marketplace shipping &amp; VAT</div><span class="kpi-ic">${icon('chart', 18)}</span></div>
      </div>
      <div class="admin-toolbar">
        <div class="left"><span class="muted" style="font-size:13.5px">Only orders containing your listings are shown — each one lists your own line items and your subtotal only.</span></div>
      </div>
      ${orders.length ? `<div class="table-wrap fade-up">
        <table class="data">
          <thead><tr><th>Tracking</th><th>Buyer</th><th>Your items</th><th>Your subtotal</th><th>Order status</th><th>Placed</th></tr></thead>
          <tbody>
            ${orders.map((o) => `<tr>
              <td><span class="order-code">${esc(o.tracking_code)}</span></td>
              <td><div class="cell-name">${esc(o.customer_name)}</div><div class="cell-sub">${esc(o.email)}</div>
                  <div class="cell-sub">${esc([o.address, o.city, o.state].filter(Boolean).join(', '))}</div></td>
              <td style="max-width:240px"><div class="cell-sub" style="font-size:12.5px;color:var(--ink-2)">${o.items.map((i) => `${esc(i.name)} ×${i.quantity}${i.variant ? ` (${esc(i.variant)})` : ''}`).join(', ')}</div></td>
              <td><strong>${money(o.vendor_subtotal_cents)}</strong><div class="cell-sub">${o.vendor_units} unit${o.vendor_units === 1 ? '' : 's'}</div></td>
              <td><span class="status-chip" data-status="${esc(o.status)}">${esc(titleCase(o.status))}</span></td>
              <td class="muted" style="white-space:nowrap">${fmtDate(o.created_at)}</td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>` : `<div class="empty" style="padding:46px 20px"><div class="empty-ic">${icon('package', 24)}</div>
        <h3>No orders yet</h3><p>When a buyer checks out with one of your listings, the order lands here with your line items.</p></div>`}`;
  };

  /* -------------------------------------------------------- INQUIRIES --- */
  const inquiriesTab = async () => {
    const { inquiries, open_count } = await api.vendor.inquiries();
    openInquiries = open_count;
    paintTabs();
    content.innerHTML = `
      <div class="admin-toolbar">
        <div class="left"><span class="muted" style="font-size:13.5px">${inquiries.length} inquiries sent to your listings · replies are saved and appear in the buyer's account page</span></div>
      </div>
      <div class="inq-grid fade-up">
        ${inquiries.length ? inquiries.map((i) => `<div class="inq-card">
          <div class="inq-top">
            <div class="inq-prod">
              ${i.product_image ? `<img src="${i.product_image}" alt="">` : ''}
              <div>
                <div style="font-weight:700;font-size:14px">${i.product_slug ? `<a href="/item/${i.product_slug}" data-link target="_blank" style="color:inherit">${esc(i.product_name || 'Listing')}</a>` : esc(i.product_name || 'Listing removed')}</div>
                <div class="inq-buyer">${esc(i.department_name || '')}</div>
              </div>
            </div>
            <div style="text-align:right;line-height:1.4">
              <div style="font-weight:700;font-size:13px">${esc(i.name)} <span class="muted" style="font-weight:500">· ${esc(i.email)}</span></div>
              <div class="inq-buyer">${fmtDateTime(i.created_at)}</div>
            </div>
            <span class="status-chip" data-status="${esc(i.status)}">${i.status === 'answered' ? 'Answered' : 'Open'}</span>
          </div>
          <p class="inq-msg">${esc(i.message)}</p>
          ${i.replies.length ? `<div class="inq-replies">${i.replies.map((r) => `<div class="reply"><div class="meta">Seller reply · ${fmtDateTime(r.created_at)}</div>${esc(r.body)}</div>`).join('')}</div>` : ''}
          <form class="inq-reply-form" data-vreply-form="${i.id}">
            <textarea class="input" name="body" placeholder="Write a reply — the buyer sees it in My Seller Inquiries…" required></textarea>
            <button class="btn btn-primary btn-sm" type="submit">${icon('chat', 14)} Send reply</button>
          </form>
        </div>`).join('') : `<div class="empty"><div class="empty-ic">${icon('inbox', 24)}</div><h3>No inquiries yet</h3><p>Buyer messages from your listing pages land here. Only inquiries for your own listings are shown.</p></div>`}
      </div>`;

    content.querySelectorAll('[data-vreply-form]').forEach((form) => {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const id = Number(form.dataset.vreplyForm);
        const ta = form.querySelector('textarea');
        const body = ta.value.trim();
        if (!body) return;
        const btn = form.querySelector('button');
        btn.disabled = true;
        btn.textContent = 'Sending…';
        try {
          await api.vendor.replyInquiry(id, body);
          toast('Reply sent — visible in the buyer\'s account', 'success');
          await reload();
        } catch (err) {
          toast(err.message, 'error');
          btn.disabled = false;
          btn.innerHTML = `${icon('chat', 14)} Send reply`;
        }
      });
    });
  };

  /* ---------------------------------------------------- STORE & BILLING --- */
  const storeTab = async () => {
    const { store: s, plans, payments, usage } = await api.vendor.subscription();
    storeInfo = s;
    paintHeader();
    let pickedPlan = s.plan;
    const pl = plans.find((p) => p.id === s.plan) || plans[0];
    content.innerHTML = `
      <div class="store-billing-grid fade-up">
        <div class="card" style="margin-bottom:0">
          <h2 class="card-title">${icon('home', 17)} Store profile</h2>
          <p class="form-note">This is what buyers see on your public storefront at <code>/store/${esc(s.slug)}</code>.</p>
          <form id="vs-profile-form">
            <div class="form-grid">
              <div class="field span-2"><label for="vs-name">Store name</label><input class="input" id="vs-name" name="store_name" required minlength="2" maxlength="80" value="${esc(s.store_name)}"></div>
              <div class="field span-2"><label for="vs-desc">Store bio</label><textarea class="input" id="vs-desc" name="description" maxlength="1000" rows="3">${esc(s.description)}</textarea></div>
              <div class="field"><label for="vs-phone">Store phone</label><input class="input" id="vs-phone" name="phone" maxlength="40" value="${esc(s.phone)}"></div>
              <div class="field"><label for="vs-location">Location</label><input class="input" id="vs-location" name="location" maxlength="120" value="${esc(s.location)}"></div>
              <div class="field span-2"><label>Store contact email (your login email)</label><input class="input" value="${esc(s.email)}" disabled></div>
            </div>
            <div id="vs-form-error"></div>
            <div style="display:flex;justify-content:flex-end;gap:8px">
              <a class="btn btn-ghost btn-sm" href="/store/${esc(s.slug)}" data-link>${icon('arrowRight', 15)} Preview storefront</a>
              <button class="btn btn-primary btn-sm" type="submit">Save profile</button>
            </div>
          </form>
        </div>

        <div class="card" style="margin-bottom:0">
          <h2 class="card-title">${icon('card', 17)} Monthly plan &amp; billing</h2>
          <div class="billing-current">
            <div>
              <div class="muted" style="font-size:12px;font-weight:800;letter-spacing:.08em;text-transform:uppercase">Current plan</div>
              <div class="billing-plan">${esc(pl.name)} ${planBadge(pl.id, pl.name)}</div>
              <div class="muted" style="font-size:13px">${pl.listing_limit ? `Up to ${pl.listing_limit} listings` : 'Unlimited listings'} · ${usage.count} used</div>
            </div>
            <div style="text-align:right">
              <div class="billing-price">${ngn(s.monthly_fee_ngn)} <span>/ ${usd(s.monthly_fee_usd)} a month</span></div>
              <div>${statusChipVendor(s.subscription_status)}</div>
              <div class="muted" style="font-size:12.5px;margin-top:4px">Next billing: <strong>${esc(s.next_billing_date || '—')}</strong></div>
            </div>
          </div>
          <form id="vs-plan-form">
            <label class="field-label" style="display:block;font-size:12.5px;font-weight:800;margin:14px 0 8px">Renew or switch plan (test mode)</label>
            <div class="plan-cards">
              ${plans.map((p) => `<label class="plan-pick ${p.id === pickedPlan ? 'selected' : ''}" data-plan="${esc(p.id)}">
                <input type="radio" name="vplan" value="${esc(p.id)}" ${p.id === pickedPlan ? 'checked' : ''}>
                <div class="plan-pick-body">
                  <div class="plan-top"><strong>${esc(p.name)}</strong>${p.id === 'pro' ? '<span class="plan-badge pro">Pro</span>' : '<span class="plan-badge starter">Starter</span>'}</div>
                  <div class="plan-price">${ngn(p.fee_ngn)} <span>or ${usd(p.fee_usd)} / month</span></div>
                  <div class="plan-tagline">${esc(p.tagline || '')}</div>
                </div>
              </label>`).join('')}
            </div>
            <div class="form-grid" style="margin-top:10px">
              <div class="field"><label for="vs-method">Test payment method</label>
                <select class="input" id="vs-method" name="method">
                  <option value="paystack_test">Paystack (Test)</option>
                  <option value="stripe_test">Stripe Card (Test)</option>
                </select></div>
              <div class="field"><label>&nbsp;</label>
                <button class="btn btn-primary" type="submit" id="vs-pay-btn">${icon('card', 15)} Pay &amp; renew — test payment</button></div>
            </div>
            <p class="form-note" style="margin:4px 0 0"><strong>DEMO — Test Payment Only:</strong> no real card is charged. A simulated payment record is added below and the next billing date moves 30 days ahead.</p>
            <div id="vs-plan-error"></div>
          </form>
        </div>
      </div>

      <div class="table-wrap fade-up" style="margin-top:18px">
        <table class="data">
          <thead><tr><th>Reference</th><th>Plan</th><th>Amount</th><th>Method</th><th>Billing period</th><th>Status</th><th>Paid on</th></tr></thead>
          <tbody>
            ${payments.length ? payments.map((p) => `<tr>
              <td><code>${esc(p.reference)}</code></td>
              <td>${planBadge(p.plan, p.plan_name)}</td>
              <td><strong>${ngn(p.amount_ngn)}</strong><div class="cell-sub">${usd(p.amount_usd)}</div></td>
              <td class="cell-sub">${p.method === 'stripe_test' ? 'Stripe (Test)' : 'Paystack (Test)'}</td>
              <td class="cell-sub">${fmtDate(p.period_start)} → ${fmtDate(p.period_end)}</td>
              <td><span class="status-chip" data-status="delivered">${esc(titleCase(p.status))}</span></td>
              <td class="muted" style="white-space:nowrap">${fmtDate(p.created_at)}</td>
            </tr>`).join('') : '<tr><td colspan="7" class="muted">No payments yet.</td></tr>'}
          </tbody>
        </table>
      </div>`;

    const profForm = document.getElementById('vs-profile-form');
    profForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(profForm);
      const errBox = document.getElementById('vs-form-error');
      errBox.innerHTML = '';
      const btn = profForm.querySelector('button[type=submit]');
      btn.disabled = true;
      try {
        const res = await api.vendor.updateStore({
          store_name: fd.get('store_name'), description: fd.get('description') || '',
          phone: fd.get('phone') || '', location: fd.get('location') || '',
        });
        storeInfo = res.store;
        paintHeader();
        toast('Store profile updated', 'success');
        await reload();
      } catch (err) {
        errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
        btn.disabled = false;
      }
    });

    const planForm = document.getElementById('vs-plan-form');
    planForm.querySelectorAll('input[name="vplan"]').forEach((r) => {
      r.addEventListener('change', () => {
        pickedPlan = r.value;
        planForm.querySelectorAll('.plan-pick').forEach((el) => el.classList.toggle('selected', el.dataset.plan === pickedPlan));
      });
    });
    planForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const errBox = document.getElementById('vs-plan-error');
      errBox.innerHTML = '';
      const btn = document.getElementById('vs-pay-btn');
      btn.disabled = true;
      try {
        const res = await api.vendor.pay({ plan: pickedPlan, method: document.getElementById('vs-method').value });
        storeInfo = res.store;
        paintHeader();
        toast(res.message, 'success');
        await reload();
      } catch (err) {
        errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
        btn.disabled = false;
      }
    });
  };

  async function refreshDepartmentsSafe() {
    if (state.departments && state.departments.length) return;
    try {
      const d = await api.departments();
      state.departments = d.departments;
    } catch (e) { /* ignore */ }
  }

  load = async () => {
    content.innerHTML = '<div class="spinner"></div>';
    try {
      if (tab === 'products') await productsTab();
      else if (tab === 'orders') await ordersTab();
      else if (tab === 'inquiries') await inquiriesTab();
      else await storeTab();
    } catch (e) {
      content.innerHTML = `<div class="form-error">${esc(e.message || 'Could not load this tab.')}</div>`;
    }
  };
  await load();
}
