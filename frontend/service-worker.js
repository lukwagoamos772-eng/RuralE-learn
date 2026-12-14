/* RuralLearn service worker.
 * - Static UI files (/ui/, public pages): stale-while-revalidate, so the app opens offline.
 * - /api/ and /files/ are NEVER cached: private data must not leak between users.
 * - Page navigations fall back to /offline/ when the server is unreachable.
 */
const VERSION = 'rl-v1';
const PRECACHE = ['/', '/offline/', '/login/', '/register/', '/about/', '/faq/', '/ui/css/variables.css', '/ui/css/reset.css', '/ui/css/style.css', '/ui/css/layout.css',
  '/ui/css/forms.css', '/ui/css/tables.css', '/ui/css/dashboard.css', '/ui/css/animations.css', '/ui/css/responsive.css', '/ui/css/accessibility.css', '/ui/css/print.css',
  '/ui/js/core/theme-init.js', '/ui/js/pages/public.js', '/ui/js/pages/auth-pages.js', '/ui/js/pwa/offline-page.js', '/ui/assets/icons/icon.svg'];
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
  if (url.pathname.startsWith('/ui/') || url.pathname === '/manifest.json') {
    event.respondWith(caches.open(VERSION).then(async (cache) => {
      const hit = await cache.match(req);
      const net = fetch(req).then((res) => { if (res.ok) cache.put(req, res.clone()); return res; }).catch(() => hit);
      return hit || net;
    }));
  }
});
