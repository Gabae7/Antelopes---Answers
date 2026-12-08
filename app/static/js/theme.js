/*
 * Antelopes & Answers - "Desert Southwest" pixel-art theme.
 *
 * Draws an animated pixel-art desert behind every page (retro striped sun or
 * moon, mesas, saguaros, a tumbleweed and a running pronghorn, plus stars and
 * shooting stars in dark mode) and an antelope mascot that pages can control:
 *
 *     AAA.mascot('idle' | 'cheer' | 'sad' | 'hidden', 'optional speech bubble text')
 *
 * A page picks its starting mascot state with <body data-mascot="..."
 * data-bubble="...">. Everything is drawn in code at low resolution and scaled
 * up, so there are no image files and it runs fine on a Raspberry Pi.
 * If the device has "reduce motion" turned on, the scene is drawn once and
 * stays still.
 */
(function () {
  'use strict';

  var sceneCanvas = document.getElementById('aaa-scene');
  var mascotCanvas = document.getElementById('aaa-mascot');
  var bubbleEl = document.getElementById('aaa-bubble');
  if (!sceneCanvas || !sceneCanvas.getContext) return;

  var sc = sceneCanvas.getContext('2d');
  var mc = mascotCanvas.getContext('2d');
  var motionQuery = window.matchMedia ? matchMedia('(prefers-reduced-motion: reduce)') : null;
  var reduce = !!(motionQuery && motionQuery.matches);

  var W = 80, H = 160, SCALE = 5;           // logical scene size + pixel size (recomputed on resize)
  var mood = document.body.getAttribute('data-mascot') || 'hidden';
  var bubble = document.body.getAttribute('data-bubble') || '';

  /* ---------- colors (built from the app's light/dark palettes) ---------- */
  var PAL = {
    light: {
      sky: ['#9d86c6', '#b19bd0', '#c6a8d2', '#d8b6cf'],
      sunHi: '#fbe98a', sun: '#f5d547', sun2: '#f0a35e',
      mesa: '#8a6fb8', mesa2: '#6b4ca5', mid: '#7353ab', strata: '#5f3f9c', near: '#552b9a', ground: '#43207f',
      cactus: '#2b1650', weed: '#7a5a3a', deer: { b: '#d9b06a', d: '#5a3a1e', w: '#f4e8d0' }
    },
    dark: {
      sky: ['#232222', '#2b2930', '#352e3e', '#40334c'],
      sunHi: '#ffffff', sun: '#e8e1f2', sun2: '#c9bde0',
      mesa: '#3a2a4e', mesa2: '#401665', mid: '#401665', strata: '#2e0f4a', near: '#331052', ground: '#260c3d',
      cactus: '#1a1414', weed: '#5a4330', deer: { b: '#b58f55', d: '#3e2814', w: '#d6c8ad' }
    }
  };
  function mode() { return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'; }

  /* ---------- drawing helpers ---------- */
  function R(c, x, y, w, h, col) { c.fillStyle = col; c.fillRect(Math.round(x), Math.round(y), w, h); }
  function rng(seed) {
    return function () {
      seed |= 0; seed = seed + 0x6D2B79F5 | 0;
      var t = Math.imul(seed ^ seed >>> 15, 1 | seed);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function sprite(c, rows, x, y, map) {
    for (var j = 0; j < rows.length; j++) {
      var row = rows[j];
      for (var i = 0; i < row.length; i++) {
        var col = map[row[i]];
        if (col) R(c, x + i, y + j, 1, 1, col);
      }
    }
  }

  /* running pronghorn (2 frames) */
  var RUN_TOP = ['...........d..', '..........dd..', '.........bbbb.', '.........bbdbb',
                 'd.bbbbbbbbb...', '.bbbbbbbbbb...', '.bwwwwwwwbb...'];
  var RUN_A = RUN_TOP.concat(['b.........b...', 'd..........d..']);
  var RUN_B = RUN_TOP.concat(['..b......b....', '..d......d....']);

  /* ---------- the desert scene ---------- */
  function drawScene(c, t, m) {
    var p = PAL[m];
    var horizon = H - 48;

    // sky, in bands with a dithered seam between each
    var bh = horizon / p.sky.length;
    p.sky.forEach(function (col, i) {
      R(c, 0, i * bh, W, Math.ceil(bh) + 1, col);
      if (i > 0) for (var x = 0; x < W; x += 2) R(c, x + (i % 2), Math.round(i * bh) - 1, 1, 1, col);
    });

    if (m === 'dark') {
      // twinkling stars
      var r = rng(11), n = Math.round(W * Math.max(0, H - 80) / 110);
      for (var s = 0; s < n; s++) {
        var sx = Math.floor(r() * W), sy = Math.floor(r() * (H - 80)), sp = 1 + r() * 2, ph = r() * 6;
        var on = Math.sin(t * sp + ph);
        if (on > -0.3) R(c, sx, sy, 1, 1, on > 0.6 ? '#ffffff' : '#9c8fb8');
      }
      // occasional shooting star
      var k = (t % 7) / 0.8;
      if (k < 1) {
        var hx = W * 0.88 - k * 40, hy = 8 + k * 20;
        for (var q = 0; q < 6; q++) R(c, hx + q * 2, hy - q, 1, 1, q ? '#9c8fb8' : '#ffffff');
      }
    }

    // striped retro sun (moon at night) sinking behind the mesas
    var cx = Math.round(W / 2), cy = H - 60, rad = Math.min(24, Math.max(15, Math.round(W * 0.1)));
    for (var y = -rad; y <= rad; y++) {
      if (y > 2 && (y % 4 === 0 || (y > 9 && y % 4 === 1))) continue;
      var w = Math.round(Math.sqrt(rad * rad - y * y));
      R(c, cx - w, cy + y, w * 2 + 1, 1, y < -4 ? p.sunHi : (y < 6 ? p.sun : p.sun2));
    }

    // mesas (flat tops, stepped sides)
    function mesa(x0, x1, top, col) {
      for (var x = x0; x < x1; x++) {
        var e = Math.min(x - x0, x1 - 1 - x);
        var yy = top + Math.max(0, 4 - e) * 2;
        R(c, x, yy, 1, H - yy, col);
      }
    }
    mesa(-4, Math.round(W * 0.32), H - 62, p.mesa);
    mesa(Math.round(W * 0.68), W + 6, H - 66, p.mesa);
    mesa(Math.round(W * 0.18), Math.round(W * 0.42), H - 54, p.mesa2);
    if (W > 140) mesa(Math.round(W * 0.6), Math.round(W * 0.8), H - 56, p.mesa2);

    // canyon floor with strata dashes
    R(c, 0, horizon, W, H - horizon, p.mid);
    for (var yy2 = horizon + 4; yy2 < H - 28; yy2 += 4)
      for (var x2 = (yy2 % 8); x2 < W; x2 += 8) R(c, x2, yy2, 4, 1, p.strata);
    R(c, 0, H - 28, W, 28, p.near);

    // saguaros
    function cactus(x, base, h) {
      x = Math.round(x);
      R(c, x, base - h, 2, h, p.cactus);
      R(c, x - 3, base - h + 5, 1, 4, p.cactus); R(c, x - 3, base - h + 8, 3, 1, p.cactus);
      R(c, x + 4, base - h + 3, 1, 5, p.cactus); R(c, x + 2, base - h + 7, 3, 1, p.cactus);
    }
    cactus(W * 0.4, H - 26, 16); cactus(W * 0.62, H - 26, 11);
    if (W > 140) { cactus(W * 0.12, H - 26, 13); cactus(W * 0.88, H - 26, 15); }

    // tumbleweed rolling right-to-left now and then
    var tw = ((t + 4) % 11) / (4 * Math.max(1, W / 80));
    if (tw < 1) {
      var tx = W + 4 - tw * (W + 12), ty = H - 32 - Math.abs(Math.sin(tw * 18 * Math.max(1, W / 80))) * 4;
      var f = Math.floor(t * 6) % 2;
      sprite(c, f ? ['.ww.', 'w.ww', 'ww.w', '.ww.'] : ['.ww.', 'ww.w', 'w.ww', '.ww.'], tx, ty, { w: p.weed });
    }

    // pronghorn sprinting left-to-right now and then (speed scales with width)
    var dur = 3 * Math.max(1, W / 80), rp = (t % (dur + 8)) / dur;
    if (rp <= 1) {
      var fr = Math.floor(t * 8) % 2;
      sprite(c, fr ? RUN_A : RUN_B, -16 + rp * (W + 20), H - 27 - 9 - (fr ? 1 : 0), p.deer);
    }

    // foreground
    R(c, 0, H - 12, W, 12, p.ground);
    for (var x3 = 2; x3 < W; x3 += 7) R(c, x3, H - 10 + (x3 % 4), 2, 1, p.strata);
  }

  /* ---------- the mascot ---------- */
  var M_BASE = ['.h............h.', '.hh..........hh.', '..h..........h..', '..hh........hh..', '...h........h...',
    'ee..ffffffff..ee', '.eeeffffffffeee.', '....ffffffff....', '....fxkffxkf....', '....fkkffkkf....',
    '....ffffffff....', '....ffmmmmff....', '.....ffffff.....', '....pppppppp....', '...bbbbbbbbbb...',
    '...bbwwwwwwbb...', '...bbwwwwwwbb...', '....dd....dd....'];
  var M_COL = { h: '#6b4423', e: '#b88a4a', f: '#d9b06a', k: '#1e1a22', x: '#ffffff', m: '#3a2a1a', r: '#e07a8a',
    p: '#552b9a', b: '#c99a52', w: '#f4e8d0', d: '#5a3a1e', t: '#7fc8f0' };

  function mascotRows(md, blink) {
    var r = M_BASE.slice();
    if (md === 'cheer') {            // happy squint, big open mouth, ears perked up
      r[4] = 'e..h........h..e'; r[5] = '.e..ffffffff..e.'; r[6] = '..eeffffffffee..';
      r[8] = '....ffffffff....'; r[9] = '....fkkffkkf....';
      r[11] = '....fmmmmmmf....'; r[12] = '.....fmrrmf.....';
    } else if (md === 'sad') {       // droopy ears, frown
      r[5] = '....ffffffff....'; r[6] = '.eeeffffffffeee.'; r[7] = 'ee..ffffffff..ee';
      r[8] = '....ffffffff....'; r[9] = '....fkkffkkf....';
      r[11] = '....fffmmfff....'; r[12] = '.....fmffmf.....';
    } else if (blink) {
      r[8] = '....ffffffff....'; r[9] = '....fkkffkkf....';
    }
    return r;
  }

  function drawMascot(c, t, md) {
    md = md || mood;
    c.clearRect(0, 0, 20, 24);
    var ox = 2, oy = 5;
    if (md === 'idle') oy += Math.floor(t * 1.6) % 2;
    if (md === 'cheer') {
      oy -= Math.round(Math.abs(Math.sin(t * 6)) * 4);
      var r = rng(Math.floor(t * 6));
      for (var i = 0; i < 4; i++) R(c, Math.floor(r() * 20), Math.floor(r() * 10), 1, 1, '#f5d547'); // sparkles
    }
    if (md === 'sad') ox += Math.round(Math.sin(t * 1.5) * 0.6);
    sprite(c, mascotRows(md, (t % 3.2) < 0.15), ox, oy, M_COL);
    if (md === 'sad') R(c, ox + 5, oy + 10 + (Math.floor(t * 4) % 6), 1, 1, M_COL.t);    // falling tear
  }

  /* ---------- layout ---------- */
  // On phones the browser's address bar slides in and out while you swipe,
  // which changes the window height many times a second. Resizing the scene
  // for each of those made it jump and flash, so the height only grows while
  // the width stays the same (a new width = rotated phone or resized window
  // starts fresh). The canvas is pinned to the bottom of the screen, so when
  // it's taller than the window only a bit of sky is hidden at the top.
  var stableW = 0, stableH = 0;
  // The "large viewport" height (address bar hidden), so the scene is sized
  // for it from the start. Older browsers without lvh just use the window.
  var lvhProbe = document.createElement('div');
  lvhProbe.style.cssText = 'position:fixed;top:0;left:0;width:0;height:100lvh;visibility:hidden;pointer-events:none';
  document.body.appendChild(lvhProbe);
  function layout() {
    var vw = window.innerWidth, vh = Math.max(window.innerHeight, lvhProbe.offsetHeight || 0);
    if (vw !== stableW) { stableW = vw; stableH = vh; }
    else stableH = Math.max(stableH, vh);
    vh = stableH;
    var scale = Math.max(3, Math.round(vh / 170));
    var w = Math.ceil(vw / scale), h = Math.ceil(vh / scale);
    if (scale === SCALE && w === W && h === H && sceneCanvas.width === W) return false;   // nothing changed
    SCALE = scale; W = w; H = h;
    sceneCanvas.width = W; sceneCanvas.height = H;             // (this clears the canvas)
    sceneCanvas.style.width = (W * SCALE) + 'px'; sceneCanvas.style.height = (H * SCALE) + 'px';

    var mw = 20 * SCALE, mh = 24 * SCALE;
    mascotCanvas.style.width = mw + 'px'; mascotCanvas.style.height = mh + 'px';
    mascotCanvas.style.bottom = (26 * SCALE) + 'px';

    // Wide screens: stand just to the right of the 480px content column.
    // Narrow screens (phones): stand in the bottom-right corner.
    var wide = vw >= 480 + 2 * (mw + 40);
    var left = wide ? Math.round(vw / 2 + 240 + 24) : vw - mw - 8;
    mascotCanvas.style.left = left + 'px';

    bubbleEl.style.bottom = (26 * SCALE + mh - 2 * SCALE) + 'px';
    bubbleEl.classList.toggle('tail-left', wide);
    if (wide) { bubbleEl.style.left = left + 'px'; bubbleEl.style.right = 'auto'; }
    else { bubbleEl.style.right = '8px'; bubbleEl.style.left = 'auto'; }
    return true;
  }

  function applyMood() {
    var hidden = mood === 'hidden';
    mascotCanvas.style.display = hidden ? 'none' : 'block';
    bubbleEl.textContent = bubble || '';
    bubbleEl.style.display = (!hidden && bubble) ? 'block' : 'none';
  }

  /* ---------- animation loop (~15 fps for a chunky pixel feel) ---------- */
  var last = 0, running = false;
  var lastT = 0;
  function render(t) {
    lastT = t;
    sc.clearRect(0, 0, W, H);
    drawScene(sc, t, mode());
    if (mood !== 'hidden') drawMascot(mc, t);
  }
  function loop(now) {
    if (reduce) { running = false; return; }
    if (now - last > 66) { last = now; render(now / 1000); }
    requestAnimationFrame(loop);
  }
  function refresh() {
    if (reduce) render(1.3);                  // a single still frame
    else if (!running) { running = true; requestAnimationFrame(loop); }
  }

  // Redraw right away after a real resize, so there's never a blank frame.
  window.addEventListener('resize', function () { if (layout()) render(reduce ? 1.3 : lastT); });
  if (motionQuery) {
    var onMotion = function (e) { reduce = e.matches; refresh(); };
    if (motionQuery.addEventListener) motionQuery.addEventListener('change', onMotion);
    else if (motionQuery.addListener) motionQuery.addListener(onMotion);
  }
  // Redraw immediately when the Settings page switches light/dark.
  new MutationObserver(function () { if (reduce) render(1.3); })
    .observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  /* ---------- public API for pages ---------- */
  window.AAA = window.AAA || {};
  window.AAA.mascot = function (newMood, text) {
    mood = newMood || 'idle';
    bubble = text || '';
    applyMood();
    if (reduce) render(1.3);
  };

  // Draw a still mascot into any <canvas> (used by the How to Play page).
  window.AAA.drawMascotSprite = function (canvas, md) {
    canvas.width = 20; canvas.height = 24;
    drawMascot(canvas.getContext('2d'), { idle: 1, cheer: 0.26, sad: 0.9 }[md] || 1, md);
  };

  layout(); applyMood(); refresh();
})();
