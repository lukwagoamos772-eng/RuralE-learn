/* RuralLearn service worker.
 * - Static UI files (/css/, /js/, /assets/, /ui/, public pages): stale-while-revalidate, so the app opens offline.
 * - /api/ and /files/ are NEVER cached: private data must not leak between users.
 * - Page navigations fall back to /offline/ when the server is unreachable.
 */
const VERSION = 'rl-v2';
const PRECACHE = ['/', '/offline/', '/login/', '/register/', '/about/', '/faq/', '/css/variables.css', '/css/reset.css', '/css/style.css', '/css/layout.css',
  '/css/forms.css', '/css/tables.css', '/css/dashboard.css', '/css/animations.css', '/css/responsive.css', '/css/accessibility.css', '/css/print.css',
  '/js/core/theme-init.js', '/js/pages/public.js', '/js/pages/auth-pages.js', '/js/pwa/offline-page.js', '/assets/icons/icon.svg'];
const PUBLIC_PAGES = new Set(['/', '/offline/', '/login/', '/register/', '/about/', '/faq/', '/contact/', '/terms/', '/privacy/']);

self.addEventListener('install', (e) => { e.waitUntil(caches.open(VERSION).then((c) => Promise.all(PRECACHE.map((u) => c.add(u).catch(() => null)))).then(() => self.skipWaiting())); });
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });

self.addEventListener('fetch', (event) => {
  const req = event.request; const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/files/') || url.pathname.startsWith('/ws/') || url.pathname.startsWith('/django-admin/')) return; // network only
  if (req.mode === 'navigate') {
    event.respondWith(fetch(req).then((res) => { if (PUBLIC_PAGES.has(url.pathname) && res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); } return res; })
      .catch(() => caches.match(req).then((hit) => hit || caches.match('/offline/'))));
    return;
  }
  if (url.pathname.startsWith('/css/') || url.pathname.startsWith('/js/') || url.pathname.startsWith('/assets/') || url.pathname.startsWith('/ui/') || url.pathname === '/manifest.json') {
    event.respondWith(caches.open(VERSION).then(async (cache) => {
      const hit = await cache.match(req);
      const net = fetch(req).then((res) => { if (res.ok) cache.put(req, res.clone()); return res; }).catch(() => hit);
      return hit || net;
    }));
  }
});
