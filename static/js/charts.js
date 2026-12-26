/*!
 * charts.js — tiny dependency-free chart helpers (SVG / HTML) for the dashboard & analytics pages.
 * Every helper renders into a container element and draws ONLY the data it is given;
 * callers decide when to show an empty state instead.
 */
(function (global) {
  'use strict';

  var NS = 'http://www.w3.org/2000/svg';
  var PALETTE = ['#c18bff', '#ff9ac1', '#ffd479', '#5eead4', '#7dd3fc', '#fb923c', '#a3e635', '#f0abfc'];
  var uid = 0;

  function esc(v) { return global.App ? global.App.esc(v) : String(v); }
  function el(name, attrs, text) {
    var n = document.createElementNS(NS, name);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text != null) n.textContent = text;
    return n;
  }
  function niceMax(v) {
    if (v <= 0) return 1;
    var p = Math.pow(10, Math.floor(Math.log10(v))), n = v / p;
    return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p;
  }
  /** Gridline count: whole-number steps when the maximum is small (counts can't be fractional). */
  function tickCount(max) { return max <= 4 && Math.floor(max) === max ? max : 4; }
  function defs(svg, id) {
    var d = el('defs');
    var g1 = el('linearGradient', { id: 'gradBar' + id, x1: 0, y1: 0, x2: 0, y2: 1 });
    g1.appendChild(el('stop', { offset: '0%', 'stop-color': '#ff9ac1' }));
    g1.appendChild(el('stop', { offset: '100%', 'stop-color': '#c18bff' }));
    var g2 = el('linearGradient', { id: 'gradArea' + id, x1: 0, y1: 0, x2: 0, y2: 1 });
    g2.appendChild(el('stop', { offset: '0%', 'stop-color': '#c18bff', 'stop-opacity': 0.35 }));
    g2.appendChild(el('stop', { offset: '100%', 'stop-color': '#c18bff', 'stop-opacity': 0 }));
    d.appendChild(g1); d.appendChild(g2); svg.appendChild(d);
  }

  /** Horizontal bars (HTML) — best for long category labels. items: [{label, value, sub?}] */
  function hbars(container, items, opts) {
    opts = opts || {};
    var max = Math.max.apply(null, items.map(function (i) { return Number(i.value) || 0; }).concat([1]));
    var fmt = opts.format || function (v) { return String(v); };
    container.innerHTML = '<div class="hbar-list">' + items.map(function (i) {
      var w = Math.max(2, (Number(i.value) || 0) / max * 100);
      return '<div class="hbar"><div class="hbar-top"><span title="' + esc(i.label) + '">' + esc(i.label) + '</span><span>' + esc(fmt(i.value)) + (i.sub ? ' · ' + esc(i.sub) : '') + '</span></div>' +
        '<div class="hbar-track" role="img" aria-label="' + esc(i.label) + ': ' + esc(fmt(i.value)) + '"><i style="width:' + w + '%"></i></div></div>';
    }).join('') + '</div>';
  }

  /** Vertical columns (SVG). items: [{label, value}] */
  function columns(container, items, opts) {
    opts = opts || {};
    var id = ++uid, W = 520, H = 220, m = { l: 34, r: 8, t: 14, b: 30 };
    var max = niceMax(Math.max.apply(null, items.map(function (i) { return Number(i.value) || 0; }).concat([1])));
    var svg = el('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': opts.label || 'Bar chart' });
    defs(svg, id);
    var ticks = tickCount(max);
    for (var g = 0; g <= ticks; g++) {
      var y = m.t + (H - m.t - m.b) * (1 - g / ticks);
      svg.appendChild(el('line', { x1: m.l, x2: W - m.r, y1: y, y2: y, 'class': 'grid-line' }));
      svg.appendChild(el('text', { x: m.l - 6, y: y + 3, 'text-anchor': 'end' }, String(Math.round(max * g / ticks * 10) / 10)));
    }
    var bw = (W - m.l - m.r) / items.length;
    items.forEach(function (it, i) {
      var v = Number(it.value) || 0, h = (H - m.t - m.b) * v / max, x = m.l + i * bw + bw * 0.18, w = bw * 0.64, y = H - m.b - h;
      var r = el('rect', { x: x, y: y, width: w, height: Math.max(h, 0), rx: 5, fill: 'url(#gradBar' + id + ')', 'class': 'bar-rect' });
      r.appendChild(el('title', {}, it.label + ': ' + v));
      svg.appendChild(r);
      svg.appendChild(el('text', { x: x + w / 2, y: y - 5, 'text-anchor': 'middle', 'class': 'value-label' }, String(v)));
      svg.appendChild(el('text', { x: x + w / 2, y: H - m.b + 16, 'text-anchor': 'middle' }, it.label));
    });
    container.innerHTML = ''; container.appendChild(svg);
  }

  /** Line + area over categorical x (SVG). points: [{label, value}] */
  function line(container, points, opts) {
    opts = opts || {};
    var id = ++uid, W = 520, H = 220, m = { l: 34, r: 14, t: 16, b: 30 };
    var max = niceMax(Math.max.apply(null, points.map(function (p) { return Number(p.value) || 0; }).concat([1])));
    var svg = el('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': opts.label || 'Line chart' });
    defs(svg, id);
    var ticks = tickCount(max);
    for (var g = 0; g <= ticks; g++) {
      var y = m.t + (H - m.t - m.b) * (1 - g / ticks);
      svg.appendChild(el('line', { x1: m.l, x2: W - m.r, y1: y, y2: y, 'class': 'grid-line' }));
      svg.appendChild(el('text', { x: m.l - 6, y: y + 3, 'text-anchor': 'end' }, String(Math.round(max * g / ticks * 10) / 10)));
    }
    var n = points.length, innerW = W - m.l - m.r;
    var xy = points.map(function (p, i) {
      return [m.l + (n === 1 ? innerW / 2 : innerW * i / (n - 1)), H - m.b - (H - m.t - m.b) * (Number(p.value) || 0) / max];
    });
    if (n > 1) {
      var d = xy.map(function (p, i) { return (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1); }).join(' ');
      svg.appendChild(el('path', { d: d + ' L' + xy[n - 1][0] + ' ' + (H - m.b) + ' L' + xy[0][0] + ' ' + (H - m.b) + ' Z', fill: 'url(#gradArea' + id + ')' }));
      svg.appendChild(el('path', { d: d, 'class': 'line-path' }));
    }
    var every = Math.ceil(n / 7);
    points.forEach(function (p, i) {
      var c = el('circle', { cx: xy[i][0], cy: xy[i][1], r: 4, 'class': 'dot' });
      c.appendChild(el('title', {}, p.label + ': ' + p.value));
      svg.appendChild(c);
      if (i % every === 0 || i === n - 1) svg.appendChild(el('text', { x: xy[i][0], y: H - m.b + 16, 'text-anchor': 'middle' }, p.label));
    });
    container.innerHTML = ''; container.appendChild(svg);
  }

  /** Donut + legend. items: [{label, value}] */
  function donut(container, items, opts) {
    opts = opts || {};
    var total = items.reduce(function (s, i) { return s + (Number(i.value) || 0); }, 0);
    var R = 54, C = 2 * Math.PI * R, off = 0;
    var svg = el('svg', { viewBox: '0 0 150 150', role: 'img', 'aria-label': opts.label || 'Distribution chart' });
    svg.appendChild(el('circle', { cx: 75, cy: 75, r: R, fill: 'none', stroke: 'rgba(255,255,255,.08)', 'stroke-width': 18 }));
    items.forEach(function (it, i) {
      var frac = total ? (Number(it.value) || 0) / total : 0, len = frac * C;
      var c = el('circle', { cx: 75, cy: 75, r: R, fill: 'none', stroke: PALETTE[i % PALETTE.length], 'stroke-width': 18,
        'stroke-dasharray': len.toFixed(2) + ' ' + (C - len).toFixed(2), 'stroke-dashoffset': (-off).toFixed(2), transform: 'rotate(-90 75 75)' });
      c.appendChild(el('title', {}, it.label + ': ' + it.value));
      svg.appendChild(c); off += len;
    });
    svg.appendChild(el('text', { x: 75, y: 76, 'text-anchor': 'middle', 'class': 'donut-center' }, String(opts.center != null ? opts.center : total)));
    svg.appendChild(el('text', { x: 75, y: 92, 'text-anchor': 'middle', 'class': 'donut-sub' }, opts.centerLabel || 'total'));
    var wrap = document.createElement('div');
    wrap.className = 'donut-wrap';
    wrap.appendChild(svg);
    var ul = document.createElement('ul');
    ul.className = 'legend';
    ul.innerHTML = items.map(function (it, i) {
      var p = total ? Math.round((Number(it.value) || 0) / total * 100) : 0;
      return '<li><i style="background:' + PALETTE[i % PALETTE.length] + '"></i><span>' + esc(it.label) + '</span><b>' + esc(it.value) + ' <span class="faint">(' + p + '%)</span></b></li>';
    }).join('');
    wrap.appendChild(ul);
    container.innerHTML = ''; container.appendChild(wrap);
  }

  global.Charts = { hbars: hbars, columns: columns, line: line, donut: donut, PALETTE: PALETTE };
})(window);
