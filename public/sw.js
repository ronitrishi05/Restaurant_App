// static/sw.js - Service Worker for Offline Restaurant POS
const CACHE_NAME = 'restaurant-pos-v2.7';

const STATIC_ASSETS = [
  '/',
  '/login',
  '/favicon.ico',
  '/manifest.json',
  '/static/css/style.css',
  '/static/css/style.css?v=2.7',
  '/static/js/app.js',
  '/static/js/app.js?v=2.7',
  '/static/js/db.js',
  '/static/js/db.js?v=2.7',
  '/static/icons/logo.png',
  '/static/icons/favicon-32x32.png',
  '/static/icons/icon-72x72.png',
  '/static/icons/icon-96x96.png',
  '/static/icons/icon-144x144.png',
  '/static/icons/icon-192x192.png',
  '/static/icons/icon-512x512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      console.log('[SW] Pre-caching static assets');
      return cache.addAll(STATIC_ASSETS);
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key !== CACHE_NAME) {
            console.log('[SW] Removing old cache', key);
            return caches.delete(key);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // Auth endpoints must always go directly to the network
  if (url.pathname.startsWith('/api/auth/')) {
    event.respondWith(fetch(event.request));
    return;
  }

  // For API endpoints, prefer network, fall back to offline handling
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(
      fetch(event.request).catch((err) => {
        // If offline and request is for menu or categories, try serving cached version
        if (url.pathname === '/api/menu' || url.pathname === '/api/categories') {
          return caches.match(event.request).then((cachedResponse) => {
            if (cachedResponse) return cachedResponse;
            return new Response(JSON.stringify({ success: false, offline: true, error: "Network offline" }), {
              headers: { 'Content-Type': 'application/json' }
            });
          });
        }
        return new Response(JSON.stringify({ success: false, offline: true, error: "Network unavailable. Saved to offline queue." }), {
          status: 503,
          headers: { 'Content-Type': 'application/json' }
        });
      })
    );
    return;
  }

  // For app shell and static files: Cache first, then network fallback
  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      if (cachedResponse) {
        // Return cached and update cache in background
        fetch(event.request).then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200) {
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, networkResponse));
          }
        }).catch(() => {});
        return cachedResponse;
      }
      return fetch(event.request).then((networkResponse) => {
        if (!networkResponse || networkResponse.status !== 200 || networkResponse.type !== 'basic') {
          return networkResponse;
        }
        const responseToCache = networkResponse.clone();
        caches.open(CACHE_NAME).then((cache) => cache.put(event.request, responseToCache));
        return networkResponse;
      });
    })
  );
});
