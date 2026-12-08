/*
 * "Antelope Race" answer totals for the host screen ("Dust Trail" layout).
 *
 *   const race = AAA.answerRace(containerElement);
 *   race.play({ type, options: ['Lion', ...], counts: [3, 9, 5, 1], correct: [1] });
 *   race.stop();                                   // stop animating (screen hidden)
 *
 * One wide lane per answer, in the answer's color with its shape and text.
 * A pixel antelope runs out along the lane, kicking up a dust trail, and stops
 * at a distance matching its vote count while the number counts up. When the
 * race is over the correct lane(s) get a checkmark and the others fade.
 * Lane i finishes at 0.2s + i*0.08s + 1.6s (host_game.html times the flag
 * sound from this). Shows the finished result instantly if the device asks
 * for reduced motion.
 */
(function () {
  'use strict';

  var RUN_TOP = ['...........d..', '..........dd..', '.........bbbb.', '.........bbdbb',
                 'd.bbbbbbbbbs..', '.bbbbbbbbbs...', '.bwwwwwwwbb...'];
  var RUN_A = RUN_TOP.concat(['b.........b...', 'd..........d..']);
  var RUN_B = RUN_TOP.concat(['..b......b....', '..d......d....']);
  var STAND = RUN_TOP.concat(['.b.b.....b.b..', '.d.d.....d.d..']);
  var DEER = { b: '#d9b06a', d: '#5a3a1e', w: '#f4e8d0', s: '#ffffff' };
  var SW = 14, SH = 10, PX = 3;          // sprite size (cells) and cell size (canvas px), 1 row of bob room

  function drawDeer(cv, rows, bob) {
    var c = cv.getContext('2d');
    c.clearRect(0, 0, cv.width, cv.height);
    for (var j = 0; j < rows.length; j++)
      for (var i = 0; i < rows[j].length; i++) {
        var col = DEER[rows[j][i]];
        if (col) { c.fillStyle = col; c.fillRect(i * PX, (j + 1 - bob) * PX, PX, PX); }
      }
  }
  function ease(t) { t = Math.min(1, Math.max(0, t)); return 1 - Math.pow(1 - t, 3); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  window.AAA = window.AAA || {};
  window.AAA.answerRace = function (box) {
    var lanes = [], data = null, t0 = 0, raf = 0, last = 0, finished = false;
    var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

    function build(d) {
      box.innerHTML = '';
      box.className = 'trail n' + d.counts.length;
      var max = Math.max.apply(null, [1].concat(d.counts));
      lanes = d.counts.map(function (count, i) {
        var correct = d.correct.indexOf(i) !== -1;
        var lane = el('div', 'lane c' + (i % 6 + 1) + (correct ? ' ok' : ' no'));
        var ico = el('span', 'ico'); ico.innerHTML = AAA.answerShape(i, d.type);
        var track = el('div', 'track'), dust = el('div', 'dust'), runner = el('span', 'runner');
        var cv = el('canvas'); cv.width = SW * PX; cv.height = SH * PX;
        var num = el('b', 'num', String(count));   // final number while measuring (see below)
        runner.appendChild(cv); runner.appendChild(num);
        track.appendChild(dust); track.appendChild(runner);
        var tick = el('span', 'tick'); tick.innerHTML = '&#10003;'; tick.setAttribute('aria-hidden', 'true');
        lane.appendChild(ico); lane.appendChild(el('span', 'txt', (d.options || [])[i] ?? '?'));
        lane.appendChild(track); lane.appendChild(tick);
        box.appendChild(lane);
        return { lane: lane, dust: dust, runner: runner, cv: cv, num: num, count: count, share: count / max };
      });
      measure();
    }

    // The top answer runs right up to the end of its track, leaving room for
    // the antelope and its (final) number. Measured again if the window resizes.
    function measure() {
      lanes.forEach(function (L) { var shown = L.num.textContent; L.num.textContent = String(L.count); L.room = L.runner.offsetWidth + 6; L.num.textContent = shown; });
    }
    window.addEventListener('resize', function () { if (!lanes.length) return; measure(); if (finished) draw(99); });

    function draw(t) {
      var done = true;
      lanes.forEach(function (L, i) {
        var k = ease((t - 0.2 - i * 0.08) / 1.6);
        if (k < 1) done = false;
        var running = k > 0 && k < 1 && L.count > 0, fr = Math.floor(t * 10) % 2;
        var at = 'calc((100% - ' + L.room + 'px) * ' + (L.share * k).toFixed(4) + ')';
        L.runner.style.left = at;
        L.dust.style.width = at;
        L.num.textContent = Math.round(L.count * k);
        drawDeer(L.cv, running ? (fr ? RUN_A : RUN_B) : STAND, running && fr ? 1 : 0);
      });
      if (done && !finished) { finished = true; box.classList.add('done'); }
      return done;
    }

    function frame(now) {
      if (!data) return;
      if (now - last > 50) { last = now; if (draw((now - t0) / 1000)) { raf = 0; return; } }   // ~20 fps
      raf = requestAnimationFrame(frame);
    }
    function stop() { cancelAnimationFrame(raf); raf = 0; }

    return {
      play: function (d) {
        stop();
        data = { type: d.type, options: (d.options || []).slice(), counts: d.counts.slice(), correct: (d.correct || []).slice() };
        finished = false;
        build(data);
        if (reduce) { draw(99); return; }
        t0 = performance.now(); last = 0; raf = requestAnimationFrame(frame);
      },
      stop: stop
    };
  };
})();
