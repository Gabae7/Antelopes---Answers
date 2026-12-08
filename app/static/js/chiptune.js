/*
 * Antelopes & Answers - soft chiptune music + sound effects, made in code.
 *
 * Everything is synthesized live with the Web Audio API: no audio files, no
 * licensing, works offline (e.g. on a Raspberry Pi). Voices are gentle pulse
 * and triangle waves through a low-pass filter with a little reverb, so it
 * sounds like a cozy retro game rather than arcade beeps.
 *
 *   const a = AAA.chiptune;          // shared engine
 *   a.playSong('porch_swing');       // crossfades from whatever is playing
 *   a.stop();                        // fade out
 *   a.sfx('ding');                   // one-shot sound effect
 *   a.setVolume('music', 0.5);       // 0..1  (also 'sfx')
 *
 * Browsers only allow sound after the user clicks or taps the page once;
 * call a.unlock() from a click handler (the engine also does this on the
 * first click/keypress automatically).
 */
(function () {
  'use strict';

  /* ------------------------------------------------------------------ music theory */
  var SCALES = {
    major: [0, 2, 4, 5, 7, 9, 11], minor: [0, 2, 3, 5, 7, 8, 10],
    dorian: [0, 2, 3, 5, 7, 9, 10], mixolydian: [0, 2, 4, 5, 7, 9, 10]
  };
  var KEYS = { C: 60, Db: 61, D: 62, Eb: 63, E: 64, F: 65, Gb: 66, G: 67, Ab: 68, A: 69, Bb: 70, B: 71 };
  var ROMAN = { i: 0, ii: 1, iii: 2, iv: 3, v: 4, vi: 5, vii: 6 };
  function freq(m) { return 440 * Math.pow(2, (m - 69) / 12); }
  function scaleNote(root, scale, degree) {           // degree can be any integer
    var oct = Math.floor(degree / 7), d = ((degree % 7) + 7) % 7;
    return root + scale[d] + 12 * oct;
  }
  // 'IV7' -> [root, third, fifth, seventh] of that diatonic chord (midi), around the key's octave
  function chord(root, scale, symbol) {
    var m = /^([ivIV]+)(7?)$/.exec(symbol);
    var deg = ROMAN[m[1].toLowerCase()], notes = [];
    for (var k = 0; k < (m[2] ? 4 : 3); k++) notes.push(scaleNote(root, scale, deg + 2 * k));
    return notes;
  }
  function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

  /* ------------------------------------------------------------------ songs
   * Each song: key/mode, tempo, meter (beats per bar, counted in 8th notes x2),
   * a 4-chord progression (one chord per bar), a texture template, and two
   * one-bar melody motifs. Motif rhythm: 'x' new note, '-' hold, '.' rest.
   * Motif pitches are chord-tone steps (0 = root, 1 = third, 2 = fifth,
   * 3 = root an octave up, -1 = fifth below...). The 8-bar loop plays the
   * progression twice: A B A cadence | A B A resolve.
   */
  var SONGS = {
    // ----- menu
    porch_swing: { name: 'Porch Swing at Dusk', slot: 'menu', key: 'F', mode: 'major', bpm: 76, meter: 3,
      prog: ['I', 'vi', 'IV', 'V'], template: 'lullaby', lead: 'tri',
      a: { r: 'x-x-x.', p: [2, 3, 2] }, b: { r: 'x---x-', p: [4, 3] },
      desc: 'Slow waltz with music-box arpeggios. Very calm.' },
    mesa_morning: { name: 'Mesa Morning', slot: 'menu', key: 'C', mode: 'major', bpm: 80, meter: 4,
      prog: ['I', 'V', 'vi', 'IV'], template: 'stroll', lead: 'pulse',
      a: { r: 'x.x.x---', p: [2, 3, 4] }, b: { r: 'x-x.x.x.', p: [4, 3, 2, 1] },
      desc: 'Easy walking groove with a soft pulse lead and light drums.' },
    desert_starlight: { name: 'Desert Starlight', slot: 'menu', key: 'A', mode: 'minor', bpm: 68, meter: 4,
      prog: ['i', 'vi', 'iii', 'vii'], template: 'ambient', lead: 'tri',
      a: { r: 'x---x---', p: [2, 4] }, b: { r: 'x-x-x---', p: [3, 2, 1] },
      desc: 'Dreamy pads and a sparse melody. The quietest option.' },

    // ----- gameplay (pick two; they alternate each question)
    tumbleweed_trot: { name: 'Tumbleweed Trot', slot: 'game', key: 'D', mode: 'dorian', bpm: 94, meter: 4, swing: 0.28,
      prog: ['i', 'IV', 'i', 'vii'], template: 'shuffle', lead: 'pulse',
      a: { r: 'x.x.x.x-', p: [2, 3, 2, 1] }, b: { r: '..x.x-x.', p: [3, 4, 3] },
      desc: 'Laid-back swung shuffle with a walking bass.' },
    heat_shimmer: { name: 'Heat Shimmer', slot: 'game', key: 'E', mode: 'minor', bpm: 98, meter: 4,
      prog: ['i', 'vi', 'vii', 'i'], template: 'bounce', lead: 'pulse',
      a: { r: 'x-.x.x-.', p: [4, 3, 2] }, b: { r: 'x.x.x.x.', p: [2, 3, 4, 5] },
      desc: 'Gentle bouncy bass with a thinking-music feel.' },
    canyon_echo: { name: 'Canyon Echo', slot: 'game', key: 'G', mode: 'major', bpm: 96, meter: 4,
      prog: ['I', 'IV', 'vi', 'V'], template: 'stroll', lead: 'pluck', echo: true,
      a: { r: 'x.x.x...', p: [3, 4, 3] }, b: { r: '....x.x.', p: [2, 1] },
      desc: 'Call-and-response melody that echoes back, like across a canyon.' },
    cactus_bloom: { name: 'Cactus Bloom', slot: 'game', key: 'Bb', mode: 'major', bpm: 102, meter: 4,
      prog: ['I', 'iii', 'IV', 'V'], template: 'bounce', lead: 'tri',
      a: { r: 'x.xxx.x.', p: [3, 2, 3, 4, 3] }, b: { r: 'x---x.x.', p: [5, 4, 3] },
      desc: 'Bright and cheerful, the most upbeat of the four.' },

    // ----- leaderboard
    summit_view: { name: 'Summit View', slot: 'board', key: 'G', mode: 'major', bpm: 88, meter: 4, swing: 0.25,
      prog: ['I', 'vi', 'ii', 'V'], template: 'shuffle', lead: 'pulse',
      a: { r: 'x.x-x.x.', p: [4, 3, 2, 3] }, b: { r: 'x---x---', p: [2, 1] },
      desc: 'Relaxed swing, like catching your breath at the top.' },
    trail_break: { name: 'Trail Break', slot: 'board', key: 'D', mode: 'major', bpm: 84, meter: 4,
      prog: ['I', 'IV', 'I', 'V'], template: 'stroll', lead: 'tri', pad: true,
      a: { r: 'x.x.x---', p: [3, 2, 1] }, b: { r: 'x.x.x.x.', p: [1, 2, 3, 4] },
      desc: 'Warm and steady with soft pads underneath.' },
    ledge_lullaby: { name: 'Ledge Lullaby', slot: 'board', key: 'G', mode: 'major', bpm: 84, meter: 3,
      prog: ['I', 'IV', 'V', 'IV'], template: 'lullaby', lead: 'pulse',
      a: { r: 'x-x-x-', p: [3, 2, 1] }, b: { r: 'x---xx', p: [2, 3, 4] },
      desc: 'Gentle waltz, a short calm breather between questions.' },

    // ----- final results
    golden_hour: { name: 'Golden Hour', slot: 'results', key: 'C', mode: 'major', bpm: 80, meter: 4,
      prog: ['IV', 'V', 'iii', 'vi'], template: 'stroll', lead: 'pulse', pad: true,
      a: { r: 'x-x-x---', p: [3, 4, 5] }, b: { r: 'x.x.x---', p: [5, 4, 3] },
      desc: 'Warm and proud, a sunset after a good game.' },
    sheriffs_toast: { name: "Sheriff's Toast", slot: 'results', key: 'F', mode: 'major', bpm: 92, meter: 4, swing: 0.3,
      prog: ['I', 'IV', 'V', 'I'], template: 'shuffle', lead: 'pulse',
      a: { r: 'x.x.x.x-', p: [3, 3, 4, 5] }, b: { r: 'x---x-x-', p: [4, 3, 2] },
      desc: 'Celebratory saloon-style shuffle. Fits the wanted posters.' },
    oasis_night: { name: 'Oasis Night', slot: 'results', key: 'D', mode: 'major', bpm: 68, meter: 4,
      prog: ['I', 'V', 'vi', 'IV'], template: 'ambient', lead: 'tri',
      a: { r: 'x---x-x-', p: [3, 2, 4] }, b: { r: 'x-------', p: [5] },
      desc: 'Soft and reflective, a calm goodbye.' }
  };

  /* Turn a song into a list of note events for one 8-bar loop.
   * Event: { step, len (in steps), inst, midi, vel }. One step = one 8th note. */
  function compose(s) {
    var root = KEYS[s.key], scale = SCALES[s.mode], spb = s.meter * 2, ev = [];
    var bars = s.prog.length * 2, r = rng(root * 7 + s.bpm);
    function add(step, len, inst, midi, vel) { ev.push({ step: step, len: len, inst: inst, midi: midi, vel: vel }); }
    function motifNotes(motif, tones, barStart, cadence) {
      var notes = [], pi = 0;
      for (var i = 0; i < motif.r.length; i++) {
        if (motif.r[i] !== 'x') continue;
        var len = 1; while (i + len < motif.r.length && motif.r[i + len] === '-') len++;
        var k = motif.p[pi++ % motif.p.length];
        var midi = tones[((k % 3) + 3) % 3] + 12 * Math.floor(k / 3) + 12;
        notes.push([barStart + i, len, midi]);
      }
      if (cadence) {           // last bar of a phrase: one long note on the root or third
        var t = cadence === 'root' ? tones[0] + 12 : tones[1] + 12;
        notes = [[barStart, Math.min(spb, 6), t]];
      }
      return notes;
    }
    for (var bar = 0; bar < bars; bar++) {
      var sym = s.prog[bar % s.prog.length], tones = chord(root - 12, scale, sym), st = bar * spb;
      var rootLow = tones[0] - 12, fifthLow = tones[2] - 12;
      // ---- melody: A B A cadence | A B A resolve
      var pos = bar % 4, motif = pos === 1 ? s.b : s.a;
      var cad = pos === 3 ? (bar < 4 ? 'third' : 'root') : null;
      motifNotes(motif, tones, st, cad).forEach(function (n) {
        add(n[0], n[1], s.lead, n[2], 0.9);
        if (s.echo) add(n[0] + 3, n[1], 'echo', n[2], 0.45);
      });
      // ---- accompaniment templates
      if (s.template === 'lullaby') {                      // 3/4 music box
        add(st, spb, 'bass', rootLow, 0.8);
        [0, 1, 2, 3, 2, 1].forEach(function (k, i) { add(st + i, 1, 'arp', tones[k % 3] + 12 * Math.floor(k / 3), 0.7); });
      } else if (s.template === 'stroll') {                // 4/4 easy walk
        add(st, 4, 'bass', rootLow, 0.85); add(st + 4, 4, 'bass', fifthLow, 0.7);
        [0, 2, 1, 2, 0, 2, 1, 2].forEach(function (k, i) { add(st + i, 1, 'arp', tones[k], 0.55); });
        add(st, 1, 'kick', 0, 0.8); add(st + 4, 1, 'kick', 0, 0.6);
        [1, 3, 5, 7].forEach(function (i) { add(st + i, 1, 'hat', 0, 0.5); });
      } else if (s.template === 'ambient') {               // pads + sparse plucks
        add(st, spb, 'pad', tones[0], 0.8); add(st, spb, 'pad', tones[1], 0.7); add(st, spb, 'pad', tones[2], 0.7);
        add(st, spb, 'bass', rootLow, 0.6);
        if (bar % 2 === 1) add(st + 4 + Math.floor(r() * 3), 2, 'arp', tones[Math.floor(r() * 3)] + 12, 0.45);
        [0, 2, 4, 6].forEach(function (i) { add(st + i, 1, 'shaker', 0, 0.35); });
      } else if (s.template === 'shuffle') {               // swung walking bass
        var nextRoot = chord(root - 12, scale, s.prog[(bar + 1) % s.prog.length])[0];
        var walk = [tones[0], tones[1], tones[2], nextRoot - 1];      // last note leads into the next chord
        walk.forEach(function (m, i) { add(st + i * 2, 2, 'bass', m - 12, 0.8); });
        add(st, 1, 'kick', 0, 0.75); add(st + 4, 1, 'kick', 0, 0.6);
        add(st + 2, 1, 'rim', 0, 0.55); add(st + 6, 1, 'rim', 0, 0.55);
        for (var h = 0; h < 8; h++) add(st + h, 1, 'hat', 0, h % 2 ? 0.35 : 0.5);
        [1, 5].forEach(function (i) { tones.forEach(function (m) { add(st + i, 1, 'chop', m + 12, 0.45); }); });
      } else if (s.template === 'bounce') {                // octave bass, a bit livelier
        for (var b = 0; b < 8; b++) add(st + b, 1, 'bass', rootLow + (b % 2 ? 12 : 0), b % 2 ? 0.55 : 0.8);
        add(st, 1, 'kick', 0, 0.8); add(st + 3, 1, 'kick', 0, 0.5); add(st + 4, 1, 'kick', 0, 0.7);
        add(st + 2, 1, 'rim', 0, 0.45); add(st + 6, 1, 'rim', 0, 0.45);
        [1, 3, 5, 7].forEach(function (i) { add(st + i, 1, 'hat', 0, 0.45); });
        [0, 4].forEach(function (i) { add(st + i, 3, 'arp', tones[1] + 12, 0.4); add(st + i, 3, 'arp', tones[2] + 12, 0.35); });
      }
      if (s.pad) { add(st, spb, 'pad', tones[0], 0.6); add(st, spb, 'pad', tones[1], 0.5); add(st, spb, 'pad', tones[2], 0.5); }
    }
    return { events: ev, steps: bars * spb, stepDur: 30 / s.bpm, swing: s.swing || 0 };
  }

  /* ------------------------------------------------------------------ audio graph */
  function pulseWave(ctx, duty) {                         // band-limited pulse wave (softer than square)
    var n = 40, real = new Float32Array(n), imag = new Float32Array(n);
    for (var k = 1; k < n; k++) imag[k] = (2 / (k * Math.PI)) * Math.sin(k * Math.PI * duty);
    return ctx.createPeriodicWave(real, imag);
  }
  function makeGraph(ctx) {
    var g = { ctx: ctx };
    g.master = ctx.createDynamicsCompressor();
    g.master.threshold.value = -16; g.master.ratio.value = 3; g.master.attack.value = 0.01; g.master.release.value = 0.25;
    g.master.connect(ctx.destination);
    g.music = ctx.createGain(); g.music.gain.value = 0.5; g.music.connect(g.master);
    g.sfx = ctx.createGain(); g.sfx.gain.value = 0.6; g.sfx.connect(g.master);
    g.songBus = ctx.createGain(); g.songBus.connect(g.music);              // crossfades happen here
    // soft reverb (generated impulse), shared by music and sfx
    var len = Math.floor(ctx.sampleRate * 1.6), imp = ctx.createBuffer(2, len, ctx.sampleRate), rr = rng(9);
    for (var c = 0; c < 2; c++) { var d = imp.getChannelData(c); for (var i = 0; i < len; i++) d[i] = (rr() * 2 - 1) * Math.pow(1 - i / len, 3); }
    g.reverb = ctx.createConvolver(); g.reverb.buffer = imp;
    g.wet = ctx.createGain(); g.wet.gain.value = 0.22; g.reverb.connect(g.wet); g.wet.connect(g.master);
    g.pulse25 = pulseWave(ctx, 0.25); g.pulse125 = pulseWave(ctx, 0.125);
    var nb = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate), nd = nb.getChannelData(0), nr = rng(3);
    for (var j = 0; j < nd.length; j++) nd[j] = nr() * 2 - 1;
    g.noise = nb;
    return g;
  }

  // One tone: oscillator -> envelope -> low-pass -> out (+ reverb send)
  function tone(g, out, t, f, dur, o) {
    var ctx = g.ctx, osc = ctx.createOscillator(), env = ctx.createGain(), lp = ctx.createBiquadFilter();
    t = Math.max(t, ctx.currentTime);   // a note scheduled a hair in the past (e.g. right as audio starts) plays now
    if (o.wave === 'pulse') osc.setPeriodicWave(g.pulse25);
    else if (o.wave === 'pulse12') osc.setPeriodicWave(g.pulse125);
    else osc.type = o.wave || 'triangle';
    osc.frequency.setValueAtTime(f, t);
    if (o.slideTo) osc.frequency.exponentialRampToValueAtTime(o.slideTo, t + (o.slideTime || dur));
    if (o.detune) osc.detune.value = o.detune;
    lp.type = 'lowpass'; lp.frequency.value = o.cutoff || 2400; lp.Q.value = 0.3;
    var a = o.a || 0.01, peak = o.vol, sus = peak * (o.s == null ? 0.6 : o.s), rel = o.r || 0.12;
    env.gain.setValueAtTime(0.0001, t);
    env.gain.linearRampToValueAtTime(peak, t + a);
    env.gain.exponentialRampToValueAtTime(Math.max(sus, 0.0001), t + a + (o.d || 0.12));
    var end = t + Math.max(dur, a + (o.d || 0.12) + 0.005);   // keep envelope events in time order
    env.gain.setValueAtTime(Math.max(sus, 0.0001), end);
    env.gain.exponentialRampToValueAtTime(0.0001, end + rel);
    osc.connect(env); env.connect(lp); lp.connect(out);
    if (o.send) { var s = ctx.createGain(); s.gain.value = o.send; lp.connect(s); s.connect(g.reverb); }
    osc.start(t); osc.stop(end + rel + 0.05);
  }
  function noise(g, out, t, dur, o) {
    var ctx = g.ctx, src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), env = ctx.createGain();
    t = Math.max(t, ctx.currentTime);
    src.buffer = g.noise; src.loop = true;
    f.type = o.type || 'highpass'; f.frequency.value = o.freq || 7000; f.Q.value = o.q || 0.7;
    if (o.sweepTo) f.frequency.exponentialRampToValueAtTime(o.sweepTo, t + dur);
    env.gain.setValueAtTime(0.0001, t);
    env.gain.linearRampToValueAtTime(o.vol, t + (o.a || 0.002));
    env.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    src.connect(f); f.connect(env); env.connect(out);
    if (o.send) { var s = ctx.createGain(); s.gain.value = o.send; env.connect(s); s.connect(g.reverb); }
    src.start(t, Math.random() * 0.5); src.stop(t + dur + 0.05);
  }

  // Instruments used by the songs. vel is 0..1.
  var INST = {
    pulse:  function (g, o, t, m, d, v) { tone(g, o, t, freq(m), d, { wave: 'pulse', vol: 0.11 * v, cutoff: 2000, a: 0.012, d: 0.18, s: 0.55, r: 0.16, send: 0.35 }); },
    tri:    function (g, o, t, m, d, v) { tone(g, o, t, freq(m), d, { wave: 'triangle', vol: 0.2 * v, cutoff: 3000, a: 0.012, d: 0.2, s: 0.6, r: 0.18, send: 0.35 }); },
    pluck:  function (g, o, t, m, d, v) { tone(g, o, t, freq(m), d, { wave: 'pulse12', vol: 0.11 * v, cutoff: 2600, a: 0.004, d: 0.3, s: 0.05, r: 0.2, send: 0.4 }); },
    echo:   function (g, o, t, m, d, v) { tone(g, o, t, freq(m), d, { wave: 'pulse12', vol: 0.07 * v, cutoff: 1400, a: 0.004, d: 0.3, s: 0.05, r: 0.25, send: 0.7 }); },
    arp:    function (g, o, t, m, d, v) { tone(g, o, t, freq(m), d, { wave: 'pulse', vol: 0.05 * v, cutoff: 1500, a: 0.004, d: 0.16, s: 0.15, r: 0.12, send: 0.3 }); },
    chop:   function (g, o, t, m, d, v) { tone(g, o, t, freq(m), d * 0.5, { wave: 'pulse12', vol: 0.035 * v, cutoff: 1800, a: 0.004, d: 0.08, s: 0.1, r: 0.06, send: 0.2 }); },
    pad:    function (g, o, t, m, d, v) {
      tone(g, o, t, freq(m), d, { wave: 'triangle', vol: 0.045 * v, cutoff: 1100, a: 0.5, d: 0.4, s: 0.85, r: 0.8, detune: -7, send: 0.5 });
      tone(g, o, t, freq(m), d, { wave: 'triangle', vol: 0.045 * v, cutoff: 1100, a: 0.5, d: 0.4, s: 0.85, r: 0.8, detune: 7, send: 0.5 }); },
    bass:   function (g, o, t, m, d, v) { tone(g, o, t, freq(m), d * 0.9, { wave: 'triangle', vol: 0.26 * v, cutoff: 900, a: 0.008, d: 0.15, s: 0.7, r: 0.08 }); },
    kick:   function (g, o, t, m, d, v) { tone(g, o, t, 110, 0.05, { wave: 'sine', vol: 0.4 * v, slideTo: 42, slideTime: 0.12, a: 0.002, d: 0.12, s: 0.01, r: 0.08 }); },
    hat:    function (g, o, t, m, d, v) { noise(g, o, t, 0.035, { freq: 7500, vol: 0.035 * v }); },
    shaker: function (g, o, t, m, d, v) { noise(g, o, t, 0.07, { type: 'bandpass', freq: 5500, q: 1.2, vol: 0.05 * v, a: 0.02 }); },
    rim:    function (g, o, t, m, d, v) { noise(g, o, t, 0.06, { type: 'bandpass', freq: 1800, q: 1.5, vol: 0.09 * v, send: 0.3 });
      tone(g, o, t, 330, 0.02, { wave: 'triangle', vol: 0.05 * v, a: 0.001, d: 0.04, s: 0.01, r: 0.03 }); }
  };

  /* ------------------------------------------------------------------ sound effects */
  function notes(g, t0, list, step, inst) { list.forEach(function (m, i) { inst(g, g.sfx, t0 + i * step, m); }); }
  var blip = function (g, o, t, m) { tone(g, o, t, freq(m), 0.06, { wave: 'pulse', vol: 0.22, cutoff: 3000, a: 0.004, d: 0.08, s: 0.3, r: 0.12, send: 0.3 }); };
  var bell = function (g, o, t, m, vol) {
    tone(g, o, t, freq(m), 0.05, { wave: 'sine', vol: (vol || 0.16) * 1.5, a: 0.002, d: 0.5, s: 0.15, r: 0.6, send: 0.5 });
    tone(g, o, t, freq(m) * 2.76, 0.03, { wave: 'sine', vol: (vol || 0.16) * 0.35, a: 0.002, d: 0.25, s: 0.05, r: 0.3, send: 0.5 }); };
  var SFX = {
    join:      { name: 'Player joins', desc: 'Soft two-note "bloop" each time someone joins the lobby.',
      play: function (g, t) { notes(g, t, [72, 79], 0.07, blip); } },
    click:     { name: 'Button click', desc: 'Tiny click for menu buttons.',
      play: function (g, t) { tone(g, g.sfx, t, 1200, 0.01, { wave: 'triangle', vol: 0.22, a: 0.001, d: 0.03, s: 0.01, r: 0.02 }); } },
    start:     { name: 'Game start', desc: 'Rising chime arpeggio when the host presses Start.',
      play: function (g, t) { notes(g, t, [60, 64, 67, 72, 76, 79, 84], 0.06, blip); } },
    question:  { name: 'Question appears', desc: 'Soft whoosh with a low chime as each question shows up.',
      play: function (g, t) { noise(g, g.sfx, t, 0.45, { type: 'bandpass', freq: 600, sweepTo: 3000, q: 0.8, vol: 0.12, a: 0.2, send: 0.4 }); bell(g, g.sfx, t + 0.25, 64, 0.1); } },
    answers:   { name: 'Answers open', desc: 'Bright "ding" when the answer tiles appear and the timer starts.',
      play: function (g, t) { bell(g, g.sfx, t, 84, 0.13); } },
    tick:      { name: 'Last 5 seconds', desc: 'Quiet wooden tick each second for the last five; the final one is higher.',
      play: function (g, t) { [0, 1, 2, 3, 4].forEach(function (i) { tone(g, g.sfx, t + i * 0.5, i === 4 ? 1320 : 880, 0.01, { wave: 'triangle', vol: 0.2, a: 0.001, d: 0.05, s: 0.01, r: 0.04 }); }); } },
    allin:     { name: 'Everyone answered', desc: 'Happy two-note chime when all players are in early.',
      play: function (g, t) { bell(g, g.sfx, t, 79, 0.11); bell(g, g.sfx, t + 0.12, 84, 0.12); } },
    timesup:   { name: "Time's up", desc: 'Gentle descending three-note "bwoop" when the timer runs out.',
      play: function (g, t) { notes(g, t, [72, 67, 60], 0.11, function (g2, o, tt, m) { tone(g2, o, tt, freq(m), 0.08, { wave: 'triangle', vol: 0.22, a: 0.005, d: 0.1, s: 0.4, r: 0.15, send: 0.3 }); }); } },
    hooves:    { name: 'Race hoofbeats', desc: 'Light pitter-patter while the antelopes run in the answer race.',
      play: function (g, t) { for (var i = 0; i < 12; i++) { var tt = t + i * 0.12 + (i % 2) * 0.03; noise(g, g.sfx, tt, 0.05, { type: 'bandpass', freq: 900 + (i % 3) * 200, q: 0.9, vol: 0.32 }); } } },
    flag:      { name: 'Correct answer flag', desc: 'Little sparkle when the checkered flag appears on the right answer.',
      play: function (g, t) { notes(g, t, [84, 88, 91, 96], 0.05, function (g2, o, tt, m) { bell(g2, o, tt, m, 0.07); }); } },
    hop:       { name: 'Leaderboard hop', desc: 'Small "boing" as antelopes hop to new ledges.',
      play: function (g, t) { tone(g, g.sfx, t, 300, 0.12, { wave: 'triangle', vol: 0.28, slideTo: 700, slideTime: 0.1, a: 0.005, d: 0.1, s: 0.3, r: 0.08 }); } },
    rankup:    { name: 'Moved up', desc: 'Quick sparkle for players who climbed (the green ▲).',
      play: function (g, t) { notes(g, t, [79, 83, 86, 91], 0.04, blip); } },
    poster:    { name: 'Poster drop', desc: 'Soft "thump" when each wanted poster hits the wall.',
      play: function (g, t) { tone(g, g.sfx, t, 140, 0.05, { wave: 'sine', vol: 0.45, slideTo: 60, slideTime: 0.12, a: 0.002, d: 0.12, s: 0.01, r: 0.1 }); noise(g, g.sfx, t, 0.08, { type: 'lowpass', freq: 900, vol: 0.2 }); } },
    drumroll:  { name: 'Drumroll', desc: 'Soft snare roll that builds while the mascot says "And the winner is…".',
      play: function (g, t) { for (var i = 0; i < 26; i++) noise(g, g.sfx, t + i * 0.05, 0.05, { type: 'bandpass', freq: 1700, q: 0.9, vol: 0.06 + 0.2 * (i / 26) }); } },
    fanfare:   { name: 'Winner fanfare', desc: 'Short chiptune fanfare when the champion is revealed.',
      play: function (g, t) {
        var f = function (m, at, d) { tone(g, g.sfx, t + at, freq(m), d, { wave: 'pulse', vol: 0.09, cutoff: 2600, a: 0.01, d: 0.1, s: 0.7, r: 0.2, send: 0.4 }); };
        f(67, 0, 0.12); f(67, 0.15, 0.12); f(67, 0.3, 0.12); f(72, 0.45, 0.7); f(76, 0.45, 0.7); f(79, 0.45, 0.7);
        tone(g, g.sfx, t + 0.45, freq(48), 0.7, { wave: 'triangle', vol: 0.2, a: 0.01, d: 0.2, s: 0.7, r: 0.3 }); } }
  };

  /* ------------------------------------------------------------------ engine */
  var engine = {
    songs: SONGS, effects: SFX, ctx: null, g: null, current: null,
    _vol: { music: 0.5, sfx: 0.6 },
    unlock: function () {
      if (!this.ctx) {
        var AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return false;
        this.ctx = new AC(); this.g = makeGraph(this.ctx);
        this.g.music.gain.value = this._vol.music; this.g.sfx.gain.value = this._vol.sfx;
      }
      if (this.ctx.state === 'suspended') this.ctx.resume();
      return true;
    },
    setVolume: function (which, v) {
      this._vol[which] = v;
      if (this.g) this.g[which].gain.setTargetAtTime(v, this.ctx.currentTime, 0.05);
    },
    sfx: function (id) {
      if (!this.unlock() || !SFX[id]) return;
      SFX[id].play(this.g, this.ctx.currentTime + 0.02);
    },
    // Crossfade to a song (no-op if it's already playing). opts.startAt = seconds into the loop.
    playSong: function (id, opts) {
      if (!this.unlock() || !SONGS[id]) return;
      if (this.current && this.current.id === id) return;
      this.stop(0.9);
      var ctx = this.ctx, bus = ctx.createGain(), c = compose(SONGS[id]);
      bus.gain.setValueAtTime(0.0001, ctx.currentTime);
      bus.gain.exponentialRampToValueAtTime(1, ctx.currentTime + 1.2);
      bus.connect(this.g.songBus);
      var loopLen = c.steps * c.stepDur, offset = (opts && opts.startAt ? opts.startAt % loopLen : 0);
      var song = { id: id, bus: bus, c: c, loopStart: ctx.currentTime + 0.08 - offset, next: 0, loopLen: loopLen, timer: null };
      // skip events before the offset in the first loop
      var self = this;
      song.timer = setInterval(function () { self._schedule(song); }, 40);
      this._schedule(song);
      this.current = song;
    },
    // where we are in the current song's loop (seconds) - lets pages resume music after navigating
    position: function () {
      if (!this.current) return 0;
      return Math.max(0, this.ctx.currentTime - this.current.loopStart) % this.current.loopLen;
    },
    _schedule: function (song) {
      var ctx = this.ctx, ahead = ctx.currentTime + 0.25, c = song.c, ev = c.events;
      while (true) {
        var loop = Math.floor(song.next / ev.length), e = ev[song.next % ev.length];
        var t = song.loopStart + loop * song.loopLen + e.step * c.stepDur + (e.step % 2 ? c.swing * c.stepDur : 0);
        if (t > ahead) break;
        if (t >= ctx.currentTime - 0.01) INST[e.inst](this.g, song.bus, t, e.midi, e.len * c.stepDur, e.vel);
        song.next++;
      }
    },
    stop: function (fade) {
      var s = this.current; if (!s) return;
      this.current = null;
      var ctx = this.ctx, f = fade == null ? 0.8 : fade;
      clearInterval(s.timer);
      s.bus.gain.cancelScheduledValues(ctx.currentTime);
      s.bus.gain.setValueAtTime(s.bus.gain.value || 0.0001, ctx.currentTime);
      s.bus.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + f + 0.01);
      setTimeout(function () { s.bus.disconnect(); }, (f + 0.6) * 1000);
    },
    // ---- for testing: render a song or effect offline into an AudioBuffer
    renderOffline: function (kind, id, seconds) {
      var OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
      var ctx = new OAC(2, Math.ceil(44100 * seconds), 44100), g = makeGraph(ctx);
      g.music.gain.value = this._vol.music; g.sfx.gain.value = this._vol.sfx;
      if (kind === 'sfx') SFX[id].play(g, 0.05);
      else {
        var c = compose(SONGS[id]), loopLen = c.steps * c.stepDur;
        for (var L = 0; L * loopLen < seconds; L++) c.events.forEach(function (e) {
          var t = 0.05 + L * loopLen + e.step * c.stepDur + (e.step % 2 ? c.swing * c.stepDur : 0);
          if (t < seconds) INST[e.inst](g, g.songBus, t, e.midi, e.len * c.stepDur, e.vel);
        });
      }
      return ctx.startRendering();
    },
    loopSeconds: function (id) { var c = compose(SONGS[id]); return c.steps * c.stepDur; }
  };

  // first click / key press anywhere unlocks audio (browser autoplay rule)
  ['pointerdown', 'keydown', 'touchstart'].forEach(function (ev) {
    window.addEventListener(ev, function () { engine.unlock(); }, { once: true, capture: true });
  });

  window.AAA = window.AAA || {};
  window.AAA.chiptune = engine;
})();
