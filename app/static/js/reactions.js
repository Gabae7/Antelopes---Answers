/*
 * Player reactions: 8-bit antelope sprites built on the game's mascot.
 *
 *   AAA.reactions.list                 -> [{ id, name }]   (the 6 reactions, in button order)
 *   AAA.reactions.draw(canvas, id)     draws one sprite (22x22 pixels; scale with CSS)
 *   AAA.reactions.layer(el)            -> { pop(id) }      floats a reaction up over `el`
 *
 * The server keeps its own copy of the allowed ids (REACTION_IDS in game.py),
 * so add/rename a reaction in both places.
 */
(function () {
  'use strict';
  var SIZE = 22, OX = 3, OY = 3;   // mascot sits at (3,3) so props can stick out around it
  var BASE = ['.h............h.', '.hh..........hh.', '..h..........h..', '..hh........hh..', '...h........h...',
    'ee..ffffffff..ee', '.eeeffffffffeee.', '....ffffffff....', '....fxkffxkf....', '....fkkffkkf....',
    '....ffffffff....', '....ffmmmmff....', '.....ffffff.....', '....pppppppp....', '...bbbbbbbbbb...',
    '...bbwwwwwwbb...', '...bbwwwwwwbb...', '....dd....dd....'];
  var PAL = { h: '#6b4423', e: '#b88a4a', f: '#d9b06a', k: '#1e1a22', x: '#ffffff', m: '#3a2a1a',
    p: '#552b9a', b: '#c99a52', w: '#f4e8d0', d: '#5a3a1e', R: '#e0405a', B: '#7fc8f0', g: '#0b0b10', G: '#7d9cb2',
    Y: '#ffe82c', D: '#b8860b', P: '#ff7eb6', Z: '#e8e1f2' };

  function grid() { var g = []; for (var y = 0; y < SIZE; y++) g.push(new Array(SIZE).fill('.')); return g; }
  function set(g, x, y, c) { x += OX; y += OY; if (x >= 0 && y >= 0 && x < SIZE && y < SIZE) g[y][x] = c; }
  function pts(g, list, c) { list.forEach(function (p) { set(g, p[0], p[1], c); }); }
  function row(g, y, x0, x1, c) { for (var x = x0; x <= x1; x++) set(g, x, y, c); }
  function stamp(g, rows, x0, y0) {
    rows.forEach(function (r, j) { for (var i = 0; i < r.length; i++) if (r[i] !== '.') set(g, (x0 || 0) + i, (y0 || 0) + j, r[i]); });
  }

  function eyesClosed(g) { pts(g, [[5, 8], [6, 8], [9, 8], [10, 8]], 'f'); }
  function eyesHappy(g) { pts(g, [[5, 8], [6, 8], [9, 8], [10, 8], [5, 9], [6, 9], [9, 9], [10, 9]], 'f'); pts(g, [[5, 9], [6, 8], [9, 8], [10, 9]], 'k'); }
  function mouthSmile(g) { row(g, 11, 6, 9, 'f'); pts(g, [[6, 11], [9, 11]], 'm'); row(g, 12, 7, 8, 'm'); }
  function mouthFrown(g) { row(g, 11, 6, 9, 'f'); pts(g, [[7, 11], [8, 11], [6, 12], [9, 12]], 'm'); }
  function mouthFlat(g) { row(g, 11, 6, 9, 'f'); pts(g, [[7, 11], [8, 11]], 'm'); }
  var HEART = ['R.R', 'RRR', '.R.'];

  var ORDER = ['love', 'cool', 'sad', 'trophy', 'sleepy', 'thinking'];
  var REACTIONS = {
    love: { name: 'Love', draw: function (g) {
      stamp(g, BASE); stamp(g, HEART, 4, 7); stamp(g, HEART, 9, 7); mouthSmile(g);
      stamp(g, HEART, 14, -3); stamp(g, ['P.P', 'PPP', '.P.'], -3, 0); } },
    cool: { name: 'Cool', draw: function (g) {
      stamp(g, BASE);
      row(g, 8, 3, 12, 'g'); row(g, 9, 4, 6, 'g'); row(g, 9, 9, 11, 'g'); pts(g, [[4, 8], [9, 8]], 'G');   // shades
      row(g, 11, 6, 9, 'f'); pts(g, [[7, 11], [8, 11], [9, 11], [10, 10]], 'm');                         // smirk
      pts(g, [[16, 2], [17, 1], [16, 0]], 'Y'); } },
    sad: { name: 'So Sad', draw: function (g) {
      stamp(g, BASE);
      row(g, 5, 0, 3, '.'); row(g, 5, 12, 15, '.'); row(g, 5, 4, 11, 'f');                                // droopy ears
      pts(g, [[0, 7], [1, 7], [14, 7], [15, 7], [1, 6], [14, 6]], 'e');
      pts(g, [[5, 8], [6, 8], [9, 8], [10, 8]], 'f'); pts(g, [[4, 7], [11, 7]], 'k');                   // sad brows
      mouthFrown(g);
      pts(g, [[5, 10], [5, 11], [10, 10], [10, 11], [5, 13], [10, 13]], 'B'); } },                       // tears
    trophy: { name: 'Champion', draw: function (g) {
      stamp(g, BASE); eyesHappy(g); mouthSmile(g);
      stamp(g, ['.YYYYYYYY.', 'DYYYYYYYYD', 'D.YYYYYY.D', '...YYYY...', '....DD....', '...DDDD...'], 3, 12);
      pts(g, [[-1, 9], [16, 8], [15, 3]], 'Y'); } },
    sleepy: { name: 'Sleepy', draw: function (g) {
      stamp(g, BASE); eyesClosed(g); mouthFlat(g);
      stamp(g, ['ZZZ', '..Z', '.Z.', 'Z..', 'ZZZ'], 14, -3); stamp(g, ['ZZ', 'ZZ'], 12, 2); } },
    thinking: { name: 'Hmm...', draw: function (g) {
      stamp(g, BASE); pts(g, [[5, 8], [9, 8]], 'k'); pts(g, [[6, 9], [10, 9]], 'f'); mouthFlat(g);
      pts(g, [[11, 13], [12, 14]], 'b'); pts(g, [[9, 12], [10, 12]], 'd');                               // hoof on chin
      stamp(g, ['YY.', '..Y', '.Y.', '...', '.Y.'], 15, -3); } }
  };

  // Draw each sprite once, then copy it (a class of 30 can send a lot of these).
  var cache = {};
  function sprite(id) {
    if (cache[id]) return cache[id];
    var g = grid(); REACTIONS[id].draw(g);
    var cv = document.createElement('canvas'); cv.width = SIZE; cv.height = SIZE;
    var c = cv.getContext('2d');
    for (var y = 0; y < SIZE; y++) for (var x = 0; x < SIZE; x++) {
      var k = g[y][x]; if (k !== '.') { c.fillStyle = PAL[k]; c.fillRect(x, y, 1, 1); }
    }
    return (cache[id] = cv);
  }
  function draw(canvas, id) {
    if (!REACTIONS[id]) return;
    canvas.width = SIZE; canvas.height = SIZE;
    var c = canvas.getContext('2d'); c.clearRect(0, 0, SIZE, SIZE); c.drawImage(sprite(id), 0, 0);
  }

  var MAX_ON_SCREEN = 40;   // extra reactions are skipped instead of piling up
  function layer(el) {
    return {
      pop: function (id) {
        if (!REACTIONS[id] || el.childElementCount >= MAX_ON_SCREEN) return;
        var c = document.createElement('canvas'); c.className = 'rx-fly'; c.setAttribute('aria-hidden', 'true');
        draw(c, id);
        c.style.left = (4 + Math.random() * 88) + '%';
        c.style.animationDuration = (1.5 + Math.random() * 0.4).toFixed(2) + 's';
        c.addEventListener('animationend', function () { c.remove(); });
        el.appendChild(c);
      }
    };
  }

  window.AAA = window.AAA || {};
  window.AAA.reactions = {
    list: ORDER.map(function (id) { return { id: id, name: REACTIONS[id].name }; }),
    draw: draw,
    layer: layer
  };
})();
