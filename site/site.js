(function () {
  'use strict';
  function copied(button) {
    if (button.dataset.copying) return;
    var label = button.querySelector('.btn-label') || button;
    var original = label.textContent;
    button.dataset.copying = 'true';
    label.textContent = 'Copied';
    setTimeout(function () {
      label.textContent = original;
      delete button.dataset.copying;
    }, 1600);
  }
  function legacyCopy(text, done) {
    var area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.top = '0';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (err) {}
    document.body.removeChild(area);
    if (ok) done();
  }
  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { legacyCopy(text, done); });
      return;
    }
    legacyCopy(text, done);
  }
  document.addEventListener('click', function (e) {
    var hit = e.target && e.target.closest ? e.target.closest('[data-jump]') : null;
    if (hit) {
      var target = document.querySelector(hit.getAttribute('data-jump'));
      if (target) {
        var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        target.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' });
      }
    }
    var copy = e.target && e.target.closest ? e.target.closest('.cmd .btn') : null;
    if (copy) {
      var code = copy.closest('.cmd').querySelector('.cmd-code');
      if (code) copyText(code.textContent, function () { copied(copy); });
    }
  });
})();

(function () {
  'use strict';
  var board = document.querySelector('.switchboard');
  if (!board) return;
  var roots = Array.prototype.slice.call(board.querySelectorAll('.sb-root'));
  var count = board.querySelector('.sb-roots-head span:last-child');
  function sync() {
    var linked = 0;
    roots.forEach(function (root) {
      var toggle = root.querySelector('.tgl');
      var state = root.querySelector('.sb-state');
      var on = toggle.getAttribute('data-state') === 'on';
      toggle.setAttribute('aria-checked', on ? 'true' : 'false');
      root.classList.toggle('is-off', !on);
      state.textContent = on ? 'on' : 'off';
      state.className = 'sb-state ' + (on ? 'on' : 'off');
      if (on) linked++;
    });
    count.textContent = linked + ' of ' + roots.length + ' linked';
  }
  board.addEventListener('click', function (e) {
    var toggle = e.target && e.target.closest ? e.target.closest('.tgl') : null;
    if (!toggle || !board.contains(toggle)) return;
    toggle.setAttribute('data-state', toggle.getAttribute('data-state') === 'on' ? 'off' : 'on');
    sync();
  });
  sync();
})();

(function () {
  var cv = document.getElementById('dither-field');
  if (!cv || !cv.getContext) return;
  var ctx = cv.getContext('2d');
  if (!ctx) return;
  var ALPHA = 88;
  var FRAME_MS = 40;
  var BAYER = new Float32Array(64);
  (function () {
    var M = [[0,32,8,40,2,34,10,42],[48,16,56,24,50,18,58,26],[12,44,4,36,14,46,6,38],[60,28,52,20,62,30,54,22],[3,35,11,43,1,33,9,41],[51,19,59,27,49,17,57,25],[15,47,7,39,13,45,5,37],[63,31,55,23,61,29,53,21]];
    for (var y = 0; y < 8; y++) for (var x = 0; x < 8; x++) BAYER[(y << 3) | x] = (M[y][x] + 0.5) / 64;
  })();
  function hash2(ix, iy) {
    var h = (Math.imul(ix | 0, 374761393) + Math.imul(iy | 0, 668265263)) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  }
  function vnoise(x, y) {
    var ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
    var ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
    var a = hash2(ix, iy), b = hash2(ix + 1, iy), c = hash2(ix, iy + 1), d = hash2(ix + 1, iy + 1);
    return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy;
  }
  function fbm(x, y, oct) {
    var s = 0, a = 0.5, n = 0;
    for (var i = 0; i < oct; i++) { s += a * vnoise(x, y); n += a; x = x * 2.03 + 17.3; y = y * 2.03 + 9.7; a *= 0.5; }
    return s / n;
  }
  function sstep(a, b, t) { t = Math.max(0, Math.min(1, (t - a) / (b - a))); return t * t * (3 - 2 * t); }
  function accentRGB() {
    var raw = (getComputedStyle(document.documentElement).getPropertyValue('--color-accent') || '').trim();
    if (raw.charAt(0) === '#') {
      if (raw.length === 4) raw = '#' + raw.charAt(1) + raw.charAt(1) + raw.charAt(2) + raw.charAt(2) + raw.charAt(3) + raw.charAt(3);
      if (raw.length >= 7) return [parseInt(raw.slice(1, 3), 16), parseInt(raw.slice(3, 5), 16), parseInt(raw.slice(5, 7), 16)];
    }
    return [233, 180, 76];
  }
  function density(X, Y, heroTop, finalTop, t) {
    t *= 2;
    var d = 0.0024 + 0.010 * sstep(0.32, 0.8, fbm(X / 240 + 9.1 + t * 0.027, Y / 240 + 4.3 + t * 0.014, 4));
    var hx = (X - (1040 + 24 * Math.sin(t * 0.26))) / 360, hy = (Y - (heroTop + 205 + 10 * Math.sin(t * 0.2 + 1.2))) / 125;
    var he = 1 - hx * hx - hy * hy;
    if (he > 0) {
      he = he * he;
      var hn = fbm(X / 110 + 11.7 + t * 0.036, Y / 110 + 2.4 + t * 0.02, 4);
      var hd = he * (0.009 + 0.085 * sstep(0.3, 0.7, hn));
      if (hd > d) d = hd;
    }
    var fx = (X - (420 + 30 * Math.sin(t * 0.23 + 2.1))) / 520, fy = (Y - (finalTop + 200 + 11 * Math.sin(t * 0.17 + 0.4))) / 245;
    var fe = 1 - fx * fx - fy * fy;
    if (fe > 0) {
      fe = fe * fe;
      var fn = fbm(X / 125 + 33.8 + t * 0.03, Y / 125 + 6.2 + t * 0.016, 4);
      var fd = fe * (0.005 + 0.058 * sstep(0.28, 0.7, fn));
      if (fd > d) d = fd;
    }
    return d;
  }
  function nowMs() { return window.performance && performance.now ? performance.now() : Date.now(); }
  var state = { c: 0, r: 0, sc: 1, heroTop: 0, finalTop: 0, img: null, u32: null, rows: 0, start: nowMs(), last: 0, raf: 0, running: false, reduce: false, timer: 0 };
  function paint(rowStart, rows, t) {
    if (!state.img || rows > state.rows || rows < 1) return;
    var c = state.c, sc = state.sc, u32 = state.u32;
    u32.fill(0);
    var col = accentRGB();
    var packed = ((ALPHA << 24) | (col[2] << 16) | (col[1] << 8) | col[0]) >>> 0;
    var step = 8, gw = Math.ceil(c / step) + 1, gh = Math.ceil(rows / step) + 1;
    var g = new Float32Array(gw * gh);
    for (var gy = 0; gy < gh; gy++) for (var gx = 0; gx < gw; gx++) g[gy * gw + gx] = density(gx * step * sc, (rowStart + gy * step) * sc, state.heroTop, state.finalTop, t);
    for (var yy = 0; yy < rows; yy++) {
      var gyf = yy / step, iy = gyf | 0, ty = gyf - iy;
      for (var x = 0; x < c; x++) {
        var gxf = x / step, ix = gxf | 0, tx = gxf - ix;
        var a = g[iy * gw + ix], b = g[iy * gw + ix + 1], cc = g[(iy + 1) * gw + ix], dd = g[(iy + 1) * gw + ix + 1];
        var de = a + (b - a) * tx + (cc - a) * ty + (a - b - cc + dd) * tx * ty;
        if (de > BAYER[(((rowStart + yy) & 7) << 3) | (x & 7)]) u32[yy * c + x] = packed;
      }
    }
  }
  function renderFull(t) {
    state.rows = Math.min(state.r, Math.ceil(window.innerHeight || document.documentElement.clientHeight || 900) + 2);
    state.img = ctx.createImageData(state.c, state.rows);
    state.u32 = new Uint32Array(state.img.data.buffer);
    for (var y = 0; y < state.r; y += state.rows) {
      var rows = Math.min(state.rows, state.r - y);
      paint(y, rows, t);
      ctx.putImageData(state.img, 0, y, 0, 0, state.c, rows);
    }
  }
  function renderView(t) {
    if (!state.img) return;
    var y0 = Math.max(0, Math.floor(window.pageYOffset || document.documentElement.scrollTop || 0));
    var rows = Math.min(state.rows, state.r - y0, Math.ceil(window.innerHeight || document.documentElement.clientHeight || 900) + 2);
    if (rows < 1) return;
    paint(y0, rows, t);
    ctx.putImageData(state.img, 0, y0, 0, 0, state.c, rows);
  }
  function measure() {
    var width = document.documentElement.clientWidth || window.innerWidth;
    var height = Math.max(document.documentElement.scrollHeight, document.body.scrollHeight || 0);
    if (width < 1 || height < 1) return;
    var sc = 1440 / width;
    var sy = window.pageYOffset || document.documentElement.scrollTop || 0;
    var hero = document.querySelector('.hero'), fin = document.getElementById('get-started');
    state.c = width; state.r = height; state.sc = sc;
    state.heroTop = hero ? (hero.getBoundingClientRect().top + sy) * sc : 69;
    state.finalTop = fin ? (fin.getBoundingClientRect().top + sy) * sc : Math.max(0, height * sc - 511);
    cv.width = width; cv.height = height;
    renderFull((nowMs() - state.start) / 1000);
  }
  function scheduleFull() {
    if (state.timer) clearTimeout(state.timer);
    state.timer = setTimeout(function () { state.timer = 0; measure(); }, 120);
  }
  function animate() {
    if (!state.running) return;
    var now = nowMs();
    if (now - state.last >= FRAME_MS) { state.last = now; renderView((now - state.start) / 1000); }
    state.raf = requestAnimationFrame(animate);
  }
  function startMotion() {
    if (state.running || state.reduce) return;
    state.running = true; state.last = 0; state.raf = requestAnimationFrame(animate);
  }
  function stopMotion() {
    state.running = false;
    if (state.raf) cancelAnimationFrame(state.raf);
    state.raf = 0;
  }
  var motionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
  function syncMotion() {
    state.reduce = !!(motionQuery && motionQuery.matches);
    if (state.reduce) { stopMotion(); renderFull((nowMs() - state.start) / 1000); }
    else startMotion();
  }
  window.addEventListener('resize', scheduleFull);
  window.addEventListener('load', scheduleFull);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(scheduleFull);
  if (window.ResizeObserver) new ResizeObserver(scheduleFull).observe(document.body);
  if (motionQuery) {
    if (motionQuery.addEventListener) motionQuery.addEventListener('change', syncMotion);
    else if (motionQuery.addListener) motionQuery.addListener(syncMotion);
  }
  measure();
  state.reduce = !!(motionQuery && motionQuery.matches);
  if (state.reduce) renderFull((nowMs() - state.start) / 1000);
  else startMotion();
})();
