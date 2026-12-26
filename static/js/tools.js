/*!
 * tools.js — AI Tools Catalog (/tools)
 *
 * Backend: GET /api/tools?category&subcategory&pricing&difficulty&platform&capability&search&limit&offset
 *   -> { success, tools: [...], count }       (no total is returned, so pagination/sorting are done on the
 *      filtered result client-side; filtering itself is always performed by the backend)
 * `capability` only matches names in the tool_features table (see /api/analytics capability_distribution).
 */
(function () {
  'use strict';
  var App = window.App, API = window.API, $ = App.$, esc = App.esc;
  var root = $('#tools-grid');
  if (!root) return;

  var PAGE_SIZE = 12;
  var FIELDS = ['search', 'category', 'pricing', 'difficulty', 'platform', 'capability'];
  var state = { search: '', category: '', pricing: '', difficulty: '', platform: '', capability: '', sort: 'rating-desc', page: 1 };
  var tools = [];          // current filtered result
  var requestId = 0;

  var SORTS = {
    'rating-desc': function (a, b) { return (b.rating || 0) - (a.rating || 0) || a.tool_name.localeCompare(b.tool_name); },
    'rating-asc': function (a, b) { return (a.rating || 0) - (b.rating || 0) || a.tool_name.localeCompare(b.tool_name); },
    'name-asc': function (a, b) { return a.tool_name.localeCompare(b.tool_name); },
    'name-desc': function (a, b) { return b.tool_name.localeCompare(a.tool_name); }
  };

  function readUrl() {
    var qs = new URLSearchParams(location.search);
    FIELDS.forEach(function (f) { state[f] = qs.get(f === 'search' ? 'q' : f) || ''; });
    if (SORTS[qs.get('sort')]) state.sort = qs.get('sort');
    state.page = Math.max(1, parseInt(qs.get('page'), 10) || 1);
  }
  function writeUrl() {
    var qs = new URLSearchParams();
    FIELDS.forEach(function (f) { if (state[f]) qs.set(f === 'search' ? 'q' : f, state[f]); });
    if (state.sort !== 'rating-desc') qs.set('sort', state.sort);
    if (state.page > 1) qs.set('page', state.page);
    var s = qs.toString();
    history.replaceState(null, '', location.pathname + (s ? '?' + s : ''));
  }
  function syncControls() {
    $('#t-search').value = state.search;
    ['category', 'pricing', 'difficulty', 'platform', 'capability'].forEach(function (f) { var el = $('#t-' + f); if (el) el.value = state[f]; });
    $('#t-sort').value = state.sort;
  }
  function activeCount() { return FIELDS.filter(function (f) { return state[f]; }).length; }

  function fillSelect(id, values, labeler) {
    var s = $(id); if (!s) return;
    var keep = s.value;
    s.innerHTML = '<option value="">All</option>' + values.map(function (v) { return '<option value="' + esc(v) + '">' + esc(labeler ? labeler(v) : v) + '</option>'; }).join('');
    s.value = keep;
  }
  function uniq(a) { return Array.from(new Set(a.filter(Boolean))).sort(function (x, y) { return String(x).localeCompare(String(y)); }); }

  /* ---- option lists come from live data ---- */
  function loadOptions() {
    return API.tools().then(function (res) {
      var all = API.list(res, 'tools');
      fillSelect('#t-category', uniq(all.map(function (t) { return t.category; })));
      fillSelect('#t-pricing', uniq(all.map(function (t) { return t.pricing_type; })));
      fillSelect('#t-difficulty', uniq(all.map(function (t) { return t.difficulty; })));
      fillSelect('#t-platform', uniq([].concat.apply([], all.map(function (t) { return App.csv(t.platform); }))));
      syncControls();
      return all;
    });
  }
  function loadCapabilities() {
    return API.analytics().then(function (res) {
      var a = API.pick(res, 'analytics') || {};
      var names = (a.capability_distribution || []).map(function (c) { return c.feature_name; });
      if (!names.length) throw new Error('none');
      fillSelect('#t-capability', names, App.pretty);
      syncControls();
    }).catch(function () { var f = $('#t-capability-field'); if (f) f.hidden = true; });
  }

  /* ---- fetch with server-side filters ---- */
  function fetchTools() {
    var id = ++requestId;
    root.setAttribute('aria-busy', 'true');
    root.innerHTML = App.skeletons(6, 210);
    $('#tools-pager').innerHTML = '';
    var params = {};
    FIELDS.forEach(function (f) { if (state[f] && String(state[f]).trim()) params[f] = String(state[f]).trim(); });
    return API.tools(params).then(function (res) {
      if (id !== requestId) return;
      tools = API.list(res, 'tools');
      render();
    }).catch(function (err) {
      if (id !== requestId) return;
      root.removeAttribute('aria-busy');
      root.innerHTML = '<div style="grid-column:1/-1">' + App.errorState(err, 'data-retry') + '</div>';
      $('#tools-meta').textContent = '';
      var b = root.querySelector('[data-retry]'); if (b) b.addEventListener('click', fetchTools);
    });
  }

  function render() {
    root.removeAttribute('aria-busy');
    var sorted = tools.slice().sort(SORTS[state.sort] || SORTS['rating-desc']);
    var pages = Math.max(1, Math.ceil(sorted.length / PAGE_SIZE));
    if (state.page > pages) state.page = pages;
    var start = (state.page - 1) * PAGE_SIZE, slice = sorted.slice(start, start + PAGE_SIZE);
    writeUrl();

    $('#tools-meta').innerHTML = sorted.length
      ? 'Showing <strong>' + (start + 1) + '–' + (start + slice.length) + '</strong> of <strong>' + sorted.length + '</strong> tool' + (sorted.length === 1 ? '' : 's') + (activeCount() ? ' <span class="faint">(filtered)</span>' : '')
      : '';
    $('#t-reset').hidden = activeCount() === 0;

    if (!sorted.length) {
      root.innerHTML = '<div style="grid-column:1/-1">' + App.stateHtml('empty', 'No tools match your filters', 'Try a broader search, or clear some filters.', '<button type="button" class="btn btn-sm" id="empty-reset">Clear all filters</button>') + '</div>';
      $('#empty-reset').addEventListener('click', reset);
      return;
    }
    root.innerHTML = slice.map(App.toolCard).join('');
    App.refreshToolButtons();
    renderPager(pages);
  }

  function renderPager(pages) {
    var p = $('#tools-pager');
    if (pages <= 1) { p.innerHTML = ''; return; }
    var html = '<button type="button" class="btn btn-sm" data-page="' + (state.page - 1) + '"' + (state.page === 1 ? ' disabled' : '') + '>← Prev</button>';
    for (var i = 1; i <= pages; i++) html += '<button type="button" class="btn btn-sm" data-page="' + i + '"' + (i === state.page ? ' aria-current="page"' : '') + '>' + i + '</button>';
    html += '<button type="button" class="btn btn-sm" data-page="' + (state.page + 1) + '"' + (state.page === pages ? ' disabled' : '') + '>Next →</button>';
    p.innerHTML = html;
  }

  function reset() {
    FIELDS.forEach(function (f) { state[f] = ''; });
    state.page = 1; syncControls(); fetchTools();
  }

  /* ---- events ---- */
  var onSearch = App.debounce(function () { state.search = $('#t-search').value; state.page = 1; fetchTools(); }, 300);
  $('#t-search').addEventListener('input', onSearch);
  ['category', 'pricing', 'difficulty', 'platform', 'capability'].forEach(function (f) {
    $('#t-' + f).addEventListener('change', function (e) { state[f] = e.target.value; state.page = 1; fetchTools(); });
  });
  $('#t-sort').addEventListener('change', function (e) { state.sort = e.target.value; state.page = 1; render(); });
  $('#t-reset').addEventListener('click', reset);
  $('#tools-pager').addEventListener('click', function (e) {
    var b = e.target.closest('[data-page]'); if (!b || b.disabled) return;
    state.page = parseInt(b.getAttribute('data-page'), 10); render();
    $('#tools-toolbar').scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  $('#tools-form').addEventListener('submit', function (e) { e.preventDefault(); state.search = $('#t-search').value; state.page = 1; fetchTools(); });

  /* ---- boot ---- */
  readUrl();
  root.innerHTML = App.skeletons(6, 210);
  loadOptions().catch(function () { /* the list request below surfaces the error */ }).then(function () {
    syncControls();
    loadCapabilities().then(syncControls);
    return fetchTools();
  });

  // open ?tool=<id> deep link
  var deep = parseInt(new URLSearchParams(location.search).get('tool'), 10);
  if (deep) App.openTool(deep);
})();
