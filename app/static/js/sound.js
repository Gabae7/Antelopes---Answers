/*
 * Music + sound effects for the host's computer.
 *
 * Which song plays where (change these to swap songs; the options live in
 * chiptune.js):
 */
var AAA_SONGS = {
  menu: 'mesa_morning',      // title, menus, editor, How to Play, Settings, host lobby
  game: 'heat_shimmer',      // every question (and the answer race)
  board: 'ledge_lullaby',    // Mesa Climb standings
  results: 'tumbleweed_trot' // Wanted Posters final results
};
/*
 * Pages say which music they want with <body data-music="menu|game|...|none">.
 * Sound only plays on the host's computer (<body data-audio="on">); players'
 * phones never load the music engine, and AAA.sound calls do nothing there.
 *
 *   AAA.sound.music('game')   // crossfade to the gameplay song
 *   AAA.sound.sfx('poster')   // play an effect
 *
 * Volumes and mute are saved in this browser (Settings page + speaker button).
 * The menu song carries on where it left off when you click between pages.
 */
(function () {
  'use strict';
  window.AAA = window.AAA || {};
  var body = document.body;
  var engine = window.AAA.chiptune;
  var enabled = body.getAttribute('data-audio') === 'on' && !!engine;
  var KEY = { music: 'aaa-music-vol', sfx: 'aaa-sfx-vol', muted: 'aaa-muted', state: 'aaa-music-state' };

  function load(k, d) { try { var v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } }
  function save(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }

  var prefs = {
    music: parseFloat(load(KEY.music, '0.5')),
    sfx: parseFloat(load(KEY.sfx, '0.6')),
    muted: load(KEY.muted, '0') === '1'
  };
  var wanted = null;            // the slot this page wants playing

  function applyVolumes() {
    if (!enabled) return;
    engine.setVolume('music', prefs.muted ? 0 : prefs.music);
    engine.setVolume('sfx', prefs.muted ? 0 : prefs.sfx);
  }

  // Resume the same song from where the previous page left off.
  function resumePoint(id) {
    try {
      var s = JSON.parse(sessionStorage.getItem(KEY.state) || 'null');
      if (s && s.id === id) return s.pos + (Date.now() - s.t) / 1000;
    } catch (e) {}
    return 0;
  }
  window.addEventListener('pagehide', function () {
    if (!enabled || !engine.current) return;
    try { sessionStorage.setItem(KEY.state, JSON.stringify({ id: engine.current.id, pos: engine.position(), t: Date.now() })); } catch (e) {}
  });

  function startWanted() {
    if (!enabled || !wanted) return;
    if (wanted === 'none') { engine.stop(); return; }
    var id = AAA_SONGS[wanted];
    if (!id || (engine.current && engine.current.id === id)) return;
    engine.playSong(id, { startAt: resumePoint(id) });
  }

  var api = {
    enabled: enabled,
    songs: AAA_SONGS,
    music: function (slot) { wanted = slot; startWanted(); },
    sfx: function (name) { if (enabled && !prefs.muted) engine.sfx(name); },
    isMuted: function () { return prefs.muted; },
    setMuted: function (m) {
      prefs.muted = !!m; save(KEY.muted, m ? '1' : '0'); applyVolumes(); updateButton();
      window.dispatchEvent(new CustomEvent('aaa-sound-change'));   // keeps the Settings checkbox in sync
    },
    getVolume: function (which) { return prefs[which]; },
    setVolume: function (which, v) { prefs[which] = v; save(KEY[which], String(v)); applyVolumes(); }
  };
  window.AAA.sound = api;
  if (!enabled) return;

  applyVolumes();

  // ---- speaker button (top-right on host screens)
  var btn = document.getElementById('aaa-mute');
  function updateButton() {
    if (!btn) return;
    btn.classList.toggle('is-muted', prefs.muted);
    btn.setAttribute('aria-pressed', prefs.muted ? 'true' : 'false');
    btn.setAttribute('aria-label', prefs.muted ? 'Unmute music and sounds' : 'Mute music and sounds');
    btn.title = prefs.muted ? 'Sound off (click to turn on)' : 'Sound on (click to mute)';
  }
  if (btn) {
    btn.hidden = false;
    btn.addEventListener('click', function () { api.setMuted(!prefs.muted); if (!prefs.muted) startWanted(); });
    updateButton();
  }

  // ---- soft click on buttons
  document.addEventListener('click', function (e) {
    var t = e.target.closest('.btn, .pic-btn');
    if (t && t.id !== 'aaa-mute') api.sfx('click');
  }, true);

  // ---- start this page's music. Browsers may block sound until the first
  // click on a page; if so, start it on the first click/key/tap.
  wanted = body.getAttribute('data-music') || 'menu';
  engine.unlock();
  startWanted();
  ['pointerdown', 'keydown', 'touchstart'].forEach(function (ev) {
    window.addEventListener(ev, function () { engine.unlock(); startWanted(); }, { capture: true });
  });
})();
