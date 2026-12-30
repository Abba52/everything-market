// Everything Market — shared UI components, cart drawer, modal, toast
import { api } from './api.js';
import { state, money, initials } from './store.js';

/* ------------------------------------------------------------------ html */
export function esc(value) {
  return String(value === null || value === undefined ? '' : value)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

/* ----------------------------------------------------------------- icons */
const ICON_PATHS = {
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.2-3.2"/>',
  cart: '<path d="M3 4h2l2.4 11.2a1.5 1.5 0 0 0 1.5 1.2h8.6a1.5 1.5 0 0 0 1.5-1.1L21 7H6"/><circle cx="9.5" cy="20" r="1.2"/><circle cx="17.5" cy="20" r="1.2"/>',
  user: '<circle cx="12" cy="8" r="3.6"/><path d="M4.5 20c.8-3.4 3.7-5.4 7.5-5.4s6.7 2 7.5 5.4"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  minus: '<path d="M5 12h14"/>',
  trash: '<path d="M4 7h16M9 7V4.8h6V7M7 7l.8 12.2h8.4L17 7"/><path d="M10 11v5M14 11v5"/>',
  arrowRight: '<path d="M4 12h15M13 6l6 6-6 6"/>',
  arrowLeft: '<path d="M20 12H5M11 6l-6 6 6 6"/>',
  chevronDown: '<path d="m6 9 6 6 6-6"/>',
  shield: '<path d="M12 3 5 6v5.5c0 4.3 2.9 7.7 7 9.5 4.1-1.8 7-5.2 7-9.5V6l-7-3Z"/><path d="m9 12 2.2 2.2L15.2 10"/>',
  truck: '<path d="M3 6h11v10H3zM14 9h4l3 3.5V16h-7"/><circle cx="7" cy="17.5" r="1.8"/><circle cx="17" cy="17.5" r="1.8"/>',
  chat: '<path d="M4 5h16v11H9l-4 3.5V16H4z"/>',
  package: '<path d="M12 3 4 7v10l8 4 8-4V7l-8-4Z"/><path d="M4 7l8 4 8-4M12 11v10"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  tag: '<path d="M3 12V4h8l9.5 9.5-8 8L3 12Z"/><circle cx="7.5" cy="8.5" r="1.3"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  pin: '<path d="M12 21s7-5.6 7-11a7 7 0 1 0-14 0c0 5.4 7 11 7 11Z"/><circle cx="12" cy="10" r="2.5"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16v4Z"/><path d="m13.5 6.5 4 4"/>',
  logout: '<path d="M10 4H5v16h5M14 8l4 4-4 4M18 12H9"/>',
  card: '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3 10h18M7 15h4"/>',
  info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8h.01"/>',
  spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z"/>',
  download: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
  inbox: '<path d="M3 13l2.5-8h13L21 13v6H3v-6Z"/><path d="M3 13h5l1.5 2.5h5L16 13h5"/>',
  car: '<path d="M3.5 16v-4.5l2.2-4.8A1.5 1.5 0 0 1 7 6h10a1.5 1.5 0 0 1 1.4.9l2.1 4.6V16a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1Z"/><path d="M5.5 11.5H19"/><circle cx="7.5" cy="16.5" r="1.6"/><circle cx="16.5" cy="16.5" r="1.6"/>',
  food: '<path d="M4 11h16a8 8 0 0 1-16 0Z"/><path d="M8.5 7.5c0-1.5 1-1.5 1-3M12 7.5c0-1.5 1-1.5 1-3M15.5 7.5c0-1.5 1-1.5 1-3"/><path d="M3 20h18"/>',
  clothes: '<path d="M8.5 4 4 6.5l2 4 2.5-1.2V20h7V9.3l2.5 1.2 2-4L15.5 4a3.5 3.5 0 0 1-7 0Z"/>',
  gadgets: '<rect x="7" y="3" width="10" height="18" rx="2.4"/><path d="M10.5 18h3"/>',
  home: '<path d="M3.5 11 12 4l8.5 7"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5.5h4V20"/>',
  digital: '<path d="M7 3h8l4 4v14H7z"/><path d="M15 3v4h4"/><path d="M10 13l4 2.5-4 2.5z"/>',
  box: '<path d="M12 3 4 7v10l8 4 8-4V7l-8-4Z"/><path d="M4 7l8 4 8-4M12 11v10"/>',
};
export const ICON_KEYS = ['car', 'food', 'clothes', 'gadgets', 'home', 'digital', 'tag', 'box', 'star', 'spark'];

export function icon(name, size = 18, stroke = 1.8) {
  const path = ICON_PATHS[name] || ICON_PATHS.tag;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${stroke}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="vertical-align:-0.18em;flex-shrink:0">${path}</svg>`;
}

export function starsHtml(rating, size = 14) {
  const r = Math.round(Number(rating) || 0);
  let out = '<span style="display:inline-flex;gap:1px;vertical-align:-0.15em">';
  for (let i = 1; i <= 5; i++) {
    out += `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="${i <= r ? '#f59e0b' : '#d9d6cd'}" aria-hidden="true"><path d="M12 2.6l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4 6.2 20.5l1.1-6.5L2.6 9.4l6.5-.9L12 2.6Z"/></svg>`;
  }
  return out + '</span>';
}

/* ---------------------------------------------------------------- toasts */
let toastTimer = null;
export function toast(message, type = '') {
  const root = document.getElementById('toast-root');
  if (!root) return;
  root.innerHTML = `<div class="toast ${type}">${esc(message)}</div>`;
  const el = root.firstElementChild;
  requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add('show')));
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.classList.remove('show');
    setTimeout(() => { if (el.parentNode) el.parentNode.removeChild(el); }, 300);
  }, 3400);
}

/* ---------------------------------------------------------------- modals */
export function openModal(html, { wide = false } = {}) {
  const root = document.getElementById('modal-root');
  if (!root) return;
  root.innerHTML = `<div class="modal-layer"><div class="modal-backdrop" data-modal-close></div><div class="modal-card ${wide ? 'wide' : ''}" role="dialog" aria-modal="true">${html}</div></div>`;
  document.body.style.overflow = 'hidden';
}

export function closeModal() {
  const root = document.getElementById('modal-root');
  if (root) root.innerHTML = '';
  document.body.style.overflow = '';
}

/* ------------------------------------------------------------- status ui */
export const STATUS_LABELS = { placed: 'Placed', packed: 'Packed', shipped: 'Shipped', delivered: 'Delivered' };
export function statusChip(status) {
  return `<span class="status-chip" data-status="${esc(status)}">${esc(STATUS_LABELS[status] || status)}</span>`;
}

/* ----------------------------------------------------------- product card */
export function stockTag(p) {
  if (p.stock <= 0) return '<span class="stock-tag out">Sold out</span>';
  if (p.stock <= (state.config.low_stock_threshold || 5)) return `<span class="stock-tag low">Only ${p.stock} left</span>`;
  return '<span class="stock-tag">In stock</span>';
}

export function productCard(p) {
  const accent = p.department.accent;
  const needsOptions = (p.options && p.options.length > 0) || p.deposit_cents;
  const out = p.stock <= 0;
  let action;
  if (out) action = `<a class="btn-add" href="/item/${p.slug}" data-link>View</a>`;
  else if (needsOptions) action = `<a class="btn-add" href="/item/${p.slug}" data-link>${icon('arrowRight', 13)} Options</a>`;
  else action = `<button class="btn-add" type="button" data-add-quick="${p.id}" aria-label="Add ${esc(p.name)} to cart">${icon('plus', 13)} Add</button>`;

  return `<article class="p-card" style="--accent:${accent}">
    <a class="p-media" href="/item/${p.slug}" data-link tabindex="-1" aria-hidden="true">
      <img src="${p.image}" alt="${esc(p.name)}" loading="lazy">
      ${p.badge ? `<span class="p-badge">${esc(p.badge)}</span>` : ''}
    </a>
    <div class="p-body">
      <div class="p-cat"><span class="dot"></span>${esc(p.department.name)}</div>
      <a href="/item/${p.slug}" data-link style="text-decoration:none;color:inherit"><h3 class="p-name">${esc(p.name)}</h3></a>
      <p class="p-tag">${esc(p.tagline)}</p>
      ${p.vendor ? `<a class="p-sold" href="/store/${esc(p.vendor.slug)}" data-link>Sold by <strong>${esc(p.vendor.store_name)}</strong></a>` : ''}
      <div class="p-meta">
        <span class="p-rating">${starsHtml(p.rating_avg, 13)} ${p.rating_avg ? p.rating_avg.toFixed(1) : 'New'}</span>
        <span class="price-now">${money(p.price_cents)}</span>
      </div>
      <div class="p-foot">
        ${p.compare_at_cents ? `<span class="price-was">${money(p.compare_at_cents)}</span>` : stockTag(p)}
        ${action}
      </div>
    </div>
  </article>`;
}

export function deptCard(d) {
  const media = d.hero_image
    ? `<div class="dept-media" style="background-image:url('${esc(d.hero_image)}')">`
    : `<div class="dept-media fallback" style="--accent:${esc(d.accent)}">`;
  return `<a class="dept-card" href="/department/${d.slug}" data-link style="--accent:${esc(d.accent)}">
    ${media}
      <span class="dept-icon">${icon(d.icon, 22)}</span>
      <span class="dept-count">${d.product_count} listing${d.product_count === 1 ? '' : 's'}</span>
    </div>
    <div class="dept-body">
      <h3>${esc(d.name)}</h3>
      <p>${esc(d.tagline || d.description)}</p>
      <span class="dept-more">Explore ${icon('arrowRight', 15)}</span>
    </div>
  </a>`;
}

/* -------------------------------------------------------------- chrome */
export function pillsHtml() {
  const pills = [`<a class="pill" href="/" data-link data-pill="/">${icon('spark', 15)}<span>All</span></a>`];
  for (const d of state.departments) {
    pills.push(`<a class="pill" href="/department/${d.slug}" data-link data-pill="/department/${d.slug}"><span class="dot" style="background:${esc(d.accent)}"></span>${esc(d.name)}</a>`);
  }
  pills.push(`<a class="pill pill-soft" href="/vendors" data-link data-pill="/vendors">${icon('home', 15)}<span>Vendors</span></a>`);
  pills.push(`<a class="pill pill-cta" href="/become-vendor" data-link data-pill="/become-vendor">${icon('spark', 15)}<span>Sell on Everything Market</span></a>`);
  return pills.join('');
}

export function footerDeptsHtml() {
  return state.departments.map((d) => `<a href="/department/${d.slug}" data-link>${esc(d.name)}</a>`).join('');
}

export function headerHtml() {
  return `<header class="site-header">
    <div class="container header-top">
      <a class="brand" href="/" data-link aria-label="Everything Market home">
        <span class="brand-mark">E</span>
        <span class="brand-word">Everything<em>Market</em></span>
      </a>
      <form class="search" id="global-search" role="search">
        <span class="search-ic">${icon('search', 18)}</span>
        <input id="global-search-input" type="search" placeholder="Search cars, jollof, sneakers, phones…" aria-label="Search Everything Market" autocomplete="off">
        <button class="search-btn" type="submit">Search</button>
      </form>
      <div class="header-actions">
        <div class="currency-toggle" role="group" aria-label="Currency">
          <button type="button" data-currency="USD" class="active">$ USD</button>
          <button type="button" data-currency="NGN">₦ NGN</button>
        </div>
        <a class="icon-link" href="/track" data-link title="Track an order">${icon('package', 18)}<span class="hide-sm">Track</span></a>
        <span id="role-link"></span>
        <a class="icon-link" href="/account" data-link id="account-link" title="Account">${icon('user', 18)}<span class="hide-sm">Sign in</span></a>
        <button class="cart-btn" id="cart-btn" type="button" aria-label="Open cart">${icon('cart', 18)}<span class="hide-sm">Cart</span><span class="count" id="cart-count">0</span></button>
      </div>
    </div>
    <nav class="pills-wrap" aria-label="Departments"><div class="container pills" id="dept-pills">${pillsHtml()}</div></nav>
  </header>`;
}

export function footerHtml() {
  return `<footer class="site-footer">
    <div class="container footer-grid">
      <div>
        <div class="footer-brand"><span class="brand-mark" style="width:34px;height:34px;border-radius:10px;font-size:17px">E</span> Everything Market</div>
        <p class="footer-note">Everything. One Market. A flagship full-stack portfolio store — cars, food, fashion, gadgets, home and digital in one checkout, built with Flask + SQLite.</p>
        <span class="demo-pill"><span class="dot"></span> DEMO STORE · TEST PAYMENTS ONLY</span>
      </div>
      <div class="footer-col"><h4>Departments</h4><div id="footer-depts">${footerDeptsHtml()}</div></div>
      <div class="footer-col">
        <h4>Your account</h4>
        <a href="/track" data-link>Track an order</a>
        <a href="/account" data-link>My account</a>
        <a href="/register" data-link>Create an account</a>
        <a href="/vendors" data-link>Vendor stores</a>
        <a href="/become-vendor" data-link>Sell on Everything Market</a>
        <a href="/admin" data-link>Admin sign in</a>
      </div>
      <div class="footer-col">
        <h4>Built by Mohammad Lawal (Abba)</h4>
        <a href="https://www.youtube.com/@All-In-OnePlace" target="_blank" rel="noopener">YouTube — Everything ↗</a>
        <a href="https://abba52.github.io" target="_blank" rel="noopener">Portfolio — abba52.github.io ↗</a>
        <a href="https://github.com/Abba52" target="_blank" rel="noopener">GitHub — @Abba52 ↗</a>
      </div>
    </div>
    <div class="container footer-bottom">
      <span>© 2026 Everything Market · Flask + SQLite · Demo store — test payments only</span>
      <span>No real payments are processed. All orders and payments on this site are simulated.</span>
    </div>
  </footer>`;
}

export function syncChrome() {
  document.querySelectorAll('[data-currency]').forEach((b) => {
    b.classList.toggle('active', b.dataset.currency === state.currency);
  });
  const count = document.getElementById('cart-count');
  if (count) count.textContent = state.cart ? state.cart.count : 0;
  const acc = document.getElementById('account-link');
  if (acc) {
    acc.innerHTML = `${icon('user', 18)}<span class="hide-sm">${state.user ? esc(state.user.name.split(' ')[0]) : 'Sign in'}</span>`;
  }
  const roleLink = document.getElementById('role-link');
  if (roleLink) {
    const role = state.user ? state.user.role : null;
    if (role === 'admin') {
      roleLink.innerHTML = `<a class="icon-link role-link" href="/admin" data-link title="Admin dashboard">${icon('shield', 18)}<span class="hide-sm">Admin</span></a>`;
    } else if (role === 'vendor') {
      roleLink.innerHTML = `<a class="icon-link role-link" href="/vendor" data-link title="Vendor dashboard">${icon('tag', 18)}<span class="hide-sm">Vendor Dashboard</span></a>`;
    } else {
      roleLink.innerHTML = '';
    }
  }
  const path = location.pathname.replace(/\/+$/, '') || '/';
  document.querySelectorAll('#dept-pills .pill').forEach((p) => {
    const target = p.dataset.pill || '';
    let active = false;
    if (target === '/') active = path === '/';
    else active = path === target || path.startsWith(target + '/');
    p.classList.toggle('active', active);
  });
}

export async function refreshDepartments() {
  try {
    const data = await api.departments();
    state.departments = data.departments;
    const pills = document.getElementById('dept-pills');
    if (pills) pills.innerHTML = pillsHtml();
    const fd = document.getElementById('footer-depts');
    if (fd) fd.innerHTML = footerDeptsHtml();
    syncChrome();
  } catch (e) { /* ignore */ }
}

/* -------------------------------------------------------------- cart ops */
export async function refreshCart(delivery) {
  try {
    const res = await api.getCart(delivery);
    state.cart = res.cart;
    updateCartUi();
  } catch (e) { /* ignore */ }
}

export function updateCartUi() {
  renderCartDrawer();
  syncChrome();
}

function notifyCartChanged() {
  document.dispatchEvent(new CustomEvent('cart:change'));
}

export async function addToCart(productId, { choices = [], mode = 'standard', quantity = 1 } = {}, { open = true } = {}) {
  try {
    const res = await api.addCartItem({ product_id: productId, choices, mode, quantity });
    state.cart = res.cart;
    updateCartUi();
    notifyCartChanged();
    toast(mode === 'deposit' ? 'Reservation deposit added to cart' : 'Added to cart', 'success');
    if (open) openCart();
    return true;
  } catch (e) {
    toast(e.message || 'Could not add to cart', 'error');
    return false;
  }
}

export async function setCartQty(itemId, qty) {
  try {
    const res = qty <= 0 ? await api.removeCartItem(itemId) : await api.updateCartItem(itemId, { quantity: qty });
    state.cart = res.cart;
    updateCartUi();
    notifyCartChanged();
  } catch (e) { toast(e.message, 'error'); }
}

export async function removeCartItem(itemId) {
  try {
    const res = await api.removeCartItem(itemId);
    state.cart = res.cart;
    updateCartUi();
    notifyCartChanged();
  } catch (e) { toast(e.message, 'error'); }
}

export async function applyPromo(code) {
  try {
    const res = await api.applyPromo(code);
    state.cart = res.cart;
    updateCartUi();
    notifyCartChanged();
    toast(`Promo ${res.cart.promo?.code || code} applied`, 'success');
    return true;
  } catch (e) {
    toast(e.message || 'That promo code could not be applied', 'error');
    return false;
  }
}

export async function removePromo() {
  try {
    const res = await api.removePromo();
    state.cart = res.cart;
    updateCartUi();
    notifyCartChanged();
  } catch (e) { toast(e.message, 'error'); }
}

export function openCart() { state.cartOpen = true; renderCartDrawer(); }
export function closeCart() { state.cartOpen = false; renderCartDrawer(); }
export function toggleCart() { state.cartOpen = !state.cartOpen; renderCartDrawer(); }

/* ------------------------------------------------------------ cart drawer */
function cartItemHtml(it) {
  return `<div class="cart-item">
    <img src="${it.image}" alt="">
    <div style="min-width:0">
      <a class="ci-name" href="/item/${it.slug}" data-link data-cart-close>${esc(it.name)}</a>
      <div class="ci-dept" style="color:${it.accent}">${esc(it.department_name)}</div>
      ${it.variant ? `<div class="ci-var">${esc(it.variant)}</div>` : ''}
      <div class="ci-controls">
        <span class="qty-mini">
          <button type="button" data-cart-qty="-1" data-item-id="${it.id}" data-qty="${it.quantity}" aria-label="Decrease quantity">−</button>
          <span>${it.quantity}</span>
          <button type="button" data-cart-qty="1" data-item-id="${it.id}" data-qty="${it.quantity}" aria-label="Increase quantity">+</button>
        </span>
        <button class="ci-remove" type="button" data-remove-item="${it.id}">Remove</button>
      </div>
    </div>
    <div class="ci-price">${money(it.line_total_cents)}<span class="ci-unit">${money(it.unit_price_cents)} each</span></div>
  </div>`;
}

function cartFootHtml(cart) {
  const threshold = cart.free_shipping_threshold_cents || 20000;
  const taxable = cart.subtotal_cents - cart.discount_cents;
  let shipHtml = '';
  if (cart.all_digital) {
    shipHtml = '<div class="ship-line">Digital order — instant delivery, no shipping fee</div>';
  } else if (cart.free_shipping_reached) {
    shipHtml = '<div class="ship-line">Your order ships free 🎉</div><div class="ship-progress"><i style="width:100%"></i></div>';
  } else {
    const remaining = Math.max(threshold - taxable, 0);
    const pct = Math.max(4, Math.min(100, Math.round((taxable / threshold) * 100)));
    shipHtml = `<div class="ship-line">Add ${money(remaining)} more for free shipping</div><div class="ship-progress"><i style="width:${pct}%"></i></div>`;
  }
  const promoBlock = cart.promo && !cart.promo_error
    ? `<div class="promo-chip"><span>${icon('tag', 13)} ${esc(cart.promo.code)} · ${cart.promo.percent_off}% off applied</span><button type="button" data-promo-remove>Remove</button></div>`
    : `<form class="promo-row" id="promo-form">
         <input id="promo-input" type="text" placeholder="Promo code — try WELCOME10" aria-label="Promo code" autocomplete="off">
         <button class="btn btn-primary btn-sm" type="submit">Apply</button>
       </form>${cart.promo_error ? `<div class="promo-error">${esc(cart.promo_error)}</div>` : ''}`;

  return `<div class="cart-foot">
    ${promoBlock}
    ${shipHtml}
    <div class="totals-row"><span>Subtotal</span><span>${money(cart.subtotal_cents)}</span></div>
    ${cart.discount_cents ? `<div class="totals-row discount"><span>Discount (${esc(cart.promo?.code || cart.promo_code || '')})</span><span>−${money(cart.discount_cents)}</span></div>` : ''}
    <div class="totals-row"><span>${cart.all_digital ? 'Delivery (digital)' : 'Shipping (standard)'}</span><span>${cart.shipping_cents === 0 ? 'Free' : money(cart.shipping_cents)}</span></div>
    <div class="totals-row"><span>VAT (7.5%)</span><span>${money(cart.tax_cents)}</span></div>
    <div class="totals-row total"><span>Total</span><span>${money(cart.total_cents)}</span></div>
    <a class="btn btn-primary btn-block" href="/checkout" data-link data-cart-close style="margin-top:12px">Checkout · ${money(cart.total_cents)}</a>
    <p class="cart-note">${icon('shield', 12)} Demo store — test payments only. No real charges.</p>
  </div>`;
}

export function renderCartDrawer() {
  const root = document.getElementById('cart-root');
  if (!root) return;
  const cart = state.cart;
  const items = (cart && cart.items) || [];
  const isOpen = state.cartOpen;
  root.innerHTML = `<div class="cart-layer ${isOpen ? 'open' : ''}" aria-hidden="${isOpen ? 'false' : 'true'}">
    <div class="cart-backdrop" data-cart-close></div>
    <aside class="cart-drawer" role="dialog" aria-label="Shopping cart">
      <div class="cart-head">
        <h2>Your Cart ${items.length ? `<span class="muted" style="font-weight:600;font-size:14px">(${cart.count} item${cart.count === 1 ? '' : 's'})</span>` : ''}</h2>
        <button class="icon-btn" type="button" data-cart-close aria-label="Close cart">${icon('close', 18)}</button>
      </div>
      <div class="cart-body">
        ${items.length ? items.map(cartItemHtml).join('') : `<div class="cart-empty">
          <div class="empty-ic" style="margin:0 auto">${icon('cart', 24)}</div>
          <h3>Your cart is empty</h3>
          <p>Browse the departments and add something good.</p>
          <a class="btn btn-primary btn-sm" href="/" data-link data-cart-close>Start shopping</a>
        </div>`}
      </div>
      ${items.length ? cartFootHtml(cart) : ''}
    </aside>
  </div>`;
}

/* ------------------------------------------------------- summary helpers */
export function paymentMethodLabel(method) {
  return method === 'stripe_test' ? 'Stripe Card (Test) — simulated' : 'Paystack (Test) — simulated';
}

export function initialsOf(name) { return initials(name); }
