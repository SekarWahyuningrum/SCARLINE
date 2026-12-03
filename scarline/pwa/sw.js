/* SCARLINE service worker.
 * Prinsip keamanan data: halaman (HTML) dan API TIDAK PERNAH disimpan di cache, karena berisi data
 * siswa dan token CSRF. Yang disimpan hanya berkas statis (CSS/JS/gambar/font) dan halaman offline. */
var VERSION = '__VERSION__';
var STATIC_CACHE = 'scarline-static-' + VERSION;
var FONT_CACHE = 'scarline-fonts-v1';
var OFFLINE_URL = '/offline';
var PRECACHE = [OFFLINE_URL, '/static/css/scarline.css', '/static/css/world.css', '/static/js/core.js', '/static/js/fx.js',
  '/static/js/pwa.js', '/static/img/favicon.svg', '/static/img/app/icon-192.png', '/static/img/app/icon-512.png'];

self.addEventListener('install', function (event) {
  event.waitUntil(caches.open(STATIC_CACHE).then(function (cache) {
    // satu berkas gagal tidak boleh menggagalkan pemasangan
    return Promise.all(PRECACHE.map(function (url) { return cache.add(new Request(url, { cache: 'reload' })).catch(function () {}); }));
  }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener('activate', function (event) {
  event.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k.indexOf('scarline-') === 0 && k !== STATIC_CACHE && k !== FONT_CACHE; })
      .map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

function staleWhileRevalidate(request, cacheName) {
  return caches.open(cacheName).then(function (cache) {
    return cache.match(request).then(function (hit) {
      var network = fetch(request).then(function (res) {
        if (res && (res.ok || res.type === 'opaque')) cache.put(request, res.clone());
        return res;
      }).catch(function () { return hit; });
      return hit || network;
    });
  });
}

self.addEventListener('fetch', function (event) {
  var req = event.request;
  if (req.method !== 'GET') return;                       // POST (jawaban, login, API) selalu langsung ke server
  var url = new URL(req.url);
  if (url.origin === self.location.origin) {
    if (url.pathname.indexOf('/static/') === 0) { event.respondWith(staleWhileRevalidate(req, STATIC_CACHE)); return; }
    if (req.mode === 'navigate') {                         // halaman: selalu dari jaringan; offline → halaman offline
      event.respondWith(fetch(req).catch(function () {
        return caches.match(OFFLINE_URL).then(function (r) { return r || new Response('Offline', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } }); });
      }));
    }
    return;                                               // /api dan lainnya: tidak disentuh
  }
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    event.respondWith(staleWhileRevalidate(req, FONT_CACHE));
  }
});
