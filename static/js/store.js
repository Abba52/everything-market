// Everything Market — shared client state + formatting helpers
export const state = {
  config: {
    store_name: 'Everything Market',
    tagline: 'Everything. One Market.',
    ngn_rate: 1550,
    free_shipping_threshold_cents: 20000,
    shipping: { standard: 790, express: 1690 },
    tax_rate: 0.075,
    low_stock_threshold: 5,
    demo_mode: true,
  },
  user: null,
  cart: null,
  departments: [],
  currency: (() => {
    try { return localStorage.getItem('em_currency') === 'NGN' ? 'NGN' : 'USD'; } catch (e) { return 'USD'; }
  })(),
  cartOpen: false,
  checkoutResult: null,
};

export function setCurrency(c) {
  state.currency = c === 'NGN' ? 'NGN' : 'USD';
  try { localStorage.setItem('em_currency', state.currency); } catch (e) { /* ignore */ }
}

export function money(cents, opts = {}) {
  if (cents === null || cents === undefined || Number.isNaN(Number(cents))) return '—';
  const value = Number(cents);
  if (state.currency === 'NGN') {
    const ngn = (value / 100) * (state.config.ngn_rate || 1550);
    return new Intl.NumberFormat('en-NG', { style: 'currency', currency: 'NGN', maximumFractionDigits: 0 }).format(Math.round(ngn));
  }
  const whole = opts.whole || (Math.abs(value) >= 1000000 && value % 100 === 0);
  return new Intl.NumberFormat('en-US', {
    style: 'currency', currency: 'USD',
    minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: whole ? 0 : 2,
  }).format(value / 100);
}

export function fmtDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

export function fmtDateTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) + ', ' +
    d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
}

export function initials(name) {
  const parts = String(name || '?').trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return '?';
  return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase();
}

export function titleCase(str) {
  return String(str || '').replace(/\w\S*/g, (w) => w.charAt(0).toUpperCase() + w.slice(1));
}

export function paymentLabel(method) {
  if (method === 'stripe_test') return 'Stripe Card (Test)';
  return 'Paystack (Test)';
}
