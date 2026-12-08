/*
 * "Wanted Posters" final results for the host screen.
 *
 *   const posters = AAA.wantedPosters(containerElement);
 *   posters.show(leaderboard, { onDrop(rank) {...}, onDrumroll() {...}, onWinner() {...} });
 *   posters.stop();
 *
 * The top 3 get Old-West wanted posters nailed to a pixel-art wooden wall.
 * 3rd and 2nd drop in and swing on their nails, then (after a short
 * drumroll) the larger champion poster with a gold sheriff star. The "bounty"
 * is the final score. Plays by itself in about 4 seconds; with reduced motion
 * everything appears at once.
 */
(function () {
  'use strict';

  var CW = 240, CH = 120;
  var WOOD = { light: ['#8a5a32', '#7a4e2a', '#946338'], dark: ['#5a3a22', '#4e321d', '#644127'] };
  var WOOD_DK = { light: '#5a3a1e', dark: '#3a2414' };
  // where each poster hangs (percent of the wall) and how far it tilts
  var POS = { 1: { left: 50, top: 6, w: 25, r: 1.5 }, 2: { left: 21, top: 13, w: 20, r: -2.5 }, 3: { left: 79, top: 15, w: 20, r: 2.5 } };
  var POS_TWO = { 1: { left: 61, top: 6, w: 25, r: 1.5 }, 2: { left: 35, top: 13, w: 20, r: -2.5 } };   // centered pair
  var PLACE = { 1: 'CHAMPION', 2: '2ND PLACE', 3: '3RD PLACE' };
  var STAR = '<svg class="wp-star" viewBox="0 0 11 11" shape-rendering="crispEdges" aria-hidden="true">' +
    '<path fill="#b8860b" d="M5 0h1v2h1v1h4v1h-1v1h-1v1h1v2h1v2h-1v-1h-1v-1h-2v1h-1v-1h-1v1h-2v1h-1v1h-1v-2h1v-2h1v-1h-1v-1h-1v-1h4v-1h1z"/>' +
    '<path fill="#ffe82c" d="M5 2h1v1h1v1h2v1h-1v1h-1v1h1v1h-1v-1h-1v-1h-1v1h-1v1h-1v-1h1v-1h-1v-1h-1v-1h2v-1h1z"/></svg>';

  function R(c, x, y, w, h, col) { c.fillStyle = col; c.fillRect(Math.round(x), Math.round(y), w, h); }
  function mode() { return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'; }

  function drawWall(c, t) {
    var m = mode(), wood = WOOD[m], dk = WOOD_DK[m];
    for (var y = 0, i = 0; y < CH; y += 12, i++) {
      R(c, 0, y, CW, 12, wood[i % 3]); R(c, 0, y + 11, CW, 1, dk);
      for (var x = (i * 37) % 60; x < CW; x += 60) { R(c, x, y, 1, 11, dk); R(c, x + 3, y + 2, 1, 1, dk); R(c, x + 3, y + 8, 1, 1, dk); }
      for (var k = 0; k < 6; k++) R(c, (i * 53 + k * 41) % CW, y + 3 + (k % 6), 6, 1, dk);   // wood grain
    }
    if (m === 'dark') { c.fillStyle = 'rgba(0,0,0,.25)'; c.fillRect(0, 0, CW, CH); }
    c.fillStyle = 'rgba(255,220,120,' + (0.12 + 0.04 * Math.sin(t * 3)) + ')';           // flickering lantern light
    c.fillRect(0, 0, CW, CH);
  }

  window.AAA = window.AAA || {};
  window.AAA.wantedPosters = function (container) {
    container.innerHTML = '<div class="wp-wall"><canvas width="' + CW + '" height="' + CH + '" aria-hidden="true"></canvas></div>';
    var wall = container.querySelector('.wp-wall');
    var ctx = container.querySelector('canvas').getContext('2d');
    var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    var raf = 0, timers = [];

    function stop() { cancelAnimationFrame(raf); raf = 0; timers.forEach(clearTimeout); timers = []; }
    function loop(t0) {
      (function frame(now) { drawWall(ctx, (now - t0) / 1000); raf = requestAnimationFrame(frame); })(t0);
    }
    new MutationObserver(function () { drawWall(ctx, 0); })
      .observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

    function poster(p, count) {
      var pos = (count === 2 ? POS_TWO : POS)[p.rank], el = document.createElement('article');
      el.className = 'wp-poster' + (p.rank === 1 ? ' is-champ' : '');
      el.style.left = (pos.left - pos.w / 2) + '%';
      el.style.top = pos.top + '%';
      el.style.width = pos.w + '%';
      el.style.setProperty('--r', pos.r + 'deg');
      var html = '<div class="wp-wanted">WANTED</div><div class="wp-place"></div>' +
        '<img class="wp-av" alt=""><div class="wp-name"></div>' +
        '<div class="wp-bounty">BOUNTY<br><b></b> pts</div>' + (p.rank === 1 ? STAR : '');
      el.innerHTML = html;
      el.querySelector('.wp-place').textContent = PLACE[p.rank];
      el.querySelector('.wp-av').src = '/static/avatars/' + p.avatar + '.png';
      el.querySelector('.wp-name').textContent = p.name;
      el.querySelector('.wp-bounty b').textContent = p.score.toLocaleString();
      el.setAttribute('aria-label', PLACE[p.rank].toLowerCase() + ': ' + p.name + ', ' + p.score + ' points');
      return el;
    }

    return {
      show: function (board, hooks) {
        hooks = hooks || {};
        stop();
        Array.prototype.forEach.call(wall.querySelectorAll('.wp-poster'), function (e) { e.remove(); });
        var top = board.slice(0, 3).map(function (p, i) { return Object.assign({}, p, { rank: i + 1 }); });
        var els = {};
        // add in DOM order 2, 1, 3 so the champion overlaps neighbors nicely
        [2, 1, 3].forEach(function (rk) { if (top[rk - 1]) { els[rk] = poster(top[rk - 1], top.length); wall.appendChild(els[rk]); } });

        if (reduce) {
          Object.keys(els).forEach(function (k) { els[k].classList.add('is-up', 'no-anim'); });
          drawWall(ctx, 0);
          if (hooks.onWinner) hooks.onWinner();
          return;
        }
        loop(performance.now());
        // timeline: lowest place first, then a drumroll pause, then the champion
        var at = 600, order = [3, 2].filter(function (rk) { return els[rk]; });
        order.forEach(function (rk) { timers.push(setTimeout(function () { els[rk].classList.add('is-up'); if (hooks.onDrop) hooks.onDrop(rk); }, at)); at += 800; });
        if (els[1]) {
          if (order.length) { timers.push(setTimeout(function () { if (hooks.onDrumroll) hooks.onDrumroll(); }, at)); at += 1400; }
          timers.push(setTimeout(function () { els[1].classList.add('is-up'); if (hooks.onDrop) hooks.onDrop(1); if (hooks.onWinner) hooks.onWinner(); }, at));
        }
      },
      stop: stop
    };
  };
})();
