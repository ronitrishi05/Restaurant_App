// static/js/db.js - IndexedDB Manager for Offline-First Storage

const DB_NAME = 'RestaurantOfflineDB';
const DB_VERSION = 1;

let idb = null;

function openOfflineDB() {
  return new Promise((resolve, reject) => {
    if (idb) return resolve(idb);

    const request = indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = (event) => {
      const db = event.target.result;

      // Store for offline orders waiting to sync
      if (!db.objectStoreNames.contains('offline_orders')) {
        const orderStore = db.createObjectStore('offline_orders', { keyPath: 'client_order_id' });
        orderStore.createIndex('order_date', 'order_date', { unique: false });
        orderStore.createIndex('created_at', 'created_at', { unique: false });
      }

      // Store for cached menu items
      if (!db.objectStoreNames.contains('cached_menu')) {
        db.createObjectStore('cached_menu', { keyPath: 'id' });
      }

      // Store for cached categories
      if (!db.objectStoreNames.contains('cached_categories')) {
        db.createObjectStore('cached_categories', { keyPath: 'id' });
      }
    };

    request.onsuccess = (event) => {
      idb = event.target.result;
      resolve(idb);
    };

    request.onerror = (event) => {
      console.error('IndexedDB error:', event.target.error);
      reject(event.target.error);
    };
  });
}

// ---------------- Order Operations ----------------

async function saveOfflineOrder(order) {
  const db = await openOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('offline_orders', 'readwrite');
    const store = tx.objectStore('offline_orders');
    const req = store.put(order);
    req.onsuccess = () => resolve(true);
    req.onerror = (e) => reject(e.target.error);
  });
}

async function getPendingOfflineOrders() {
  const db = await openOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('offline_orders', 'readonly');
    const store = tx.objectStore('offline_orders');
    const req = store.getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = (e) => reject(e.target.error);
  });
}

async function removeOfflineOrder(client_order_id) {
  const db = await openOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('offline_orders', 'readwrite');
    const store = tx.objectStore('offline_orders');
    const req = store.delete(client_order_id);
    req.onsuccess = () => resolve(true);
    req.onerror = (e) => reject(e.target.error);
  });
}

async function countPendingOrders() {
  const db = await openOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('offline_orders', 'readonly');
    const store = tx.objectStore('offline_orders');
    const req = store.count();
    req.onsuccess = () => resolve(req.result || 0);
    req.onerror = () => resolve(0);
  });
}

// ---------------- Menu Cache Operations ----------------

async function cacheMenuData(items) {
  const db = await openOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('cached_menu', 'readwrite');
    const store = tx.objectStore('cached_menu');
    store.clear();
    items.forEach(item => store.put(item));
    tx.oncomplete = () => resolve(true);
    tx.onerror = (e) => reject(e.target.error);
  });
}

async function getCachedMenu() {
  const db = await openOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('cached_menu', 'readonly');
    const store = tx.objectStore('cached_menu');
    const req = store.getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => resolve([]);
  });
}

async function cacheCategoriesData(categories) {
  const db = await openOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('cached_categories', 'readwrite');
    const store = tx.objectStore('cached_categories');
    store.clear();
    categories.forEach(cat => store.put(cat));
    tx.oncomplete = () => resolve(true);
    tx.onerror = (e) => reject(e.target.error);
  });
}

async function getCachedCategories() {
  const db = await openOfflineDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction('cached_categories', 'readonly');
    const store = tx.objectStore('cached_categories');
    const req = store.getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => resolve([]);
  });
}
