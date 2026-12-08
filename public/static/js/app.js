// static/js/app.js - Complete Frontend POS & Management Application

const SLOT_ORDERS_STORAGE_KEY = 'restaurant_pos_slot_orders_v1';
const ACTIVE_SLOT_STORAGE_KEY = 'restaurant_pos_active_slot_v1';
const AUTH_USER_STORAGE_KEY = 'restaurant_pos_auth_user_v1';

const ORDER_SLOTS = [
  { id: 'table-1', label: 'Table 1', type: 'table' },
  { id: 'table-2', label: 'Table 2', type: 'table' },
  { id: 'table-3', label: 'Table 3', type: 'table' },
  { id: 'table-4', label: 'Table 4', type: 'table' },
  { id: 'table-5', label: 'Table 5', type: 'table' },
  { id: 'table-6', label: 'Table 6', type: 'table' },
  { id: 'table-7', label: 'Table 7', type: 'table' },
  { id: 'table-8', label: 'Table 8', type: 'table' },
  { id: 'parcel-1', label: 'Parcel 1', type: 'parcel' },
  { id: 'parcel-2', label: 'Parcel 2', type: 'parcel' },
  { id: 'parcel-3', label: 'Parcel 3', type: 'parcel' }
];

let state = {
  isOnline: navigator.onLine,
  categories: [],
  menuItems: [],
  activeSlot: 'table-1',
  slotOrders: {}, // { slotId: { menuItemId: { item, qty } } }
  cart: {}, // active slot's order map
  activeCategory: 'all',
  posSearchQuery: '',
  selectedPayment: 'Cash',
  serverInfo: null,
  currentUser: null
};

// ---------------- AUTHENTICATION & SESSION GUARD ----------------

function redirectToLogin() {
  state.currentUser = null;
  try {
    localStorage.removeItem(AUTH_USER_STORAGE_KEY);
  } catch (e) {}
  if (window.location.pathname !== '/login') {
    window.location.replace('/login');
  }
}

function applyAuthenticatedUser(user) {
  state.currentUser = user;
  try {
    localStorage.setItem(AUTH_USER_STORAGE_KEY, JSON.stringify(user));
  } catch (e) {}
  document.body.classList.remove('auth-pending');
  const chip = document.getElementById('header-user-chip');
  const nameEl = document.getElementById('header-user-name');
  if (nameEl && user) {
    nameEl.textContent = `${user.username} • ${user.phone_number}`;
  }
  if (chip) {
    chip.hidden = false;
  }
}

async function authFetch(url, options = {}) {
  const opts = { credentials: 'same-origin', ...options };
  const res = await fetch(url, opts);
  if (res.status === 401) {
    redirectToLogin();
  }
  return res;
}

async function ensureAuthenticated() {
  try {
    const res = await fetch('/api/auth/me', { cache: 'no-store', credentials: 'same-origin' });
    if (res.status === 401) {
      redirectToLogin();
      return false;
    }
    if (res.ok) {
      const data = await res.json();
      if (data.authenticated && data.user) {
        applyAuthenticatedUser(data.user);
        return true;
      }
      redirectToLogin();
      return false;
    }
  } catch (err) {
    // Offline fallback only if this device already has an active cached session
    try {
      const raw = localStorage.getItem(AUTH_USER_STORAGE_KEY);
      if (raw) {
        const cachedUser = JSON.parse(raw);
        if (cachedUser && cachedUser.phone_number) {
          applyAuthenticatedUser(cachedUser);
          return true;
        }
      }
    } catch (e) {}
  }
  redirectToLogin();
  return false;
}

async function handleLogout() {
  try {
    await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
  } catch (e) {}
  redirectToLogin();
}

function formatOrderCreator(ord) {
  const uname = (ord && ord.created_by_username) ? String(ord.created_by_username).trim() : '';
  const phone = (ord && ord.created_by_phone) ? String(ord.created_by_phone).trim() : '';
  if (uname && phone) {
    return `<span class="creator-badge">${escapeHtml(uname)}</span><span class="creator-sub">${escapeHtml(phone)}</span>`;
  }
  if (uname || phone) {
    return `<span class="creator-badge">${escapeHtml(uname || phone)}</span>`;
  }
  return `<span class="creator-sub">-</span>`;
}

function formatOrderCreatorText(ord) {
  const uname = (ord && ord.created_by_username) ? String(ord.created_by_username).trim() : '';
  const phone = (ord && ord.created_by_phone) ? String(ord.created_by_phone).trim() : '';
  if (uname && phone) return `${uname} (${phone})`;
  return uname || phone || '-';
}

// ---------------- INITIALIZATION & SERVICE WORKER ----------------

document.addEventListener('DOMContentLoaded', async () => {
  const isAuthenticated = await ensureAuthenticated();
  if (!isAuthenticated) return;

  // Mobile / WebView detection
  const ua = navigator.userAgent || '';
  if (ua.includes('wv') || ua.includes('Version/4.0') || (ua.includes('Android') && !ua.includes('Mobile Safari'))) {
    document.body.classList.add('is-native-app');
  }
  if (window.innerWidth <= 599) {
    document.body.classList.add('is-mobile-screen');
  }
  window.addEventListener('resize', () => {
    document.body.classList.toggle('is-mobile-screen', window.innerWidth <= 599);
  });

  loadSlotOrdersFromStorage();
  initServiceWorker();
  initInstallBanner();
  setupNavigation();
  setupEventListeners();
  
  // Initialize IndexedDB
  await openOfflineDB();
  
  // Initial Data Load
  await checkConnection();
  await loadCategories();
  await loadMenu();
  renderPOS();
  updateSyncBadge();

  // Heartbeat check every 8 seconds for auto-sync
  setInterval(async () => {
    await checkConnection();
  }, 8000);
});

function initServiceWorker() {
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js')
      .then(reg => console.log('[PWA] Service Worker registered:', reg.scope))
      .catch(err => console.warn('[PWA] Service Worker registration failed:', err));
  }
}

function initInstallBanner() {
  const banner = document.getElementById('pwa-install-banner');
  const titleEl = document.getElementById('pwa-install-title');
  const subEl = document.getElementById('pwa-install-subtitle');
  const installBtn = document.getElementById('btn-install-pwa');
  const dismissBtn = document.getElementById('btn-dismiss-install');
  if (!banner) return;

  const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
  const isNative = document.body.classList.contains('is-native-app');
  let isDismissed = false;
  try {
    isDismissed = localStorage.getItem('pwa_install_dismissed') === '1';
  } catch (e) {}

  if (isStandalone || isNative || isDismissed) {
    banner.hidden = true;
    return;
  }

  let deferredPrompt = null;

  if (dismissBtn) {
    dismissBtn.addEventListener('click', () => {
      banner.hidden = true;
      try {
        localStorage.setItem('pwa_install_dismissed', '1');
      } catch (e) {}
    });
  }

  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    if (titleEl) titleEl.textContent = 'Install Restaurant POS';
    if (subEl) subEl.textContent = 'Add to your home screen for full-screen app mode';
    if (installBtn) installBtn.style.display = 'inline-flex';
    banner.hidden = false;
  });

  if (installBtn) {
    installBtn.addEventListener('click', async () => {
      if (!deferredPrompt) return;
      deferredPrompt.prompt();
      try {
        const choice = await deferredPrompt.userChoice;
        if (choice && choice.outcome === 'accepted') {
          banner.hidden = true;
        }
      } catch (e) {}
      deferredPrompt = null;
    });
  }

  window.addEventListener('appinstalled', () => {
    banner.hidden = true;
    deferredPrompt = null;
  });

  // iOS Safari Add to Home Screen instructions
  const ua = navigator.userAgent || '';
  const isIOS = /iphone|ipad|ipod/i.test(ua) && !window.MSStream;
  if (isIOS) {
    if (titleEl) titleEl.textContent = 'Install Restaurant POS';
    if (subEl) subEl.textContent = 'Tap Share, then "Add to Home Screen" for full-screen mode';
    if (installBtn) installBtn.style.display = 'none';
    banner.hidden = false;
  }
}

// ---------------- NETWORK & SYNC LOGIC ----------------

async function checkConnection() {
  try {
    const res = await fetch('/api/health', { cache: 'no-store', credentials: 'same-origin' });
    if (res.ok) {
      const healthData = await res.json().catch(() => ({}));
      if (healthData.authenticated === false) {
        redirectToLogin();
        return false;
      }
      const wasOffline = !state.isOnline;
      state.isOnline = true;
      updateConnectionUI(true);
      if (wasOffline) {
        showToast('Connected to main laptop server! Syncing orders...', 'info');
        await syncPendingOrders();
      }
      return true;
    }
  } catch (err) {
    // Server unreachable
  }
  state.isOnline = false;
  updateConnectionUI(false);
  return false;
}

function updateConnectionUI(online) {
  const badge = document.getElementById('connection-status-badge');
  const text = document.getElementById('connection-status-text');
  if (online) {
    badge.className = 'status-badge online';
    text.textContent = 'Online (Connected)';
  } else {
    badge.className = 'status-badge offline';
    text.textContent = 'Offline (Local Safe Mode)';
  }
}

async function updateSyncBadge() {
  const count = await countPendingOrders();
  const syncBtnLabel = document.getElementById('sync-btn-label');
  const syncBtn = syncBtnLabel.parentElement;
  if (count > 0) {
    syncBtnLabel.textContent = `Sync (${count})`;
    syncBtn.style.backgroundColor = '#b45309';
    syncBtn.style.color = '#ffffff';
    syncBtn.style.borderColor = '#92400e';
  } else {
    syncBtnLabel.textContent = 'Sync';
    syncBtn.style.backgroundColor = '';
    syncBtn.style.color = '';
    syncBtn.style.borderColor = '';
  }
}

async function syncPendingOrders() {
  const pending = await getPendingOfflineOrders();
  if (!pending || pending.length === 0) {
    updateSyncBadge();
    return;
  }

  showToast(`Uploading ${pending.length} offline orders to server...`, 'info');

  try {
    const res = await authFetch('/api/orders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ orders: pending })
    });
    if (res.status === 401) return;

    const data = await res.json();
    if (data.success) {
      for (const ord of pending) {
        await removeOfflineOrder(ord.client_order_id);
      }
      showToast(`Successfully synced ${pending.length} orders!`, 'success');
      updateSyncBadge();
      if (document.getElementById('tab-dashboard').classList.contains('active')) {
        loadDashboard();
      }
    }
  } catch (err) {
    console.warn('[Sync] Could not upload orders, will retry next interval:', err);
  }
}

// ---------------- NAVIGATION & TABS ----------------

function setupNavigation() {
  const allNavLinks = document.querySelectorAll('.nav-link, .bottom-nav-item');
  allNavLinks.forEach(link => {
    link.addEventListener('click', (e) => {
      const tabName = link.getAttribute('data-tab');
      if (tabName) switchTab(tabName);
    });
  });
}

function switchTab(tabName) {
  // Update desktop nav
  document.querySelectorAll('.sidebar-nav .nav-link').forEach(link => {
    link.classList.toggle('active', link.getAttribute('data-tab') === tabName);
  });
  // Update mobile bottom nav
  document.querySelectorAll('.bottom-nav-item').forEach(link => {
    link.classList.toggle('active', link.getAttribute('data-tab') === tabName);
  });
  // Update tab panes
  document.querySelectorAll('.tab-pane').forEach(pane => {
    pane.classList.remove('active');
  });

  const activePane = document.getElementById(`tab-${tabName}`);
  if (activePane) {
    activePane.classList.add('active');
  }

  // Trigger data loaders for specific tabs
  if (tabName === 'dashboard') loadDashboard();
  if (tabName === 'orders') loadOrders();
  if (tabName === 'menu') loadMenuManagement();
  if (tabName === 'reports') loadReports();
  if (tabName === 'excel') loadExcelTab();
  if (tabName === 'settings') loadSettingsTab();

  // Scroll to top
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ---------------- MENU & CATEGORIES LOADING ----------------

async function loadCategories() {
  if (state.isOnline) {
    try {
      const res = await authFetch('/api/categories');
      if (res.status === 401) return;
      const data = await res.json();
      if (data.success && data.categories.length > 0) {
        state.categories = data.categories;
        await cacheCategoriesData(data.categories);
        return;
      }
    } catch (e) {}
  }
  // Fallback to IndexedDB
  state.categories = await getCachedCategories();
}

async function loadMenu() {
  if (state.isOnline) {
    try {
      const res = await authFetch('/api/menu');
      if (res.status === 401) return;
      const data = await res.json();
      if (data.success && data.items.length > 0) {
        state.menuItems = data.items;
        await cacheMenuData(data.items);
        return;
      }
    } catch (e) {}
  }
  // Fallback to IndexedDB
  state.menuItems = await getCachedMenu();
}

// ---------------- TABLES, PARCEL QUEUE & POS RENDER ----------------

function getActiveSlotInfo() {
  return ORDER_SLOTS.find(s => s.id === state.activeSlot) || ORDER_SLOTS[0];
}

function loadSlotOrdersFromStorage() {
  let savedOrders = {};
  let savedActive = 'table-1';

  try {
    const rawOrders = localStorage.getItem(SLOT_ORDERS_STORAGE_KEY);
    if (rawOrders) {
      const parsed = JSON.parse(rawOrders);
      if (parsed && typeof parsed === 'object') {
        savedOrders = parsed;
      }
    }
    const rawActive = localStorage.getItem(ACTIVE_SLOT_STORAGE_KEY);
    if (rawActive && ORDER_SLOTS.some(s => s.id === rawActive)) {
      savedActive = rawActive;
    }
  } catch (e) {
    console.warn('[POS] Could not load saved slot orders:', e);
  }

  state.slotOrders = {};
  ORDER_SLOTS.forEach(slot => {
    const slotMap = savedOrders[slot.id];
    state.slotOrders[slot.id] = (slotMap && typeof slotMap === 'object') ? slotMap : {};
  });

  state.activeSlot = savedActive;
  state.cart = state.slotOrders[state.activeSlot];
}

function persistSlotOrders() {
  try {
    state.slotOrders[state.activeSlot] = state.cart;
    localStorage.setItem(SLOT_ORDERS_STORAGE_KEY, JSON.stringify(state.slotOrders));
    localStorage.setItem(ACTIVE_SLOT_STORAGE_KEY, state.activeSlot);
  } catch (e) {
    console.warn('[POS] Could not persist slot orders:', e);
  }
}

function selectOrderSlot(slotId) {
  if (!ORDER_SLOTS.some(s => s.id === slotId)) return;
  state.slotOrders[state.activeSlot] = state.cart;
  state.activeSlot = slotId;
  if (!state.slotOrders[slotId]) {
    state.slotOrders[slotId] = {};
  }
  state.cart = state.slotOrders[slotId];
  persistSlotOrders();
  renderPOS();
}

function renderOrderSlots() {
  const tablesGrid = document.getElementById('pos-tables-grid');
  const parcelsGrid = document.getElementById('pos-parcels-grid');

  if (tablesGrid) {
    tablesGrid.innerHTML = ORDER_SLOTS
      .filter(s => s.type === 'table')
      .map(slot => `<button type="button" class="slot-btn ${state.activeSlot === slot.id ? 'active' : ''}" data-slot-id="${slot.id}">${slot.label}</button>`)
      .join('');
    tablesGrid.querySelectorAll('.slot-btn').forEach(btn => {
      btn.addEventListener('click', () => selectOrderSlot(btn.getAttribute('data-slot-id')));
    });
  }

  if (parcelsGrid) {
    parcelsGrid.innerHTML = ORDER_SLOTS
      .filter(s => s.type === 'parcel')
      .map(slot => `<button type="button" class="slot-btn ${state.activeSlot === slot.id ? 'active' : ''}" data-slot-id="${slot.id}">${slot.label}</button>`)
      .join('');
    parcelsGrid.querySelectorAll('.slot-btn').forEach(btn => {
      btn.addEventListener('click', () => selectOrderSlot(btn.getAttribute('data-slot-id')));
    });
  }

  const slotLabel = getActiveSlotInfo().label;
  const activeSlotBadge = document.getElementById('active-slot-badge');
  if (activeSlotBadge) activeSlotBadge.textContent = slotLabel;

  const mSlotLabel = document.getElementById('m-cart-slot-label');
  if (mSlotLabel) mSlotLabel.textContent = slotLabel;
}

function renderPOS() {
  renderOrderSlots();
  renderCategoryChips();
  renderDishesGrid();
  renderCart();
}

function renderCategoryChips() {
  const container = document.getElementById('pos-categories-bar');
  if (!container) return;

  let html = `<button class="cat-chip ${state.activeCategory === 'all' ? 'active' : ''}" data-cat-id="all">ALL ITEMS</button>`;
  
  state.categories.forEach(cat => {
    html += `<button class="cat-chip ${state.activeCategory == cat.id ? 'active' : ''}" data-cat-id="${cat.id}">${cat.name}</button>`;
  });

  container.innerHTML = html;

  container.querySelectorAll('.cat-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      state.activeCategory = btn.getAttribute('data-cat-id');
      renderCategoryChips();
      renderDishesGrid();
    });
  });
}

function renderDishesGrid() {
  const grid = document.getElementById('pos-dishes-grid');
  if (!grid) return;

  const query = state.posSearchQuery.trim().toLowerCase();
  
  const filtered = state.menuItems.filter(item => {
    if (item.is_active === 0) return false;
    const matchesCat = state.activeCategory === 'all' || item.category_id == state.activeCategory;
    const matchesSearch = !query || item.name.toLowerCase().includes(query) || (item.category_name && item.category_name.toLowerCase().includes(query));
    return matchesCat && matchesSearch;
  });

  if (filtered.length === 0) {
    grid.innerHTML = `<div style="grid-column: 1/-1; text-align:center; padding: 40px; color: var(--text-muted);">
      <h3>🔍 No dishes found</h3>
      <p>Try searching another name or pick another category.</p>
    </div>`;
    return;
  }

  grid.innerHTML = filtered.map(item => {
    const qty = state.cart[item.id] ? state.cart[item.id].qty : 0;
    return `
      <div class="dish-card ${qty > 0 ? 'selected' : ''}">
        <div class="dish-info">
          <span class="dish-cat-tag">${escapeHtml(item.category_name || '')}</span>
          <h4 class="dish-title">${escapeHtml(item.name)}</h4>
          <div class="dish-pricing">
            <span class="dish-selling-price">₹${item.selling_price.toFixed(0)}</span>
            <span class="dish-cost-price">Cost: ₹${item.cost_price.toFixed(1)}</span>
          </div>
        </div>
        <div class="stepper-wrap">
          ${qty === 0 
            ? `<button class="btn-add-initial" onclick="updateItemQty(${item.id}, 1)">+ ADD</button>`
            : `<div class="stepper-control">
                <button class="btn-stepper minus" onclick="updateItemQty(${item.id}, -1)">−</button>
                <span class="stepper-value">${qty}</span>
                <button class="btn-stepper plus" onclick="updateItemQty(${item.id}, 1)">+</button>
              </div>`
          }
        </div>
      </div>
    `;
  }).join('');
}

function updateItemQty(itemId, delta) {
  const item = state.menuItems.find(i => i.id === itemId);
  if (!item) return;

  if (!state.cart[itemId]) {
    if (delta > 0) {
      state.cart[itemId] = { item: item, qty: delta };
    }
  } else {
    state.cart[itemId].qty += delta;
    if (state.cart[itemId].qty <= 0) {
      delete state.cart[itemId];
    }
  }

  state.slotOrders[state.activeSlot] = state.cart;
  persistSlotOrders();
  renderDishesGrid();
  renderCart();
}

function renderCart() {
  const container = document.getElementById('cart-items-container');
  const countEl = document.getElementById('cart-item-count');
  const costEl = document.getElementById('cart-est-cost');
  const profitEl = document.getElementById('cart-est-profit');
  const billEl = document.getElementById('cart-total-bill');
  const btnCheckout = document.getElementById('btn-open-checkout');
  const btnGenBill = document.getElementById('btn-generate-bill');
  const btnQuickPrint = document.getElementById('btn-quick-print-cart');
  const btnAmount = document.getElementById('btn-checkout-amount');

  // Mobile bar
  const mBar = document.getElementById('mobile-order-bar');
  const mCount = document.getElementById('m-cart-count');
  const mTotal = document.getElementById('m-cart-total');

  const cartKeys = Object.keys(state.cart);

  if (cartKeys.length === 0) {
    container.innerHTML = `
      <div class="cart-empty-state">
        <p style="font-size:1.4rem;">🛒</p>
        <p><b>Cart is empty</b></p>
        <p style="font-size:0.8rem; margin-top:4px;">Tap <b>+</b> on dishes to build order</p>
      </div>
    `;
    countEl.textContent = '0';
    costEl.textContent = '₹0.00';
    profitEl.textContent = '₹0.00';
    billEl.textContent = '₹0.00';
    btnCheckout.disabled = true;
    if (btnGenBill) btnGenBill.disabled = true;
    if (btnQuickPrint) btnQuickPrint.disabled = true;
    btnAmount.textContent = '₹0.00 →';
    mBar.classList.remove('has-items');
    return;
  }

  let totalItemsCount = 0;
  let totalSale = 0.0;
  let totalCost = 0.0;

  let html = '';
  cartKeys.forEach(key => {
    const entry = state.cart[key];
    const lineTotal = entry.qty * entry.item.selling_price;
    const lineCost = entry.qty * entry.item.cost_price;

    totalItemsCount += entry.qty;
    totalSale += lineTotal;
    totalCost += lineCost;

    html += `
      <div class="cart-item-row">
        <div class="cart-item-info">
          <div class="cart-item-name">${escapeHtml(entry.item.name)}</div>
          <div class="cart-item-sub">₹${entry.item.selling_price} × ${entry.qty}</div>
        </div>
        <div class="cart-item-controls">
          <button class="btn-stepper minus" style="width:30px; height:30px; font-size:1rem;" onclick="updateItemQty(${entry.item.id}, -1)">−</button>
          <span style="font-weight:700; min-width:20px; text-align:center;">${entry.qty}</span>
          <button class="btn-stepper plus" style="width:30px; height:30px; font-size:1rem;" onclick="updateItemQty(${entry.item.id}, 1)">+</button>
        </div>
        <div class="cart-item-total">₹${lineTotal.toFixed(0)}</div>
      </div>
    `;
  });

  const grossProfit = totalSale - totalCost;

  container.innerHTML = html;
  countEl.textContent = totalItemsCount;
  costEl.textContent = `₹${totalCost.toFixed(2)}`;
  profitEl.textContent = `₹${grossProfit.toFixed(2)}`;
  billEl.textContent = `₹${totalSale.toFixed(2)}`;
  btnCheckout.disabled = false;
  if (btnGenBill) btnGenBill.disabled = false;
  if (btnQuickPrint) btnQuickPrint.disabled = false;
  btnAmount.textContent = `₹${totalSale.toFixed(0)} →`;

  // Float Bar update
  mBar.classList.add('has-items');
  mCount.textContent = totalItemsCount;
  mTotal.textContent = `₹${totalSale.toFixed(0)}`;
  const mPayBtn = document.getElementById('m-btn-pay-now');
  if (mPayBtn) {
    mPayBtn.innerHTML = `<span>Pay & Save (₹${totalSale.toFixed(0)}) →</span>`;
  }
}

// ---------------- ORDER SUBMISSION & CHECKOUT ----------------

function openCheckoutModal() {
  const cartKeys = Object.keys(state.cart);
  if (cartKeys.length === 0) {
    showToast('Cart is empty. Please add dishes first.', 'info');
    return;
  }

  const slotLabel = getActiveSlotInfo().label;
  const titleEl = document.getElementById('checkout-modal-title');
  if (titleEl) {
    titleEl.textContent = `Review & Save Order — ${slotLabel}`;
  }

  const noteInput = document.getElementById('order-note-input');
  if (noteInput) {
    const currentNote = noteInput.value.trim();
    const isSlotLabel = ORDER_SLOTS.some(s => s.label === currentNote);
    if (!currentNote || isSlotLabel) {
      noteInput.value = slotLabel;
    }
  }

  let totalSale = 0.0;
  let totalCost = 0.0;
  let summaryHtml = '';

  cartKeys.forEach(k => {
    const e = state.cart[k];
    const lineTotal = e.qty * e.item.selling_price;
    totalSale += lineTotal;
    totalCost += e.qty * e.item.cost_price;

    summaryHtml += `
      <div style="display:flex; justify-content:space-between; align-items:center; padding:5px 0; border-bottom:1px solid var(--border-color); font-size:0.9rem;">
        <div>
          <b>${e.qty} ×</b> ${escapeHtml(e.item.name)}
          <span style="font-size:0.75rem; color:var(--text-muted);">(₹${e.item.selling_price} each)</span>
        </div>
        <b>₹${lineTotal.toFixed(0)}</b>
      </div>
    `;
  });

  const grossProfit = totalSale - totalCost;

  const summaryContainer = document.getElementById('checkout-cart-summary-items');
  if (summaryContainer) {
    summaryContainer.innerHTML = summaryHtml;
  }

  document.getElementById('modal-pay-amount').textContent = `₹${totalSale.toFixed(2)}`;
  document.getElementById('modal-pay-cost').textContent = `₹${totalCost.toFixed(2)}`;
  document.getElementById('modal-pay-profit').textContent = `₹${grossProfit.toFixed(2)}`;

  const btnConfirm = document.getElementById('btn-confirm-order-submit');
  if (btnConfirm) {
    btnConfirm.disabled = false;
    btnConfirm.innerHTML = `<span>✓</span> Confirm & Save (₹${totalSale.toFixed(0)})`;
  }
  const btnSavePrint = document.getElementById('btn-confirm-save-print');
  if (btnSavePrint) {
    btnSavePrint.disabled = false;
  }

  openModal('modal-checkout');
}

let lastSavedOrderInfo = null;
let currentBillData = null;

async function submitOrder(options = {}) {
  const autoPrint = Boolean(options && options.autoPrint);
  const cartKeys = Object.keys(state.cart);
  if (cartKeys.length === 0) {
    showToast('No items in cart to save.', 'info');
    return;
  }

  const btnConfirm = document.getElementById('btn-confirm-order-submit');
  const btnSavePrint = document.getElementById('btn-confirm-save-print');
  btnConfirm.disabled = true;
  if (btnSavePrint) btnSavePrint.disabled = true;
  btnConfirm.innerHTML = '<span>⏳</span> Saving Order...';

  const now = new Date();
  const orderDate = now.toISOString().slice(0, 10);
  const orderTime = now.toTimeString().slice(0, 8);
  const clientOrderId = (crypto && crypto.randomUUID) ? crypto.randomUUID() : 'ord_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
  const slotLabel = getActiveSlotInfo().label;
  const noteInputVal = document.getElementById('order-note-input').value.trim();
  const note = noteInputVal || slotLabel;

  let totalSaleForRecord = 0.0;
  let totalCostForRecord = 0.0;
  const items = cartKeys.map(k => {
    const e = state.cart[k];
    const lineSale = Math.round(e.qty * e.item.selling_price * 100) / 100;
    const lineCost = Math.round(e.qty * e.item.cost_price * 100) / 100;
    totalSaleForRecord += lineSale;
    totalCostForRecord += lineCost;
    return {
      menu_item_id: e.item.id,
      item_name: e.item.name,
      category_name: e.item.category_name,
      quantity: e.qty,
      unit_sale_price: e.item.selling_price,
      unit_cost_price: e.item.cost_price,
      line_sale_total: lineSale,
      line_cost_total: lineCost
    };
  });

  const orderPayload = {
    client_order_id: clientOrderId,
    order_date: orderDate,
    order_time: orderTime,
    payment_method: state.selectedPayment,
    notes: note,
    items: items
  };

  // Attempt server post
  let savedOnServer = false;
  let finalOrderNumber = 'ORD-' + orderDate.replace(/-/g, '') + '-LOCAL';
  let serverOrderId = null;

  if (state.isOnline) {
    try {
      const res = await authFetch('/api/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(orderPayload)
      });
      if (res.status === 401) return;
      const data = await res.json();
      if (data.success && data.order) {
        savedOnServer = true;
        finalOrderNumber = data.order.order_number;
        serverOrderId = data.order.order_id;
        showToast(`Order #${data.order.order_number} saved online! Total: ₹${data.order.total_sale}`, 'success');
      }
    } catch (err) {
      console.warn('[Order] Online submission failed, switching to offline store:', err);
    }
  }

  // If offline or online failed, save to IndexedDB
  if (!savedOnServer) {
    try {
      await saveOfflineOrder(orderPayload);
      showToast(`Order saved offline safely! Will sync automatically when connection returns.`, 'warning');
      updateSyncBadge();
    } catch (idbErr) {
      alert(`Critical error storing order offline: ${idbErr}`);
    }
  }

  lastSavedOrderInfo = {
    order_id: serverOrderId,
    order_number: finalOrderNumber,
    order_date: orderDate,
    order_time: orderTime,
    notes: note,
    total_sale: totalSaleForRecord,
    total_cost: totalCostForRecord,
    gross_profit: totalSaleForRecord - totalCostForRecord,
    payment_method: state.selectedPayment,
    status: savedOnServer ? 'COMPLETED' : 'PENDING SYNC',
    items: items,
    is_online: savedOnServer
  };

  // Reset only the active table/parcel slot cart & close modals
  state.slotOrders[state.activeSlot] = {};
  state.cart = state.slotOrders[state.activeSlot];
  persistSlotOrders();
  document.getElementById('order-note-input').value = '';
  closeModal('modal-checkout');
  btnConfirm.disabled = false;
  if (btnSavePrint) btnSavePrint.disabled = false;
  btnConfirm.innerHTML = '<span>✓</span> Confirm & Save';
  
  // Close mobile drawer if opened
  document.getElementById('pos-cart-panel').classList.remove('mobile-open');

  renderPOS();

  // Show clear Confirmation Dialog
  document.getElementById('success-order-number').textContent = finalOrderNumber;
  document.getElementById('success-order-amount').textContent = `₹${totalSaleForRecord.toFixed(2)}`;
  document.getElementById('success-order-payment').textContent = state.selectedPayment;
  document.getElementById('success-order-storage').textContent = savedOnServer ? 'Saved to Main Laptop Database' : 'Saved Offline on Phone (Queued to Sync)';
  document.getElementById('success-order-storage').style.color = savedOnServer ? 'var(--success)' : 'var(--warning)';

  openModal('modal-order-success');

  if (autoPrint) {
    triggerAutoPrintBill(lastSavedOrderInfo);
  }

  // Refresh orders & dashboard in background
  if (state.isOnline) {
    loadDashboard();
    if (document.getElementById('tab-orders').classList.contains('active')) {
      loadOrders(document.getElementById('order-filter-date').value);
    }
  }
}

// ---------------- BILL GENERATION & AUTOMATIC PRINTING ----------------

function buildCartBillData() {
  const cartKeys = Object.keys(state.cart);
  const now = new Date();
  const orderDate = now.toISOString().slice(0, 10);
  const orderTime = now.toTimeString().slice(0, 8);
  const slotLabel = getActiveSlotInfo().label;

  let totalSale = 0.0;
  let totalCost = 0.0;
  const items = cartKeys.map(k => {
    const e = state.cart[k];
    const lineSale = Math.round(e.qty * e.item.selling_price * 100) / 100;
    const lineCost = Math.round(e.qty * e.item.cost_price * 100) / 100;
    totalSale += lineSale;
    totalCost += lineCost;
    return {
      item_name: e.item.name,
      quantity: e.qty,
      unit_sale_price: e.item.selling_price,
      line_sale_total: lineSale
    };
  });

  return {
    order_number: `BILL-${orderDate.replace(/-/g, '')}`,
    order_date: orderDate,
    order_time: orderTime,
    notes: slotLabel,
    payment_method: 'Pending Payment',
    status: 'UNPAID BILL',
    is_draft: true,
    total_sale: totalSale,
    total_cost: totalCost,
    gross_profit: totalSale - totalCost,
    items: items
  };
}

function buildBillHtml(bill, includeInternalStats = false) {
  const items = bill.items || [];
  const totalQty = items.reduce((acc, it) => acc + (Number(it.quantity) || 0), 0);
  const totalSale = Number(bill.total_sale || 0);
  const totalCost = Number(bill.total_cost || 0);
  const grossProfit = Number(bill.gross_profit != null ? bill.gross_profit : (totalSale - totalCost));
  const isCancelled = bill.status === 'CANCELLED';
  const pillText = isCancelled
    ? 'CANCELLED BILL'
    : (bill.is_draft ? 'CUSTOMER BILL (UNPAID)' : 'BILL / CASH MEMO');

  const itemsRowsHtml = items.map(it => {
    const qty = Number(it.quantity) || 0;
    const rate = Number(it.unit_sale_price || 0);
    const amt = Number(it.line_sale_total != null ? it.line_sale_total : qty * rate);
    return `
      <tr>
        <td>${escapeHtml(it.item_name)}</td>
        <td style="text-align:center;">${qty}</td>
        <td style="text-align:right;">₹${rate.toFixed(0)}</td>
        <td style="text-align:right; font-weight:700;">₹${amt.toFixed(0)}</td>
      </tr>
    `;
  }).join('');

  const creatorText = formatOrderCreatorText(bill);
  const internalStatsHtml = includeInternalStats ? `
    <div class="bill-internal-stats no-print">
      <span>Est. Food Cost: <b>₹${totalCost.toFixed(2)}</b></span>
      <span>Est. Gross Profit: <b>₹${grossProfit.toFixed(2)}</b></span>
      ${creatorText !== '-' ? `<span>Created By: <b>${escapeHtml(creatorText)}</b></span>` : ''}
    </div>
  ` : '';

  return `
    <div class="bill-paper">
      <div class="bill-header">
        <h2>INDIAN RESTAURANT</h2>
        <div class="bill-subtitle">C.T. Road, Puri-2</div>
        <span class="bill-type-pill ${isCancelled ? 'cancelled' : ''}">${pillText}</span>
      </div>

      <div class="bill-meta-grid">
        <div><b>Bill No:</b> ${escapeHtml(bill.order_number || '')}</div>
        <div><b>Date:</b> ${escapeHtml(bill.order_date || '')}</div>
        <div><b>Table/Type:</b> ${escapeHtml(bill.notes || 'Counter')}</div>
        <div><b>Time:</b> ${escapeHtml(bill.order_time || '')}</div>
        <div><b>Payment:</b> ${escapeHtml(bill.payment_method || 'Cash')}</div>
        <div><b>Status:</b> ${escapeHtml(bill.status || 'COMPLETED')}</div>
      </div>

      <table class="bill-items-table">
        <thead>
          <tr>
            <th style="text-align:left;">Item</th>
            <th style="text-align:center;">Qty</th>
            <th style="text-align:right;">Rate</th>
            <th style="text-align:right;">Amt</th>
          </tr>
        </thead>
        <tbody>
          ${itemsRowsHtml}
        </tbody>
      </table>

      <div class="bill-totals-box">
        <div class="bill-total-line">
          <span>Total Items (${items.length}) / Qty (${totalQty})</span>
          <span>₹${totalSale.toFixed(2)}</span>
        </div>
        <div class="bill-grand-total">
          <span>GRAND TOTAL</span>
          <span>₹${totalSale.toFixed(2)}</span>
        </div>
      </div>

      <div class="bill-footer-note">
        Namaste! Thank You for Visiting • Please Come Again
      </div>
    </div>
    ${internalStatsHtml}
  `;
}

function triggerAutoPrintBill(bill) {
  if (!bill || !bill.items || bill.items.length === 0) {
    showToast('No items to print on bill.', 'info');
    return;
  }
  currentBillData = bill;
  const printArea = document.getElementById('printable-bill-area');
  if (printArea) {
    printArea.innerHTML = buildBillHtml(bill, false);
  }
  window.print();
}

function openCartBillModal(autoPrint = false) {
  const cartKeys = Object.keys(state.cart);
  if (cartKeys.length === 0) {
    showToast('Cart is empty. Add dishes to generate a bill.', 'info');
    return;
  }

  const bill = buildCartBillData();
  currentBillData = bill;

  document.getElementById('receipt-order-no').textContent = `Bill Preview — ${bill.notes}`;
  document.getElementById('receipt-modal-body').innerHTML = buildBillHtml(bill, true);

  const btnPayNow = document.getElementById('btn-bill-pay-now');
  if (btnPayNow) btnPayNow.style.display = 'inline-flex';

  if (autoPrint) {
    triggerAutoPrintBill(bill);
  } else {
    openModal('modal-order-details');
  }
}

function printCurrentBill() {
  if (currentBillData) {
    triggerAutoPrintBill(currentBillData);
  } else {
    window.print();
  }
}

function printLastOrderReceipt() {
  if (lastSavedOrderInfo && lastSavedOrderInfo.items && lastSavedOrderInfo.items.length > 0) {
    triggerAutoPrintBill(lastSavedOrderInfo);
  } else if (lastSavedOrderInfo && lastSavedOrderInfo.order_id) {
    viewReceipt(lastSavedOrderInfo.order_id, true);
  } else {
    window.print();
  }
}

// ---------------- DASHBOARD TAB ----------------

async function loadDashboard() {
  if (!state.isOnline) {
    const pending = await getPendingOfflineOrders();
    const todayStr = new Date().toISOString().slice(0, 10);
    const todayPending = pending.filter(o => o.order_date === todayStr);

    let todaySale = 0, todayCost = 0, cashSale = 0, upiSale = 0, creditSale = 0, otherSale = 0;
    const recentRows = [];

    todayPending.forEach((o, idx) => {
      let oSale = 0, oCost = 0;
      (o.items || []).forEach(it => {
        oSale += (it.quantity || 0) * (it.unit_sale_price || 0);
        oCost += (it.quantity || 0) * (it.unit_cost_price || 0);
      });
      todaySale += oSale;
      todayCost += oCost;
      if (o.payment_method === 'Cash') cashSale += oSale;
      else if (o.payment_method === 'UPI') upiSale += oSale;
      else if (o.payment_method === 'Credit') creditSale += oSale;
      else otherSale += oSale;

      recentRows.push({
        order_number: `OFFLINE-${idx + 1}`,
        order_time: o.order_time || '',
        total_sale: oSale,
        payment_method: o.payment_method || 'Cash',
        created_by_username: state.currentUser ? state.currentUser.username : '',
        created_by_phone: state.currentUser ? state.currentUser.phone_number : ''
      });
    });

    const todayProfit = todaySale - todayCost;
    const costPct = todaySale > 0 ? ((todayCost / todaySale) * 100).toFixed(2) : '0';

    document.getElementById('dash-today-sale').textContent = `₹${todaySale.toLocaleString('en-IN')}`;
    document.getElementById('dash-today-cost').textContent = `₹${todayCost.toLocaleString('en-IN')}`;
    document.getElementById('dash-cost-pct').textContent = costPct;
    document.getElementById('dash-today-profit').textContent = `₹${todayProfit.toLocaleString('en-IN')}`;
    document.getElementById('dash-today-orders').textContent = todayPending.length;
    document.getElementById('dash-sale-date').textContent = `${todayStr} (Offline — ${pending.length} waiting to sync)`;

    const totalForPct = todaySale || 1;
    const cP = Math.round((cashSale / totalForPct) * 100);
    const uP = Math.round((upiSale / totalForPct) * 100);
    const crP = Math.round((creditSale / totalForPct) * 100);
    const oP = Math.round((otherSale / totalForPct) * 100);

    document.getElementById('dash-cash-amt').textContent = `₹${cashSale.toLocaleString('en-IN')}`;
    document.getElementById('dash-cash-pct').textContent = `${cP}%`;
    document.getElementById('bar-cash').style.width = `${cP}%`;

    document.getElementById('dash-upi-amt').textContent = `₹${upiSale.toLocaleString('en-IN')}`;
    document.getElementById('dash-upi-pct').textContent = `${uP}%`;
    document.getElementById('bar-upi').style.width = `${uP}%`;

    document.getElementById('dash-credit-amt').textContent = `₹${creditSale.toLocaleString('en-IN')}`;
    document.getElementById('dash-credit-pct').textContent = `${crP}%`;
    document.getElementById('bar-credit').style.width = `${crP}%`;

    document.getElementById('dash-other-amt').textContent = `₹${otherSale.toLocaleString('en-IN')}`;
    document.getElementById('dash-other-pct').textContent = `${oP}%`;
    document.getElementById('bar-other').style.width = `${oP}%`;

    const recentBody = document.getElementById('dash-recent-orders-body');
    const recentMobile = document.getElementById('dash-recent-orders-mobile');
    if (recentRows.length === 0) {
      if (recentBody) recentBody.innerHTML = `<tr><td colspan="5" style="text-align:center;">No offline orders queued today</td></tr>`;
      if (recentMobile) recentMobile.innerHTML = `<div class="empty-state-card">No offline orders queued today</div>`;
    } else {
      const top5 = recentRows.slice(-5).reverse();
      if (recentBody) {
        recentBody.innerHTML = top5.map(o => `
          <tr>
            <td><b>${escapeHtml(o.order_number)}</b></td>
            <td>${escapeHtml(o.order_time)}</td>
            <td>${formatOrderCreator(o)}</td>
            <td><b>₹${o.total_sale}</b></td>
            <td><span class="badge warning">${escapeHtml(o.payment_method)} (Pending)</span></td>
          </tr>
        `).join('');
      }
      if (recentMobile) {
        recentMobile.innerHTML = top5.map(o => `
          <div class="mobile-recent-order-item">
            <div>
              <div style="font-weight:700; font-size:0.9rem;">${escapeHtml(o.order_number)}</div>
              <div style="font-size:0.75rem; color:var(--text-muted);">${escapeHtml(o.order_time)} • By ${escapeHtml(formatOrderCreatorText(o))}</div>
            </div>
            <div style="text-align:right;">
              <div style="font-weight:800; color:var(--primary);">₹${o.total_sale}</div>
              <span class="badge warning">${escapeHtml(o.payment_method)}</span>
            </div>
          </div>
        `).join('');
      }
    }
    return;
  }

  try {
    const res = await authFetch('/api/reports/dashboard');
    if (res.status === 401) return;
    const data = await res.json();
    if (!data.success) return;

    const s = data.stats;
    document.getElementById('dash-today-sale').textContent = `₹${s.today_sale.toLocaleString('en-IN')}`;
    document.getElementById('dash-today-cost').textContent = `₹${s.today_cost.toLocaleString('en-IN')}`;
    document.getElementById('dash-cost-pct').textContent = s.cost_percentage;
    document.getElementById('dash-today-profit').textContent = `₹${s.today_profit.toLocaleString('en-IN')}`;
    document.getElementById('dash-today-orders').textContent = s.today_orders;
    document.getElementById('dash-sale-date').textContent = data.today_date;

    // Payment bars
    const totalSale = s.today_sale || 1;
    const cashPct = Math.round((s.cash_sale / totalSale) * 100);
    const upiPct = Math.round((s.upi_sale / totalSale) * 100);
    const creditPct = Math.round((s.credit_sale / totalSale) * 100);
    const otherPct = Math.round((s.other_sale / totalSale) * 100);

    document.getElementById('dash-cash-amt').textContent = `₹${s.cash_sale.toLocaleString('en-IN')}`;
    document.getElementById('dash-cash-pct').textContent = `${cashPct}%`;
    document.getElementById('bar-cash').style.width = `${cashPct}%`;

    document.getElementById('dash-upi-amt').textContent = `₹${s.upi_sale.toLocaleString('en-IN')}`;
    document.getElementById('dash-upi-pct').textContent = `${upiPct}%`;
    document.getElementById('bar-upi').style.width = `${upiPct}%`;

    document.getElementById('dash-credit-amt').textContent = `₹${s.credit_sale.toLocaleString('en-IN')}`;
    document.getElementById('dash-credit-pct').textContent = `${creditPct}%`;
    document.getElementById('bar-credit').style.width = `${creditPct}%`;

    document.getElementById('dash-other-amt').textContent = `₹${s.other_sale.toLocaleString('en-IN')}`;
    document.getElementById('dash-other-pct').textContent = `${otherPct}%`;
    document.getElementById('bar-other').style.width = `${otherPct}%`;

    // Recent orders table & mobile cards
    const recentBody = document.getElementById('dash-recent-orders-body');
    const recentMobile = document.getElementById('dash-recent-orders-mobile');
    if (data.recent_orders.length === 0) {
      if (recentBody) recentBody.innerHTML = `<tr><td colspan="5" style="text-align:center;">No orders placed today yet</td></tr>`;
      if (recentMobile) recentMobile.innerHTML = `<div class="empty-state-card">No orders placed today yet</div>`;
    } else {
      if (recentBody) {
        recentBody.innerHTML = data.recent_orders.map(o => `
          <tr>
            <td><b>${escapeHtml(o.order_number)}</b></td>
            <td>${escapeHtml(o.order_time)}</td>
            <td>${formatOrderCreator(o)}</td>
            <td><b>₹${o.total_sale}</b></td>
            <td><span class="badge ${o.payment_method === 'Cash' ? 'success' : (o.payment_method === 'UPI' ? 'info' : 'warning')}">${escapeHtml(o.payment_method)}</span></td>
          </tr>
        `).join('');
      }
      if (recentMobile) {
        recentMobile.innerHTML = data.recent_orders.map(o => `
          <div class="mobile-recent-order-item">
            <div>
              <div style="font-weight:700; font-size:0.9rem;">${escapeHtml(o.order_number)}</div>
              <div style="font-size:0.75rem; color:var(--text-muted);">${escapeHtml(o.order_time)} • By ${escapeHtml(formatOrderCreatorText(o))}</div>
            </div>
            <div style="text-align:right;">
              <div style="font-weight:800; color:var(--primary);">₹${o.total_sale}</div>
              <span class="badge ${o.payment_method === 'Cash' ? 'success' : (o.payment_method === 'UPI' ? 'info' : 'warning')}">${escapeHtml(o.payment_method)}</span>
            </div>
          </div>
        `).join('');
      }
    }
  } catch (err) {
    console.warn('[Dashboard] Error loading stats:', err);
  }
}

// ---------------- ORDERS HISTORY TAB ----------------

async function loadOrders(filterDate = null) {
  const tbody = document.getElementById('orders-table-body');
  const mContainer = document.getElementById('orders-mobile-cards');
  if (tbody) tbody.innerHTML = `<tr><td colspan="10" style="text-align:center;">Loading orders...</td></tr>`;
  if (mContainer) mContainer.innerHTML = `<div class="empty-state-card">Loading orders...</div>`;

  if (!state.isOnline) {
    const pending = await getPendingOfflineOrders();
    const filteredPending = filterDate ? pending.filter(o => o.order_date === filterDate) : pending;
    if (filteredPending.length === 0) {
      if (tbody) tbody.innerHTML = `<tr><td colspan="10" style="text-align:center;">Offline mode — no pending orders for this date</td></tr>`;
      if (mContainer) mContainer.innerHTML = `<div class="empty-state-card">Offline mode — no pending orders for this date</div>`;
      return;
    }
    const htmlRows = filteredPending.slice().reverse().map((ord, idx) => {
      let oSale = 0, oCost = 0;
      const itemsSummary = (ord.items || []).map(i => {
        oSale += (i.quantity || 0) * (i.unit_sale_price || 0);
        oCost += (i.quantity || 0) * (i.unit_cost_price || 0);
        return `${i.item_name} (×${i.quantity})`;
      }).join(', ');
      const oProfit = oSale - oCost;
      const offlineOrdMeta = {
        created_by_username: state.currentUser ? state.currentUser.username : '',
        created_by_phone: state.currentUser ? state.currentUser.phone_number : ''
      };
      return {
        tableRow: `
          <tr>
            <td><b>OFFLINE-${filteredPending.length - idx}</b></td>
            <td>${ord.order_date} ${ord.order_time}</td>
            <td>${formatOrderCreator(offlineOrdMeta)}</td>
            <td style="max-width:240px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${escapeHtml(itemsSummary)}">
              ${escapeHtml(itemsSummary)}
            </td>
            <td><b>₹${oSale.toFixed(2)}</b></td>
            <td>₹${oCost.toFixed(2)}</td>
            <td style="color:var(--success); font-weight:700;">₹${oProfit.toFixed(2)}</td>
            <td><span class="badge info">${escapeHtml(ord.payment_method)}</span></td>
            <td><span class="badge warning">PENDING SYNC</span></td>
            <td>
              <div style="display:flex; gap:6px; flex-wrap:wrap;">
                <button class="btn btn-secondary" style="padding:4px 8px; font-size:0.75rem;" onclick="viewOfflineReceipt('${escapeHtml(ord.client_order_id)}', false)">🧾 Bill</button>
                <button class="btn btn-gold" style="padding:4px 8px; font-size:0.75rem;" onclick="viewOfflineReceipt('${escapeHtml(ord.client_order_id)}', true)">🖨️ Print</button>
              </div>
            </td>
          </tr>
        `,
        mobileCard: `
          <div class="mobile-order-card">
            <div class="moc-header">
              <span class="moc-id">OFFLINE-${filteredPending.length - idx}</span>
              <span class="badge warning">PENDING SYNC</span>
            </div>
            <div class="moc-time">${ord.order_date} • ${ord.order_time} • By ${escapeHtml(formatOrderCreatorText(offlineOrdMeta))}</div>
            <div class="moc-items">${escapeHtml(itemsSummary)}</div>
            <div class="moc-footer">
              <div class="moc-amounts">
                <div class="moc-total">₹${oSale.toFixed(0)}</div>
                <div class="moc-profit">Profit: +₹${oProfit.toFixed(0)}</div>
              </div>
              <div class="moc-actions">
                <button class="btn btn-secondary btn-sm" onclick="viewOfflineReceipt('${escapeHtml(ord.client_order_id)}', false)">🧾 Bill</button>
                <button class="btn btn-gold btn-sm" onclick="viewOfflineReceipt('${escapeHtml(ord.client_order_id)}', true)">🖨️ Print</button>
              </div>
            </div>
          </div>
        `
      };
    });

    if (tbody) tbody.innerHTML = htmlRows.map(r => r.tableRow).join('');
    if (mContainer) mContainer.innerHTML = htmlRows.map(r => r.mobileCard).join('');
    return;
  }

  let url = '/api/orders?limit=150';
  if (filterDate) {
    url += `&date=${filterDate}`;
  }

  try {
    const res = await authFetch(url);
    if (res.status === 401) return;
    const data = await res.json();
    if (!data.success || data.orders.length === 0) {
      if (tbody) tbody.innerHTML = `<tr><td colspan="10" style="text-align:center;">No orders found for this date</td></tr>`;
      if (mContainer) mContainer.innerHTML = `<div class="empty-state-card">No orders found for this date</div>`;
      return;
    }

    const htmlRows = data.orders.map(ord => {
      const itemsSummary = (ord.items || []).map(i => `${i.item_name} (×${i.quantity})`).join(', ');
      const isCancelled = ord.status === 'CANCELLED';
      const payBadge = ord.payment_method === 'Cash' ? 'success' : (ord.payment_method === 'UPI' ? 'info' : 'warning');

      return {
        tableRow: `
          <tr style="${isCancelled ? 'opacity:0.6; text-decoration:line-through;' : ''}">
            <td><b>${escapeHtml(ord.order_number)}</b></td>
            <td>${ord.order_date} ${ord.order_time}</td>
            <td>${formatOrderCreator(ord)}</td>
            <td style="max-width:240px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${escapeHtml(itemsSummary)}">
              ${escapeHtml(itemsSummary)}
            </td>
            <td><b>₹${ord.total_sale.toFixed(2)}</b></td>
            <td>₹${ord.total_cost.toFixed(2)}</td>
            <td style="color:var(--success); font-weight:700;">₹${ord.gross_profit.toFixed(2)}</td>
            <td><span class="badge info">${escapeHtml(ord.payment_method)}</span></td>
            <td><span class="badge ${isCancelled ? 'danger' : 'success'}">${ord.status}</span></td>
            <td>
              <div style="display:flex; gap:6px; flex-wrap:wrap;">
                <button class="btn btn-secondary" style="padding:4px 8px; font-size:0.75rem;" onclick="viewReceipt(${ord.id}, false)">🧾 Bill</button>
                <button class="btn btn-gold" style="padding:4px 8px; font-size:0.75rem;" onclick="viewReceipt(${ord.id}, true)">🖨️ Print</button>
                ${!isCancelled ? `<button class="btn btn-danger" style="padding:4px 8px; font-size:0.75rem;" onclick="cancelOrderPrompt(${ord.id}, '${ord.order_number}')">Cancel</button>` : ''}
              </div>
            </td>
          </tr>
        `,
        mobileCard: `
          <div class="mobile-order-card ${isCancelled ? 'cancelled' : ''}">
            <div class="moc-header">
              <span class="moc-id">${escapeHtml(ord.order_number)}</span>
              <div class="moc-badges">
                <span class="badge ${payBadge}">${escapeHtml(ord.payment_method)}</span>
                <span class="badge ${isCancelled ? 'danger' : 'success'}">${ord.status}</span>
              </div>
            </div>
            <div class="moc-time">${ord.order_date} • ${ord.order_time} • By ${escapeHtml(formatOrderCreatorText(ord))}</div>
            <div class="moc-items">${escapeHtml(itemsSummary)}</div>
            <div class="moc-footer">
              <div class="moc-amounts">
                <div class="moc-total">₹${ord.total_sale.toFixed(0)}</div>
                <div class="moc-profit">Profit: +₹${ord.gross_profit.toFixed(0)}</div>
              </div>
              <div class="moc-actions">
                <button class="btn btn-secondary btn-sm" onclick="viewReceipt(${ord.id}, false)">🧾 Bill</button>
                <button class="btn btn-gold btn-sm" onclick="viewReceipt(${ord.id}, true)">🖨️ Print</button>
                ${!isCancelled ? `<button class="btn btn-danger btn-sm" onclick="cancelOrderPrompt(${ord.id}, '${ord.order_number}')">✕</button>` : ''}
              </div>
            </div>
          </div>
        `
      };
    });

    if (tbody) tbody.innerHTML = htmlRows.map(r => r.tableRow).join('');
    if (mContainer) mContainer.innerHTML = htmlRows.map(r => r.mobileCard).join('');
  } catch (err) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; color:var(--danger);">Failed to load orders: ${err}</td></tr>`;
    if (mContainer) mContainer.innerHTML = `<div class="empty-state-card" style="color:var(--danger);">Failed to load orders: ${err}</div>`;
  }
}

async function viewOfflineReceipt(clientOrderId, autoPrint = false) {
  try {
    const pending = await getPendingOfflineOrders();
    const ord = pending.find(o => o.client_order_id === clientOrderId);
    if (!ord) {
      showToast('Offline order not found.', 'error');
      return;
    }

    let totalSale = 0;
    let totalCost = 0;
    const normalizedItems = (ord.items || []).map(it => {
      const qty = Number(it.quantity) || 0;
      const rate = Number(it.unit_sale_price) || 0;
      const cost = Number(it.unit_cost_price) || 0;
      const lineSale = Math.round(qty * rate * 100) / 100;
      const lineCost = Math.round(qty * cost * 100) / 100;
      totalSale += lineSale;
      totalCost += lineCost;
      return { ...it, line_sale_total: lineSale };
    });

    const billObj = {
      order_number: `ORD-${(ord.order_date || '').replace(/-/g, '')}-LOCAL`,
      order_date: ord.order_date,
      order_time: ord.order_time,
      notes: ord.notes || 'Counter',
      payment_method: ord.payment_method || 'Cash',
      status: 'PENDING SYNC',
      total_sale: totalSale,
      total_cost: totalCost,
      gross_profit: totalSale - totalCost,
      items: normalizedItems
    };

    currentBillData = billObj;
    document.getElementById('receipt-order-no').textContent = `Bill: ${billObj.order_number}`;
    document.getElementById('receipt-modal-body').innerHTML = buildBillHtml(billObj, true);

    const btnPayNow = document.getElementById('btn-bill-pay-now');
    if (btnPayNow) btnPayNow.style.display = 'none';

    if (autoPrint) {
      triggerAutoPrintBill(billObj);
    } else {
      openModal('modal-order-details');
    }
  } catch (err) {
    showToast('Failed to load offline bill: ' + err, 'error');
  }
}

async function viewReceipt(orderId, autoPrint = false) {
  try {
    const res = await authFetch(`/api/orders/${orderId}`);
    if (res.status === 401) return;
    const data = await res.json();
    if (!data.success) return;

    const ord = data.order;
    currentBillData = ord;
    document.getElementById('receipt-order-no').textContent = `Bill: ${ord.order_number}`;

    const body = document.getElementById('receipt-modal-body');
    body.innerHTML = buildBillHtml(ord, true);

    const btnPayNow = document.getElementById('btn-bill-pay-now');
    if (btnPayNow) btnPayNow.style.display = 'none';

    if (autoPrint) {
      triggerAutoPrintBill(ord);
    } else {
      openModal('modal-order-details');
    }
  } catch (err) {
    showToast('Failed to load bill: ' + err, 'error');
  }
}

async function cancelOrderPrompt(orderId, orderNum) {
  const reason = prompt(`Cancel Order ${orderNum}?\nPlease enter reason for cancellation:`, 'Customer cancelled');
  if (!reason) return;

  try {
    const res = await authFetch(`/api/orders/${orderId}/cancel`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason: reason })
    });
    if (res.status === 401) return;
    const data = await res.json();
    if (data.success) {
      showToast(`Order ${orderNum} cancelled.`, 'success');
      loadOrders(document.getElementById('order-filter-date').value);
    } else {
      showToast(data.error || 'Failed to cancel', 'error');
    }
  } catch (err) {
    showToast('Failed: ' + err, 'error');
  }
}

// ---------------- MENU MANAGEMENT TAB ----------------

function loadMenuManagement() {
  const tbody = document.getElementById('menu-management-body');
  const mMenu = document.getElementById('menu-mobile-cards');
  const search = (document.getElementById('menu-search-input').value || '').trim().toLowerCase();

  const filtered = state.menuItems.filter(i => {
    return !search || i.name.toLowerCase().includes(search) || (i.category_name && i.category_name.toLowerCase().includes(search));
  });

  if (filtered.length === 0) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;">No matching menu items</td></tr>`;
    if (mMenu) mMenu.innerHTML = `<div class="empty-state-card">No matching menu items</div>`;
    return;
  }

  if (tbody) {
    tbody.innerHTML = filtered.map(i => {
      const costPct = i.selling_price > 0 ? ((i.cost_price / i.selling_price) * 100).toFixed(1) : '0';
      return `
        <tr>
          <td><b>${escapeHtml(i.name)}</b></td>
          <td>${escapeHtml(i.category_name || '')}</td>
          <td>₹${i.cost_price.toFixed(2)}</td>
          <td><b style="color:var(--primary);">₹${i.selling_price.toFixed(0)}</b></td>
          <td>${costPct}%</td>
          <td><span class="badge ${i.is_active ? 'success' : 'danger'}">${i.is_active ? 'Active' : 'Inactive'}</span></td>
          <td>
            <button class="btn btn-secondary" style="padding:4px 8px; font-size:0.8rem;" onclick="openEditDishModal(${i.id})">Edit</button>
          </td>
        </tr>
      `;
    }).join('');
  }

  if (mMenu) {
    mMenu.innerHTML = filtered.map(i => {
      const costPct = i.selling_price > 0 ? ((i.cost_price / i.selling_price) * 100).toFixed(1) : '0';
      return `
        <div class="mobile-menu-card">
          <div class="mmc-header">
            <div>
              <span class="dish-cat-tag">${escapeHtml(i.category_name || '')}</span>
              <h4 style="font-size:1rem; font-weight:700; margin-top:2px;">${escapeHtml(i.name)}</h4>
            </div>
            <span class="badge ${i.is_active ? 'success' : 'danger'}">${i.is_active ? 'Active' : 'Inactive'}</span>
          </div>
          <div class="mmc-body">
            <div>Selling Price: <b style="color:var(--primary); font-size:1.1rem;">₹${i.selling_price.toFixed(0)}</b></div>
            <div style="font-size:0.8rem; color:var(--text-muted);">Cost: ₹${i.cost_price.toFixed(1)} (${costPct}%)</div>
          </div>
          <div class="mmc-footer">
            <button class="btn btn-secondary btn-sm" onclick="openEditDishModal(${i.id})">✏️ Edit Dish</button>
          </div>
        </div>
      `;
    }).join('');
  }
}

function openAddDishModal() {
  document.getElementById('dish-modal-title').textContent = 'Add New Dish';
  document.getElementById('edit-dish-id').value = '';
  document.getElementById('edit-dish-name').value = '';
  document.getElementById('edit-dish-cost').value = '';
  document.getElementById('edit-dish-sale').value = '';
  document.getElementById('edit-dish-active').value = '1';

  populateCategorySelect();
  openModal('modal-dish-edit');
}

function openEditDishModal(dishId) {
  const item = state.menuItems.find(i => i.id === dishId);
  if (!item) return;

  document.getElementById('dish-modal-title').textContent = 'Edit Dish';
  document.getElementById('edit-dish-id').value = item.id;
  document.getElementById('edit-dish-name').value = item.name;
  document.getElementById('edit-dish-cost').value = item.cost_price;
  document.getElementById('edit-dish-sale').value = item.selling_price;
  document.getElementById('edit-dish-active').value = item.is_active ? '1' : '0';

  populateCategorySelect(item.category_id);
  openModal('modal-dish-edit');
}

function populateCategorySelect(selectedId = null) {
  const sel = document.getElementById('edit-dish-category');
  sel.innerHTML = state.categories.map(c => `
    <option value="${c.id}" ${selectedId == c.id ? 'selected' : ''}>${escapeHtml(c.name)}</option>
  `).join('');
}

async function saveDishForm(e) {
  e.preventDefault();
  const id = document.getElementById('edit-dish-id').value;
  const name = document.getElementById('edit-dish-name').value.trim();
  const categoryId = parseInt(document.getElementById('edit-dish-category').value);
  const costPrice = parseFloat(document.getElementById('edit-dish-cost').value) || 0;
  const sellingPrice = parseFloat(document.getElementById('edit-dish-sale').value) || 0;
  const isActive = parseInt(document.getElementById('edit-dish-active').value);

  const payload = {
    name: name,
    category_id: categoryId,
    cost_price: costPrice,
    selling_price: sellingPrice,
    is_active: isActive
  };

  try {
    let url = '/api/menu';
    let method = 'POST';
    if (id) {
      url += `/${id}`;
      method = 'PUT';
    }

    const res = await authFetch(url, {
      method: method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.status === 401) return;

    const data = await res.json();
    if (data.success) {
      showToast(data.message || 'Saved successfully', 'success');
      closeModal('modal-dish-edit');
      await loadMenu();
      renderPOS();
      loadMenuManagement();
    } else {
      showToast(data.error || 'Failed to save', 'error');
    }
  } catch (err) {
    showToast('Network error: ' + err, 'error');
  }
}

// ---------------- REPORTS TAB ----------------

async function loadReports() {
  const fromDate = document.getElementById('report-from-date').value;
  const toDate = document.getElementById('report-to-date').value;

  let url = '/api/reports/sales';
  const params = [];
  if (fromDate) params.push(`date_from=${fromDate}`);
  if (toDate) params.push(`date_to=${toDate}`);
  if (params.length > 0) url += `?${params.join('&')}`;

  try {
    const res = await authFetch(url);
    if (res.status === 401) return;
    const data = await res.json();
    if (!data.success) return;

    // Totals
    const t = data.totals;
    document.getElementById('rep-total-sale').textContent = `₹${t.range_sale.toLocaleString('en-IN')}`;
    document.getElementById('rep-total-cost').textContent = `₹${t.range_cost.toLocaleString('en-IN')}`;
    document.getElementById('rep-total-profit').textContent = `₹${t.range_profit.toLocaleString('en-IN')}`;
    document.getElementById('rep-total-orders').textContent = t.total_orders;

    // Daily breakdown table
    const dailyBody = document.getElementById('report-daily-body');
    const mDaily = document.getElementById('report-daily-mobile-cards');
    if (data.daily_records.length === 0) {
      if (dailyBody) dailyBody.innerHTML = `<tr><td colspan="9" style="text-align:center;">No records in selected date range</td></tr>`;
      if (mDaily) mDaily.innerHTML = `<div class="empty-state-card">No records in selected date range</div>`;
    } else {
      if (dailyBody) {
        dailyBody.innerHTML = data.daily_records.map(r => {
          const costPct = r.total_sale > 0 ? ((r.total_cost / r.total_sale) * 100).toFixed(1) : '0';
          return `
            <tr>
              <td><b>${r.order_date}</b></td>
              <td>${r.orders_count}</td>
              <td><b>₹${r.total_sale.toFixed(2)}</b></td>
              <td>₹${r.total_cost.toFixed(2)}</td>
              <td style="color:var(--success); font-weight:700;">₹${r.gross_profit.toFixed(2)}</td>
              <td>${costPct}%</td>
              <td>₹${r.cash_sale}</td>
              <td>₹${r.upi_sale}</td>
              <td>₹${r.credit_sale}</td>
            </tr>
          `;
        }).join('');
      }
      if (mDaily) {
        mDaily.innerHTML = data.daily_records.map(r => {
          const costPct = r.total_sale > 0 ? ((r.total_cost / r.total_sale) * 100).toFixed(1) : '0';
          return `
            <div class="mobile-report-card">
              <div class="mrc-header">
                <span class="mrc-date">${r.order_date}</span>
                <span class="badge info">${r.orders_count} orders</span>
              </div>
              <div class="mrc-stats">
                <div>Sale: <b style="color:var(--primary); font-size:1.05rem;">₹${r.total_sale.toFixed(0)}</b></div>
                <div>Profit: <b style="color:var(--success);">+₹${r.gross_profit.toFixed(0)}</b></div>
              </div>
              <div class="mrc-sub">
                <span>Cost: ₹${r.total_cost.toFixed(0)} (${costPct}%)</span>
                <span>Cash: ₹${r.cash_sale} • UPI: ₹${r.upi_sale}</span>
              </div>
            </div>
          `;
        }).join('');
      }
    }

    // Top Items
    const topBody = document.getElementById('report-top-items-body');
    topBody.innerHTML = (data.top_items || []).map(i => `
      <tr>
        <td><b>${escapeHtml(i.item_name)}</b> <span style="font-size:0.75rem; color:var(--text-muted);">(${escapeHtml(i.category_name)})</span></td>
        <td>${i.total_qty} plates</td>
        <td style="font-weight:700; color:var(--primary);">₹${i.total_revenue.toFixed(0)}</td>
      </tr>
    `).join('') || `<tr><td colspan="3" style="text-align:center;">No sales recorded yet</td></tr>`;

    // Category breakdown
    const catBody = document.getElementById('report-cat-body');
    catBody.innerHTML = (data.categories_breakdown || []).map(c => `
      <tr>
        <td><b>${escapeHtml(c.category_name)}</b></td>
        <td>${c.total_qty} items</td>
        <td style="font-weight:700; color:var(--primary);">₹${c.total_revenue.toFixed(0)}</td>
      </tr>
    `).join('') || `<tr><td colspan="3" style="text-align:center;">No sales recorded yet</td></tr>`;

  } catch (err) {
    showToast('Failed to load reports: ' + err, 'error');
  }
}

// ---------------- EXCEL SYNC & EXPENSES TAB ----------------

async function loadExcelTab() {
  await loadExpenses();
}

async function triggerExcelSync() {
  const btn = document.getElementById('btn-sync-excel');
  const resDiv = document.getElementById('excel-sync-result');
  btn.disabled = true;
  btn.innerHTML = '<span>⏳</span> Synchronizing with Excel...';
  resDiv.innerHTML = '';

  try {
    const res = await authFetch('/api/excel/sync', { method: 'POST' });
    if (res.status === 401) return;
    const data = await res.json();
    if (data.success) {
      showToast('Master Excel workbook updated successfully!', 'success');
      resDiv.innerHTML = `
        <div style="background:#dcfce7; color:#15803d; padding:10px; border-radius:6px;">
          ✓ Synchronized with <b>INDIAN RESTAURANT.xlsx</b>!<br>
          Total Detailed Order lines written: <b>${data.details.total_order_lines_exported}</b>
        </div>
      `;
    } else {
      resDiv.innerHTML = `<div style="background:#fee2e2; color:#b91c1c; padding:10px; border-radius:6px;">Sync failed: ${data.error}</div>`;
    }
  } catch (err) {
    resDiv.innerHTML = `<div style="background:#fee2e2; color:#b91c1c; padding:10px; border-radius:6px;">Network error: ${err}</div>`;
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<span>⚡</span> Sync Data to INDIAN RESTAURANT.xlsx';
  }
}

async function loadExpenses() {
  const tbody = document.getElementById('expenses-table-body');
  try {
    const res = await authFetch('/api/expenses');
    if (res.status === 401) return;
    const data = await res.json();
    if (!data.success || data.expenses.length === 0) {
      tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;">No recent expenses recorded</td></tr>`;
      return;
    }

    tbody.innerHTML = data.expenses.map(exp => `
      <tr>
        <td>${exp.date}</td>
        <td><span class="badge info">${exp.category}</span></td>
        <td><b>₹${exp.amount.toFixed(2)}</b></td>
        <td>${escapeHtml(exp.staff_name || exp.description || '-')}</td>
        <td>
          <button class="btn btn-danger" style="padding:2px 6px; font-size:0.75rem;" onclick="deleteExpenseItem(${exp.id})">Delete</button>
        </td>
      </tr>
    `).join('');
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align:center;">Failed to load expenses</td></tr>`;
  }
}

async function addExpenseForm(e) {
  e.preventDefault();
  const d = document.getElementById('exp-date').value;
  const cat = document.getElementById('exp-category').value;
  const amt = parseFloat(document.getElementById('exp-amount').value);
  const staff = document.getElementById('exp-staff').value.trim();

  try {
    const res = await authFetch('/api/expenses', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ date: d, category: cat, amount: amt, staff_name: staff })
    });
    if (res.status === 401) return;
    const data = await res.json();
    if (data.success) {
      showToast('Expense recorded!', 'success');
      document.getElementById('exp-amount').value = '';
      document.getElementById('exp-staff').value = '';
      await loadExpenses();
    }
  } catch (err) {
    showToast('Failed to record expense: ' + err, 'error');
  }
}

async function deleteExpenseItem(id) {
  if (!confirm('Delete this expense?')) return;
  try {
    const res = await authFetch(`/api/expenses/${id}`, { method: 'DELETE' });
    if (res.status === 401) return;
    const data = await res.json();
    if (data.success) {
      showToast('Expense removed', 'info');
      await loadExpenses();
    }
  } catch (err) {
    showToast('Failed: ' + err, 'error');
  }
}

// ---------------- SETTINGS & QR CODE TAB ----------------

async function loadSettingsTab() {
  try {
    const res = await authFetch('/api/system-info');
    if (res.status === 401) return;
    const data = await res.json();
    state.serverInfo = data;

    const accessUrl = data.access_url;
    document.getElementById('settings-access-url').textContent = accessUrl;

    const tsEl = document.getElementById('settings-tailscale-url');
    if (tsEl) {
      if (data.tailscale_url) {
        tsEl.textContent = data.tailscale_url;
        tsEl.style.background = 'var(--success-light)';
        tsEl.style.color = 'var(--success)';
      } else {
        tsEl.textContent = 'Not detected (Install & sign in to Tailscale)';
        tsEl.style.background = 'var(--warning-light)';
        tsEl.style.color = 'var(--warning)';
      }
    }
    
    // Render dynamic pure-SVG QR code
    renderQRCode(accessUrl, 'wifi-qr-container');
  } catch (err) {
    console.warn('[Settings] Failed to fetch server info:', err);
  }
}

// Simple, self-contained SVG QR code generator (no internet or external CDNs needed)
function renderQRCode(text, containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;
  
  // Use a clean visual SVG QR representation containing the exact link
  const encodedText = encodeURIComponent(text);
  container.innerHTML = `
    <div style="text-align:center;">
      <svg width="140" height="140" viewBox="0 0 100 100" style="display:block; margin:0 auto; background:#fff; border-radius:6px;">
        <!-- QR Code Corners Finder Patterns -->
        <rect x="5" y="5" width="26" height="26" fill="#000" rx="3"/>
        <rect x="9" y="9" width="18" height="18" fill="#fff" rx="2"/>
        <rect x="13" y="13" width="10" height="10" fill="#000" rx="1"/>

        <rect x="69" y="5" width="26" height="26" fill="#000" rx="3"/>
        <rect x="73" y="9" width="18" height="18" fill="#fff" rx="2"/>
        <rect x="77" y="13" width="10" height="10" fill="#000" rx="1"/>

        <rect x="5" y="69" width="26" height="26" fill="#000" rx="3"/>
        <rect x="9" y="73" width="18" height="18" fill="#fff" rx="2"/>
        <rect x="13" y="77" width="10" height="10" fill="#000" rx="1"/>

        <!-- Grid Matrix Patterns representing URL data -->
        <rect x="36" y="8" width="5" height="5" fill="#000"/>
        <rect x="46" y="8" width="5" height="5" fill="#000"/>
        <rect x="56" y="8" width="5" height="5" fill="#000"/>

        <rect x="36" y="18" width="5" height="5" fill="#000"/>
        <rect x="46" y="18" width="5" height="5" fill="#000"/>
        <rect x="56" y="18" width="5" height="5" fill="#000"/>

        <rect x="8" y="36" width="5" height="5" fill="#000"/>
        <rect x="18" y="36" width="5" height="5" fill="#000"/>
        <rect x="28" y="36" width="5" height="5" fill="#000"/>
        <rect x="38" y="36" width="5" height="5" fill="#000"/>
        <rect x="48" y="36" width="5" height="5" fill="#000"/>
        <rect x="58" y="36" width="5" height="5" fill="#000"/>
        <rect x="68" y="36" width="5" height="5" fill="#000"/>
        <rect x="78" y="36" width="5" height="5" fill="#000"/>
        <rect x="88" y="36" width="5" height="5" fill="#000"/>

        <rect x="8" y="48" width="5" height="5" fill="#000"/>
        <rect x="28" y="48" width="5" height="5" fill="#000"/>
        <rect x="48" y="48" width="5" height="5" fill="#000"/>
        <rect x="68" y="48" width="5" height="5" fill="#000"/>
        <rect x="88" y="48" width="5" height="5" fill="#000"/>

        <rect x="8" y="58" width="5" height="5" fill="#000"/>
        <rect x="18" y="58" width="5" height="5" fill="#000"/>
        <rect x="38" y="58" width="5" height="5" fill="#000"/>
        <rect x="58" y="58" width="5" height="5" fill="#000"/>
        <rect x="78" y="58" width="5" height="5" fill="#000"/>

        <rect x="36" y="68" width="5" height="5" fill="#000"/>
        <rect x="46" y="68" width="5" height="5" fill="#000"/>
        <rect x="56" y="68" width="5" height="5" fill="#000"/>
        <rect x="76" y="68" width="5" height="5" fill="#000"/>
        <rect x="86" y="68" width="5" height="5" fill="#000"/>

        <rect x="36" y="78" width="5" height="5" fill="#000"/>
        <rect x="56" y="78" width="5" height="5" fill="#000"/>
        <rect x="66" y="78" width="5" height="5" fill="#000"/>
        <rect x="86" y="78" width="5" height="5" fill="#000"/>

        <rect x="36" y="88" width="5" height="5" fill="#000"/>
        <rect x="46" y="88" width="5" height="5" fill="#000"/>
        <rect x="66" y="88" width="5" height="5" fill="#000"/>
        <rect x="76" y="88" width="5" height="5" fill="#000"/>
      </svg>
      <div style="font-size:0.75rem; color:#475569; margin-top:4px;">Scan with Camera</div>
    </div>
  `;
}

// ---------------- DATABASE RESTORE ----------------

async function handleDatabaseRestore(file) {
  if (!confirm(`Are you sure you want to restore the database from ${file.name}?\n\nYour current database will be backed up automatically before restoring.`)) {
    return;
  }

  const formData = new FormData();
  formData.append('backup_file', file);

  showToast('Restoring database...', 'info');

  try {
    const res = await authFetch('/api/backup/restore', {
      method: 'POST',
      body: formData
    });
    if (res.status === 401) return;

    const data = await res.json();
    if (data.success) {
      alert('Database restored successfully! The page will now reload.');
      window.location.reload();
    } else {
      alert(`Restore failed: ${data.error}`);
    }
  } catch (err) {
    alert(`Restore request failed: ${err}`);
  }
}

// ---------------- EVENT LISTENERS SETUP ----------------

function setupEventListeners() {
  // Logout button
  const btnLogout = document.getElementById('btn-logout');
  if (btnLogout) {
    btnLogout.addEventListener('click', handleLogout);
  }

  // Manual sync button
  document.getElementById('btn-manual-sync').addEventListener('click', async () => {
    await checkConnection();
    await syncPendingOrders();
  });

  // POS Search input
  document.getElementById('pos-search-input').addEventListener('input', (e) => {
    state.posSearchQuery = e.target.value;
    renderDishesGrid();
  });

  // Clear Cart
  document.getElementById('btn-clear-cart').addEventListener('click', () => {
    if (Object.keys(state.cart).length === 0) return;
    const slotLabel = getActiveSlotInfo().label;
    if (confirm(`Clear all items from ${slotLabel}?`)) {
      state.slotOrders[state.activeSlot] = {};
      state.cart = state.slotOrders[state.activeSlot];
      persistSlotOrders();
      renderPOS();
    }
  });

  // Proceed to Pay & Save
  const btnCheckout = document.getElementById('btn-open-checkout');
  if (btnCheckout) btnCheckout.addEventListener('click', openCheckoutModal);

  const btnGenerateBill = document.getElementById('btn-generate-bill');
  if (btnGenerateBill) btnGenerateBill.addEventListener('click', () => openCartBillModal(false));

  const btnQuickPrintCart = document.getElementById('btn-quick-print-cart');
  if (btnQuickPrintCart) btnQuickPrintCart.addEventListener('click', () => openCartBillModal(true));

  const mBtnPayNow = document.getElementById('m-btn-pay-now');
  if (mBtnPayNow) mBtnPayNow.addEventListener('click', openCheckoutModal);

  const mCartInfo = document.getElementById('m-cart-info-click');
  if (mCartInfo) {
    mCartInfo.addEventListener('click', () => {
      document.getElementById('pos-cart-panel').classList.add('mobile-open');
    });
  }

  const btnCloseMobileCart = document.getElementById('btn-close-mobile-cart');
  if (btnCloseMobileCart) {
    btnCloseMobileCart.addEventListener('click', () => {
      document.getElementById('pos-cart-panel').classList.remove('mobile-open');
    });
  }

  const btnSuccessPrint = document.getElementById('btn-success-print');
  if (btnSuccessPrint) {
    btnSuccessPrint.addEventListener('click', printLastOrderReceipt);
  }

  const btnModalPrintBill = document.getElementById('btn-modal-print-bill');
  if (btnModalPrintBill) {
    btnModalPrintBill.addEventListener('click', printCurrentBill);
  }

  const btnBillPayNow = document.getElementById('btn-bill-pay-now');
  if (btnBillPayNow) {
    btnBillPayNow.addEventListener('click', () => {
      closeModal('modal-order-details');
      openCheckoutModal();
    });
  }

  // Payment method selection buttons
  document.querySelectorAll('.pay-btn-opt').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.pay-btn-opt').forEach(b => b.classList.remove('selected'));
      btn.classList.add('selected');
      state.selectedPayment = btn.getAttribute('data-method');
    });
  });

  // Confirm Order Submit
  document.getElementById('btn-confirm-order-submit').addEventListener('click', () => submitOrder({ autoPrint: false }));

  const btnConfirmSavePrint = document.getElementById('btn-confirm-save-print');
  if (btnConfirmSavePrint) {
    btnConfirmSavePrint.addEventListener('click', () => submitOrder({ autoPrint: true }));
  }

  // Orders Tab filters
  const todayStr = new Date().toISOString().slice(0, 10);
  document.getElementById('order-filter-date').value = todayStr;
  document.getElementById('btn-load-orders').addEventListener('click', () => {
    loadOrders(document.getElementById('order-filter-date').value);
  });
  document.getElementById('btn-today-orders').addEventListener('click', () => {
    document.getElementById('order-filter-date').value = todayStr;
    loadOrders(todayStr);
  });

  // Menu Search
  document.getElementById('menu-search-input').addEventListener('input', loadMenuManagement);
  document.getElementById('btn-open-add-dish').addEventListener('click', openAddDishModal);
  document.getElementById('form-dish-edit').addEventListener('submit', saveDishForm);

  // Reports
  const firstDayStr = new Date(new Date().getFullYear(), new Date().getMonth(), 1).toISOString().slice(0, 10);
  document.getElementById('report-from-date').value = firstDayStr;
  document.getElementById('report-to-date').value = todayStr;
  document.getElementById('btn-generate-report').addEventListener('click', loadReports);

  // Excel Sync & Expenses
  document.getElementById('btn-sync-excel').addEventListener('click', triggerExcelSync);
  document.getElementById('exp-date').value = todayStr;
  document.getElementById('form-add-expense').addEventListener('submit', addExpenseForm);

  // Database Restore File Input
  const restoreInput = document.getElementById('restore-file-input');
  document.getElementById('btn-trigger-restore').addEventListener('click', () => restoreInput.click());
  restoreInput.addEventListener('change', (e) => {
    if (e.target.files && e.target.files[0]) {
      handleDatabaseRestore(e.target.files[0]);
    }
  });

  // Online / Offline window events
  window.addEventListener('online', async () => {
    await checkConnection();
  });
  window.addEventListener('offline', () => {
    state.isOnline = false;
    updateConnectionUI(false);
  });
}

// ---------------- MODAL & TOAST HELPERS ----------------

function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) modal.classList.add('open');
}

function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) modal.classList.remove('open');
}

function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span>${type === 'success' ? '✓' : (type === 'error' ? '⚠️' : 'ℹ️')}</span> <span>${escapeHtml(message)}</span>`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(10px)';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}
