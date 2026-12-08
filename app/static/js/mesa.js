/*
 * "Mesa Climb" leaderboard for the host screen (shown between questions).
 *
 *   const mesa = AAA.mesaClimb(containerElement);
 *   mesa.show(standings);   // standings from the server's "reveal" event
 *   mesa.stop();            // stop animating (screen hidden)
 *
 * The top 5 players stand on ledges climbing a pixel-art mesa; the leader is
 * on the summit next to a flag. Each round, antelopes hop from their previous
 * ledge to their new one (newcomers to the top 5 climb in from the bottom
 * left), scores count up, and a ▲/▼ badge shows how many spots they moved.
 * Light/dark aware; shows the final state instantly with reduced motion.
 */
(function () {
  'use strict';

  var CW = 240, CH = 100, TOP_N = 5;
  // ledge spots as fractions of the scene: rank 1 (summit) ... rank 5
  var LEDGES = [[0.81, 0.24], [0.65, 0.40], [0.49, 0.55], [0.33, 0.69], [0.17, 0.82]];
  var OFFSTAGE = [-0.06, 0.98];
  var PAL = {
    light: { sky: ['#9d86c6', '#b19bd0', '#c6a8d2', '#d8b6cf'], sun: '#f5d547', sunHi: '#fbe98a', far: '#8a6fb8',
             mesa: '#6b4ca5', mesaHi: '#8a6fb8', mesaDk: '#552b9a', strata: '#5f3f9c', ground: '#43207f', cactus: '#2b1650' },
    dark:  { sky: ['#232222', '#2b2930', '#352e3e', '#40334c'], sun: '#e8e1f2', sunHi: '#ffffff', far: '#3a2a4e',
             mesa: '#401665', mesaHi: '#55247f', mesaDk: '#2e0f4a', strata: '#2e0f4a', ground: '#260c3d', cactus: '#1a1414' }
  };

  function R(c, x, y, w, h, col) { c.fillStyle = col; c.fillRect(Math.round(x), Math.round(y), w, h); }
  function disc(c, cx, cy, r, col) { for (var y = -r; y <= r; y++) { var w = Math.round(Math.sqrt(r * r - y * y)); R(c, cx - w, cy + y, 2 * w + 1, 1, col); } }
  function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function ease(t) { t = Math.min(1, Math.max(0, t)); return 1 - Math.pow(1 - t, 3); }
  function mode() { return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'; }

  function drawScene(c, t, ledgeCount) {
    var p = PAL[mode()], bh = 70 / p.sky.length, i;
    for (i = 0; i < p.sky.length; i++) R(c, 0, i * bh, CW, Math.ceil(bh) + 1, p.sky[i]);
    if (mode() === 'dark') {
      var r = rng(7);
      for (i = 0; i < 45; i++) { var x = r() * CW, y = r() * 60, s = Math.sin(t * (1 + r() * 2) + r() * 6); if (s > -0.3) R(c, x, y, 1, 1, s > 0.6 ? '#fff' : '#9c8fb8'); }
      disc(c, 34, 20, 6, p.sun);
    } else { disc(c, 34, 22, 9, p.sunHi); disc(c, 34, 22, 7, p.sun); }
    for (var x2 = 0; x2 < CW; x2++) { var hy = Math.round(64 + 4 * Math.sin(x2 * 0.05)); R(c, x2, hy, 1, CH - hy, p.far); }
    // stepped mesa: lowest ledge first so higher steps draw over it
    for (i = TOP_N - 1; i >= 0; i--) {
      var lx = Math.round(LEDGES[i][0] * CW) - 17, ly = Math.round(LEDGES[i][1] * CH) + 1;
      R(c, lx, ly, CW - lx, CH - ly, p.mesa);
      R(c, lx, ly, CW - lx, 2, i < ledgeCount ? p.mesaHi : p.mesa);
      for (var sy = ly + 6; sy < CH; sy += 6) R(c, lx + 2, sy, CW, 1, p.strata);
      R(c, lx, ly, 2, CH - ly, p.mesaDk);
    }
    // summit flag (GCU purple + gold), waving
    var fx = Math.round(LEDGES[0][0] * CW) + 12, fy = Math.round(LEDGES[0][1] * CH), wave = Math.floor(t * 4) % 2;
    R(c, fx, fy - 18, 1, 18, '#fff');
    for (var yy = 0; yy < 6; yy++) for (var xx = 0; xx < 9; xx++)
      R(c, fx + 1 + xx, fy - 18 + yy + (xx > 4 && wave ? 1 : 0), 1, 1, (xx + yy) % 2 ? '#552b9a' : '#ffe82c');
    R(c, 0, CH - 6, CW, 6, p.ground);
    // a little cactus at the foot
    var cx = 8, base = CH - 6;
    R(c, cx, base - 11, 2, 11, p.cactus); R(c, cx - 3, base - 7, 1, 4, p.cactus); R(c, cx - 3, base - 4, 3, 1, p.cactus);
    R(c, cx + 4, base - 9, 1, 5, p.cactus); R(c, cx + 2, base - 5, 3, 1, p.cactus);
  }

  function countUp(el, from, to, dur) {
    var t0 = performance.now();
    (function step(now) {
      var k = ease((now - t0) / dur);
      el.textContent = Math.round(from + (to - from) * k);
      if (k < 1) requestAnimationFrame(step);
    })(t0);
  }

  window.AAA = window.AAA || {};
  window.AAA.mesaClimb = function (container) {
    container.innerHTML =
      '<div class="mesa-scene"><canvas width="' + CW + '" height="' + CH + '" aria-hidden="true"></canvas></div>' +
      '<ol class="visually-hidden mesa-sr"></ol>';
    var scene = container.querySelector('.mesa-scene');
    var ctx = container.querySelector('canvas').getContext('2d');
    var srList = container.querySelector('.mesa-sr');
    var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    var raf = 0, tokens = [], ledgeCount = TOP_N, t0 = 0, started = false;

    function frame(now) {
      var t = (now - t0) / 1000;
      ctx.clearRect(0, 0, CW, CH);
      drawScene(ctx, t, ledgeCount);
      tokens.forEach(function (tk, i) {
        var k = ease((t - 0.4 - i * 0.12) / 0.9);
        tk.place(k);
        if (k >= 1 && !tk.done) { tk.done = true; tk.el.classList.add('arrived'); }
      });
      if (!started && t > 0.4) {
        started = true;
        tokens.forEach(function (tk) { countUp(tk.scoreEl, tk.from, tk.to, 1000); });
      }
      raf = requestAnimationFrame(frame);
    }
    function stop() { cancelAnimationFrame(raf); raf = 0; }

    new MutationObserver(function () { if (reduce) { ctx.clearRect(0, 0, CW, CH); drawScene(ctx, 1, ledgeCount); } })
      .observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

    return {
      show: function (standings) {
        stop();
        tokens.forEach(function (tk) { tk.el.remove(); });
        tokens = []; started = false; srList.innerHTML = '';
        var top = standings.slice(0, TOP_N);
        ledgeCount = top.length;
        top.forEach(function (p) {
          var moved = p.prev_rank ? p.prev_rank - p.rank : 0;
          var el = document.createElement('div');
          el.className = 'mesa-tok' + (p.rank === 1 ? ' is-leader' : '');
          var img = document.createElement('img'); img.className = 'mesa-av'; img.alt = '';
          img.src = '/static/avatars/' + p.avatar + '.png';
          var rk = document.createElement('span'); rk.className = 'mesa-rank'; rk.textContent = p.rank;
          var tag = document.createElement('span'); tag.className = 'mesa-tag';
          var nm = document.createElement('span'); nm.className = 'mesa-name'; nm.textContent = p.name;
          var sc = document.createElement('span'); sc.className = 'mesa-score';
          sc.textContent = reduce ? p.score : p.prev_score;
          tag.appendChild(nm); tag.appendChild(sc);
          el.appendChild(img); el.appendChild(rk); el.appendChild(tag);
          if (moved) {
            var mv = document.createElement('span');
            mv.className = 'mesa-move ' + (moved > 0 ? 'up' : 'down');
            mv.textContent = (moved > 0 ? '▲' : '▼') + Math.abs(moved);
            el.appendChild(mv);
          }
          scene.appendChild(el);

          var from = p.prev_rank && p.prev_rank <= TOP_N ? LEDGES[p.prev_rank - 1] : OFFSTAGE;
          var to = LEDGES[p.rank - 1], hops = from !== to;
          var tk = {
            el: el, scoreEl: sc, from: p.prev_score, to: p.score, done: false,
            place: function (k) {
              var x = from[0] + (to[0] - from[0]) * k;
              var y = from[1] + (to[1] - from[1]) * k - (hops ? Math.sin(Math.PI * k) * 0.14 : 0);
              el.style.left = (x * 100) + '%'; el.style.top = (y * 100) + '%';
            }
          };
          tokens.push(tk);

          var li = document.createElement('li');
          li.textContent = p.name + ', ' + p.score + ' points' +
            (moved > 0 ? ', up ' + moved : moved < 0 ? ', down ' + (-moved) : '');
          srList.appendChild(li);
        });

        if (reduce) {
          tokens.forEach(function (tk) { tk.place(1); tk.el.classList.add('arrived'); });
          ctx.clearRect(0, 0, CW, CH); drawScene(ctx, 1, ledgeCount);
          return;
        }
        tokens.forEach(function (tk) { tk.place(0); });
        t0 = performance.now(); raf = requestAnimationFrame(frame);
      },
      stop: stop
    };
  };
})();
