/* SCARLINE sebagai aplikasi (PWA): daftarkan service worker dan tampilkan tombol "Pasang aplikasi". */
(function () {
  'use strict';
  var root = document.documentElement;
  var standalone = (window.matchMedia && matchMedia('(display-mode: standalone)').matches) || window.navigator.standalone === true;
  if (standalone) root.classList.add('is-app');
  var ua = navigator.userAgent || '';
  var ios = /iphone|ipad|ipod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  root.setAttribute('data-platform', ios ? 'ios' : (/android/i.test(ua) ? 'android' : 'desktop'));

  var secure = location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1';
  if ('serviceWorker' in navigator && secure) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(function () { /* web tetap berjalan tanpa SW */ });
    });
  }

  var deferred = null;
  function each(sel, fn) { Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }
  function refresh() {
    each('[data-install-app]', function (b) { b.hidden = standalone || !deferred; });
    each('[data-install-ios]', function (b) { b.hidden = standalone || !ios; });
    each('[data-installed-note]', function (b) { b.hidden = !standalone; });
    each('[data-install-unavailable]', function (b) { b.hidden = standalone || ios || !!deferred; });
  }
  window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); deferred = e; refresh(); });
  window.addEventListener('appinstalled', function () {
    deferred = null; refresh();
    if (window.SC && SC.toast) SC.toast('Aplikasi terpasang!', 'SCARLINE kini ada di layar utama perangkatmu.', 'happy');
  });
  document.addEventListener('click', function (e) {
    var btn = e.target.closest && e.target.closest('[data-install-app]');
    if (!btn || !deferred) return;
    e.preventDefault();
    deferred.prompt();
    deferred.userChoice.then(function () { deferred = null; refresh(); });
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', refresh); else refresh();
})();
