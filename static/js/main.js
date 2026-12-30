// Everything Market — app boot, router wiring and global event delegation
import { api } from './api.js';
import { state, setCurrency } from './store.js';
import {
  esc, headerHtml, footerHtml, renderCartDrawer, syncChrome, addToCart, setCartQty,
  removeCartItem, applyPromo, removePromo, closeCart, toggleCart, closeModal,
} from './ui.js';
import { registerRoute, navigate, takeScrollMode } from './router.js';
import {
  renderHome, renderDepartment, renderItem, renderCheckout, renderTrack,
  renderLogin, renderRegister, renderAccount, renderNotFound,
} from './pages.js';
import { renderAdmin } from './admin.js';
import {
  renderVendors, renderStore, renderBecomeVendor, renderVendorDashboard,
} from './vendor.js';

let routing = false;
let queued = false;

async function route() {
  if (routing) { queued = true; return; }
  routing = true;
  try {
    await doRoute();
  } finally {
    routing = false;
    if (queued) { queued = false; route(); }
  }
}

async function doRoute() {
  const view = document.getElementById('view');
  if (!view) return;
  const url = new URL(location.href);
  const path = url.pathname.replace(/\/+$/, '') || '/';
  const params = url.searchParams;
  if (path !== '/checkout') state.checkoutResult = null;
  const scrollMode = takeScrollMode();

  const input = document.getElementById('global-search-input');
  if (input) input.value = path === '/' ? (params.get('q') || '') : '';

  view.innerHTML = '<div class="loading-wrap"><div class="spinner"></div></div>';
  let title = 'Everything Market — Everything. One Market.';

  try {
    const mDept = path.match(/^\/department\/([^/]+)$/);
    const mItem = path.match(/^\/item\/([^/]+)$/);
    const mStore = path.match(/^\/store\/([^/]+)$/);
    if (path === '/') {
      await renderHome(view, params);
    } else if (mDept) {
      await renderDepartment(view, decodeURIComponent(mDept[1]), params);
    } else if (mItem) {
      await renderItem(view, decodeURIComponent(mItem[1]));
    } else if (path === '/checkout') {
      title = 'Checkout · Everything Market';
      await renderCheckout(view);
    } else if (path === '/track') {
      title = 'Track order · Everything Market';
      await renderTrack(view, params);
    } else if (path === '/login') {
      title = 'Sign in · Everything Market';
      await renderLogin(view, params);
    } else if (path === '/register') {
      title = 'Create account · Everything Market';
      await renderRegister(view, params);
    } else if (path === '/account') {
      title = 'My account · Everything Market';
      await renderAccount(view);
    } else if (path === '/admin') {
      title = 'Admin dashboard · Everything Market';
      await renderAdmin(view, params);
    } else if (path === '/vendors') {
      title = 'Vendor stores · Everything Market';
      await renderVendors(view, params);
    } else if (path === '/become-vendor') {
      title = 'Sell on Everything Market · Become a vendor';
      await renderBecomeVendor(view, params);
    } else if (mStore) {
      await renderStore(view, decodeURIComponent(mStore[1]));
    } else if (path === '/vendor') {
      title = 'Vendor dashboard · Everything Market';
      await renderVendorDashboard(view, params);
    } else {
      title = 'Page not found · Everything Market';
      renderNotFound(view);
    }
  } catch (e) {
    console.error('route error', e);
    view.innerHTML = `<div class="container page-wrap"><div class="empty" style="max-width:620px;margin:30px auto">
      <h3>Something went wrong</h3><p>${esc(e.message || 'Unexpected error')}</p>
      <a class="btn btn-primary" href="/" data-link>Back to the store</a></div></div>`;
  }

  if (path === '/') {
    title = params.get('q') ? `Search: ${params.get('q')} · Everything Market` : 'Everything Market — Everything. One Market.';
  } else if (!['/checkout', '/track', '/login', '/register', '/account', '/admin', '/vendors', '/become-vendor', '/vendor'].includes(path)) {
    const h = view.querySelector('h1');
    if (h) title = `${h.textContent.trim()} · Everything Market`;
  }
  document.title = title;
  syncChrome();

  if (scrollMode !== 'keep') {
    if (url.hash) {
      const el = document.getElementById(url.hash.slice(1));
      if (el) el.scrollIntoView();
      else window.scrollTo(0, 0);
    } else {
      window.scrollTo(0, 0);
    }
  }
}

function bindGlobalEvents() {
  document.addEventListener('click', (e) => {
    const t = e.target;
    if (t.classList && t.classList.contains('modal-backdrop')) { closeModal(); return; }

    if (t.closest('[data-modal-close]')) closeModal();

    const cur = t.closest('[data-currency]');
    if (cur) {
      if (cur.dataset.currency !== state.currency) {
        setCurrency(cur.dataset.currency);
        navigate(location.pathname + location.search, { replace: true, keepScroll: true });
      }
      return;
    }

    if (t.closest('#cart-btn')) { toggleCart(); return; }

    if (t.closest('[data-cart-close]')) closeCart();

    const qbtn = t.closest('[data-cart-qty]');
    if (qbtn) {
      setCartQty(Number(qbtn.dataset.itemId), Number(qbtn.dataset.qty) + Number(qbtn.dataset.cartQty));
      return;
    }
    const rmv = t.closest('[data-remove-item]');
    if (rmv) { removeCartItem(Number(rmv.dataset.removeItem)); return; }

    if (t.closest('[data-promo-remove]')) { removePromo(); return; }

    const qa = t.closest('[data-add-quick]');
    if (qa) {
      e.preventDefault();
      addToCart(Number(qa.dataset.addQuick), {}, { open: true });
      return;
    }

    const a = t.closest('a[href]');
    if (a) {
      if (a.target === '_blank' || a.hasAttribute('download')) return;
      const href = a.getAttribute('href');
      if (href.startsWith('/') && !href.startsWith('/static/')) {
        e.preventDefault();
        navigate(href);
      }
    }
  });

  document.addEventListener('submit', (e) => {
    const form = e.target;
    if (form.id === 'global-search') {
      e.preventDefault();
      const q = (document.getElementById('global-search-input')?.value || '').trim();
      navigate(q ? `/?q=${encodeURIComponent(q)}` : '/');
    } else if (form.id === 'promo-form') {
      e.preventDefault();
      const input = document.getElementById('promo-input');
      const code = (input?.value || '').trim();
      if (code) applyPromo(code);
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeModal();
      if (state.cartOpen) closeCart();
    }
  });

  window.addEventListener('popstate', () => route());
}

async function boot() {
  const app = document.getElementById('app');
  if (!app) return;
  try {
    const [config, me, departments, cart] = await Promise.all([
      api.config(), api.me(), api.departments(), api.getCart(),
    ]);
    state.config = config;
    state.user = me.user;
    state.departments = departments.departments;
    state.cart = cart.cart;
  } catch (e) {
    console.error('boot error', e);
  }
  app.innerHTML = headerHtml() + '<main id="view"></main>' + footerHtml();
  renderCartDrawer();
  bindGlobalEvents();
  registerRoute(route);
  await route();
}

boot();
