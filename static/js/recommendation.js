/*!
 * recommendation.js — Recommendation Studio (/recommend) and Results (/result).
 *
 * Backend contract (POST /api/recommend):
 *   body    { task (1..3000 chars), top_k (1..50), user_id?, filters?: { free_only, difficulty, pricing, category, platform } }
 *   success { success, query, session_id, recommendations: [ { rank, tool_id, tool_name, match_score (0-100), website, rating,
 *             pricing_type, category, subcategory, description, difficulty, platform, reasons[], score_breakdown{} } ] }
 * Results page data: GET /api/history/<session_id>  ->  { success, data: { ...session, items: [...] } }
 *
 * NOTE: the validator ignores any capability filter, so the Studio deliberately offers none.
 */
(function () {
  'use strict';
  var App = window.App, API = window.API, $ = App.$, esc = App.esc;
  var MAX_TASK = 3000;
  var LAST_KEY = 'airs.lastResult';

  var EXAMPLES = [
    'Analyze a CSV of monthly sales and create charts for my manager',
    'Create a presentation deck for a college project',
    'Write and debug Python code for a data pipeline',
    'Generate a promotional image for a social media campaign',
    'Summarize long research papers and find reliable sources',
    'Transcribe a meeting recording and extract action items'
  ];

  /* ---------------------------- shared helpers ---------------------------- */
  function splitReasons(text) {
    return String(text || '').split(/;\s+/).map(function (s) { return s.trim(); }).filter(Boolean);
  }
  function normalizeSessionItems(items) {
    return (items || []).map(function (i) {
      return {
        rank: i.rank, tool_id: i.tool_id, tool_name: i.tool_name, match_score: i.match_score, rating: i.tool_rating,
        pricing_type: i.pricing_type, category: i.category, difficulty: i.difficulty, website: i.website,
        reasons: splitReasons(i.explanation),
        score_breakdown: {
          nlp_score: i.nlp_score, capability_score: i.capability_score, task_fit_score: i.task_fit_score,
          input_output_score: i.input_output_score, preference_score: i.preference_score, rating_score: i.rating_score
        }
      };
    });
  }
  function cacheResult(r) { App.setStore(LAST_KEY, r, 'session'); }
  function readCache() { return App.getStore(LAST_KEY, 'session'); }

  function filterSummary(f, topK) {
    var parts = [];
    if (f && f.free_only) parts.push('Free plan only');
    ['pricing', 'difficulty', 'category', 'platform'].forEach(function (k) { if (f && f[k]) parts.push(App.pretty(k) + ': ' + f[k]); });
    if (topK) parts.push('Top ' + topK);
    return parts;
  }

  /* ================================ STUDIO ================================ */
  function initStudio() {
    var form = $('#rec-form');
    if (!form) return;
    var taskEl = $('#task'), counter = $('#task-count'), results = $('#rec-results'), submit = $('#rec-submit'), taskErr = $('#task-error');
    var busy = false;

    // example prompts
    $('#examples').innerHTML = EXAMPLES.map(function (e) { return '<button type="button" class="chip" data-example="' + esc(e) + '">' + esc(e) + '</button>'; }).join('');
    $('#examples').addEventListener('click', function (e) {
      var b = e.target.closest('[data-example]'); if (!b) return;
      taskEl.value = b.getAttribute('data-example'); updateCounter(); taskEl.focus();
    });

    function updateCounter() {
      var n = taskEl.value.length;
      counter.textContent = n.toLocaleString() + ' / ' + MAX_TASK.toLocaleString();
      counter.className = 'counter' + (n > MAX_TASK ? ' over' : n > MAX_TASK * 0.9 ? ' warn' : '');
      if (n > MAX_TASK) setErr('Please shorten your description to ' + MAX_TASK.toLocaleString() + ' characters or fewer.');
      else if (taskErr.textContent && n > 0) setErr('');
    }
    function setErr(msg) { taskErr.textContent = msg || ''; taskEl.setAttribute('aria-invalid', msg ? 'true' : 'false'); }
    taskEl.addEventListener('input', updateCounter);
    taskEl.addEventListener('keydown', function (e) { if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); form.requestSubmit(); } });

    // filter options come from the live catalog
    API.tools().then(function (res) {
      var tools = API.list(res, 'tools');
      fillSelect('#f-category', uniq(tools.map(function (t) { return t.category; })));
      fillSelect('#f-platform', uniq([].concat.apply([], tools.map(function (t) { return App.csv(t.platform); }))));
      fillSelect('#f-pricing', uniq(tools.map(function (t) { return t.pricing_type; })));
    }).catch(function () {
      ['#f-category', '#f-platform', '#f-pricing'].forEach(function (s) { $(s).disabled = true; });
      $('#filter-note').hidden = false;
    });

    // prefill from URL (?task=...&free=1)
    var qs = new URLSearchParams(location.search);
    if (qs.get('task')) taskEl.value = qs.get('task').slice(0, MAX_TASK + 200);
    if (qs.get('free') === '1') $('#free_only').checked = true;
    updateCounter();

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (busy) return;
      var task = taskEl.value.trim();
      if (!task) { setErr('Describe the task you need an AI tool for.'); taskEl.focus(); return; }
      if (task.length > MAX_TASK) { setErr('Please shorten your description to ' + MAX_TASK.toLocaleString() + ' characters or fewer.'); taskEl.focus(); return; }
      setErr('');

      var topK = parseInt($('#top_k').value, 10) || 3;
      var filters = {};
      if ($('#free_only').checked) filters.free_only = true;
      ['pricing', 'difficulty', 'category', 'platform'].forEach(function (k) { var v = $('#f-' + k).value; if (v) filters[k] = v; });
      var body = { task: task, top_k: topK };
      if (Object.keys(filters).length) body.filters = filters;
      var u = App.getUser(); if (u) body.user_id = u.user_id;

      busy = true; App.setBusy(submit, true, 'Finding the best tools…');
      results.innerHTML = '<div class="rec-list" aria-busy="true">' + App.skeletons(Math.min(topK, 3), 190) + '</div>';
      results.scrollIntoView({ behavior: 'smooth', block: 'start' });

      API.recommend(body).then(function (res) {
        var recs = API.list(res, 'recommendations');
        var sid = res.session_id != null ? res.session_id : (res.data && res.data.session_id);
        var result = { session_id: sid || null, query: res.query || task, filters: filters, top_k: topK, recommendations: recs, at: Date.now() };
        cacheResult(result);
        renderStudioResults(results, result);
      }).catch(function (err) {
        results.innerHTML = '<div class="state error" role="alert"><div class="icon" aria-hidden="true">⚠️</div><h3>We couldn’t get recommendations</h3><p>' + esc(App.errMsg(err)) + '</p></div>';
        App.toast('error', App.errMsg(err));
      }).then(function () { busy = false; App.setBusy(submit, false); });
    });

    $('#rec-reset').addEventListener('click', function () {
      form.reset(); updateCounter(); setErr(''); results.innerHTML = initialState(); taskEl.focus();
    });

    results.innerHTML = initialState();
    var cached = readCache();
    if (cached && cached.recommendations && cached.recommendations.length && !qs.get('task')) {
      results.innerHTML = '<div class="alert info" style="margin-bottom:14px">Showing your most recent results from this browser tab. Submit again for fresh recommendations.</div>' + '<div id="cached-slot"></div>';
      renderStudioResults($('#cached-slot'), cached);
    }
  }

  function initialState() {
    return App.stateHtml('empty', 'Your recommendations will appear here', 'Describe the work you need to get done. Add filters on the right to narrow the field.');
  }
  function uniq(a) { return Array.from(new Set(a.filter(Boolean))).sort(function (x, y) { return String(x).localeCompare(String(y)); }); }
  function fillSelect(sel, values) {
    var s = $(sel); if (!s) return;
    s.innerHTML = '<option value="">Any</option>' + values.map(function (v) { return '<option value="' + esc(v) + '">' + esc(v) + '</option>'; }).join('');
  }

  function renderStudioResults(root, r) {
    var recs = r.recommendations || [];
    if (!recs.length) {
      root.innerHTML = App.stateHtml('empty', 'No matching tools', 'Nothing satisfied those filters. Try removing a filter, or describe the task differently.');
      return;
    }
    var ids = recs.slice(0, App.compare.max).map(function (x) { return x.tool_id; });
    var chips = filterSummary(r.filters, r.top_k).map(function (c) { return '<span class="badge">' + esc(c) + '</span>'; }).join('');
    root.innerHTML =
      '<div class="card flat" style="margin-bottom:16px"><div class="row between"><div><h2 style="margin:0 0 4px">' + recs.length + ' recommendation' + (recs.length === 1 ? '' : 's') + '</h2>' +
      '<div class="muted" style="font-size:.88rem;overflow-wrap:anywhere">for “' + esc(r.query) + '”</div></div>' +
      '<div class="row">' + (r.session_id ? '<a class="btn btn-sm" href="/result?session=' + esc(r.session_id) + '">Open full results</a>' : '') +
      (ids.length > 1 ? '<a class="btn btn-sm" href="/compare?ids=' + ids.join(',') + '">Compare top ' + ids.length + '</a>' : '') + '</div></div>' +
      '<div class="row" style="margin-top:10px">' + chips + (r.session_id ? '<span class="badge accent">Saved as session #' + esc(r.session_id) + '</span>' : '<span class="badge warn" title="The recommendations were generated but the session could not be stored.">Not saved to history</span>') + '</div></div>' +
      '<div class="rec-list">' + recs.map(function (x) { return App.recCard(x, { sessionId: r.session_id }); }).join('') + '</div>';
    App.refreshToolButtons();
  }

  /* ================================ RESULT ================================ */
  function initResult() {
    var root = $('#result-root');
    if (!root) return;
    var qs = new URLSearchParams(location.search);
    var sid = parseInt(qs.get('session'), 10);
    var cached = readCache();

    if (!sid && cached && cached.session_id) sid = cached.session_id;
    if (!sid && cached && cached.recommendations && cached.recommendations.length) { renderResult(root, { session: null, result: cached }); return; }
    if (!sid) {
      root.innerHTML = App.stateHtml('empty', 'No recommendation session selected', 'Run a recommendation first, or open one from your history.',
        '<div class="row"><a class="btn btn-primary" href="/recommend">Open the Studio</a><a class="btn" href="/history">Browse history</a></div>');
      return;
    }
    load(sid);

    function load(id) {
      root.innerHTML = '<div class="stack" aria-busy="true">' + App.skeletons(1, 120) + App.skeletons(2, 190) + '</div>';
      Promise.all([
        API.session(id),
        API.tools().then(function (r) { return API.list(r, 'tools'); }, function () { return []; })
      ]).then(function (out) {
        var s = API.pick(out[0], 'data') || API.pick(out[0], 'session');
        if (!s) throw new Error('The server returned no data for this session.');
        var catalog = {}; out[1].forEach(function (t) { catalog[t.tool_id] = t; });
        var recs = normalizeSessionItems(s.items);
        // prefer the richer response from this tab if it is the same session (has reasons/platform/description)
        if (cached && Number(cached.session_id) === Number(id) && cached.recommendations && cached.recommendations.length) recs = cached.recommendations;
        recs.forEach(function (r) { var t = catalog[r.tool_id]; if (t) { if (!r.description) r.description = t.description; if (!r.subcategory) r.subcategory = t.subcategory; if (!r.platform) r.platform = t.platform; if (r.rating == null) r.rating = t.rating; } });
        renderResult(root, { session: s, result: { session_id: id, query: s.task_description, recommendations: recs, filters: s.free_only ? { free_only: true } : {}, top_k: recs.length } });
      }).catch(function (err) {
        root.innerHTML = err && err.status === 404
          ? App.stateHtml('error', 'Session not found', 'Recommendation session #' + id + ' does not exist.', '<a class="btn btn-sm" href="/history">Back to history</a>')
          : App.errorState(err, 'data-retry');
        var b = root.querySelector('[data-retry]'); if (b) b.addEventListener('click', function () { load(id); });
      });
    }
  }

  function renderResult(root, o) {
    var s = o.session, r = o.result, recs = r.recommendations || [];
    var scores = recs.map(function (x) { return Number(x.match_score) || 0; });
    var top = scores.length ? Math.max.apply(null, scores) : null;
    var avg = scores.length ? scores.reduce(function (a, b) { return a + b; }, 0) / scores.length : null;
    var ids = recs.slice(0, App.compare.max).map(function (x) { return x.tool_id; });
    var meta = [];
    if (s) {
      if (s.detected_category) meta.push(['Detected category', s.detected_category]);
      if (s.detected_input_type) meta.push(['Detected input', s.detected_input_type]);
      if (s.detected_output_type) meta.push(['Detected output', s.detected_output_type]);
      meta.push(['Created', App.fmtDate(s.created_at)]);
      meta.push(['Free plan only', s.free_only ? 'Yes' : 'No']);
    }
    root.innerHTML =
      '<div class="card" style="margin-bottom:18px"><p class="section-label">Your request</p>' +
      '<p style="font-size:1.1rem;margin:0 0 14px;overflow-wrap:anywhere">“' + esc(r.query) + '”</p>' +
      (meta.length ? '<dl class="kv">' + meta.map(function (m) { return '<div><dt>' + esc(m[0]) + '</dt><dd>' + esc(m[1]) + '</dd></div>'; }).join('') + '</dl>' : '') +
      '<div class="row" style="margin-top:16px">' +
        '<a class="btn btn-primary btn-sm" href="/recommend?task=' + encodeURIComponent(r.query || '') + (s && s.free_only ? '&free=1' : '') + '">↻ Edit & run again</a>' +
        (ids.length > 1 ? '<a class="btn btn-sm" href="/compare?ids=' + ids.join(',') + '">⇄ Compare top ' + ids.length + '</a>' : '') +
        '<a class="btn btn-sm btn-ghost" href="/history">All sessions</a></div></div>' +
      (recs.length ? '<div class="kpi-grid" style="margin-bottom:18px">' +
        kpi('Tools recommended', recs.length, 'ranked by match score') + kpi('Best match', App.fmtScore(top) + '%', esc(recs[0] && recs[0].tool_name || '')) + kpi('Average match', App.fmtScore(avg) + '%', 'across this session') + '</div>' : '') +
      (recs.length ? '<div class="rec-list">' + recs.map(function (x) { return App.recCard(x, { sessionId: r.session_id }); }).join('') + '</div>'
        : App.stateHtml('empty', 'This session has no recommended tools', 'Nothing was stored for this request.', '<a class="btn btn-sm" href="/recommend">Try a new request</a>'));
    App.refreshToolButtons();
  }
  function kpi(label, value, sub) {
    return '<div class="kpi"><div class="kpi-label">' + esc(label) + '</div><div class="kpi-value">' + esc(value) + '</div><div class="kpi-sub">' + sub + '</div></div>';
  }

  function boot() { initStudio(); initResult(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
