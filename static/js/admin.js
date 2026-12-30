// Everything Market — admin dashboard (overview, departments CRUD, listings CRUD, orders, inquiries)
import { api } from './api.js';
import { state, money, fmtDate, fmtDateTime, titleCase } from './store.js';
import { navigate } from './router.js';
import {
  esc, icon, toast, openModal, closeModal, statusChip, refreshDepartments, ICON_KEYS, STATUS_LABELS,
} from './ui.js';

const TABS = [
  { id: 'overview', label: 'Overview', icon: 'chart' },
  { id: 'departments', label: 'Departments', icon: 'box' },
  { id: 'listings', label: 'Listings', icon: 'tag' },
  { id: 'orders', label: 'Orders', icon: 'package' },
  { id: 'inquiries', label: 'Inquiries', icon: 'inbox' },
  { id: 'vendors', label: 'Vendors & Subscriptions', icon: 'home' },
];
const ORDER_STATUSES = ['placed', 'packed', 'shipped', 'delivered'];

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

function revChartSvg(rows) {
  const W = 640, rowH = 46, padTop = 8, left = 148, right = 92, barH = 22;
  const max = Math.max(...rows.map((r) => r.revenue_cents), 1);
  const H = padTop + rows.length * rowH + 8;
  let svg = `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Revenue by department">`;
  for (let g = 0; g <= 4; g++) {
    const x = left + ((W - left - right) * g) / 4;
    svg += `<line x1="${x}" y1="${padTop}" x2="${x}" y2="${H - 4}" stroke="#e6e3da" stroke-width="1" ${g ? 'stroke-dasharray="3 4"' : ''}/>`;
  }
  rows.forEach((r, i) => {
    const y = padTop + i * rowH;
    const bw = Math.max(4, ((W - left - right) * r.revenue_cents) / max);
    svg += `<text x="0" y="${y + barH - 4}" font-size="13" font-weight="700" fill="#0b1220" font-family="system-ui,Segoe UI,sans-serif">${esc(r.name)}</text>`;
    svg += `<rect x="${left}" y="${y}" width="${W - left - right}" height="${barH}" rx="11" fill="#f1efe8"/>`;
    svg += `<rect x="${left}" y="${y}" width="${bw.toFixed(1)}" height="${barH}" rx="11" fill="${esc(r.accent || '#2563eb')}"/>`;
    svg += `<text x="${W}" y="${y + barH - 4}" text-anchor="end" font-size="12.5" font-weight="800" fill="#0b1220" font-family="system-ui,Segoe UI,sans-serif">${esc(money(r.revenue_cents))}</text>`;
  });
  return svg + '</svg>';
}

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

function paymentShort(method) {
  return method === 'stripe_test' ? 'Stripe (Test)' : 'Paystack (Test)';
}

export async function renderAdmin(view, params) {
  if (!state.user) {
    view.innerHTML = deniedHtml(401, 'Sign in required', 'The admin dashboard is restricted to store administrators. Sign in with an admin account to continue.', '/login?next=/admin', 'Sign in');
    return;
  }
  if (state.user.role !== 'admin') {
    view.innerHTML = deniedHtml(403, 'Admins only', "Your account doesn't have admin access to this dashboard.", '/', 'Back to the store');
    return;
  }

  const requested = params.get('tab') || 'overview';
  const tab = TABS.some((t) => t.id === requested) ? requested : 'overview';
  const editId = params.get('edit') || '';

  view.innerHTML = `<div class="container page-wrap">
    <div class="admin-head">
      <div>
        <div class="kicker">Store control room</div>
        <h1 style="margin:6px 0 4px">Admin dashboard</h1>
        <p class="page-sub">Manage departments, listings, orders and seller inquiries — live against SQLite.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <a class="btn btn-ghost btn-sm" href="/" data-link>${icon('arrowLeft', 15)} View store</a>
        <span class="demo-pill" style="color:#b45309;background:#fff7ed;border-color:#fdba74"><span class="dot" style="background:#ea580c"></span> TEST MODE</span>
      </div>
    </div>
    <div class="admin-tabs" id="admin-tabs"></div>
    <div id="admin-content"><div class="spinner"></div></div>
  </div>`;

  const content = document.getElementById('admin-content');
  const tabsEl = document.getElementById('admin-tabs');
  let openInquiries = 0;

  const paintTabs = () => {
    tabsEl.innerHTML = TABS.map((t) => `<a class="tab ${t.id === tab ? 'active' : ''}" href="/admin?tab=${t.id}" data-link>${icon(t.icon, 15)} ${t.label}${t.id === 'inquiries' && openInquiries ? `<span class="n">${openInquiries}</span>` : ''}</a>`).join('');
  };

  let load = async () => {};
  const reload = async () => { await load(); };

  /* ------------------------------------------------------ OVERVIEW ---- */
  const overviewTab = async () => {
    const s = await api.admin.stats();
    openInquiries = s.open_inquiries;
    paintTabs();
    const sc = s.status_counts || {};
    content.innerHTML = `
      <div class="kpi-grid fade-up">
        <div class="kpi accent"><div class="label">Total revenue</div><div class="value">${money(s.revenue_cents, { whole: true })}</div><div class="sub">Avg order ${money(s.avg_order_cents)} · all test orders</div><span class="kpi-ic">${icon('chart', 18)}</span></div>
        <div class="kpi"><div class="label">Orders</div><div class="value">${s.orders}</div><div class="sub">${sc.placed || 0} placed · ${sc.shipped || 0} shipped · ${sc.delivered || 0} delivered</div><span class="kpi-ic">${icon('package', 18)}</span></div>
        <div class="kpi"><div class="label">Active listings</div><div class="value">${s.active_products}</div><div class="sub">across ${s.departments} departments</div><span class="kpi-ic">${icon('tag', 18)}</span></div>
        <div class="kpi"><div class="label">Departments</div><div class="value">${s.departments}</div><div class="sub"><a href="/admin?tab=departments" data-link style="color:var(--accent);font-weight:700;text-decoration:none">Manage departments →</a></div><span class="kpi-ic">${icon('box', 18)}</span></div>
        <div class="kpi ${s.open_inquiries ? 'warn' : ''}"><div class="label">Open seller inquiries</div><div class="value">${s.open_inquiries}</div><div class="sub"><a href="/admin?tab=inquiries" data-link style="color:var(--accent);font-weight:700;text-decoration:none">Open inbox →</a></div><span class="kpi-ic">${icon('inbox', 18)}</span></div>
        <div class="kpi ${s.low_stock ? 'warn' : ''}"><div class="label">Low stock alerts</div><div class="value">${s.low_stock}</div><div class="sub">listings at ≤ ${state.config.low_stock_threshold || 5} units</div><span class="kpi-ic">${icon('info', 18)}</span></div>
        <div class="kpi"><div class="label">Vendor stores</div><div class="value">${s.vendors || 0}</div><div class="sub">${s.active_vendors || 0} active · ${s.suspended_vendors || 0} suspended · <a href="/admin?tab=vendors" data-link style="color:var(--accent);font-weight:700;text-decoration:none">Manage vendors →</a></div><span class="kpi-ic">${icon('home', 18)}</span></div>
        <div class="kpi accent"><div class="label">Subscription revenue (test)</div><div class="value">₦${Number(s.subscription_revenue_ngn || 0).toLocaleString('en-NG')}</div><div class="sub">$${Number(s.subscription_revenue_usd || 0).toLocaleString('en-US')} · ${s.subscription_payments || 0} test monthly payments</div><span class="kpi-ic">${icon('card', 18)}</span></div>
      </div>

      <div class="admin-two-col fade-up">
        <div class="card" style="margin-bottom:0">
          <div class="card-title" style="justify-content:space-between;margin-bottom:16px">Revenue by department
            <span class="muted" style="font-weight:600;font-size:12.5px">Order value · all statuses</span></div>
          ${s.revenue_by_department.length ? revChartSvg(s.revenue_by_department) : '<p class="muted">No order data yet.</p>'}
        </div>
        <div class="card" style="margin-bottom:0">
          <div class="card-title">${icon('package', 17)} Order pipeline</div>
          <div class="pipe-grid">
            ${ORDER_STATUSES.map((st) => `<div class="pipe"><span>${st}</span><strong>${sc[st] || 0}</strong></div>`).join('')}
          </div>
          <div class="card-title" style="margin:10px 0 6px;font-size:14px">${icon('info', 15)} Low stock alerts</div>
          ${s.low_stock_products.length
            ? s.low_stock_products.map((p) => `<div class="low-item">
                <img src="${p.image}" alt="">
                <div class="li-name">${esc(p.name)}<div class="li-sub">${esc(p.department_name)}</div></div>
                <span class="stock-tag ${p.stock === 0 ? 'out' : 'low'}">${p.stock} left</span>
                <button class="icon-action" type="button" data-edit-product="${p.id}" title="Edit listing">${icon('edit', 15)}</button>
              </div>`).join('')
            : '<p class="muted" style="font-size:13px;margin:0">All listings are well stocked.</p>'}
        </div>
      </div>

      <div class="section-title" style="margin-top:20px">Recent orders
        <a class="btn btn-ghost btn-xs" href="/admin?tab=orders" data-link>Manage all orders →</a></div>
      <div class="table-wrap fade-up">
        <table class="data">
          <thead><tr><th>Tracking</th><th>Customer</th><th>Items</th><th>Total</th><th>Status</th><th>Date</th></tr></thead>
          <tbody>
            ${s.recent_orders.map((o) => `<tr>
              <td><span class="order-code">${esc(o.tracking_code)}</span></td>
              <td><div class="cell-name">${esc(o.customer_name)}</div><div class="cell-sub">${esc(o.email)}</div></td>
              <td style="max-width:220px"><div class="cell-sub" style="font-size:12.5px;color:var(--ink-2)">${o.items.map((i) => `${esc(i.name)} ×${i.quantity}`).join(', ')}</div></td>
              <td><strong>${money(o.total_cents)}</strong></td>
              <td>${statusChip(o.status)}</td>
              <td class="muted" style="white-space:nowrap">${fmtDate(o.created_at)}</td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>`;

    content.querySelectorAll('[data-edit-product]').forEach((b) => {
      b.addEventListener('click', () => navigate(`/admin?tab=listings&edit=${b.dataset.editProduct}`));
    });
  };

  /* --------------------------------------------------- DEPARTMENTS ---- */
  const openDeptModal = (dept) => {
    const isEdit = !!dept;
    openModal(`
      <div class="modal-head"><h3>${isEdit ? 'Edit department' : 'New department'}</h3><button class="icon-btn" type="button" data-modal-close aria-label="Close">${icon('close', 18)}</button></div>
      <p class="modal-sub">Departments appear immediately in the navbar, homepage and filters — add as many as you like.</p>
      <form id="dept-form">
        <div class="form-grid">
          <div class="field"><label for="dept-name">Name</label><input class="input" id="dept-name" name="name" required minlength="2" maxlength="60" value="${esc(dept ? dept.name : '')}" placeholder="e.g. Books & Music"></div>
          <div class="field"><label for="dept-slug">Slug (URL)</label><input class="input" id="dept-slug" name="slug" maxlength="60" value="${esc(dept ? dept.slug : '')}" placeholder="auto from name"></div>
          <div class="field span-2"><label for="dept-tagline">Tagline</label><input class="input" id="dept-tagline" name="tagline" maxlength="160" value="${esc(dept ? dept.tagline : '')}" placeholder="Short line shown on cards"></div>
          <div class="field span-2"><label for="dept-desc">Description</label><textarea class="input" id="dept-desc" name="description" maxlength="2000" rows="3">${esc(dept ? dept.description : '')}</textarea></div>
          <div class="field"><label for="dept-icon">Icon</label><select class="input" id="dept-icon" name="icon">${ICON_KEYS.map((k) => `<option value="${k}" ${dept && dept.icon === k ? 'selected' : ''}>${k}</option>`).join('')}</select></div>
          <div class="field"><label for="dept-accent">Accent colour</label>
            <div style="display:flex;gap:8px;align-items:center">
              <input type="color" id="dept-accent-color" value="${esc(dept ? dept.accent : '#2563eb')}" aria-label="Pick accent colour" style="width:46px;height:42px;border:1px solid var(--line-2);border-radius:10px;background:#fff;padding:2px;flex-shrink:0">
              <input class="input" id="dept-accent" name="accent" maxlength="7" value="${esc(dept ? dept.accent : '#2563eb')}" placeholder="#2563eb">
            </div>
          </div>
          <div class="field"><label for="dept-order">Sort order</label><input class="input" id="dept-order" name="sort_order" type="number" value="${dept ? dept.sort_order : 10}"></div>
          <div class="field"><label>Preview</label><div style="padding-top:8px"><span class="dept-icon" id="dept-preview" style="color:${esc(dept ? dept.accent : '#2563eb')};background:#fff;border:1px solid var(--line)">${icon(dept ? dept.icon : 'tag', 20)}</span></div></div>
        </div>
        <div id="dept-form-error"></div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:6px">
          <button class="btn btn-ghost btn-sm" type="button" data-modal-close>Cancel</button>
          <button class="btn btn-primary btn-sm" type="submit">${isEdit ? 'Save changes' : 'Create department'}</button>
        </div>
      </form>`);

    const form = document.getElementById('dept-form');
    const colorInput = document.getElementById('dept-accent-color');
    const accentInput = document.getElementById('dept-accent');
    const iconSel = document.getElementById('dept-icon');
    const slugInput = document.getElementById('dept-slug');
    const preview = document.getElementById('dept-preview');
    const refreshPreview = () => {
      preview.style.color = accentInput.value;
      preview.innerHTML = icon(iconSel.value, 20);
    };
    colorInput.addEventListener('input', () => { accentInput.value = colorInput.value; refreshPreview(); });
    accentInput.addEventListener('input', () => { if (/^#[0-9a-fA-F]{6}$/.test(accentInput.value)) colorInput.value = accentInput.value; refreshPreview(); });
    iconSel.addEventListener('change', refreshPreview);
    if (!isEdit) {
      document.getElementById('dept-name').addEventListener('input', (e) => {
        if (!slugInput.dataset.touched) {
          slugInput.value = e.target.value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60);
        }
      });
      slugInput.addEventListener('input', () => { slugInput.dataset.touched = '1'; });
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const errBox = document.getElementById('dept-form-error');
      const btn = form.querySelector('button[type=submit]');
      const accent = (fd.get('accent') || '').trim();
      if (!/^#[0-9a-fA-F]{6}$/.test(accent)) {
        errBox.innerHTML = '<div class="form-error">Accent colour must be a hex value like #e35d2b.</div>';
        return;
      }
      const payload = {
        name: fd.get('name'), slug: (fd.get('slug') || '').trim() || undefined,
        tagline: fd.get('tagline') || '', description: fd.get('description') || '',
        icon: fd.get('icon'), accent, sort_order: parseInt(fd.get('sort_order') || '0', 10) || 0,
      };
      btn.disabled = true;
      try {
        if (isEdit) await api.admin.updateDepartment(dept.id, payload);
        else await api.admin.createDepartment(payload);
        closeModal();
        toast(isEdit ? 'Department updated' : `Department “${payload.name}” created`, 'success');
        await refreshDepartments();
        await reload();
      } catch (err) {
        errBox.innerHTML = `<div class="form-error">${esc(err.message)}</div>`;
        btn.disabled = false;
      }
    });
  };

  const confirmDeleteDept = (d) => {
    openModal(`
      <div class="modal-head"><h3>Delete ${esc(d.name)}?</h3><button class="icon-btn" type="button" data-modal-close aria-label="Close">${icon('close', 18)}</button></div>
      <p class="modal-sub">This removes the “${esc(d.name)}” department from the navbar, homepage and storefront. Departments that still contain listings can't be deleted — move or delete those listings first.</p>
      <div style="display:flex;gap:8px;justify-content:flex-end">
        <button class="btn btn-ghost btn-sm" type="button" data-modal-close>Cancel</button>
        <button class="btn btn-danger btn-sm" type="button" id="confirm-del-dept">${icon('trash', 14)} Delete department</button>
      </div>`);
    document.getElementById('confirm-del-dept').addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      btn.textContent = 'Deleting…';
      try {
        await api.admin.deleteDepartment(d.id);
        closeModal();
        toast(`Department “${d.name}” deleted`, 'success');
        await refreshDepartments();
        await reload();
      } catch (err) {
        closeModal();
        toast(err.message, 'error');
      }
    });
  };

  const departmentsTab = async () => {
    await refreshDepartments();
    const depts = [...state.departments].sort((a, b) => (a.sort_order - b.sort_order) || (a.id - b.id));
    content.innerHTML = `
      <div class="admin-toolbar">
        <div class="left"><span class="muted" style="font-size:13.5px">${depts.length} departments · shown in the navbar, homepage, footer and filters</span></div>
        <button class="btn btn-primary btn-sm" id="add-dept-btn" type="button">${icon('plus', 15)} Add department</button>
      </div>
      <div class="table-wrap fade-up">
        <table class="data">
          <thead><tr><th>Department</th><th>Slug</th><th>Tagline</th><th>Listings</th><th>Order</th><th style="text-align:right">Actions</th></tr></thead>
          <tbody>
            ${depts.map((d) => `<tr>
              <td><div class="cell-flex">
                <span class="dept-icon" style="width:34px;height:34px;border-radius:10px;color:${esc(d.accent)};background:#fff;border:1px solid var(--line)">${icon(d.icon, 17)}</span>
                <div><div class="cell-name"><span class="color-dot" style="background:${esc(d.accent)}"></span>${esc(d.name)}</div><div class="cell-sub">${esc(d.accent)}</div></div>
              </div></td>
              <td><code>${esc(d.slug)}</code></td>
              <td class="muted" style="max-width:260px">${esc(d.tagline || '—')}</td>
              <td><strong>${d.product_count}</strong></td>
              <td>${d.sort_order}</td>
              <td style="text-align:right;white-space:nowrap">
                <button class="icon-action" type="button" data-edit-dept="${d.id}" title="Edit department">${icon('edit', 15)}</button>
                <button class="icon-action danger" type="button" data-delete-dept="${d.id}" title="Delete department">${icon('trash', 15)}</button>
              </td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>`;

    document.getElementById('add-dept-btn').addEventListener('click', () => openDeptModal(null));
    content.querySelectorAll('[data-edit-dept]').forEach((b) => {
      b.addEventListener('click', () => openDeptModal(depts.find((d) => String(d.id) === String(b.dataset.editDept))));
    });
    content.querySelectorAll('[data-delete-dept]').forEach((b) => {
      b.addEventListener('click', () => confirmDeleteDept(depts.find((d) => String(d.id) === String(b.dataset.deleteDept))));
    });
  };

  /* ------------------------------------------------------ LISTINGS ---- */
  const openProductModal = async (product) => {
    const isEdit = !!product;
    let assets = [];
    try { assets = (await api.admin.assets()).assets; } catch (e) { assets = []; }
    const imgList = assets.length ? assets : ['/static/img/products/placeholder.png'];
    if (product && product.image && !imgList.includes(product.image)) imgList.unshift(product.image);
    const depts = state.departments;
    const selDept = product ? product.department.id : (depts[0] ? depts[0].id : '');
    const dollars = (cents) => (cents === null || cents === undefined ? '' : (cents / 100).toFixed(2));

    openModal(`
      <div class="modal-head"><h3>${isEdit ? 'Edit listing' : 'New listing'}</h3><button class="icon-btn" type="button" data-modal-close aria-label="Close">${icon('close', 18)}</button></div>
      <p class="modal-sub">Listings go live immediately in their department, search and the admin stats.</p>
      <form id="listing-form">
        <div class="form-grid">
          <div class="field span-2"><label for="lp-name">Name</label><input class="input" id="lp-name" name="name" required minlength="2" maxlength="120" value="${esc(product ? product.name : '')}" placeholder="e.g. 2020 Toyota Corolla LE"></div>
          <div class="field"><label for="lp-dept">Department</label><select class="input" id="lp-dept" name="department_id" required>
            ${depts.map((d) => `<option value="${d.id}" ${String(d.id) === String(selDept) ? 'selected' : ''}>${esc(d.name)}</option>`).join('')}
          </select></div>
          <div class="field"><label for="lp-sub">Sub-category (optional)</label><input class="input" id="lp-sub" name="subcategory" maxlength="60" value="${esc(product ? product.subcategory || '' : '')}" placeholder="e.g. Phones, Shoes, Lighting"></div>
          <div class="field span-2"><label for="lp-tagline">Tagline</label><input class="input" id="lp-tagline" name="tagline" maxlength="160" value="${esc(product ? product.tagline : '')}" placeholder="One line that sells it"></div>
          <div class="field span-2"><label for="lp-desc">Description</label><textarea class="input" id="lp-desc" name="description" maxlength="5000" rows="3">${esc(product ? product.description : '')}</textarea></div>
          <div class="field"><label for="lp-price">Price (USD $)</label><input class="input" id="lp-price" name="price" type="number" step="0.01" min="0" required value="${esc(dollars(product ? product.price_cents : 0))}"></div>
          <div class="field"><label for="lp-compare">Compare-at price (USD $, optional)</label><input class="input" id="lp-compare" name="compare_at" type="number" step="0.01" min="0" value="${esc(dollars(product ? product.compare_at_cents : null))}"></div>
          <div class="field"><label for="lp-stock">Stock</label><input class="input" id="lp-stock" name="stock" type="number" min="0" required value="${product ? product.stock : 10}"></div>
          <div class="field"><label for="lp-badge">Badge (optional)</label><input class="input" id="lp-badge" name="badge" maxlength="40" value="${esc(product ? product.badge || '' : '')}" placeholder="New, Bestseller, Verified…"></div>
          <div class="field"><label for="lp-seller">Seller name</label><input class="input" id="lp-seller" name="seller_name" maxlength="80" value="${esc(product ? product.seller_name : '')}" placeholder="Ada Motors"></div>
          <div class="field"><label for="lp-contact">Seller contact</label><input class="input" id="lp-contact" name="seller_contact" maxlength="120" value="${esc(product ? product.seller_contact : '')}" placeholder="+234 806 611 8474"></div>
          <div class="field span-2"><label for="lp-image">Artwork (local PNG)</label><select class="input" id="lp-image" name="image">
            ${imgList.map((a) => `<option value="${esc(a)}" ${product && product.image === a ? 'selected' : ''}>${esc(a.split('/').pop())}</option>`).join('')}
          </select></div>
          <div class="field"><label for="lp-deposit">Reservation deposit ($, cars only)</label><input class="input" id="lp-deposit" name="deposit" type="number" step="0.01" min="0" value="${esc(dollars(product ? product.deposit_cents : null))}" placeholder="e.g. 500"></div>
          <div class="field"><label>&nbsp;</label>
            <div style="display:flex;gap:16px;padding-top:10px">
              <label style="display:flex;gap:6px;align-items:center;font-weight:600;font-size:13.5px"><input type="checkbox" name="featured" ${product && product.featured ? 'checked' : ''}> Featured</label>
              <label style="display:flex;gap:6px;align-items:center;font-weight:600;font-size:13.5px"><input type="checkbox" name="active" ${!product || product.active ? 'checked' : ''}> Active</label>
            </div>
          </div>
          <div class="field span-2"><label for="lp-specs">Specs — one per line as <code>Key: Value</code> (e.g. <code>Year: 2020</code>, <code>RAM: 16 GB</code>)</label>
            <textarea class="input" id="lp-specs" name="specs" rows="4" style="font-family:var(--mono);font-size:12.5px" placeholder="Year: 2020&#10;Mileage: 40,000 mi&#10;Location: Lekki, Lagos">${esc(product ? specsToText(product.attrs) : '')}</textarea>
          </div>
        </div>
        <div id="listing-form-error"></div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:6px">
          <button class="btn btn-ghost btn-sm" type="button" data-modal-close>Cancel</button>
          <button class="btn btn-primary btn-sm" type="submit">${isEdit ? 'Save changes' : 'Create listing'}</button>
        </div>
      </form>`, { wide: true });

    const form = document.getElementById('listing-form');
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const errBox = document.getElementById('listing-form-error');
      const btn = form.querySelector('button[type=submit]');
      const price = parseFloat(fd.get('price'));
      const compare = fd.get('compare_at') ? parseFloat(fd.get('compare_at')) : null;
      const deposit = fd.get('deposit') ? parseFloat(fd.get('deposit')) : null;
      const stock = parseInt(fd.get('stock') || '0', 10);
      if (Number.isNaN(price) || price < 0) { errBox.innerHTML = '<div class="form-error">Enter a valid price.</div>'; return; }
      if (Number.isNaN(stock) || stock < 0) { errBox.innerHTML = '<div class="form-error">Stock must be a whole number of 0 or more.</div>'; return; }
      const payload = {
        name: fd.get('name'), slug: (fd.get('slug') || '').trim() || undefined,
        department_id: Number(fd.get('department_id')), subcategory: (fd.get('subcategory') || '').trim() || null,
        tagline: fd.get('tagline') || '', description: fd.get('description') || '',
        price_cents: Math.round(price * 100),
        compare_at_cents: compare !== null && !Number.isNaN(compare) && compare > 0 ? Math.round(compare * 100) : null,
        stock, badge: (fd.get('badge') || '').trim() || null,
        seller_name: fd.get('seller_name') || '', seller_contact: fd.get('seller_contact') || '',
        image: fd.get('image'), deposit_cents: deposit !== null && !Number.isNaN(deposit) && deposit > 0 ? Math.round(deposit * 100) : null,
        attrs: parseSpecs(fd.get('specs') || ''),
        options: product ? (product.options || []) : [],
        featured: fd.get('featured') === 'on', active: fd.get('active') === 'on',
      };
      btn.disabled = true;
      try {
        if (isEdit) await api.admin.updateProduct(product.id, payload);
        else await api.admin.createProduct(payload);
        closeModal();
        toast(isEdit ? 'Listing updated' : 'Listing created', 'success');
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
      <p class="modal-sub">This removes the listing from the storefront, search and carts. Past orders keep their item snapshots.</p>
      <div style="display:flex;gap:8px;justify-content:flex-end">
        <button class="btn btn-ghost btn-sm" type="button" data-modal-close>Cancel</button>
        <button class="btn btn-danger btn-sm" type="button" id="confirm-del-listing">${icon('trash', 14)} Delete listing</button>
      </div>`);
    document.getElementById('confirm-del-listing').addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      btn.textContent = 'Deleting…';
      try {
        await api.admin.deleteProduct(p.id);
        closeModal();
        toast('Listing deleted', 'success');
        await refreshDepartments();
        await reload();
      } catch (err) {
        closeModal();
        toast(err.message, 'error');
      }
    });
  };

  const listingsTab = async () => {
    await refreshDepartments();
    const { products } = await api.admin.products();
    const depts = state.departments;
    content.innerHTML = `
      <div class="admin-toolbar">
        <div class="left">
          <label class="select-wrap">Department
            <select id="listing-dept-filter" class="select">
              <option value="">All departments</option>
              ${depts.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join('')}
            </select>
          </label>
          <span class="muted" style="font-size:13px" id="listing-count">${products.length} listings</span>
        </div>
        <button class="btn btn-primary btn-sm" id="add-listing-btn" type="button">${icon('plus', 15)} Add listing</button>
      </div>
      <div class="table-wrap fade-up">
        <table class="data">
          <thead><tr><th>Listing</th><th>Department</th><th>Price</th><th>Stock</th><th>Status</th><th style="text-align:right">Actions</th></tr></thead>
          <tbody id="listings-body">
            ${products.map((p) => `<tr data-dept-id="${p.department.id}">
              <td><div class="cell-flex"><img class="thumb" src="${p.image}" alt=""><div><div class="cell-name">${esc(p.name)} ${p.featured ? '<span title="Featured listing" style="color:var(--gold)">★</span>' : ''}</div><div class="cell-sub">${esc(p.slug)}</div></div></div></td>
              <td style="white-space:nowrap"><span class="color-dot" style="background:${esc(p.department.accent)}"></span>${esc(p.department.name)}</td>
              <td><strong>${money(p.price_cents)}</strong>${p.compare_at_cents ? `<div class="cell-sub" style="text-decoration:line-through">${money(p.compare_at_cents)}</div>` : ''}</td>
              <td><span class="stock-tag ${p.stock === 0 ? 'out' : (p.stock <= (state.config.low_stock_threshold || 5) ? 'low' : '')}">${p.stock} in stock</span></td>
              <td>${p.active ? '<span class="status-chip" data-status="delivered">Active</span>' : '<span class="status-chip" data-status="placed">Hidden</span>'}</td>
              <td style="text-align:right;white-space:nowrap">
                <button class="icon-action" type="button" data-edit-listing="${p.id}" title="Edit listing">${icon('edit', 15)}</button>
                <button class="icon-action danger" type="button" data-delete-listing="${p.id}" title="Delete listing">${icon('trash', 15)}</button>
              </td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>`;

    const filter = document.getElementById('listing-dept-filter');
    filter.addEventListener('change', () => {
      const val = filter.value;
      let shown = 0;
      content.querySelectorAll('#listings-body tr').forEach((tr) => {
        const match = !val || tr.dataset.deptId === val;
        tr.style.display = match ? '' : 'none';
        if (match) shown += 1;
      });
      document.getElementById('listing-count').textContent = `${shown} shown of ${products.length}`;
    });

    document.getElementById('add-listing-btn').addEventListener('click', () => openProductModal(null));
    content.querySelectorAll('[data-edit-listing]').forEach((b) => {
      b.addEventListener('click', () => openProductModal(products.find((p) => String(p.id) === String(b.dataset.editListing))));
    });
    content.querySelectorAll('[data-delete-listing]').forEach((b) => {
      b.addEventListener('click', () => confirmDeleteListing(products.find((p) => String(p.id) === String(b.dataset.deleteListing))));
    });

    if (editId) {
      const target = products.find((p) => String(p.id) === String(editId));
      // clear the edit param so saving doesn't reopen the modal
      history.replaceState({}, '', '/admin?tab=listings');
      if (target) openProductModal(target);
    }
  };

  /* -------------------------------------------------------- ORDERS ---- */
  const ordersTab = async () => {
    const { orders } = await api.admin.orders();
    content.innerHTML = `
      <div class="admin-toolbar">
        <div class="left"><span class="muted" style="font-size:13.5px">${orders.length} orders · status changes update the customer's tracking timeline live</span></div>
      </div>
      <div class="table-wrap fade-up">
        <table class="data">
          <thead><tr><th>Tracking</th><th>Customer</th><th>Items</th><th>Total</th><th>Payment</th><th>Status</th><th>Placed</th></tr></thead>
          <tbody>
            ${orders.map((o) => {
              const idx = ORDER_STATUSES.indexOf(o.status);
              return `<tr>
                <td><span class="order-code">${esc(o.tracking_code)}</span>${o.promo_code ? `<div class="cell-sub">${esc(o.promo_code)}</div>` : ''}</td>
                <td><div class="cell-name">${esc(o.customer_name)}</div><div class="cell-sub">${esc(o.email)}</div></td>
                <td style="max-width:210px"><div class="cell-sub" style="font-size:12.5px;color:var(--ink-2)">${o.items.map((i) => `${esc(i.name)} ×${i.quantity}`).join(', ')}</div></td>
                <td><strong>${money(o.total_cents)}</strong></td>
                <td><div class="cell-sub">${esc(paymentShort(o.payment_method))}</div></td>
                <td>${statusChip(o.status)}
                  <div style="margin-top:6px">
                    <select class="select" data-order-status="${o.id}" data-current="${o.status}" aria-label="Update status for ${esc(o.tracking_code)}" style="padding:6px 10px;font-size:12.5px">
                      ${ORDER_STATUSES.map((st, i) => `<option value="${st}" ${st === o.status ? 'selected' : ''} ${i < idx ? 'disabled' : ''}>${STATUS_LABELS[st]}</option>`).join('')}
                    </select>
                  </div>
                </td>
                <td class="muted" style="white-space:nowrap">${fmtDate(o.created_at)}</td>
              </tr>`;
            }).join('')}
          </tbody>
        </table>
      </div>`;

    content.querySelectorAll('[data-order-status]').forEach((sel) => {
      sel.addEventListener('change', async () => {
        const id = Number(sel.dataset.orderStatus);
        const prev = sel.dataset.current;
        const val = sel.value;
        sel.disabled = true;
        try {
          const res = await api.admin.setOrderStatus(id, val);
          toast(`Order ${res.order.tracking_code} → ${STATUS_LABELS[val]}`, 'success');
          await reload();
        } catch (err) {
          toast(err.message, 'error');
          sel.value = prev;
          sel.disabled = false;
        }
      });
    });
  };

  /* ----------------------------------------------------- INQUIRIES ---- */
  const inquiriesTab = async () => {
    const { inquiries } = await api.admin.inquiries();
    openInquiries = inquiries.filter((i) => i.status === 'open').length;
    paintTabs();
    content.innerHTML = `
      <div class="admin-toolbar">
        <div class="left"><span class="muted" style="font-size:13.5px">${inquiries.length} inquiries · replies are saved to SQLite and appear in the buyer's account page</span></div>
      </div>
      <div class="inq-grid fade-up">
        ${inquiries.length ? inquiries.map((i) => `<div class="inq-card">
          <div class="inq-top">
            <div class="inq-prod">
              ${i.product_image ? `<img src="${i.product_image}" alt="">` : ''}
              <div>
                <div style="font-weight:700;font-size:14px">${i.product_slug ? `<a href="/item/${i.product_slug}" data-link target="_blank" style="color:inherit">${esc(i.product_name || 'Listing')}</a>` : esc(i.product_name || 'Listing removed')}</div>
                <div class="inq-buyer">${esc(i.department_name || '')}${i.seller_name ? ` · Seller: ${esc(i.seller_name)}` : ''}</div>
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
          <form class="inq-reply-form" data-reply-form="${i.id}">
            <textarea class="input" name="body" placeholder="Write a reply — visible to the buyer in My Seller Inquiries…" required></textarea>
            <button class="btn btn-primary btn-sm" type="submit">${icon('chat', 14)} Send reply</button>
          </form>
        </div>`).join('') : '<div class="empty"><h3>No inquiries yet</h3><p>Buyer messages from listing pages land here.</p></div>'}
      </div>`;

    content.querySelectorAll('[data-reply-form]').forEach((form) => {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const id = Number(form.dataset.replyForm);
        const ta = form.querySelector('textarea');
        const body = ta.value.trim();
        if (!body) return;
        const btn = form.querySelector('button');
        btn.disabled = true;
        btn.textContent = 'Sending…';
        try {
          await api.admin.replyInquiry(id, body);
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

  /* ------------------------------------------- VENDORS & SUBSCRIPTIONS ---- */
  const VENDOR_STATUS_LABELS = { active: 'Active', trial: 'Trial', past_due: 'Past due', suspended: 'Suspended' };
  const adminVendorStatus = (status) => `<span class="v-status" data-status="${esc(status)}">${esc(VENDOR_STATUS_LABELS[status] || status)}</span>`;

  const vendorsTab = async () => {
    const { vendors, summary } = await api.admin.vendors();
    content.innerHTML = `
      <div class="kpi-grid fade-up">
        <div class="kpi accent"><div class="label">Vendor stores</div><div class="value">${summary.total}</div><div class="sub">${summary.active} active · ${summary.suspended} suspended</div><span class="kpi-ic">${icon('home', 18)}</span></div>
        <div class="kpi"><div class="label">Subscription revenue (test)</div><div class="value">₦${Number(summary.revenue_ngn).toLocaleString('en-NG')}</div><div class="sub">$${Number(summary.revenue_usd).toLocaleString('en-US')} · ${summary.payments} monthly payments</div><span class="kpi-ic">${icon('card', 18)}</span></div>
        <div class="kpi"><div class="label">Plan mix</div><div class="value">${summary.pro}<span style="font-size:15px;font-weight:700;letter-spacing:0"> Pro</span> · ${summary.starter}<span style="font-size:15px;font-weight:700;letter-spacing:0"> Starter</span></div><div class="sub">${summary.orders_count} orders included vendor items</div><span class="kpi-ic">${icon('tag', 18)}</span></div>
      </div>
      <div class="admin-toolbar">
        <div class="left"><span class="muted" style="font-size:13.5px">${vendors.length} vendor stores · suspend/activate or override plans · monthly subscriptions are <strong>DEMO test payments only</strong></span></div>
        <span class="demo-pill" style="color:#b45309;background:#fff7ed;border-color:#fdba74"><span class="dot" style="background:#ea580c"></span> TEST MODE BILLING</span>
      </div>
      <div class="table-wrap fade-up">
        <table class="data" style="min-width:1020px">
          <thead><tr><th>Store</th><th>Owner</th><th>Plan</th><th>Status</th><th>Next billing</th><th>Listings</th><th>Sales (own items)</th><th>Paid (test)</th><th style="text-align:right">Actions</th></tr></thead>
          <tbody id="vendors-body">
            ${vendors.map((v) => `<tr data-vendor-row="${v.id}">
              <td><div class="cell-flex">
                  <span class="v-avatar sm" style="background:${esc(v.accent || '#2563eb')}">${esc((v.store_name || '?').slice(0, 1).toUpperCase())}</span>
                  <div><div class="cell-name"><a href="/store/${esc(v.slug)}" data-link target="_blank" style="color:inherit">${esc(v.store_name)}</a></div>
                  <div class="cell-sub">/store/${esc(v.slug)}</div></div>
                </div></td>
              <td><div class="cell-name">${esc(v.owner_name)}</div><div class="cell-sub">${esc(v.owner_email)}</div></td>
              <td><select class="select" data-vendor-plan="${v.id}" data-current="${esc(v.plan)}" aria-label="Plan for ${esc(v.store_name)}" style="padding:6px 10px;font-size:12.5px">
                  <option value="starter" ${v.plan === 'starter' ? 'selected' : ''}>Starter — ₦5,000/$4</option>
                  <option value="pro" ${v.plan === 'pro' ? 'selected' : ''}>Pro — ₦15,000/$12</option>
                </select>
                <div class="cell-sub">₦${Number(v.monthly_fee_ngn).toLocaleString('en-NG')} · $${v.monthly_fee_usd}/mo</div></td>
              <td>${adminVendorStatus(v.subscription_status)}${v.subscription_status === 'suspended' ? '<div class="cell-sub">Hidden from public</div>' : ''}</td>
              <td class="muted" style="white-space:nowrap">${esc(v.next_billing_date || '—')}</td>
              <td><strong>${v.active_product_count}</strong> active<div class="cell-sub">${v.product_count} total</div></td>
              <td><strong>${money(v.revenue_cents)}</strong><div class="cell-sub">${v.orders_count} order${v.orders_count === 1 ? '' : 's'}</div></td>
              <td><strong>₦${Number(v.paid_ngn).toLocaleString('en-NG')}</strong><div class="cell-sub">$${Number(v.paid_usd).toLocaleString('en-US')} · ${v.payments_count} payment${v.payments_count === 1 ? '' : 's'}</div></td>
              <td style="text-align:right;white-space:nowrap">
                ${v.subscription_status === 'suspended'
                  ? `<button class="btn btn-primary btn-xs" type="button" data-vendor-action="activate" data-vendor-id="${v.id}">${icon('check', 13)} Activate</button>`
                  : `<button class="btn btn-danger btn-xs" type="button" data-vendor-action="suspend" data-vendor-id="${v.id}">${icon('shield', 13)} Suspend</button>`}
              </td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>`;

    content.querySelectorAll('[data-vendor-action]').forEach((b) => {
      b.addEventListener('click', async () => {
        const id = Number(b.dataset.vendorId);
        const action = b.dataset.vendorAction;
        const v = vendors.find((x) => x.id === id);
        if (action === 'suspend' && !window.confirm(`Suspend “${v.store_name}”? Their storefront and listings are hidden from buyers until reactivated.`)) return;
        b.disabled = true;
        try {
          await api.admin.updateVendor(id, { action });
          toast(action === 'suspend' ? `“${v.store_name}” suspended — hidden from the marketplace` : `“${v.store_name}” activated`, 'success');
          await reload();
        } catch (err) {
          toast(err.message, 'error');
          b.disabled = false;
        }
      });
    });
    content.querySelectorAll('[data-vendor-plan]').forEach((sel) => {
      sel.addEventListener('change', async () => {
        const id = Number(sel.dataset.vendorPlan);
        const prev = sel.dataset.current;
        sel.disabled = true;
        try {
          const res = await api.admin.updateVendor(id, { plan: sel.value });
          toast(`${res.vendor.store_name} → ${res.vendor.plan_name} plan`, 'success');
          await reload();
        } catch (err) {
          toast(err.message, 'error');
          sel.disabled = false;
          sel.value = prev;
        }
      });
    });
  };

  // ---- initial load ----------------------------------------------------
  try {
    const stats = await api.admin.stats();
    openInquiries = stats.open_inquiries;
  } catch (e) { /* ignore */ }
  paintTabs();

  load = async () => {
    content.innerHTML = '<div class="spinner"></div>';
    try {
      if (tab === 'overview') await overviewTab();
      else if (tab === 'departments') await departmentsTab();
      else if (tab === 'listings') await listingsTab();
      else if (tab === 'orders') await ordersTab();
      else if (tab === 'vendors') await vendorsTab();
      else await inquiriesTab();
    } catch (e) {
      content.innerHTML = `<div class="form-error">${esc(e.message || 'Could not load this tab.')}</div>`;
    }
  };
  await load();
}
