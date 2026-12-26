/*!
 * comparison.js — side-by-side tool comparison (/compare)
 *
 * Backend: GET /api/compare?ids=1,2,3   (parameter name is `ids`; 2–10 distinct positive ints)
 *   -> { success, tools: [ { tool_id, tool_name, category, subcategory, rating, pricing_type, free_plan(bool), difficulty,
 *        platform, website, input_types, output_types, best_for, capabilities{name:0|1}, active_capabilities[], strengths[], limitations[] } ], count }
 * Selection is kept in the URL (?ids=) and in localStorage so the navigation badge / tool cards stay in sync.
 */
(function () {
  'use strict';
  var App = window.App, API = window.API, $ = App.$, esc = App.esc;
  var out = $('#cmp-output');
  if (!out) return;

  var MAX = App.compare.max;
  var catalog = [];            // all tools (id, name, category) for the picker
  var picked = [];             // [{id, name}]
  var diffOnly = false;
  var reqId = 0;
  var lastTools = null;        // last successful comparison, so the 'differences only' toggle needs no refetch

  /* ---------- selection ---------- */
  function persist() {
    App.compare.set(picked.slice());
    var qs = picked.length ? '?ids=' + picked.map(function (p) { return p.id; }).join(',') : '';
    history.replaceState(null, '', location.pathname + qs);
  }
  function nameOf(id) { var t = catalog.filter(function (c) { return Number(c.tool_id) === Number(id); })[0]; return t ? t.tool_name : 'Tool ' + id; }
  function has(id) { return picked.some(function (p) { return p.id === Number(id); }); }
  function add(id) {
    id = Number(id);
    if (has(id)) return;
    if (picked.length >= MAX) { App.toast('error', 'You can compare up to ' + MAX + ' tools at a time.'); return; }
    picked.push({ id: id, name: nameOf(id) }); changed();
  }
  function remove(id) { picked = picked.filter(function (p) { return p.id !== Number(id); }); changed(); }
  function changed() { persist(); renderPicks(); renderOptions(); run(); }

  function renderPicks() {
    var box = $('#cmp-picks');
    box.innerHTML = picked.length
      ? picked.map(function (p) { return '<span class="pick">' + esc(p.name) + '<button type="button" data-remove="' + esc(p.id) + '" aria-label="Remove ' + esc(p.name) + ' from comparison">✕</button></span>'; }).join('')
      : '<span class="muted">No tools selected yet.</span>';
    $('#cmp-count').textContent = picked.length + ' / ' + MAX;
    $('#cmp-clear').hidden = picked.length === 0;
  }
  function renderOptions() {
    var q = $('#cmp-filter').value.trim().toLowerCase();
    var list = catalog.filter(function (t) {
      return !has(t.tool_id) && (!q || (t.tool_name + ' ' + (t.category || '')).toLowerCase().indexOf(q) !== -1);
    }).slice(0, 14);
    $('#cmp-options').innerHTML = list.length
      ? list.map(function (t) { return '<button type="button" class="chip" data-add="' + esc(t.tool_id) + '" ' + (picked.length >= MAX ? 'disabled' : '') + '>+ ' + esc(t.tool_name) + ' <span class="faint">' + esc(t.category || '') + '</span></button>'; }).join('')
      : '<span class="muted">' + (q ? 'No tools match “' + esc(q) + '”.' : 'All available tools are already selected.') + '</span>';
  }

  /* ---------- comparison ---------- */
  function run() {
    var id = ++reqId;
    if (picked.length < 2) {
      out.innerHTML = App.stateHtml('empty', picked.length ? 'Pick one more tool' : 'Choose tools to compare', 'Select at least two tools above to see how they differ.');
      return;
    }
    out.innerHTML = '<div class="skeleton" style="min-height:320px" aria-busy="true"></div>';
    API.compare(picked.map(function (p) { return p.id; })).then(function (res) {
      if (id !== reqId) return;
      var tools = API.list(res, 'tools');
      if (tools.length < 2) {
        out.innerHTML = App.stateHtml('error', 'Not enough tools to compare', 'Only ' + tools.length + ' of the selected tools could be found.');
        return;
      }
      if (tools.length < picked.length) {
        var found = tools.map(function (t) { return Number(t.tool_id); });
        picked = picked.filter(function (p) { return found.indexOf(p.id) !== -1; });
        persist(); renderPicks(); renderOptions();
        App.toast('error', 'Some selected tools no longer exist and were removed.');
      }
      lastTools = tools;
      render(tools);
    }).catch(function (err) {
      if (id !== reqId) return;
      out.innerHTML = App.errorState(err, 'data-retry');
      var b = out.querySelector('[data-retry]'); if (b) b.addEventListener('click', run);
    });
  }

  function list(v) { return App.splitList(v); }
  function same(vals) { return vals.every(function (v) { return v === vals[0]; }); }

  function render(tools) {
    var rows = [];
    function row(label, fn, opts) {
      opts = opts || {};
      var cells = tools.map(fn);
      var cmpKey = cells.map(function (c) { return String(c.key != null ? c.key : c.text); });
      rows.push({ label: label, cells: cells, diff: !same(cmpKey), best: opts.best });
    }
    function text(label, get) { row(label, function (t) { var v = get(t); return { text: v || '–', html: esc(v || '–'), key: v || '' }; }); }

    text('Category', function (t) { return t.category; });
    text('Subcategory', function (t) { return t.subcategory; });
    row('Rating', function (t) { return { text: App.fmtRating(t.rating), html: '★ ' + esc(App.fmtRating(t.rating)) + ' / 5', key: t.rating, num: Number(t.rating) }; }, { best: 'max' });
    text('Pricing', function (t) { return t.pricing_type; });
    row('Free plan', function (t) { return { text: t.free_plan ? 'Yes' : 'No', html: t.free_plan ? '<span class="check">✓ Yes</span>' : '<span class="cross">No</span>', key: !!t.free_plan }; });
    text('Difficulty', function (t) { return t.difficulty; });
    text('Platforms', function (t) { return App.csv(t.platform).join(', '); });
    text('Inputs', function (t) { return App.csv(t.input_types).join(', '); });
    text('Outputs', function (t) { return App.csv(t.output_types).join(', '); });
    text('Best for', function (t) { return App.csv(t.best_for).join(', '); });

    var capNames = Array.from(new Set([].concat.apply([], tools.map(function (t) { return Object.keys(t.capabilities || {}); })))).sort();
    var capRows = capNames.map(function (c) {
      var cells = tools.map(function (t) { var on = Number((t.capabilities || {})[c]) === 1; return { text: on ? 'Yes' : 'No', html: on ? '<span class="check" aria-label="Supported">✓</span>' : '<span class="cross" aria-label="Not supported">–</span>', key: on }; });
      return { label: App.pretty(c), cells: cells, diff: !same(cells.map(function (x) { return String(x.key); })), cap: true };
    });

    var listRow = function (label, get) {
      var cells = tools.map(function (t) { var items = list(get(t)); return { text: items.join(' | '), html: items.length ? '<ul style="margin:0;padding-left:1.1em">' + items.map(function (i) { return '<li>' + esc(i) + '</li>'; }).join('') + '</ul>' : '–', key: items.join('|') }; });
      return { label: label, cells: cells, diff: !same(cells.map(function (c) { return c.key; })) };
    };
    var strengths = listRow('Strengths', function (t) { return t.strengths; });
    var limits = listRow('Limitations', function (t) { return t.limitations; });
    var site = { label: 'Website', diff: false, cells: tools.map(function (t) { var u = App.safeUrl(t.website); return { html: u ? '<a href="' + esc(u) + '" target="_blank" rel="noopener noreferrer">' + esc(u.replace(/^https?:\/\//, '').replace(/\/$/, '')) + ' ↗</a>' : '–', key: t.website || '' }; }) };

    // best-in-row highlight
    rows.forEach(function (r) {
      if (r.best === 'max') {
        var nums = r.cells.map(function (c) { return c.num; }).filter(isFinite), top = Math.max.apply(null, nums);
        r.cells.forEach(function (c) { c.best = nums.length > 1 && c.num === top && !same(nums.map(String)); });
      }
    });

    var all = rows.concat(capRows.length ? [{ section: 'Capabilities' }] : [], capRows, [{ section: 'Details' }, strengths, limits, site]);
    var visible = all.filter(function (r) { return r.section || !diffOnly || r.diff; });
    var diffCount = all.filter(function (r) { return !r.section && r.diff; }).length;

    out.innerHTML = summary(tools, capNames) +
      '<div class="row between" style="margin:18px 0 10px"><span class="muted" style="font-size:.88rem"><strong>' + diffCount + '</strong> attribute' + (diffCount === 1 ? '' : 's') + ' differ between these tools (marked ●)</span></div>' +
      '<div class="table-wrap"><table class="compare"><caption class="sr-only">Comparison of ' + esc(tools.map(function (t) { return t.tool_name; }).join(', ')) + '</caption><thead><tr><th scope="col">Attribute</th>' +
      tools.map(function (t) { return '<th scope="col"><button type="button" data-action="details" data-tool-id="' + esc(t.tool_id) + '" style="all:unset;cursor:pointer">' + esc(t.tool_name) + '</button>' +
        '<div style="margin-top:6px"><button type="button" class="btn btn-sm btn-ghost" data-remove="' + esc(t.tool_id) + '">Remove</button></div></th>'; }).join('') + '</tr></thead><tbody>' +
      visible.map(function (r) {
        if (r.section) return '<tr><th scope="colgroup" colspan="' + (tools.length + 1) + '" style="background:var(--surface-2);color:var(--accent-text);text-transform:uppercase;letter-spacing:.1em;font-size:.72rem;position:static">' + esc(r.section) + '</th></tr>';
        return '<tr class="' + (r.diff ? 'diff' : '') + '"><th scope="row">' + esc(r.label) + '</th>' + r.cells.map(function (c) { return '<td class="' + (c.best ? 'best' : '') + '">' + c.html + (c.best ? ' <span class="badge success">Highest</span>' : '') + '</td>'; }).join('') + '</tr>';
      }).join('') + '</tbody></table></div>' +
      (diffOnly && !visible.some(function (r) { return !r.section; }) ? '<p class="muted" style="margin-top:12px">These tools are identical on every compared attribute.</p>' : '');
  }

  function summary(tools, capNames) {
    var lines = [];
    var rated = tools.filter(function (t) { return isFinite(Number(t.rating)); }).sort(function (a, b) { return b.rating - a.rating; });
    if (rated.length > 1 && rated[0].rating !== rated[1].rating) lines.push('<strong>' + esc(rated[0].tool_name) + '</strong> has the highest rating (★ ' + App.fmtRating(rated[0].rating) + ').');
    else if (rated.length > 1) lines.push('The top-rated tools are tied at ★ ' + App.fmtRating(rated[0].rating) + '.');
    var free = tools.filter(function (t) { return t.free_plan; }), paid = tools.filter(function (t) { return !t.free_plan; });
    if (free.length && paid.length) lines.push('Free plan: ' + free.map(function (t) { return '<strong>' + esc(t.tool_name) + '</strong>'; }).join(', ') + ' · No free plan: ' + paid.map(function (t) { return esc(t.tool_name); }).join(', ') + '.');
    else if (free.length === tools.length) lines.push('Every selected tool offers a free plan.');
    var diffs = ['Easy', 'Medium', 'Hard'];
    var easiest = tools.slice().sort(function (a, b) { return diffs.indexOf(a.difficulty) - diffs.indexOf(b.difficulty); });
    if (easiest[0] && easiest[0].difficulty !== easiest[easiest.length - 1].difficulty) lines.push('<strong>' + esc(easiest[0].tool_name) + '</strong> is the easiest to learn (' + esc(easiest[0].difficulty) + ').');
    capNames.forEach(function (c) {
      var who = tools.filter(function (t) { return Number((t.capabilities || {})[c]) === 1; });
      if (who.length === 1 && tools.length > 2) lines.push('Only <strong>' + esc(who[0].tool_name) + '</strong> supports ' + esc(App.pretty(c).toLowerCase()) + '.');
      else if (who.length === tools.length - 1 && tools.length > 2) {
        var lacking = tools.filter(function (t) { return who.indexOf(t) === -1; })[0];
        lines.push('<strong>' + esc(lacking.tool_name) + '</strong> is the only one without ' + esc(App.pretty(c).toLowerCase()) + '.');
      }
    });
    if (!lines.length) return '';
    return '<div class="card flat"><p class="section-label">Key takeaways</p><ul class="reasons">' + lines.slice(0, 6).map(function (l) { return '<li>' + l + '</li>'; }).join('') + '</ul></div>';
  }

  /* ---------- events ---------- */
  $('#cmp-picks').addEventListener('click', function (e) { var b = e.target.closest('[data-remove]'); if (b) remove(b.getAttribute('data-remove')); });
  out.addEventListener('click', function (e) { var b = e.target.closest('[data-remove]'); if (b) remove(b.getAttribute('data-remove')); });
  $('#cmp-options').addEventListener('click', function (e) { var b = e.target.closest('[data-add]'); if (b && !b.disabled) add(b.getAttribute('data-add')); });
  $('#cmp-filter').addEventListener('input', renderOptions);
  $('#cmp-clear').addEventListener('click', function () { picked = []; changed(); });
  $('#cmp-diff').addEventListener('change', function (e) { diffOnly = e.target.checked; if (lastTools && picked.length >= 2) render(lastTools); else run(); });

  /* ---------- boot ---------- */
  API.tools().then(function (res) {
    catalog = API.list(res, 'tools').sort(function (a, b) { return a.tool_name.localeCompare(b.tool_name); });
  }).catch(function (err) {
    $('#cmp-options').innerHTML = '<span class="muted">Could not load the tool list: ' + esc(App.errMsg(err)) + '</span>';
  }).then(function () {
    var fromUrl = (new URLSearchParams(location.search).get('ids') || '').split(',').map(function (x) { return parseInt(x, 10); }).filter(function (x) { return x > 0; });
    var seed = fromUrl.length ? fromUrl : App.compare.get().map(function (x) { return x.id; });
    Array.from(new Set(seed)).slice(0, MAX).forEach(function (id) { picked.push({ id: id, name: nameOf(id) }); });
    // names for stored picks are more reliable than the catalog fallback
    App.compare.get().forEach(function (s) { picked.forEach(function (p) { if (p.id === Number(s.id) && /^Tool \d+$/.test(p.name)) p.name = s.name; }); });
    persist(); renderPicks(); renderOptions(); run();
  });
})();
