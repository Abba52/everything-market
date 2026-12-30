// Everything Market — page renderers (home, department, item, checkout, track, auth, account)
import { api } from './api.js';
import { state, money, fmtDate, fmtDateTime, initials, titleCase, paymentLabel } from './store.js';
import { navigate } from './router.js';
import {
  esc, icon, starsHtml, toast, openModal, closeModal, statusChip, productCard, deptCard,
  stockTag, addToCart, refreshCart, updateCartUi, syncChrome, refreshDepartments,
} from './ui.js';

/* ====================================================================== */
/*  HOME                                                                  */
/* ====================================================================== */
export async function renderHome(view, params) {
  const q = (params.get('q') || '').trim();

  if (q) {
    const data = await api.products({ q, limit: 60 });
    view.innerHTML = `<div class="container page-wrap fade-up">
      <div class="page-head">
        <div class="kicker">Search</div>
        <h1>Results for “${esc(q)}”</h1>
        <p class="page-sub">${data.total} listing${data.total === 1 ? '' : 's'} found across every department.</p>
      </div>
      ${data.products.length
        ? `<div class="product-grid">${data.products.map(productCard).join('')}</div>`
        : `<div class="empty"><div class="empty-ic">${icon('search', 24)}</div><h3>No matches for “${esc(q)}”</h3><p>Try a different word, or browse the departments below.</p><button class="btn btn-primary" type="button" data-clear-search>Clear search</button></div>`}
      <div style="margin-top:26px"><div class="chips">
        <a class="chip" href="/" data-link>← All departments</a>
        ${state.departments.map((d) => `<a class="chip" href="/department/${d.slug}" data-link style="border-color:${esc(d.accent)}44">${esc(d.name)}</a>`).join('')}
      </div></div>
    </div>`;
    view.querySelector('[data-clear-search]')?.addEventListener('click', () => navigate('/'));
    return;
  }

  const { products: trending } = await api.products({ featured: 1, sort: 'rating', limit: 8 });
  const depts = state.departments;
  const listings = depts.reduce((s, d) => s + d.product_count, 0);

  view.innerHTML = `
  <section class="hero">
    <div class="container hero-inner">
      <div class="hero-copy">
        <span class="eyebrow"><span class="pulse-dot"></span> EVERYTHING MARKET · FLAGSHIP DEMO STORE</span>
        <h1>Everything.<br><span class="accent-word">One Market.</span></h1>
        <p class="hero-sub">Cars, food, fashion, gadgets, home and digital — verified sellers, honest prices in USD or naira, and one checkout that tracks every order from placed to delivered.</p>
        <div class="hero-cta">
          <a class="btn btn-accent" href="#departments">Shop departments ${icon('arrowRight', 16)}</a>
          <a class="btn btn-ghost-light" href="/track" data-link>${icon('package', 16)} Track an order</a>
        </div>
        <div class="hero-stats">
          <div><strong>${depts.length}</strong><span>Departments</span></div>
          <div><strong>${listings}</strong><span>Live listings</span></div>
          <div><strong>USD · ₦</strong><span>Switch currency</span></div>
          <div><strong>24/7</strong><span>Order tracking</span></div>
        </div>
      </div>
      <div class="hero-art" aria-hidden="true">
        <div class="hero-tile t1"><img src="/static/img/products/toyota-camry-2019.png" alt=""><span class="tile-tag">CARS · FROM $8,900</span></div>
        <div class="hero-tile t2"><img src="/static/img/products/iphone-14-pro-256gb.png" alt=""><span class="tile-tag">GADGETS</span></div>
        <div class="hero-tile t3"><img src="/static/img/products/city-runner-sneakers.png" alt=""><span class="tile-tag">CLOTHES & SHOES</span></div>
      </div>
    </div>
  </section>

  <section class="section" id="departments">
    <div class="container">
      <div class="section-head">
        <div>
          <div class="kicker">Shop by department</div>
          <h2>Everything, sorted.</h2>
          <p class="section-sub">From a Camry in Lekki to jollof for ten — each department has its own filters, specs and seller contact. New departments can be added from the admin dashboard anytime.</p>
        </div>
      </div>
      <div class="dept-grid">${depts.map(deptCard).join('')}</div>
    </div>
  </section>

  <section class="section" style="padding-top:12px">
    <div class="container">
      <div class="section-head">
        <div>
          <div class="kicker">Trending across Everything</div>
          <h2>This week's picks</h2>
        </div>
        <a class="btn btn-ghost btn-sm" href="/?q=a" data-clear-search-home style="display:none"></a>
        <div class="chips">${depts.slice(0, 4).map((d) => `<a class="chip" href="/department/${d.slug}" data-link>${esc(d.name)} →</a>`).join('')}</div>
      </div>
      <div class="product-grid">${trending.map(productCard).join('')}</div>
    </div>
  </section>

  <section class="trust-strip">
    <div class="container trust-grid" style="padding-left:0;padding-right:0">
      <div class="trust-item"><span class="trust-ic">${icon('shield', 20)}</span><div><strong>Verified sellers</strong><span>Every listing shows the seller, direct contact and honest specs up front.</span></div></div>
      <div class="trust-item"><span class="trust-ic">${icon('card', 20)}</span><div><strong>Test-mode payments</strong><span>Paystack & Stripe checkouts are simulated — no real money ever moves.</span></div></div>
      <div class="trust-item"><span class="trust-ic">${icon('truck', 20)}</span><div><strong>Live order tracking</strong><span>Placed → Packed → Shipped → Delivered, updated live from the admin dashboard.</span></div></div>
      <div class="trust-item"><span class="trust-ic">${icon('tag', 20)}</span><div><strong>USD & ₦ pricing</strong><span>Toggle the currency in the header — every price updates instantly.</span></div></div>
    </div>
  </section>`;
}

/* ====================================================================== */
/*  DEPARTMENT                                                            */
/* ====================================================================== */
function deptUrl(slug, baseParams, patch = {}) {
  const p = new URLSearchParams(baseParams);
  for (const [k, v] of Object.entries(patch)) {
    if (v === undefined || v === null || v === '') p.delete(k);
    else p.set(k, v);
  }
  const s = p.toString();
  return `/department/${slug}${s ? '?' + s : ''}`;
}

export async function renderDepartment(view, slug, params) {
  let dept;
  try {
    const res = await api.department(slug);
    dept = res.department;
  } catch (e) {
    view.innerHTML = `<div class="container page-wrap"><div class="empty"><div class="empty-ic">${icon('box', 24)}</div><h3>Department not found</h3><p>That department doesn't exist (or was removed).</p><a class="btn btn-primary" href="/" data-link>Back to the store</a></div></div>`;
    return;
  }

  const query = {
    q: params.get('q') || '',
    subcategory: params.get('subcategory') || '',
    tag: params.get('tag') || '',
    transmission: params.get('transmission') || '',
    fuel: params.get('fuel') || '',
    condition: params.get('condition') || '',
    year: params.get('year') || '',
    sort: params.get('sort') || 'featured',
  };
  const { products } = await api.products({ department: slug, ...query, limit: 60 });
  const facets = dept.facets || { subcategories: [], tags: [], scalar: {} };
  const subcats = facets.subcategories || [];
  const tags = facets.tags || [];
  const scalar = facets.scalar || {};
  const hasFilters = !!(query.q || query.subcategory || query.tag || query.transmission || query.fuel || query.condition || query.year);

  const subChips = subcats.length > 1 ? `
    <div class="chips" aria-label="Sub-category">
      <a class="chip ${!query.subcategory ? 'active accent' : ''}" href="${deptUrl(slug, params, { subcategory: '' })}" data-link>All</a>
      ${subcats.map((s) => `<a class="chip ${query.subcategory === s ? 'active accent' : ''}" href="${deptUrl(slug, params, { subcategory: s })}" data-link>${esc(titleCase(s))}</a>`).join('')}
    </div>` : '';

  const scalarSelects = Object.entries(scalar).map(([key, values]) => {
    const k = key.toLowerCase();
    const current = query[k] || '';
    return `<label class="select-wrap">${esc(key)}
      <select data-dept-filter="${k}" aria-label="Filter by ${esc(key)}">
        <option value="">All</option>
        ${values.map((v) => `<option value="${esc(v)}" ${v === current ? 'selected' : ''}>${esc(v)}</option>`).join('')}
      </select></label>`;
  }).join('');

  const tagChips = tags.length ? `<div class="chips" aria-label="Dietary tags">
      ${tags.map((t) => `<a class="chip ${query.tag === t ? 'active' : ''}" href="${deptUrl(slug, params, { tag: query.tag === t ? '' : t })}" data-link>${esc(t)}</a>`).join('')}
    </div>` : '';

  view.innerHTML = `
  <section class="dept-hero ${dept.hero_image ? '' : 'no-img'}" style="--accent:${esc(dept.accent)};${dept.hero_image ? `background-image:url('${esc(dept.hero_image)}')` : ''}">
    <div class="container dept-hero-inner fade-up">
      <div class="crumbs"><a href="/" data-link>Home</a><span>/</span><span>${esc(dept.name)}</span></div>
      <span class="dept-icon big">${icon(dept.icon, 26)}</span>
      <h1>${esc(dept.name)}</h1>
      <p>${esc(dept.description || dept.tagline)}</p>
      <div class="dept-meta">
        <span>${dept.product_count} listings</span>
        ${dept.tagline ? `<span>${esc(dept.tagline)}</span>` : ''}
        <span>USD & ₦ prices</span>
        <span>Test payments only</span>
      </div>
    </div>
  </section>

  <div class="container dept-page-body">
    <div class="filter-bar">
      <form class="dept-search" id="dept-search-form" role="search">
        <span class="search-ic">${icon('search', 16)}</span>
        <input type="search" name="q" value="${esc(query.q)}" placeholder="Search in ${esc(dept.name)}…" aria-label="Search in ${esc(dept.name)}">
        <button type="submit">Search</button>
      </form>
      ${subChips}
      ${scalarSelects}
      ${tagChips}
      <label class="select-wrap" style="margin-left:auto">Sort
        <select data-dept-sort aria-label="Sort listings">
          <option value="featured" ${query.sort === 'featured' ? 'selected' : ''}>Featured</option>
          <option value="price_asc" ${query.sort === 'price_asc' ? 'selected' : ''}>Price Low–High</option>
          <option value="price_desc" ${query.sort === 'price_desc' ? 'selected' : ''}>Price High–Low</option>
          <option value="rating" ${query.sort === 'rating' ? 'selected' : ''}>Top Rated</option>
          <option value="newest" ${query.sort === 'newest' ? 'selected' : ''}>Newest</option>
        </select>
      </label>
    </div>

    <div class="filter-summary">
      <span>Showing <strong>${products.length}</strong> of ${dept.product_count} listing${dept.product_count === 1 ? '' : 's'} in ${esc(dept.name)}${query.q ? ` for “${esc(query.q)}”` : ''}${query.subcategory ? ` · ${esc(titleCase(query.subcategory))}` : ''}${query.tag ? ` · ${esc(query.tag)}` : ''}</span>
      ${hasFilters ? `<a class="clear-link" href="/department/${slug}" data-link>Clear filters</a>` : ''}
    </div>

    ${products.length
      ? `<div class="product-grid fade-up">${products.map(productCard).join('')}</div>`
      : `<div class="empty"><div class="empty-ic">${icon('search', 24)}</div><h3>No listings match those filters</h3><p>Try clearing a filter or widening your search.</p><a class="btn btn-primary" href="/department/${slug}" data-link>Clear filters</a></div>`}
  </div>`;

  document.getElementById('dept-search-form')?.addEventListener('submit', (e) => {
    e.preventDefault();
    const val = e.target.querySelector('input[name=q]').value.trim();
    navigate(deptUrl(slug, params, { q: val }));
  });
  view.querySelector('[data-dept-sort]')?.addEventListener('change', (e) => {
    navigate(deptUrl(slug, params, { sort: e.target.value }));
  });
  view.querySelectorAll('[data-dept-filter]').forEach((sel) => {
    sel.addEventListener('change', () => {
      navigate(deptUrl(slug, params, { [sel.dataset.deptFilter]: sel.value }));
    });
  });
}

/* ====================================================================== */
/*  ITEM DETAIL                                                           */
/* ====================================================================== */
function specEntries(attrs) {
  return Object.entries(attrs || {}).map(([k, v]) => [k, Array.isArray(v) ? v.join(' · ') : String(v)]);
}

function stockBadgeHtml(p) {
  if (p.stock <= 0) return '<span class="stock-badge out"><span class="dot"></span>Out of stock</span>';
  if (p.stock <= (state.config.low_stock_threshold || 5)) return `<span class="stock-badge low"><span class="dot"></span>Low stock — only ${p.stock} left</span>`;
  if (p.department.slug === 'digital') return '<span class="stock-badge"><span class="dot"></span>Available — instant download</span>';
  if (p.stock === 1 && p.deposit_cents) return '<span class="stock-badge"><span class="dot"></span>Available — one unit</span>';
  return `<span class="stock-badge"><span class="dot"></span>In stock · ${p.stock} available</span>`;
}

function reviewHtml(r) {
  return `<div class="review">
    <div class="top">
      <span class="avatar">${initials(r.author_name)}</span>
      <span class="name">${esc(r.author_name)}${r.is_own ? ' <span class="muted" style="font-weight:600">(you)</span>' : ''}</span>
      <span class="date">${fmtDate(r.created_at)}</span>
    </div>
    ${starsHtml(r.rating, 13)}
    ${r.title ? `<h4>${esc(r.title)}</h4>` : ''}
    <p>${esc(r.body)}</p>
  </div>`;
}

function reviewFormHtml(p, reviews) {
  if (!state.user) {
    return `<div class="review-form" style="display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap">
      <div><strong style="font-size:15px">Bought or used this?</strong>
        <div class="muted" style="font-size:13.5px">Sign in to write a review — it's saved to the database.</div></div>
      <a class="btn btn-primary btn-sm" href="/login?next=${encodeURIComponent('/item/' + p.slug)}" data-link>Sign in to review</a>
    </div>`;
  }
  const own = reviews.find((r) => r.is_own);
  return `<form class="review-form" id="review-form">
    <h3>${own ? 'Update your review' : 'Write a review'}</h3>
    <div class="field">
      <label>Your rating</label>
      <div class="star-input" id="star-input">
        ${[1, 2, 3, 4, 5].map((i) => `<button type="button" data-star="${i}" class="${own && i <= own.rating ? 'on' : (!own && i <= 5 ? 'on' : '')}" aria-label="${i} star${i > 1 ? 's' : ''}">★</button>`).join('')}
      </div>
      <input type="hidden" name="rating" id="rating-value" value="${own ? own.rating : 5}">
    </div>
    <div class="field"><label>Headline</label><input class="input" name="title" maxlength="120" placeholder="Sum it up in a few words" value="${esc(own ? own.title : '')}"></div>
    <div class="field"><label>Your review</label><textarea class="input" name="body" required minlength="4" maxlength="2000" placeholder="What did you like or dislike? How was the seller and delivery?">${esc(own ? own.body : '')}</textarea></div>
    <div id="review-error"></div>
    <button class="btn btn-primary" type="submit">${own ? 'Update review' : 'Post review'}</button>
  </form>`;
}

export function openContactModal(p) {
  const u = state.user;
  openModal(`
    <div class="modal-head"><h3>Contact seller</h3><button class="icon-btn" type="button" data-modal-close aria-label="Close">${icon('close', 18)}</button></div>
    <p class="modal-sub">Message <strong>${esc(p.seller_name || 'the seller')}</strong> about “${esc(p.name)}”. Replies are saved and appear in <a href="/account" data-link data-modal-close style="font-weight:700">My Seller Inquiries</a>.</p>
    <form id="inquiry-form">
      <div class="form-grid">
        <div class="field"><label for="inq-name">Your name</label><input class="input" id="inq-name" name="name" required value="${esc(u ? u.name : '')}" placeholder="Mohammad Lawal"></div>
        <div class="field"><label for="inq-email">Email</label><input class="input" id="inq-email" name="email" type="email" required value="${esc(u ? u.email : '')}" placeholder="you@example.com"></div>
        <div class="field span-2"><label for="inq-msg">Message</label><textarea class="input" id="inq-msg" name="message" required minlength="5" placeholder="Hi, is this still available? Can I book an inspection or ask about the specs?"></textarea></div>
      </div>
      <div id="inquiry-error"></div>
      <button class="btn btn-primary btn-block" type="submit">Send message</button>
      <p class="form-note" style="margin:10px 0 0;text-align:center">${p.seller_contact ? `Seller contact: ${esc(p.seller_contact)} · ` : ''}Demo store — inquiries are stored in SQLite for the admin inbox.</p>
    </form>`);
  const form = document.getElementById('inquiry-form');
  form?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(form);
    const btn = form.querySelector('button[type=submit]');
    btn.disabled = true;
    btn.textContent = 'Sending…';
    try {
      const res = await api.createInquiry({ product_id: p.id, name: fd.get('name'), email: fd.get('email'), message: fd.get('message') });
      openModal(`
        <div class="modal-head"><h3>Message sent</h3><button class="icon-btn" type="button" data-modal-close aria-label="Close">${icon('close', 18)}</button></div>
        <div class="confirm-ic" style="margin:8px auto 14px">${icon('check', 28)}</div>
        <p class="modal-sub" style="text-align:center">${esc(res.message)}</p>
        <button class="btn btn-primary btn-block" type="button" data-modal-close>Done</button>`);
    } catch (err) {
      const box = document.getElementById('inquiry-error');
      if (box) box.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
      btn.disabled = false;
      btn.textContent = 'Send message';
    }
  });
}

export async function renderItem(view, slug) {
  const data = await api.product(slug);
  const p = data.product;
  const reviews = data.reviews;
  const related = data.related;
  const accent = p.department.accent;
  const options = p.options || [];
  const chosen = {};
  options.forEach((g) => { if (g.choices && g.choices.length) chosen[g.name] = g.choices[0].label; });
  let qty = 1;

  const priceFor = () => {
    let total = p.price_cents;
    for (const g of options) {
      const c = (g.choices || []).find((x) => x.label === chosen[g.name]);
      if (c && c.delta) total += c.delta;
    }
    return total;
  };
  const chosenChoices = () => options.map((g) => ({ group: g.name, label: chosen[g.name] })).filter((c) => c.label);

  const attrs = specEntries(p.attrs);
  const specChips = attrs.slice(0, 4).map(([k, v]) => `<span class="spec-chip"><strong>${esc(k)}:</strong> ${esc(v)}</span>`).join('');
  const out = p.stock <= 0;
  const isCar = !!p.deposit_cents;
  const digital = p.department.slug === 'digital';
  const savePct = p.compare_at_cents && p.compare_at_cents > p.price_cents
    ? Math.round((1 - p.price_cents / p.compare_at_cents) * 100) : 0;

  const optionGroups = options.map((g) => `
    <div class="opt-group" data-group="${esc(g.name)}">
      <div class="opt-label">${esc(g.name)} <span data-opt-value>${esc(chosen[g.name] || '')}</span></div>
      <div class="opt-chips">
        ${(g.choices || []).map((c) => `<button type="button" class="opt-chip ${c.label === chosen[g.name] ? 'selected' : ''}" data-opt-group="${esc(g.name)}" data-opt-label="${esc(c.label)}">${c.hex ? `<span class="swatch" style="background:${esc(c.hex)}"></span>` : ''}${esc(c.label)}${c.delta ? ` +${money(c.delta)}` : ''}</button>`).join('')}
      </div>
    </div>`).join('');

  const actions = isCar
    ? `<div class="buy-row">
        <div class="qty" aria-label="Quantity">
          <button type="button" data-item-qty="-1" ${out ? 'disabled' : ''} aria-label="Decrease quantity">−</button>
          <span id="item-qty">1</span>
          <button type="button" data-item-qty="1" ${out ? 'disabled' : ''} aria-label="Increase quantity">+</button>
        </div>
        <div class="item-actions">
          <button class="btn btn-accent" type="button" data-add-mode="deposit" ${out ? 'disabled' : ''}>${icon('shield', 17)} Reserve — ${money(p.deposit_cents)} deposit</button>
          <button class="btn btn-ghost" type="button" data-add-mode="standard" ${out ? 'disabled' : ''}>Buy in full · ${money(p.price_cents)}</button>
        </div>
      </div>
      <p class="form-note" style="margin-top:10px">The ${money(p.deposit_cents)} reservation deposit holds the vehicle while you arrange inspection. In this demo store no money is taken — the deposit is a simulated cart line.</p>`
    : `<div class="buy-row">
        <div class="qty" aria-label="Quantity">
          <button type="button" data-item-qty="-1" ${out ? 'disabled' : ''} aria-label="Decrease quantity">−</button>
          <span id="item-qty">1</span>
          <button type="button" data-item-qty="1" ${out ? 'disabled' : ''} aria-label="Increase quantity">+</button>
        </div>
        <div class="item-actions">
          <button class="btn btn-primary" type="button" data-add-mode="standard" ${out ? 'disabled' : ''}>${icon('cart', 17)} ${digital ? 'Add to cart — instant download' : 'Add to cart'}</button>
          <button class="btn btn-ghost" type="button" data-buy-now ${out ? 'disabled' : ''}>Buy now</button>
        </div>
      </div>
      ${digital ? '<p class="form-note" style="margin-top:10px">Digital kit — the download link is emailed right after test payment clears.</p>' : ''}`;

  view.innerHTML = `
  <div class="container item-wrap fade-up">
    <div class="crumbs" style="color:var(--muted);margin-bottom:16px">
      <a href="/" data-link>Home</a><span>/</span>
      <a href="/department/${p.department.slug}" data-link>${esc(p.department.name)}</a><span>/</span>
      <span>${esc(p.name)}</span>
    </div>

    <div class="item-layout">
      <div>
        <div class="item-media" style="border-color:${esc(accent)}44">
          ${p.badge ? `<span class="p-badge">${esc(p.badge)}</span>` : ''}
          <img src="${p.image}" alt="${esc(p.name)}">
        </div>
        <div class="media-strip">
          <div class="media-note">${icon('shield', 16)} Test-mode checkout</div>
          <div class="media-note">${icon('truck', 16)} ${digital ? 'Instant download' : 'Tracked delivery'}</div>
          <div class="media-note">${icon('chat', 16)} Direct seller contact</div>
        </div>
      </div>

      <div class="item-info" style="--accent:${esc(accent)}">
        <a class="dept-pill" href="/department/${p.department.slug}" data-link><span class="ic">${icon(p.department.icon, 13)}</span>${esc(p.department.name)}</a>
        <h1>${esc(p.name)}</h1>
        ${p.tagline ? `<p class="item-tagline">${esc(p.tagline)}</p>` : ''}
        ${p.vendor ? `<a class="sold-by" href="/store/${esc(p.vendor.slug)}" data-link>Sold by <strong>${esc(p.vendor.store_name)}</strong> ${icon('arrowRight', 13)}</a>` : ''}
        <div class="rating-inline">
          ${starsHtml(p.rating_avg, 16)}
          <strong>${p.rating_avg ? p.rating_avg.toFixed(1) : 'New'}</strong>
          <span class="muted">·</span>
          <a href="#reviews">${reviews.length} review${reviews.length === 1 ? '' : 's'}</a>
          ${p.subcategory ? `<span class="muted">·</span><span class="muted">${esc(titleCase(p.subcategory))}</span>` : ''}
        </div>

        <div class="price-row">
          <span class="price" id="item-price">${money(priceFor())}</span>
          ${p.compare_at_cents ? `<span class="compare">${money(p.compare_at_cents)}</span>${savePct > 0 ? `<span class="save-pill">Save ${savePct}%</span>` : ''}` : ''}
        </div>
        ${stockBadgeHtml(p)}
        ${specChips ? `<div class="spec-chips">${specChips}</div>` : ''}
        ${optionGroups}
        ${actions}
        <button class="contact-link" type="button" data-contact-seller>${icon('chat', 15)} Contact seller</button>

        <div class="seller-card">
          <span class="avatar" ${p.vendor ? `style="background:${esc(p.vendor.accent || '#0b1220')}"` : ''}>${initials(p.vendor ? p.vendor.store_name : (p.seller_name || 'EM'))}</span>
          <div class="sc-info">
            <strong>${esc(p.vendor ? p.vendor.store_name : (p.seller_name || 'Everything Market seller'))} <span class="verified">${icon('check', 12)} Verified</span></strong>
            <div class="sc-sub">${p.vendor ? `Sold by <a href="/store/${esc(p.vendor.slug)}" data-link style="color:var(--accent);font-weight:700">${esc(p.vendor.store_name)}</a> · ` : ''}${esc(p.seller_contact || 'Contact via the form')}</div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            ${p.vendor ? `<a class="btn btn-primary btn-sm" href="/store/${esc(p.vendor.slug)}" data-link>Visit store</a>` : ''}
            <button class="btn btn-ghost btn-sm" type="button" data-contact-seller>Contact</button>
          </div>
        </div>
      </div>
    </div>

    <div class="item-lower">
      <div class="panel">
        <h2>Description</h2>
        <p class="body-text">${esc(p.description)}</p>
      </div>
      <div class="panel">
        <h2>Specifications</h2>
        ${attrs.length ? `<table class="spec-table">${attrs.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join('')}</table>` : '<p class="muted">No specifications listed.</p>'}
      </div>
    </div>

    <section class="reviews" id="reviews">
      <div class="reviews-head">
        <div class="review-summary">
          <div class="big-score">${p.rating_avg ? p.rating_avg.toFixed(1) : '—'}</div>
          <div>${starsHtml(p.rating_avg, 18)}<div class="muted" style="font-size:13px;margin-top:2px">${reviews.length} customer review${reviews.length === 1 ? '' : 's'}</div></div>
        </div>
        <h2 style="font-size:26px;letter-spacing:-.03em;margin:0">Customer reviews</h2>
      </div>
      ${reviews.length
        ? `<div class="review-list">${reviews.map(reviewHtml).join('')}</div>`
        : `<div class="empty" style="padding:34px"><h3>No reviews yet</h3><p>Be the first to share your experience with this listing.</p></div>`}
      ${reviewFormHtml(p, reviews)}
    </section>

    ${related.length ? `<section class="related">
      <div class="section-head"><div><div class="kicker">More in ${esc(p.department.name)}</div><h2>You might also like</h2></div></div>
      <div class="product-grid">${related.map(productCard).join('')}</div>
    </section>` : ''}
  </div>`;

  const priceEl = document.getElementById('item-price');
  const qtyEl = document.getElementById('item-qty');

  view.querySelectorAll('[data-opt-group]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const grp = btn.dataset.optGroup;
      chosen[grp] = btn.dataset.optLabel;
      view.querySelectorAll(`[data-opt-group="${CSS.escape(grp)}"]`).forEach((b) => b.classList.toggle('selected', b === btn));
      const label = view.querySelector(`.opt-group[data-group="${CSS.escape(grp)}"] [data-opt-value]`);
      if (label) label.textContent = btn.dataset.optLabel;
      if (priceEl) priceEl.textContent = money(priceFor());
    });
  });

  view.querySelectorAll('[data-item-qty]').forEach((btn) => {
    btn.addEventListener('click', () => {
      qty = Math.max(1, Math.min(Math.min(p.stock || 99, 99), qty + Number(btn.dataset.itemQty)));
      if (qtyEl) qtyEl.textContent = qty;
    });
  });

  view.querySelectorAll('[data-add-mode]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      await addToCart(p.id, { choices: chosenChoices(), mode: btn.dataset.addMode, quantity: qty }, { open: true });
    });
  });

  view.querySelector('[data-buy-now]')?.addEventListener('click', async () => {
    const okAdd = await addToCart(p.id, { choices: chosenChoices(), mode: 'standard', quantity: qty }, { open: false });
    if (okAdd) navigate('/checkout');
  });

  view.querySelectorAll('[data-contact-seller]').forEach((btn) => {
    btn.addEventListener('click', () => openContactModal(p));
  });

  // star input + review form
  const starBox = document.getElementById('star-input');
  if (starBox) {
    const ratingInput = document.getElementById('rating-value');
    const paint = (val) => starBox.querySelectorAll('button').forEach((b) => b.classList.toggle('on', Number(b.dataset.star) <= val));
    starBox.querySelectorAll('button').forEach((b) => {
      b.addEventListener('click', () => {
        const val = Number(b.dataset.star);
        if (ratingInput) ratingInput.value = val;
        paint(val);
      });
    });
  }
  const rform = document.getElementById('review-form');
  rform?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(rform);
    const errBox = document.getElementById('review-error');
    if (errBox) errBox.innerHTML = '';
    const btn = rform.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      await api.postReview(p.slug, {
        rating: Number(fd.get('rating') || 5),
        title: fd.get('title') || '',
        body: fd.get('body') || '',
      });
      toast('Review saved — thank you!', 'success');
      await renderItem(view, slug);
      document.getElementById('reviews')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (err) {
      if (errBox) errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
      btn.disabled = false;
    }
  });
}

/* ====================================================================== */
/*  CHECKOUT                                                              */
/* ====================================================================== */
function summaryInner(c) {
  return `
    <h2 class="card-title" style="justify-content:space-between">Order summary <span class="muted" style="font-weight:600;font-size:13px">${c.count} item${c.count === 1 ? '' : 's'}</span></h2>
    ${c.items.map((it) => `<div class="sum-item">
      <img src="${it.image}" alt="">
      <div style="min-width:0"><div class="nm">${esc(it.name)}</div><div class="vr">${esc(it.variant || it.department_name)}${it.quantity > 1 ? ` · ×${it.quantity}` : ''}</div></div>
      <div class="pr">${money(it.line_total_cents)}</div>
    </div>`).join('')}
    <div style="margin-top:12px">
      ${c.promo && !c.promo_error
        ? `<div class="promo-chip"><span>${icon('tag', 13)} ${esc(c.promo.code)} · ${c.promo.percent_off}% off applied</span><button type="button" data-promo-remove>Remove</button></div>`
        : `<form class="promo-row" id="promo-form">
             <input id="promo-input" type="text" placeholder="Promo code — try WELCOME10" aria-label="Promo code" autocomplete="off">
             <button class="btn btn-primary btn-sm" type="submit">Apply</button>
           </form>${c.promo_error ? `<div class="promo-error">${esc(c.promo_error)}</div>` : ''}`}
    </div>
    <div class="sum-totals">
      <div class="totals-row"><span>Subtotal</span><span>${money(c.subtotal_cents)}</span></div>
      ${c.discount_cents ? `<div class="totals-row discount"><span>Discount${c.promo ? ` (${esc(c.promo.code)})` : ''}</span><span>−${money(c.discount_cents)}</span></div>` : ''}
      <div class="totals-row"><span>${c.all_digital ? 'Delivery (digital)' : `Shipping (${esc(c.shipping_method)})`}</span><span>${c.shipping_cents === 0 ? 'Free' : money(c.shipping_cents)}</span></div>
      <div class="totals-row"><span>VAT (7.5%)</span><span>${money(c.tax_cents)}</span></div>
      <div class="totals-row total"><span>Total</span><span>${money(c.total_cents)}</span></div>
    </div>
    <button class="btn btn-accent btn-block" type="submit" form="checkout-form" id="place-order-btn" style="margin-top:14px;padding:15px">Place test order · ${money(c.total_cents)}</button>
    <p class="cart-note">${icon('shield', 12)} Demo store — test payments only. No real charge will be made.</p>`;
}

function renderConfirmation(view, o) {
  state.checkoutResult = o;
  const itemCount = o.items.reduce((s, i) => s + i.quantity, 0);
  view.innerHTML = `<div class="container page-wrap">
    <div class="confirm fade-up">
      <div class="confirm-ic">${icon('check', 30)}</div>
      <h2>Test order placed!</h2>
      <p class="sub">Payment simulated via ${esc(paymentLabel(o.payment_method))} — nothing was charged.</p>
      <div class="tracking-code">${esc(o.tracking_code)}</div>
      <p class="sub" style="margin-top:8px">Save this code — you'll need it and <strong>${esc(o.email)}</strong> to track the order.</p>
      <div class="confirm-grid">
        <div class="kv"><span>Items</span><strong>${itemCount}</strong></div>
        <div class="kv"><span>Total</span><strong>${money(o.total_cents)}</strong></div>
        <div class="kv"><span>Delivery</span><strong>${o.delivery_method === 'express' ? 'Express' : 'Standard'}${o.shipping_cents === 0 ? ' · Free' : ''}</strong></div>
        <div class="kv"><span>Payment</span><strong>${esc(paymentLabel(o.payment_method))} · simulated</strong></div>
        <div class="kv"><span>Ship to</span><strong>${esc(o.city)}, ${esc(o.state)}</strong></div>
        <div class="kv"><span>Status</span><strong>Placed</strong></div>
      </div>
      <div class="demo-ribbon" style="text-align:left;margin-bottom:18px"><span class="dot"></span> DEMO STORE · TEST PAYMENTS ONLY — this order exists in the demo database and will never be charged or shipped.</div>
      <div class="confirm-actions">
        <a class="btn btn-primary" href="/track?code=${encodeURIComponent(o.tracking_code)}&email=${encodeURIComponent(o.email)}" data-link>${icon('package', 16)} Track this order</a>
        <a class="btn btn-ghost" href="/" data-link>Keep shopping</a>
      </div>
    </div>
  </div>`;
}

export async function renderCheckout(view) {
  if (state.checkoutResult) { renderConfirmation(view, state.checkoutResult); return; }

  let delivery = 'standard';
  let payment = 'paystack_test';
  const config = state.config;

  const loadCart = async () => {
    const res = await api.getCart(delivery);
    state.cart = res.cart;
    updateCartUi();
    return res.cart;
  };

  let cart = await loadCart();
  if (!cart.items.length) {
    view.innerHTML = `<div class="container page-wrap">
      <div class="page-head"><h1>Checkout</h1><p class="page-sub">Your cart is empty.</p></div>
      <div class="empty"><div class="empty-ic">${icon('cart', 24)}</div><h3>Nothing to check out yet</h3><p>Add something from any department and come back.</p><a class="btn btn-primary" href="/" data-link>Browse departments</a></div>
    </div>`;
    return;
  }

  const taxable = (c) => c.subtotal_cents - c.discount_cents;
  const shipLabelFor = (c, method) => {
    if (c.all_digital) return 'Free';
    if (taxable(c) >= (c.free_shipping_threshold_cents || 20000)) return 'Free';
    return money(config.shipping[method]);
  };

  const deliveryCards = () => {
    if (cart.all_digital) {
      return `<div class="demo-ribbon" style="background:#ecfdf3;border-color:#abefc6;color:#067647;margin-bottom:0"><span class="dot" style="background:#0f9d58"></span> DIGITAL ORDER — instant delivery by email, no shipping fee.</div>`;
    }
    return `<div class="radio-list" id="delivery-list">
      <label class="radio-card ${delivery === 'standard' ? 'selected' : ''}">
        <input type="radio" name="delivery_method" value="standard" ${delivery === 'standard' ? 'checked' : ''}>
        <div class="radio-info"><strong>Standard delivery</strong><span>3–5 business days · tracked</span></div>
        <span class="radio-price">${shipLabelFor(cart, 'standard')}</span>
      </label>
      <label class="radio-card ${delivery === 'express' ? 'selected' : ''}">
        <input type="radio" name="delivery_method" value="express" ${delivery === 'express' ? 'checked' : ''}>
        <div class="radio-info"><strong>Express delivery</strong><span>1–2 business days · priority dispatch</span></div>
        <span class="radio-price">${shipLabelFor(cart, 'express')}</span>
      </label>
    </div>`;
  };

  view.innerHTML = `<div class="container page-wrap">
    <div class="page-head">
      <div class="crumbs" style="color:var(--muted);margin-bottom:10px"><a href="/" data-link>Home</a><span>/</span><span>Checkout</span></div>
      <h1>Checkout</h1>
      <p class="page-sub">You're one step from a real order in our demo database — payments are simulated.</p>
    </div>
    <div class="checkout-layout">
      <form id="checkout-form" novalidate>
        <div class="card">
          <h2 class="card-title"><span class="step-num">1</span> Contact & delivery address</h2>
          ${!state.user ? `<p class="form-note">Checking out as a guest. <a href="/login?next=${encodeURIComponent('/checkout')}" data-link style="font-weight:700">Sign in</a> to save this order to your account history.</p>` : ''}
          <div class="form-grid">
            <div class="field"><label for="co-name">Full name</label><input class="input" id="co-name" name="name" required value="${esc(state.user ? state.user.name : '')}" placeholder="Mohammad Lawal"></div>
            <div class="field"><label for="co-email">Email (for tracking)</label><input class="input" id="co-email" name="email" type="email" required value="${esc(state.user ? state.user.email : '')}" placeholder="you@example.com"></div>
            <div class="field"><label for="co-phone">Phone</label><input class="input" id="co-phone" name="phone" placeholder="+234 806 611 8474"></div>
            <div class="field"><label for="co-country">Country</label><input class="input" id="co-country" name="country" value="Nigeria"></div>
            <div class="field span-2"><label for="co-address">Street address</label><input class="input" id="co-address" name="address" required placeholder="12 Admiralty Way"></div>
            <div class="field"><label for="co-city">City</label><input class="input" id="co-city" name="city" required placeholder="Lekki"></div>
            <div class="field"><label for="co-state">State</label><input class="input" id="co-state" name="state" required placeholder="Lagos"></div>
          </div>
        </div>
        <div class="card">
          <h2 class="card-title"><span class="step-num">2</span> Delivery method</h2>
          <div id="delivery-root">${deliveryCards()}</div>
        </div>
        <div class="card">
          <h2 class="card-title"><span class="step-num">3</span> Payment — test mode only</h2>
          <div class="demo-ribbon"><span class="dot"></span> DEMO STORE · TEST PAYMENTS ONLY — no card details are collected and no real money moves.</div>
          <div class="radio-list" id="payment-list">
            <label class="radio-card ${payment === 'paystack_test' ? 'selected' : ''}">
              <input type="radio" name="payment_method" value="paystack_test" ${payment === 'paystack_test' ? 'checked' : ''}>
              <div class="radio-info"><strong>Paystack (Test)</strong><span>Simulated Paystack checkout — charges nothing.</span></div>
              <span class="radio-price">Simulated</span>
              <span class="test-tag">TEST MODE</span>
            </label>
            <label class="radio-card ${payment === 'stripe_test' ? 'selected' : ''}">
              <input type="radio" name="payment_method" value="stripe_test" ${payment === 'stripe_test' ? 'checked' : ''}>
              <div class="radio-info"><strong>Stripe Card (Test)</strong><span>Simulated card payment — no card number, expiry or CVC is ever asked for.</span></div>
              <span class="radio-price">Simulated</span>
              <span class="test-tag">TEST MODE</span>
            </label>
          </div>
          <p class="pay-note">${icon('info', 13)} Placing this order writes a real order + order items to SQLite, decrements stock transactionally and issues a tracking code (e.g. <code>EM-10013</code>). Nothing is charged.</p>
        </div>
        <div id="checkout-error"></div>
      </form>
      <div class="summary card" id="summary-root">${summaryInner(cart)}</div>
    </div>
  </div>`;

  const form = document.getElementById('checkout-form');
  const summaryRoot = document.getElementById('summary-root');
  const errBox = document.getElementById('checkout-error');

  const patchSummary = () => {
    if (!summaryRoot) return;
    summaryRoot.innerHTML = summaryInner(state.cart);
    const err = document.getElementById('checkout-error');
    if (err) err.innerHTML = '';
  };

  const onCartChange = async () => {
    try {
      const res = await api.getCart(delivery);
      state.cart = res.cart;
      patchSummary();
    } catch (e) { /* ignore */ }
  };
  document.addEventListener('cart:change', onCartChange);

  form.addEventListener('change', async (e) => {
    const t = e.target;
    if (t.name === 'delivery_method') {
      delivery = t.value;
      form.querySelectorAll('#delivery-list .radio-card').forEach((c) => c.classList.toggle('selected', c.querySelector('input').checked));
      await loadCart();
      patchSummary();
    } else if (t.name === 'payment_method') {
      payment = t.value;
      form.querySelectorAll('#payment-list .radio-card').forEach((c) => c.classList.toggle('selected', c.querySelector('input').checked));
    }
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    errBox.innerHTML = '';
    const fd = new FormData(form);
    const btn = document.getElementById('place-order-btn');
    const old = btn ? btn.textContent : '';
    if (btn) { btn.disabled = true; btn.textContent = 'Placing test order…'; }
    try {
      const res = await api.checkout({
        name: fd.get('name'), email: fd.get('email'), phone: fd.get('phone') || '',
        address: fd.get('address'), city: fd.get('city'), state: fd.get('state'),
        country: fd.get('country') || 'Nigeria',
        delivery_method: delivery, payment_method: payment,
      });
      document.removeEventListener('cart:change', onCartChange);
      try {
        const cres = await api.getCart('standard');
        state.cart = cres.cart;
      } catch (err) { /* ignore */ }
      updateCartUi();
      renderConfirmation(view, res.order);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
      errBox.scrollIntoView({ block: 'center', behavior: 'smooth' });
      if (btn) { btn.disabled = false; btn.textContent = old; }
    }
  });
}

/* ====================================================================== */
/*  TRACK                                                                 */
/* ====================================================================== */
function timelineHtml(order) {
  const steps = [
    ['placed', 'Placed', 'Order placed — test payment approved'],
    ['packed', 'Packed', 'Picked, packed and quality-checked'],
    ['shipped', 'Shipped', 'Handed to dispatch rider / carrier'],
    ['delivered', 'Delivered', 'Delivered to the recipient'],
  ];
  const events = {};
  (order.events || []).forEach((ev) => { if (!events[ev.status]) events[ev.status] = ev; });
  const currentIdx = steps.findIndex((s) => s[0] === order.status);
  return `<div class="timeline">${steps.map(([st, label, defNote], i) => {
    const ev = events[st];
    const done = i <= currentIdx;
    return `<div class="tl-step ${done ? 'done' : ''} ${i === currentIdx ? 'current' : ''}">
      <div class="tl-dot">${done ? icon('check', 16) : icon('clock', 15)}</div>
      <div>
        <div class="tl-label">${label}</div>
        ${ev
          ? `<div class="tl-time">${fmtDateTime(ev.created_at)}</div><div class="tl-note">${esc(ev.note || defNote)}</div>`
          : `<div class="tl-time">Pending${i === currentIdx + 1 ? ' — next step' : ''}</div>`}
      </div>
    </div>`;
  }).join('')}</div>`;
}

function trackOrderHtml(o) {
  const count = o.items.reduce((s, i) => s + i.quantity, 0);
  return `<div class="card fade-up">
    <div class="order-top" style="margin-bottom:14px">
      <div>
        <div class="muted" style="font-size:11px;font-weight:800;letter-spacing:.1em;text-transform:uppercase">Tracking code</div>
        <div class="order-code" style="font-size:22px">${esc(o.tracking_code)}</div>
      </div>
      <div class="spacer"></div>
      ${statusChip(o.status)}
    </div>
    ${timelineHtml(o)}
    <div style="border-top:1px solid var(--line);margin:18px 0 14px"></div>
    <h3 style="margin:0 0 8px;font-size:15px">Items (${count})</h3>
    ${o.items.map((it) => `<div class="order-item-row">
      <img src="${it.image}" alt="">
      <div><div style="font-weight:700;font-size:13.5px">${esc(it.name)}</div>
      <div class="muted" style="font-size:12px">${esc(it.variant || it.department_name)} · ×${it.quantity}</div></div>
      <div style="font-weight:700">${money(it.unit_price_cents * it.quantity)}</div>
    </div>`).join('')}
    <div class="totals-row" style="margin-top:12px"><span>Subtotal</span><span>${money(o.subtotal_cents)}</span></div>
    ${o.discount_cents ? `<div class="totals-row discount"><span>Discount${o.promo_code ? ` (${esc(o.promo_code)})` : ''}</span><span>−${money(o.discount_cents)}</span></div>` : ''}
    <div class="totals-row"><span>Shipping</span><span>${o.shipping_cents === 0 ? 'Free' : money(o.shipping_cents)}</span></div>
    <div class="totals-row"><span>VAT</span><span>${money(o.tax_cents)}</span></div>
    <div class="totals-row total"><span>Total</span><span>${money(o.total_cents)}</span></div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:16px;font-size:13px;line-height:1.55">
      <div>
        <div class="muted" style="font-weight:800;font-size:11px;text-transform:uppercase;letter-spacing:.09em;margin-bottom:4px">Deliver to</div>
        ${esc(o.customer_name)}<br>${esc(o.address)}<br>${esc(o.city)}, ${esc(o.state)}<br>${esc(o.country)}
      </div>
      <div>
        <div class="muted" style="font-weight:800;font-size:11px;text-transform:uppercase;letter-spacing:.09em;margin-bottom:4px">Payment & delivery</div>
        ${esc(paymentLabel(o.payment_method))} · simulated<br>${o.delivery_method === 'express' ? 'Express' : 'Standard'} delivery<br>Ordered ${fmtDateTime(o.created_at)}
      </div>
    </div>
  </div>`;
}

export async function renderTrack(view, params) {
  const preCode = params.get('code') || '';
  const preEmail = params.get('email') || '';
  view.innerHTML = `<div class="container page-wrap fade-up">
    <div class="page-head">
      <div class="kicker">Order tracking</div>
      <h1>Track your order</h1>
      <p class="page-sub">Enter your tracking code and the email used at checkout to see live status from the admin dashboard.</p>
    </div>
    <div class="track-grid">
      <div class="card">
        <h2 class="card-title">${icon('package', 18)} Find an order</h2>
        <div id="track-error"></div>
        <form id="track-form">
          <div class="field"><label for="track-code">Tracking code</label><input class="input" id="track-code" name="code" required placeholder="EM-10011" value="${esc(preCode)}" autocomplete="off"></div>
          <div class="field"><label for="track-email">Email used at checkout</label><input class="input" id="track-email" name="email" type="email" required placeholder="you@example.com" value="${esc(preEmail)}" autocomplete="email"></div>
          <button class="btn btn-primary btn-block" type="submit">${icon('search', 16)} Track order</button>
        </form>
        <div class="demo-hint">
          <strong>Try the demo order:</strong> <code>EM-10011</code> · <code>demo@everythingmarket.test</code> (demo customer, shipped).
          <div><button class="btn btn-ghost btn-xs" type="button" id="fill-demo-order">Fill demo order</button></div>
        </div>
      </div>
      <div id="track-result"></div>
    </div>
  </div>`;

  const resultBox = document.getElementById('track-result');
  const errBox = document.getElementById('track-error');
  const form = document.getElementById('track-form');

  const lookup = async (code, email) => {
    if (!resultBox) return;
    errBox.innerHTML = '';
    resultBox.innerHTML = '<div class="card"><div class="spinner"></div></div>';
    try {
      const res = await api.track(code, email);
      resultBox.innerHTML = trackOrderHtml(res.order);
    } catch (e) {
      resultBox.innerHTML = '';
      errBox.innerHTML = `<div class="form-error">${esc(e.message)}</div>`;
    }
  };

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const fd = new FormData(form);
    lookup(fd.get('code'), fd.get('email'));
  });

  document.getElementById('fill-demo-order')?.addEventListener('click', () => {
    document.getElementById('track-code').value = 'EM-10011';
    document.getElementById('track-email').value = 'demo@everythingmarket.test';
    lookup('EM-10011', 'demo@everythingmarket.test');
  });

  if (preCode && preEmail) lookup(preCode, preEmail);
}

/* ====================================================================== */
/*  AUTH                                                                  */
/* ====================================================================== */
function authSideHtml() {
  return `<aside class="auth-side">
    <div>
      <span class="eyebrow"><span class="pulse-dot"></span> EVERYTHING MARKET ACCOUNT</span>
      <h2>One account.<br>Every aisle.</h2>
      <p class="p">Sign in to track orders, write reviews and follow up on conversations with sellers — across cars, food, fashion, gadgets, home and digital.</p>
    </div>
    <div>
      <div class="auth-feature">${icon('package', 18)}<span>Order history & live tracking</span></div>
      <div class="auth-feature">${icon('chat', 18)}<span>My seller inquiries & seller replies</span></div>
      <div class="auth-feature">${icon('spark', 18)}<span>Reviews saved to your name</span></div>
    </div>
  </aside>`;
}

export async function renderLogin(view, params) {
  const next = params.get('next') || '';
  const homeFor = (role) => (role === 'admin' ? '/admin' : role === 'vendor' ? '/vendor' : '/');
  if (state.user) { navigate(next || homeFor(state.user.role), { replace: true }); return; }
  view.innerHTML = `<div class="auth-wrap">
    ${authSideHtml()}
    <div class="auth-main"><div class="auth-card fade-up">
      <h1>Welcome back</h1>
      <p class="auth-sub">Sign in to your Everything Market account.</p>
      <div id="auth-error"></div>
      <form id="login-form">
        <div class="field"><label for="login-email">Email</label><input class="input" id="login-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com"></div>
        <div class="field"><label for="login-password">Password</label><input class="input" id="login-password" name="password" type="password" required autocomplete="current-password" placeholder="••••••••"></div>
        <button class="btn btn-primary btn-block" type="submit">Sign in</button>
      </form>
      <div class="demo-box">
        <strong>Demo accounts</strong><br>
        Customer: <code>demo@everythingmarket.test</code> / <code>Demo1234!</code><br>
        Vendor: <code>vendor@everythingmarket.test</code> / <code>Vendor1234!</code><br>
        Admin: <code>admin@everythingmarket.test</code> / <code>Admin1234!</code><br>
        <button class="btn btn-ghost btn-xs" style="margin-top:8px" id="fill-demo" type="button">Fill demo customer</button>
        <button class="btn btn-ghost btn-xs" style="margin-top:8px" id="fill-demo-vendor" type="button">Fill demo vendor</button>
      </div>
      <p class="auth-alt">New here? <a href="/register${next ? `?next=${encodeURIComponent(next)}` : ''}" data-link>Create an account</a> ·
        Want to sell? <a href="/become-vendor" data-link>Become a vendor</a></p>
    </div></div>
  </div>`;

  const form = document.getElementById('login-form');
  const errBox = document.getElementById('auth-error');
  document.getElementById('fill-demo')?.addEventListener('click', () => {
    document.getElementById('login-email').value = 'demo@everythingmarket.test';
    document.getElementById('login-password').value = 'Demo1234!';
  });
  document.getElementById('fill-demo-vendor')?.addEventListener('click', () => {
    document.getElementById('login-email').value = 'vendor@everythingmarket.test';
    document.getElementById('login-password').value = 'Vendor1234!';
  });
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    errBox.innerHTML = '';
    const fd = new FormData(form);
    const btn = form.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      const res = await api.login({ email: fd.get('email'), password: fd.get('password') });
      state.user = res.user;
      syncChrome();
      await refreshCart();
      toast(`Welcome back, ${res.user.name.split(' ')[0]}!`, 'success');
      navigate(next || homeFor(res.user.role));
    } catch (err) {
      errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
      btn.disabled = false;
    }
  });
}

export async function renderRegister(view, params) {
  const next = params.get('next') || '';
  if (state.user) { navigate(next || '/', { replace: true }); return; }
  view.innerHTML = `<div class="auth-wrap">
    ${authSideHtml()}
    <div class="auth-main"><div class="auth-card fade-up">
      <h1>Create your account</h1>
      <p class="auth-sub">It takes a few seconds — your orders, reviews and seller chats stay in one place.</p>
      <div id="auth-error"></div>
      <form id="register-form">
        <div class="field"><label for="reg-name">Full name</label><input class="input" id="reg-name" name="name" required minlength="2" autocomplete="name" placeholder="Mohammad Lawal"></div>
        <div class="field"><label for="reg-email">Email</label><input class="input" id="reg-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com"></div>
        <div class="field"><label for="reg-password">Password</label><input class="input" id="reg-password" name="password" type="password" required minlength="8" autocomplete="new-password" placeholder="At least 8 characters"></div>
        <div class="field"><label for="reg-confirm">Confirm password</label><input class="input" id="reg-confirm" name="confirm" type="password" required autocomplete="new-password" placeholder="Repeat your password"></div>
        <button class="btn btn-primary btn-block" type="submit">Create account</button>
      </form>
      <p class="auth-alt">Already have an account? <a href="/login${next ? `?next=${encodeURIComponent(next)}` : ''}" data-link>Sign in</a></p>
      <p class="auth-alt" style="margin-top:6px">Want to sell? <a href="/become-vendor" data-link>Sell on Everything Market →</a></p>
      <div class="demo-box">Demo store — accounts are for demonstration only and passwords are stored hashed (scrypt via Werkzeug).</div>
    </div></div>
  </div>`;

  const form = document.getElementById('register-form');
  const errBox = document.getElementById('auth-error');
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    errBox.innerHTML = '';
    const fd = new FormData(form);
    if (fd.get('password') !== fd.get('confirm')) {
      errBox.innerHTML = '<div class="form-error">Passwords do not match.</div>';
      return;
    }
    const btn = form.querySelector('button[type=submit]');
    btn.disabled = true;
    try {
      const res = await api.register({ name: fd.get('name'), email: fd.get('email'), password: fd.get('password') });
      state.user = res.user;
      syncChrome();
      await refreshCart();
      toast(`Welcome to Everything Market, ${res.user.name.split(' ')[0]}!`, 'success');
      navigate(next || '/');
    } catch (err) {
      errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
      btn.disabled = false;
    }
  });
}

/* ====================================================================== */
/*  ACCOUNT                                                               */
/* ====================================================================== */
function orderCardHtml(o) {
  return `<div class="order-card">
    <div class="order-top">
      <span class="order-code">${esc(o.tracking_code)}</span>
      ${statusChip(o.status)}
      <span class="spacer"></span>
      <span class="muted" style="font-size:12.5px">${fmtDate(o.created_at)}</span>
      <strong>${money(o.total_cents)}</strong>
    </div>
    <div class="order-items-mini">${o.items.map((i) => `${esc(i.name)} ×${i.quantity}`).join(' · ')}</div>
    <div style="margin-top:10px">
      <a class="btn btn-ghost btn-xs" href="/track?code=${encodeURIComponent(o.tracking_code)}&email=${encodeURIComponent(o.email)}" data-link>${icon('package', 13)} Track order</a>
    </div>
  </div>`;
}

function inquiryCardHtml(i) {
  const replies = i.replies || [];
  return `<div class="inquiry-card">
    <div class="inquiry-head">
      ${i.product_image ? `<img src="${i.product_image}" alt="">` : ''}
      <div style="flex:1;min-width:0">
        <div style="font-weight:700;font-size:14px">${i.product_name ? `<a href="/item/${i.product_slug}" data-link style="color:inherit;text-decoration:none">${esc(i.product_name)}</a>` : 'Listing removed'}</div>
        <div class="muted" style="font-size:12px">${esc(i.dept_name || '')} · Sent ${fmtDate(i.created_at)}</div>
      </div>
      <span class="status-chip" data-status="${esc(i.status)}">${i.status === 'answered' ? 'Answered' : 'Open'}</span>
    </div>
    <p class="inquiry-msg">${esc(i.message)}</p>
    ${replies.map((r) => `<div class="reply"><div class="meta">${r.sender === 'seller' ? 'Seller reply' : 'Reply'} · ${fmtDateTime(r.created_at)}</div>${esc(r.body)}</div>`).join('')}
    ${replies.length === 0 ? '<div class="muted" style="font-size:12.5px;margin-top:8px">Waiting for the seller to reply — replies show up here.</div>' : ''}
  </div>`;
}

export async function renderAccount(view) {
  if (!state.user) { navigate('/login?next=/account', { replace: true }); return; }
  const [ordersRes, inqRes] = await Promise.all([
    api.accountOrders().catch(() => ({ orders: [] })),
    api.accountInquiries().catch(() => ({ inquiries: [] })),
  ]);
  const orders = ordersRes.orders;
  const inquiries = inqRes.inquiries;
  const u = state.user;

  view.innerHTML = `<div class="container page-wrap fade-up">
    <div class="page-head">
      <h1>My account</h1>
      <p class="page-sub">Your orders, reviews and seller inquiries in one place.</p>
    </div>
    <div class="account-grid">
      <div class="card profile-card">
        <span class="avatar">${initials(u.name)}</span>
        <h2>${esc(u.name)}</h2>
        <div class="muted" style="font-size:13.5px">${esc(u.email)}</div>
        <span class="role-tag ${u.role === 'admin' ? 'admin' : (u.role === 'vendor' ? 'vendor' : '')}">${esc(u.role === 'vendor' ? 'Vendor account' : u.role)}</span>
        ${u.role === 'vendor' && u.vendor ? `<div class="muted" style="font-size:12.5px;margin-top:8px">Store: <a href="/store/${esc(u.vendor.slug)}" data-link style="color:var(--accent);font-weight:700">${esc(u.vendor.store_name)}</a></div>` : ''}
        <div class="muted" style="font-size:12.5px;margin-top:12px">Member since ${fmtDate(u.created_at)}</div>
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:16px">
          ${u.role === 'admin' ? `<a class="btn btn-primary btn-sm" href="/admin" data-link>${icon('chart', 15)} Admin dashboard</a>` : ''}
          ${u.role === 'vendor' ? `<a class="btn btn-primary btn-sm" href="/vendor" data-link>${icon('tag', 15)} Vendor dashboard</a>` : ''}
          ${u.role === 'customer' ? `<a class="btn btn-ghost btn-sm" href="/become-vendor" data-link>${icon('spark', 15)} Sell on Everything Market</a>` : ''}
          <button class="btn btn-ghost btn-sm" id="logout-btn" type="button">${icon('logout', 15)} Sign out</button>
        </div>
      </div>
      <div>
        <h2 class="section-title">Order history <span class="muted" style="font-size:13px;font-weight:600">${orders.length} order${orders.length === 1 ? '' : 's'}</span></h2>
        ${orders.length
          ? orders.map(orderCardHtml).join('')
          : `<div class="empty" style="padding:38px 20px"><h3>No orders yet</h3><p>When you place a test order with this email it shows up here.</p><a class="btn btn-primary btn-sm" href="/" data-link>Start shopping</a></div>`}

        <h2 class="section-title" style="margin-top:28px">My seller inquiries <span class="muted" style="font-size:13px;font-weight:600">${inquiries.length}</span></h2>
        ${inquiries.length
          ? inquiries.map(inquiryCardHtml).join('')
          : `<div class="empty" style="padding:38px 20px"><h3>No inquiries yet</h3><p>Message a seller from any listing — replies will land here.</p></div>`}
      </div>
    </div>
  </div>`;

  document.getElementById('logout-btn')?.addEventListener('click', async () => {
    try { await api.logout(); } catch (e) { /* ignore */ }
    state.user = null;
    syncChrome();
    toast('Signed out');
    navigate('/');
  });
}

/* ====================================================================== */
/*  404                                                                   */
/* ====================================================================== */
export function renderNotFound(view) {
  view.innerHTML = `<div class="container page-wrap">
    <div class="empty" style="max-width:620px;margin:40px auto">
      <div class="empty-ic">${icon('box', 24)}</div>
      <h3 style="font-size:28px">Page not found</h3>
      <p>The page you're looking for doesn't exist in Everything Market. Try the departments or search.</p>
      <a class="btn btn-primary" href="/" data-link>Back to the store</a>
    </div>
  </div>`;
}
