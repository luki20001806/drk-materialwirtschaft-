// Hält die App-Dateien zwischen, damit sie schnell startet und auch bei schlechtem Netz öffnet.
// Daten kommen immer live vom Server; nur die Programmdateien werden zwischengespeichert.
const CACHE = 'drk-mat-v2';
const KEEP = [/^https:\/\/cdnjs\.cloudflare\.com\//, /^https:\/\/cdn\.jsdelivr\.net\//];
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET') return;
  const own = u.origin === location.origin;
  if (!own && !KEEP.some(x => x.test(r.url))) return;
  e.respondWith((own ? fetch(r.url, { cache: 'no-cache', credentials: 'same-origin' }) : fetch(r)).then(res => { if (res.ok) { const c = res.clone(); caches.open(CACHE).then(ca => ca.put(r, c)); } return res; })
    .catch(() => caches.match(r, { ignoreSearch: own }).then(m => m || (r.mode === 'navigate' ? caches.match('./') : Response.error()))));
});
