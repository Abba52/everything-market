// Everything Market — REST API client
export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

async function request(method, url, body) {
  const opts = { method, credentials: 'same-origin', headers: {} };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(url, opts);
  } catch (e) {
    throw new ApiError('Network error — please check your connection and try again.', 0, null);
  }
  const ct = res.headers.get('content-type') || '';
  let data = null;
  if (ct.includes('application/json')) data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError((data && data.error) || `Request failed (${res.status})`, res.status, data || {});
  return data;
}

function qs(params = {}) {
  const s = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') s.set(k, v);
  });
  const str = s.toString();
  return str ? `?${str}` : '';
}

export const api = {
  config: () => request('GET', '/api/config'),
  departments: () => request('GET', '/api/departments'),
  department: (slug) => request('GET', `/api/departments/${encodeURIComponent(slug)}`),
  products: (params) => request('GET', '/api/products' + qs(params)),
  product: (slug) => request('GET', `/api/products/${encodeURIComponent(slug)}`),
  postReview: (slug, body) => request('POST', `/api/products/${encodeURIComponent(slug)}/reviews`, body),

  getCart: (delivery) => request('GET', '/api/cart' + qs({ delivery })),
  addCartItem: (body) => request('POST', '/api/cart/items', body),
  updateCartItem: (id, body) => request('PATCH', `/api/cart/items/${id}`, body),
  removeCartItem: (id) => request('DELETE', `/api/cart/items/${id}`),
  applyPromo: (code) => request('POST', '/api/cart/promo', { code }),
  removePromo: () => request('DELETE', '/api/cart/promo'),

  createInquiry: (body) => request('POST', '/api/inquiries', body),
  checkout: (body) => request('POST', '/api/checkout', body),
  track: (code, email) => request('GET', '/api/orders/track' + qs({ code, email })),

  register: (body) => request('POST', '/api/auth/register', body),
  registerVendor: (body) => request('POST', '/api/auth/register-vendor', body),
  login: (body) => request('POST', '/api/auth/login', body),
  logout: () => request('POST', '/api/auth/logout', {}),
  me: () => request('GET', '/api/auth/me'),
  accountOrders: () => request('GET', '/api/account/orders'),
  accountInquiries: () => request('GET', '/api/account/inquiries'),

  vendors: () => request('GET', '/api/vendors'),
  vendorStorefront: (slug) => request('GET', `/api/vendors/${encodeURIComponent(slug)}`),

  vendor: {
    store: () => request('GET', '/api/vendor/store'),
    updateStore: (body) => request('PUT', '/api/vendor/store', body),
    products: () => request('GET', '/api/vendor/products'),
    createProduct: (body) => request('POST', '/api/vendor/products', body),
    updateProduct: (id, body) => request('PUT', `/api/vendor/products/${id}`, body),
    deleteProduct: (id) => request('DELETE', `/api/vendor/products/${id}`),
    assets: () => request('GET', '/api/vendor/assets'),
    orders: () => request('GET', '/api/vendor/orders'),
    inquiries: () => request('GET', '/api/vendor/inquiries'),
    replyInquiry: (id, body) => request('POST', `/api/vendor/inquiries/${id}/replies`, { body }),
    subscription: () => request('GET', '/api/vendor/subscription'),
    pay: (body) => request('POST', '/api/vendor/subscription/pay', body),
  },

  admin: {
    stats: () => request('GET', '/api/admin/stats'),
    products: () => request('GET', '/api/admin/products'),
    createProduct: (body) => request('POST', '/api/admin/products', body),
    updateProduct: (id, body) => request('PUT', `/api/admin/products/${id}`, body),
    deleteProduct: (id) => request('DELETE', `/api/admin/products/${id}`),
    assets: () => request('GET', '/api/admin/assets'),
    createDepartment: (body) => request('POST', '/api/admin/departments', body),
    updateDepartment: (id, body) => request('PUT', `/api/admin/departments/${id}`, body),
    deleteDepartment: (id) => request('DELETE', `/api/admin/departments/${id}`),
    orders: () => request('GET', '/api/admin/orders'),
    setOrderStatus: (id, status) => request('PATCH', `/api/admin/orders/${id}/status`, { status }),
    inquiries: () => request('GET', '/api/admin/inquiries'),
    replyInquiry: (id, body) => request('POST', `/api/admin/inquiries/${id}/replies`, { body }),
    vendors: () => request('GET', '/api/admin/vendors'),
    updateVendor: (id, body) => request('PUT', `/api/admin/vendors/${id}`, body),
  },
};
