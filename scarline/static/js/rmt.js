/* SCARLINE — pembelajaran RMT di halaman misi:
 * makna (MLE meaning), rencana penyelesaian wajib (Elaborasi), langkah + validasi (Output),
 * contoh setengah jadi, dan refleksi. Semua penilaian dilakukan server. */
(function (SC) {
  'use strict';
  var el = SC.el;
  var slug = (location.pathname.match(/\/mission\/([^/?#]+)/) || [])[1];

  /* ------------------------------------------------------------ makna */
  document.querySelectorAll('[data-rmt-meaning]').forEach(function (box) {
    var btn = box.querySelector('[data-meaning-reveal]');
    btn.addEventListener('click', function () {
      box.querySelector('[data-meaning-points]').classList.remove('hidden');
      btn.hidden = true;
      SC.sfx('click');
      gateChanged();
    });
  });

  /* ------------------------------------------------------------ langkah & validasi */
  function initSolution(card) {
    var sol = card.querySelector('[data-solution]');
    var items = sol.querySelectorAll('[data-steps] li');
    var validate = sol.querySelector('[data-validate]');
    var next = sol.querySelector('[data-next-step]');
    var shown = 0;
    function reveal(n) {
      shown = Math.min(items.length, n);
      items.forEach(function (li, i) { li.classList.toggle('show', i < shown); });
      if (shown >= items.length) { next.disabled = true; validate.classList.remove('hidden'); renderTable(validate); }
    }
    next.addEventListener('click', function () { reveal(shown + 1); });
    sol.querySelector('[data-all-steps]').addEventListener('click', function () { reveal(items.length); });
  }
  function unlockSolution(card) {
    var sol = card.querySelector('[data-solution]');
    sol.classList.remove('locked');
    var msg = sol.querySelector('.rmt-lock-msg'); if (msg) msg.hidden = true;
    sol.querySelector('.rmt-solution').hidden = false;
  }

  /* Tabel x–y untuk mencocokkan persamaan dengan representasi tabel (psychological tool). */
  function renderTable(box) {
    var host = box.querySelector('[data-rmt-table]');
    if (!host || host.firstChild) return;
    var t = JSON.parse(host.getAttribute('data-rmt-table'));
    var m = SC.parseNum(t.m), c = SC.parseNum(t.c);
    var tb = el('table', { class: 'data mini' });
    var hx = el('tr', {}, [el('th', { text: 'x' })]), hy = el('tr', {}, [el('th', { text: 'y = ' + SC.eq(m, c).slice(4) })]);
    t.x.forEach(function (x) { hx.appendChild(el('td', { text: SC.fmt(x) })); hy.appendChild(el('td', { text: SC.fmt(m * x + c) })); });
    tb.appendChild(hx); tb.appendChild(hy);
    host.appendChild(el('div', { class: 'table-wrap' }, [tb]));
  }

  /* ------------------------------------------------------------ rencana (Elaborasi) */
  document.querySelectorAll('[data-rmt-example]').forEach(function (card) {
    initSolution(card);
    var form = card.querySelector('[data-plan]');
    if (card.getAttribute('data-done')) return;
    var order = [];
    var orderBox = form.querySelector('[data-order]');
    function paintOrder() {
      orderBox.querySelectorAll('.order-item').forEach(function (b) {
        var pos = order.indexOf(b.getAttribute('data-key'));
        b.classList.toggle('picked', pos >= 0);
        b.querySelector('.order-no').textContent = pos >= 0 ? String(pos + 1) : '';
        b.setAttribute('aria-pressed', pos >= 0 ? 'true' : 'false');
      });
    }
    orderBox.addEventListener('click', function (e) {
      var b = e.target.closest('.order-item'); if (!b) return;
      var k = b.getAttribute('data-key'), pos = order.indexOf(k);
      if (pos >= 0) order.splice(pos, 1); else order.push(k);
      paintOrder(); SC.sfx('click');
    });
    form.querySelector('[data-order-reset]').addEventListener('click', function () { order = []; paintOrder(); });

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var btn = form.querySelector('button[type=submit]');
      var known = [].map.call(form.querySelectorAll('input[name=known]:checked'), function (i) { return +i.value; });
      var asked = form.querySelector('input[name=asked]:checked');
      var strategy = form.querySelector('input[name=strategy]:checked');
      SC.busy(btn, true, 'Memeriksa...');
      SC.api('/api/rmt/plan', {
        lesson: slug, example: +card.getAttribute('data-rmt-example'), known: known,
        asked: asked ? +asked.value : null, strategy: strategy ? +strategy.value : null,
        order: order.map(Number), reason: form.elements.reason.value
      }).then(function (r) {
        SC.busy(btn, false);
        if (!r.ok) { SC.toast('Gagal memeriksa', r.data.error || 'Coba lagi.', 'think'); return; }
        var d = r.data;
        Object.keys(d.parts).forEach(function (k) {
          var fb = form.querySelector('[data-fb="' + k + '"]');
          fb.textContent = d.parts[k].ok ? '✓ Tepat' : d.parts[k].feedback;
          fb.className = 'rmt-fb ' + (d.parts[k].ok ? 'ok' : 'bad');
        });
        var diag = form.querySelector('[data-diag]');
        diag.innerHTML = '';
        if (d.diagnoses.length) {
          diag.appendChild(el('p', { class: 'small', html: '<b>Diagnosis SCAR:</b>' }));
          d.diagnoses.forEach(function (x) { diag.appendChild(el('p', { class: 'small' }, [el('span', { class: 'phase-chip ph-' + x.phase, text: x.label }), ' ' + x.detail])); });
        }
        form.querySelector('[data-attempt]').textContent = d.all_correct ? '' : 'Percobaan ' + d.attempt + ' dari ' + d.max_attempts + '.';
        SC.sfx(d.all_correct ? 'correct' : 'wrong');
        if (d.unlocked) showModel(card, d);
        else if (!d.parts.reason.ok && d.attempt >= d.max_attempts) SC.toast('Tuliskan alasanmu', 'Rencana yang benar akan ditunjukkan setelah kamu menulis alasan singkat.', 'hint');
      });
    });
  });

  function showModel(card, d) {
    var model = card.querySelector('[data-model]');
    model.classList.remove('hidden');
    model.innerHTML = '';
    model.appendChild(el('p', { html: d.all_correct ? '<b>Rencanamu tepat!</b> Sekarang jalankan rencanamu pada langkah penyelesaian di bawah.' : '<b>Bandingkan dengan rencana SCAR</b>, lalu lanjutkan ke langkah penyelesaian.' }));
    var m = d.model;
    var dl = el('dl', { class: 'rmt-input' }, [
      el('dt', { text: 'Diketahui' }), el('dd', { text: m.known.join('; ') }),
      el('dt', { text: 'Ditanya' }), el('dd', { text: m.asked }),
      el('dt', { text: 'Strategi' }), el('dd', { text: m.strategy }),
      el('dt', { text: 'Urutan' }), el('dd', {}, [el('ol', {}, m.steps.map(function (s) { return el('li', { text: s }); }))]),
      el('dt', { text: 'Alasan' }), el('dd', { text: m.reason })
    ]);
    model.appendChild(dl);
    card.querySelector('[data-plan]').hidden = true;
    card.setAttribute('data-done', '1');
    unlockSolution(card);
    gateChanged();
    model.scrollIntoView({ behavior: SC.reducedMotion() ? 'auto' : 'smooth', block: 'start' });
  }

  /* ------------------------------------------------------------ contoh setengah jadi */
  document.querySelectorAll('[data-faded-form]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var answers = {};
      form.querySelectorAll('input.blank').forEach(function (i) { answers[i.name] = i.value; });
      var btn = form.querySelector('button[type=submit]');
      SC.busy(btn, true, 'Memeriksa...');
      SC.api('/api/rmt/faded', { lesson: slug, answers: answers }).then(function (r) {
        SC.busy(btn, false);
        if (!r.ok) { SC.toast('Gagal memeriksa', r.data.error || 'Coba lagi.', 'think'); return; }
        Object.keys(r.data.results).forEach(function (k) {
          var res = r.data.results[k], input = form.querySelector('input[name="' + k + '"]'), fb = form.querySelector('[data-faded-fb="' + k + '"]');
          input.classList.toggle('ok', res.ok); input.classList.toggle('bad', !res.ok);
          fb.innerHTML = res.ok ? '✓' : (res.label ? '<span class="phase-chip ph-' + res.phase + '">' + res.label + '</span> ' : '') + SC.esc(res.feedback);
          fb.className = 'faded-fb ' + (res.ok ? 'ok' : 'bad');
        });
        var done = form.querySelector('[data-faded-done]');
        if (r.data.all_correct) { done.textContent = '✓ ' + r.data.conclusion; done.classList.remove('hidden'); SC.sfx('correct'); state.fadedDone = true; gateChanged(); }
        else { done.classList.add('hidden'); SC.sfx('wrong'); }
      });
    });
  });

  /* ------------------------------------------------------------ refleksi */
  document.querySelectorAll('[data-reflect-form]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var data = { lesson: slug };
      form.querySelectorAll('textarea').forEach(function (t) { data[t.name] = t.value; });
      form.querySelectorAll('[data-rf-err]').forEach(function (s) { s.textContent = ''; });
      var btn = form.querySelector('button[type=submit]'), msg = form.querySelector('[data-reflect-msg]');
      SC.busy(btn, true, 'Menyimpan...');
      SC.api('/api/rmt/reflection', data).then(function (r) {
        SC.busy(btn, false);
        if (!r.ok) {
          msg.textContent = r.data.error || 'Gagal menyimpan.';
          Object.keys(r.data.fields || {}).forEach(function (k) { var s = form.querySelector('[data-rf-err="' + k + '"]'); if (s) s.textContent = r.data.fields[k]; });
          return;
        }
        msg.textContent = '✓ Refleksi tersimpan di akunmu.';
        SC.sfx('correct');
        SC.toast('Refleksi tersimpan', 'Terima kasih sudah merenungkan cara berpikirmu!', 'happy');
        if (SC.onReflectionSaved) SC.onReflectionSaved();
      });
    });
  });

  /* ------------------------------------------------------------ representasi bertahap (psychological tools) */
  document.querySelectorAll('[data-rmt-repr]').forEach(function (box) {
    var steps = box.querySelectorAll('[data-repr-step]'), btn = box.querySelector('[data-repr-next]');
    var labels = ['Tampilkan tabel →', 'Tampilkan grafik →', 'Tampilkan persamaan →'];
    var shown = 1;
    btn.addEventListener('click', function () {
      if (shown < steps.length) { steps[shown].classList.remove('hidden'); steps[shown].classList.add('flash-in'); shown++; SC.sfx('click'); }
      if (shown >= steps.length) { btn.hidden = true; state.reprDone = true; gateChanged(); }
      else btn.textContent = labels[shown - 1];
    });
  });

  /* ------------------------------------------------------------ coba hitung (kasus nyata) */
  document.querySelectorAll('[data-try]').forEach(function (box) {
    var input = box.querySelector('[data-try-input]'), msg = box.querySelector('[data-try-msg]');
    box.querySelector('[data-try-check]').addEventListener('click', function () {
      var raw = input.value.trim().replace(/^rp/i, '').replace(/\.(?=\d{3}(\D|$))/g, '');
      var v = SC.parseNum(raw);
      if (!isFinite(v)) { msg.textContent = 'Tulis hasilmu sebagai angka, misalnya 23000 atau 23.000.'; return; }
      var ok = Math.abs(v - (+box.getAttribute('data-try'))) < 1e-9;
      msg.innerHTML = ok ? '<b style="color:var(--green)">Tepat!</b> Bandingkan caramu dengan langkah di bawah, lalu periksa validasinya.'
                         : '<b style="color:var(--red)">Belum tepat.</b> Periksa lagi rencanamu: nilai awal (c) dan laju perubahan (m). Lihat langkah di bawah.';
      SC.sfx(ok ? 'correct' : 'wrong');
    });
  });

  /* ------------------------------------------------------------ alur fase A–E */
  var app = document.querySelector('[data-phase-app]');
  var state = { reprDone: false, fadedDone: false, quizPassed: false };
  function gateChanged() { if (app && SC._phaseRefresh) SC._phaseRefresh(); }
  if (app) (function () {
    var KEYS = ['A', 'B', 'C', 'D', 'E'];
    var review = !!app.getAttribute('data-review'), v3 = !!app.getAttribute('data-v3');
    state.fadedDone = !!app.getAttribute('data-faded-done');
    state.quizPassed = !!app.getAttribute('data-quiz-passed');
    var completed = {};
    var storeKey = 'scarline-phase-' + slug;
    var local = null;
    try { local = JSON.parse(localStorage.getItem(storeKey) || 'null'); } catch (e) { local = null; }
    JSON.parse(app.getAttribute('data-completed') || '[]').forEach(function (k) { completed[k] = true; });
    if (!v3 && local && local.completed) local.completed.forEach(function (k) { completed[k] = true; });
    var screens = {}, dots = {};
    app.querySelectorAll('[data-phase-key]').forEach(function (s) { screens[s.getAttribute('data-phase-key')] = s; });
    app.querySelectorAll('[data-goto]').forEach(function (d) { dots[d.getAttribute('data-goto')] = d; });
    var prev = app.querySelector('[data-phase-prev]'), next = app.querySelector('[data-phase-next]'), gateEl = app.querySelector('[data-phase-gate]');
    var fill = app.querySelector('[data-phase-fill]');
    var cur = app.getAttribute('data-initial') || 'A';
    if (!v3 && local && local.phase) cur = local.phase;

    function plansDone() {
      var all = app.querySelectorAll('[data-rmt-example]'), n = 0;
      all.forEach(function (c) { if (c.getAttribute('data-done')) n++; });
      var cnt = app.querySelector('[data-plan-count]'); if (cnt) cnt.textContent = n;
      return n === all.length;
    }
    function gate(k) {
      if (review || completed[k]) return { ok: true };
      if (k === 'A') return document.querySelector('[data-meaning-points]:not(.hidden)') ? { ok: true } : { ok: false, msg: 'Jawab atau buka dulu pertanyaan “mengapa materi ini penting”.' };
      if (k === 'B') return state.reprDone ? { ok: true } : { ok: false, msg: 'Buka keempat cara melihat hubungan: kata-kata, tabel, grafik, dan persamaan.' };
      if (k === 'C') return plansDone() ? { ok: true } : { ok: false, msg: 'Susun dan periksa rencana untuk setiap contoh terlebih dahulu.' };
      if (k === 'D') {
        if (!state.fadedDone) return { ok: false, msg: 'Lengkapi contoh setengah jadi sampai semua isian benar.' };
        return state.quizPassed ? { ok: true } : { ok: false, msg: 'Lulus mini quiz (minimal 2 benar) untuk lanjut ke refleksi.' };
      }
      return { ok: true };
    }
    function reachable(k) {
      var i = KEYS.indexOf(k);
      for (var j = 0; j < i; j++) if (!gate(KEYS[j]).ok) return false;
      return true;
    }
    function persist() {
      var done = KEYS.filter(function (k) { return completed[k]; });
      try { localStorage.setItem(storeKey, JSON.stringify({ phase: cur, completed: done })); } catch (e) { /* abaikan */ }
      if (v3) SC.api('/api/rmt/phase', { lesson: slug, phase: cur, completed: done });
    }
    function refresh() {
      var i = KEYS.indexOf(cur);
      KEYS.forEach(function (k, j) {
        var d = dots[k];
        d.classList.toggle('current', k === cur);
        d.classList.toggle('done', !!completed[k] || (j < i));
        var can = reachable(k);
        d.classList.toggle('locked', !can);
        d.disabled = !can;
        if (k === cur) d.setAttribute('aria-current', 'step'); else d.removeAttribute('aria-current');
      });
      fill.style.width = (i * 100 / (KEYS.length - 1)) + '%';
      prev.disabled = i === 0;
      next.hidden = i === KEYS.length - 1;
      var g = gate(cur);
      gateEl.textContent = i === KEYS.length - 1 ? '' : (g.ok ? '✓ Siap lanjut ke Fase ' + KEYS[i + 1] : g.msg);
      gateEl.className = 'phase-gate small ' + (g.ok ? 'ok' : '');
      next.classList.toggle('is-disabled', !g.ok);
    }
    SC._phaseRefresh = refresh;
    function show(k, focus) {
      if (!screens[k]) k = 'A';
      if (!reachable(k)) { k = KEYS.filter(reachable).pop(); }
      cur = k;
      KEYS.forEach(function (key) { screens[key].hidden = key !== k; });
      refresh();
      if (focus) {
        app.scrollIntoView({ behavior: SC.reducedMotion() ? 'auto' : 'smooth', block: 'start' });
        var h = screens[k].querySelector('h2'); if (h) { h.setAttribute('tabindex', '-1'); h.focus({ preventScroll: true }); }
      }
      screens[k].classList.remove('phase-enter'); void screens[k].offsetWidth; screens[k].classList.add('phase-enter');
    }
    next.addEventListener('click', function () {
      var g = gate(cur);
      if (!g.ok) { gateEl.classList.add('shake'); setTimeout(function () { gateEl.classList.remove('shake'); }, 450); SC.sfx('wrong'); return; }
      completed[cur] = true;
      var i = KEYS.indexOf(cur);
      show(KEYS[i + 1], true);
      persist();
      SC.sfx('click');
    });
    prev.addEventListener('click', function () { var i = KEYS.indexOf(cur); if (i > 0) { show(KEYS[i - 1], true); persist(); } });
    KEYS.forEach(function (k) { dots[k].addEventListener('click', function () { if (reachable(k)) { show(k, true); persist(); } }); });
    SC.onQuizPassed = function () { state.quizPassed = true; refresh(); };
    show(cur, false);
  })();
})(window.SC);
