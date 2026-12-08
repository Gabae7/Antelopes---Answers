/*
 * Pixel-art shapes for answer tiles, so players can tell answers apart at a
 * glance (and the host can say "pick the triangle!").
 *
 *   AAA.answerShape(index, questionType)  ->  inline SVG string
 *
 * The same answer index always gets the same shape on the host and player
 * screens. True/False questions use a checkmark (True) and an X (False).
 * Each shape is a 9x9 pixel grid drawn white with a dark drop shadow.
 *
 *   AAA.questionType(type)               ->  { name, say, icons }  (labels for mc / tf / ms)
 *   AAA.announceQuestionType(el, type)   fills `el` with the mascot announcing the type
 */
(function () {
  'use strict';

  var SHAPES = {
    Triangle: ['....#....', '....#....', '...###...', '...###...', '..#####..',
               '..#####..', '.#######.', '.#######.', '#########'],
    Diamond:  ['....#....', '...###...', '..#####..', '.#######.', '#########',
               '.#######.', '..#####..', '...###...', '....#....'],
    Circle:   ['...###...', '.#######.', '.#######.', '#########', '#########',
               '#########', '.#######.', '.#######.', '...###...'],
    Square:   ['.........', '.#######.', '.#######.', '.#######.', '.#######.',
               '.#######.', '.#######.', '.#######.', '.........'],
    Star:     ['....#....', '....#....', '...###...', '#########', '.#######.',
               '..#####..', '..##.##..', '.##...##.', '.#.....#.'],
    Heart:    ['.........', '.##...##.', '####.####', '#########', '#########',
               '.#######.', '..#####..', '...###...', '....#....'],
    Check:    ['.........', '........#', '.......##', '......##.', '#....##..',
               '##..##...', '.####....', '..##.....', '.........'],
    X:        ['##.....##', '###...###', '.###.###.', '..#####..', '...###...',
               '..#####..', '.###.###.', '###...###', '##.....##']
  };
  var ORDER = ['Triangle', 'Diamond', 'Circle', 'Square', 'Star', 'Heart'];

  function toPath(rows, dx, dy) {
    var d = '';
    for (var y = 0; y < rows.length; y++)
      for (var x = 0; x < rows[y].length; x++)
        if (rows[y][x] === '#') d += 'M' + (x + dx) + ' ' + (y + dy) + 'h1v1h-1z';
    return d;
  }

  var cache = {};
  function svg(name) {
    if (!cache[name]) {
      var rows = SHAPES[name];
      cache[name] =
        '<svg class="answer-shape" viewBox="0 0 10 10" shape-rendering="crispEdges" role="img" aria-label="' + name + '">' +
        '<path class="answer-shape-shadow" d="' + toPath(rows, 1, 1) + '"/>' +
        '<path class="answer-shape-fill" d="' + toPath(rows, 0, 0) + '"/>' +
        '</svg>';
    }
    return cache[name];
  }

  function answerShape(index, type) {
    if (type === 'tf') return svg(index === 0 ? 'Check' : 'X');
    return svg(ORDER[index % ORDER.length]);
  }

  // How each question type is announced before the question shows.
  var TYPES = {
    mc: { name: 'Multiple Choice', say: 'Multiple choice! Pick one answer.', tiles: 4 },
    tf: { name: 'True or False', say: 'True or false?', tiles: 2 },
    ms: { name: 'Select All', say: 'Select all that apply!', tiles: 4 }
  };
  function questionType(type) {
    var t = TYPES[type] || TYPES.mc, icons = '';
    for (var i = 0; i < t.tiles; i++)
      icons += '<span class="qt-tile c' + (i + 1) + '">' + answerShape(i, type) + (type === 'ms' && i < 2 ? '<span class="qt-check" aria-hidden="true">&#10003;</span>' : '') + '</span>';
    return { name: t.name, say: t.say, icons: icons };
  }
  function announceQuestionType(el, type) {
    var t = questionType(type);
    el.innerHTML =
      '<canvas class="qa-mascot" aria-hidden="true"></canvas>' +
      '<div class="qa-bubble" role="status"><span class="qa-say">' + t.say + '</span>' +
      '<span class="qa-badge"><span class="qa-icons" aria-hidden="true">' + t.icons + '</span><span class="qa-name">' + t.name + '</span></span></div>';
    if (window.AAA.drawMascotSprite) window.AAA.drawMascotSprite(el.querySelector('.qa-mascot'), 'cheer');
  }

  window.AAA = window.AAA || {};
  window.AAA.answerShape = answerShape;
  window.AAA.questionType = questionType;
  window.AAA.announceQuestionType = announceQuestionType;
})();
