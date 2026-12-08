/*
 * Search + sort for the quiz lists (Edit Quiz and Host screens).
 *
 * Search looks through quiz names, question text, and answer options. It's
 * case- and accent-insensitive, and every word typed must appear somewhere in
 * the quiz ("desert gila" finds a quiz with both words). When the match is
 * inside a question rather than the name, the matching question is shown
 * under the quiz with the words highlighted.
 */
(function () {
  'use strict';

  var dataEl = document.getElementById('quizData');
  if (!dataEl) return;
  var quizzes = JSON.parse(dataEl.textContent);
  var list = document.getElementById('quizList');
  var search = document.getElementById('quizSearch');
  var sortSel = document.getElementById('quizSort');
  var countEl = document.getElementById('quizCount');
  var noMatch = document.getElementById('noMatches');
  var SORT_KEY = 'aaa-quiz-sort';

  // ---------- text helpers ----------
  // Lower-case and strip accents one character at a time, so the folded text
  // stays the same length as the original and match positions line up for
  // highlighting (e.g. "Café" -> "cafe").
  function fold(s) {
    return String(s).split('').map(function (ch) {
      var f = ch.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
      return f.length ? f[0] : ch;
    }).join('');
  }
  // Fill an element with text, wrapping the matched words in <mark>.
  // Built with text nodes only (never innerHTML), so quiz text can't inject markup.
  function highlight(el, text, words) {
    el.textContent = '';
    var folded = fold(text), marks = [];
    words.forEach(function (w) {
      var from = 0, at;
      while (w && (at = folded.indexOf(w, from)) !== -1) { marks.push([at, at + w.length]); from = at + w.length; }
    });
    marks.sort(function (a, b) { return a[0] - b[0]; });
    var pos = 0;
    marks.forEach(function (m) {
      if (m[0] < pos) return;                                   // skip overlaps
      el.appendChild(document.createTextNode(text.slice(pos, m[0])));
      var mk = document.createElement('mark'); mk.textContent = text.slice(m[0], m[1]); el.appendChild(mk);
      pos = m[1];
    });
    el.appendChild(document.createTextNode(text.slice(pos)));
  }
  // Shorten long text around the first match so the snippet stays one or two lines.
  function snippet(text, words) {
    var max = 90;
    if (text.length <= max) return text;
    var f = fold(text), first = Infinity;
    words.forEach(function (w) { var i = f.indexOf(w); if (i !== -1 && i < first) first = i; });
    if (first === Infinity) first = 0;
    var start = Math.max(0, Math.min(first - 30, text.length - max));
    return (start > 0 ? '…' : '') + text.slice(start, start + max) + (start + max < text.length ? '…' : '');
  }

  // ---------- index ----------
  var items = {};
  Array.prototype.forEach.call(list.querySelectorAll('.quiz-item'), function (a) { items[a.dataset.id] = a; });
  quizzes.forEach(function (q) {
    q.foldedName = fold(q.name);
    q.parts = q.questions.map(function (qq, i) {
      return { label: 'Q' + (i + 1) + ': ', text: qq.text, options: qq.options,
               folded: fold(qq.text + ' \u0001 ' + qq.options.join(' \u0001 ')) };
    });
    q.all = q.foldedName + ' \u0001 ' + q.parts.map(function (p) { return p.folded; }).join(' \u0001 ');
    // friendly local date
    var t = items[q.id] && items[q.id].querySelector('time');
    if (t) {
      var d = new Date(q.created_at + (/[zZ]|[+-]\d\d:?\d\d$/.test(q.created_at) ? '' : 'Z'));
      if (!isNaN(d)) t.textContent = 'Created ' + d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
    }
  });

  // ---------- sort ----------
  var SORTS = {
    newest: function (a, b) { return a.created_at < b.created_at ? 1 : -1; },
    oldest: function (a, b) { return a.created_at > b.created_at ? 1 : -1; },
    name:   function (a, b) { return a.name.localeCompare(b.name, undefined, { sensitivity: 'base', numeric: true }); },
    most:   function (a, b) { return b.question_count - a.question_count || a.name.localeCompare(b.name); },
    fewest: function (a, b) { return a.question_count - b.question_count || a.name.localeCompare(b.name); }
  };
  try { var saved = localStorage.getItem(SORT_KEY); if (saved && SORTS[saved]) sortSel.value = saved; } catch (e) {}

  // ---------- render ----------
  function update() {
    var words = fold(search.value).split(/\s+/).filter(Boolean);
    var shown = 0;
    quizzes.slice().sort(SORTS[sortSel.value] || SORTS.newest).forEach(function (q) {
      var a = items[q.id]; if (!a) return;
      list.appendChild(a);                                       // reorder
      var ok = words.every(function (w) { return q.all.indexOf(w) !== -1; });
      a.hidden = !ok;
      var nameEl = a.querySelector('.quiz-name'), matchEl = a.querySelector('.quiz-match');
      if (!ok) return;
      shown++;
      highlight(nameEl, q.name, words);
      // If some typed word isn't in the name, show the question where it was found.
      var missing = words.filter(function (w) { return q.foldedName.indexOf(w) === -1; });
      var part = missing.length && q.parts.filter(function (p) {
        return missing.some(function (w) { return p.folded.indexOf(w) !== -1; });
      })[0];
      if (part) {
        var inQuestion = missing.some(function (w) { return fold(part.text).indexOf(w) !== -1; });
        var hit = inQuestion ? part.text
          : part.options.filter(function (o) { return missing.some(function (w) { return fold(o).indexOf(w) !== -1; }); })[0];
        var prefix = inQuestion ? part.label : part.label + 'answer “';
        var body = snippet(hit, missing);
        matchEl.textContent = prefix;
        var span = document.createElement('span'); highlight(span, body, missing); matchEl.appendChild(span);
        if (!inQuestion) matchEl.appendChild(document.createTextNode('”'));
        matchEl.hidden = false;
      } else {
        matchEl.hidden = true; matchEl.textContent = '';
      }
    });
    var total = quizzes.length;
    countEl.textContent = words.length ? 'Showing ' + shown + ' of ' + total + ' quiz' + (total === 1 ? '' : 'zes')
                                       : total + ' quiz' + (total === 1 ? '' : 'zes');
    noMatch.hidden = shown !== 0;
    if (!shown) noMatch.textContent = 'No quizzes match “' + search.value.trim() + '”.';
  }

  search.addEventListener('input', update);
  search.addEventListener('keydown', function (e) { if (e.key === 'Escape') { search.value = ''; update(); } });
  sortSel.addEventListener('change', function () {
    try { localStorage.setItem(SORT_KEY, sortSel.value); } catch (e) {}
    update();
  });
  update();
})();
