/*!
 * library.js — History (/history), Saved Tools (/saved) and Feedback (/feedback)
 *
 * Backend:
 *   GET    /api/history?user_id&limit              -> { success, history: [ {session_id, user_id, task_description, detected_*, free_only, created_at, items_count} ] }
 *   GET    /api/history/<id>                       -> { success, data: { ...session, items: [ {rank, tool_id, tool_name, match_score, explanation, ...} ] } }
 *   GET    /api/saved-tools?user_id                -> { success, user_id, saved_tools: [ tool row + saved_id, saved_at ], count }   (404 if user unknown)
 *   POST   /api/saved-tools {user_id, tool_id}     -> 201 | 409 duplicate | 404
 *   DELETE /api/saved-tools/<tool_id>?user_id      -> 200 | 404
 *   POST   /api/feedback {tool_id, rating?, helpful?, comment?, user_id?, session_id?}  (needs rating, helpful or comment)
 *   GET    /api/tools/<id>/feedback                -> { success, tool_id, feedback: [ {rating, helpful, comment, created_at} ], count }
 */
(function () {
  'use strict';
  var App = window.App, API = window.API, $ = App.$, esc = App.esc;

  /* ============================== HISTORY ============================== */
  function initHistory() {
    var root = $('#history-root');
    if (!root) return;
    var scope = 'all', sessions = [], reqId = 0;

    function load() {
      var id = ++reqId, params = { limit: parseInt($('#h-limit').value, 10) || 20 };
      if (scope === 'mine') { var u = App.getUser(); if (u) params.user_id = u.user_id; }
      root.innerHTML = '<div class="session-list" aria-busy="true">' + App.skeletons(4, 84) + '</div>';
      API.history(params).then(function (res) {
        if (id !== reqId) return;
        sessions = API.list(res, 'history');
        render();
      }).catch(function (err) {
        if (id !== reqId) return;
        root.innerHTML = App.errorState(err, 'data-retry');
        var b = root.querySelector('[data-retry]'); if (b) b.addEventListener('click', load);
      });
    }

    function render() {
      var q = $('#h-filter').value.trim().toLowerCase();
      var shown = sessions.filter(function (s) { return !q || (s.task_description + ' ' + (s.detected_category || '')).toLowerCase().indexOf(q) !== -1; });
      $('#h-count').textContent = sessions.length ? shown.length + ' of ' + sessions.length + ' session' + (sessions.length === 1 ? '' : 's') : '';
      if (!sessions.length) {
        root.innerHTML = App.stateHtml('empty', scope === 'mine' ? 'No sessions for your profile yet' : 'No recommendation sessions yet',
          'Every recommendation you request is stored here so you can revisit it.', '<a class="btn btn-primary btn-sm" href="/recommend">Get your first recommendation</a>');
        return;
      }
      if (!shown.length) { root.innerHTML = App.stateHtml('empty', 'No sessions match your search', 'Try different words.'); return; }
      root.innerHTML = '<div class="session-list">' + shown.map(function (s) {
        return '<article class="session"><div><h3>' + esc(s.task_description) + '</h3><div class="meta">' +
          (s.detected_category ? '<span class="badge accent">' + esc(s.detected_category) + '</span>' : '') +
          '<span class="badge">' + App.fmtInt(s.items_count) + ' tool' + (Number(s.items_count) === 1 ? '' : 's') + '</span>' +
          (s.free_only ? '<span class="badge success">Free only</span>' : '') +
          '<span class="faint" style="font-size:.8rem">#' + esc(s.session_id) + ' · ' + esc(App.fmtDate(s.created_at)) + '</span></div></div>' +
          '<div class="row"><button type="button" class="btn btn-sm" data-session="' + esc(s.session_id) + '">Quick view</button>' +
          '<a class="btn btn-sm btn-primary" href="/result?session=' + esc(s.session_id) + '">Open</a>' +
          '<a class="btn btn-sm btn-ghost" href="/recommend?task=' + encodeURIComponent(s.task_description) + (s.free_only ? '&free=1' : '') + '" title="Run this request again">↻ Run again</a></div></article>';
      }).join('') + '</div>';
    }

    function quickView(id) {
      var m = App.openModal({ title: 'Session #' + id, body: '<div class="skeleton" style="min-height:200px"></div>' });
      API.session(id).then(function (res) {
        var s = API.pick(res, 'data') || API.pick(res, 'session');
        if (!s) throw new Error('The server returned no data for this session.');
        var items = s.items || [];
        m.body.innerHTML =
          '<div><p class="section-label">Request</p><p style="margin:0;overflow-wrap:anywhere">“' + esc(s.task_description) + '”</p></div>' +
          '<dl class="kv">' + [['Created', App.fmtDate(s.created_at)], ['Category', s.detected_category], ['Input', s.detected_input_type], ['Output', s.detected_output_type], ['Free only', s.free_only ? 'Yes' : 'No']]
            .filter(function (x) { return x[1]; }).map(function (x) { return '<div><dt>' + esc(x[0]) + '</dt><dd>' + esc(x[1]) + '</dd></div>'; }).join('') + '</dl>' +
          (items.length ? '<div><p class="section-label">Recommended tools</p><ol class="stack" style="list-style:none;padding:0">' + items.map(function (i) {
            return '<li class="card flat" style="padding:12px"><div class="row between"><button type="button" data-action="details" data-tool-id="' + esc(i.tool_id) + '" style="all:unset;cursor:pointer;font-weight:650">#' + esc(i.rank) + ' ' + esc(i.tool_name) + '</button><span class="badge accent">' + App.fmtScore(i.match_score) + '% match</span></div>' +
              (i.explanation ? '<p class="muted" style="margin:6px 0 0;font-size:.88rem">' + esc(i.explanation) + '</p>' : '') + '</li>'; }).join('') + '</ol></div>'
            : '<p class="muted">No tools were stored for this session.</p>') +
          '<div class="row"><a class="btn btn-primary btn-sm" href="/result?session=' + esc(id) + '">Open full results</a></div>';
      }).catch(function (err) { m.body.innerHTML = App.stateHtml('error', 'Could not load session', App.errMsg(err)); });
    }

    $('#h-scope').addEventListener('click', function (e) {
      var b = e.target.closest('[data-scope]'); if (!b) return;
      var want = b.getAttribute('data-scope');
      function apply(v) { scope = v; App.$$('#h-scope [data-scope]').forEach(function (x) { x.setAttribute('aria-pressed', String(x.getAttribute('data-scope') === v)); }); load(); }
      if (want === 'mine' && !App.getUser()) { App.requireUser().then(function (u) { apply(u ? 'mine' : 'all'); }); return; }
      apply(want);
    });
    $('#h-limit').addEventListener('change', load);
    $('#h-filter').addEventListener('input', App.debounce(render, 150));
    $('#h-refresh').addEventListener('click', load);
    root.addEventListener('click', function (e) { var b = e.target.closest('[data-session]'); if (b) quickView(b.getAttribute('data-session')); });
    document.addEventListener('user:changed', function () { if (scope === 'mine') load(); });
    load();
  }

  /* =============================== SAVED =============================== */
  function initSaved() {
    var root = $('#saved-root');
    if (!root) return;
    var tools = [], reqId = 0;

    function load() {
      var u = App.getUser();
      if (!u) {
        root.innerHTML = App.stateHtml('empty', 'Set up a profile to save tools', 'Bookmarks are tied to a profile (a user ID stored in this browser).',
          '<button type="button" class="btn btn-primary btn-sm" id="saved-profile">Set up profile</button>');
        $('#saved-profile').addEventListener('click', function () { App.requireUser().then(function (x) { if (x) load(); }); });
        $('#saved-meta').textContent = ''; $('#saved-actions').hidden = true;
        return;
      }
      var id = ++reqId;
      root.innerHTML = '<div class="tool-grid" aria-busy="true">' + App.skeletons(3, 210) + '</div>';
      API.saved(u.user_id).then(function (res) {
        if (id !== reqId) return;
        tools = API.list(res, 'saved_tools');
        render();
      }).catch(function (err) {
        if (id !== reqId) return;
        $('#saved-actions').hidden = true;
        if (err && err.status === 404) {
          root.innerHTML = App.stateHtml('error', 'Profile not found', 'The profile saved in this browser no longer exists on the server.', '<button type="button" class="btn btn-sm" id="saved-switch">Switch profile</button>');
          $('#saved-switch').addEventListener('click', function () { App.setUser(null); App.requireUser().then(load); });
          return;
        }
        root.innerHTML = App.errorState(err, 'data-retry');
        var b = root.querySelector('[data-retry]'); if (b) b.addEventListener('click', load);
      });
    }

    function render() {
      var u = App.getUser();
      $('#saved-meta').innerHTML = tools.length ? '<strong>' + tools.length + '</strong> saved tool' + (tools.length === 1 ? '' : 's') + (u ? ' · ' + esc(u.name) : '') : '';
      var ids = tools.slice(0, App.compare.max).map(function (t) { return t.tool_id; });
      var act = $('#saved-actions'); act.hidden = ids.length < 2; $('#saved-compare').setAttribute('href', '/compare?ids=' + ids.join(','));
      if (!tools.length) {
        root.innerHTML = App.stateHtml('empty', 'No saved tools yet', 'Use ☆ Save on any tool to keep it here.', '<div class="row"><a class="btn btn-primary btn-sm" href="/tools">Browse the catalog</a><a class="btn btn-sm" href="/recommend">Get recommendations</a></div>');
        return;
      }
      root.innerHTML = '<div class="tool-grid">' + tools.map(function (t) {
        return App.toolCard(t).replace('</article>', '<div class="faint" style="font-size:.78rem">Saved ' + esc(App.fmtDate(t.saved_at)) + '</div></article>');
      }).join('') + '</div>';
      App.refreshToolButtons();
    }

    // Removing (un-saving) from a card updates the list only after the API confirmed it
    document.addEventListener('saved:changed', function (e) {
      var d = e.detail || {};
      if (d.saved === false) {
        tools = tools.filter(function (t) { return Number(t.tool_id) !== Number(d.toolId); });
        render();
      } else if (d.saved === true) load();
    });
    document.addEventListener('user:changed', load);
    load();
  }

  /* ============================== FEEDBACK ============================== */
  function initFeedback() {
    var form = $('#fb-form');
    if (!form) return;
    var rating = 0, busy = false;
    var qs = new URLSearchParams(location.search);
    var sessionId = parseInt(qs.get('session'), 10) || null;
    var toolSel = $('#fb-tool'), comment = $('#fb-comment'), counter = $('#fb-count'), alertBox = $('#fb-alert'), recent = $('#fb-recent');
    var MAX = 2000;

    function who() {
      var u = App.getUser();
      $('#fb-who').innerHTML = u ? 'Submitting as <strong>' + esc(u.name) + '</strong> (user #' + esc(u.user_id) + ').' : 'Submitting anonymously. <button type="button" class="btn btn-sm btn-ghost" id="fb-profile">Set up profile</button>';
      var b = $('#fb-profile'); if (b) b.addEventListener('click', function () { App.profileModal(); });
    }
    function sessionChip() {
      var c = $('#fb-session');
      c.hidden = !sessionId;
      c.innerHTML = sessionId ? 'Linked to recommendation session <strong>#' + esc(sessionId) + '</strong> <button type="button" class="btn btn-sm btn-ghost" id="fb-unlink">Unlink</button>' : '';
      var b = $('#fb-unlink'); if (b) b.addEventListener('click', function () { sessionId = null; sessionChip(); });
    }
    who(); sessionChip();
    document.addEventListener('user:changed', who);

    // star rating
    var starBox = $('#fb-stars');
    starBox.innerHTML = [1, 2, 3, 4, 5].map(function (n) { return '<button type="button" data-star="' + n + '" aria-label="' + n + ' star' + (n > 1 ? 's' : '') + '" aria-pressed="false">★</button>'; }).join('');
    function paintStars(hover) {
      App.$$('[data-star]', starBox).forEach(function (b) {
        var n = +b.getAttribute('data-star');
        b.classList.toggle('on', n <= (hover || rating)); b.setAttribute('aria-pressed', String(n === rating));
      });
      $('#fb-rating-label').textContent = rating ? rating + ' / 5' : 'Not rated';
    }
    starBox.addEventListener('click', function (e) { var b = e.target.closest('[data-star]'); if (!b) return; var n = +b.getAttribute('data-star'); rating = rating === n ? 0 : n; paintStars(); });
    starBox.addEventListener('mouseover', function (e) { var b = e.target.closest('[data-star]'); if (b) paintStars(+b.getAttribute('data-star')); });
    starBox.addEventListener('mouseleave', function () { paintStars(); });
    paintStars();

    function updateCounter() {
      var n = comment.value.length;
      counter.textContent = n.toLocaleString() + ' / ' + MAX.toLocaleString();
      counter.className = 'counter' + (n > MAX ? ' over' : n > MAX * 0.9 ? ' warn' : '');
    }
    comment.addEventListener('input', updateCounter); updateCounter();

    function fieldErr(name, msg) { var n = $('[data-err="' + name + '"]', form); if (n) n.textContent = msg || ''; }

    function loadRecent() {
      var id = parseInt(toolSel.value, 10);
      if (!id) { recent.innerHTML = '<p class="muted" style="margin:0">Select a tool to see what others said.</p>'; return; }
      recent.innerHTML = App.skeletons(2, 70);
      API.toolFeedback(id).then(function (res) {
        if (parseInt(toolSel.value, 10) !== id) return;
        var fb = API.list(res, 'feedback');
        recent.innerHTML = fb.length ? '<ul class="stack" style="list-style:none;padding:0;margin:0">' + fb.slice(0, 5).map(function (f) {
          return '<li class="card flat" style="padding:12px"><div class="row between"><span class="rating-inline">' + (f.rating != null ? '★ ' + esc(f.rating) + '<span>/ 5</span>' : '<span>No rating</span>') + '</span>' +
            '<span class="faint" style="font-size:.78rem">' + esc(App.fmtDate(f.created_at)) + '</span></div>' +
            (f.helpful != null ? '<span class="badge ' + (Number(f.helpful) ? 'success' : 'danger') + '" style="margin-top:6px">' + (Number(f.helpful) ? 'Helpful' : 'Not helpful') + '</span>' : '') +
            (f.comment ? '<p style="margin:8px 0 0;overflow-wrap:anywhere">' + esc(f.comment) + '</p>' : '') + '</li>'; }).join('') + '</ul>' +
          (fb.length > 5 ? '<p class="faint" style="margin:10px 0 0">Showing 5 of ' + fb.length + '.</p>' : '')
          : '<p class="muted" style="margin:0">No feedback for this tool yet.</p>';
      }).catch(function (err) { recent.innerHTML = '<p class="muted" style="margin:0">Could not load feedback: ' + esc(App.errMsg(err)) + '</p>'; });
    }

    API.tools().then(function (res) {
      var all = API.list(res, 'tools').sort(function (a, b) { return a.tool_name.localeCompare(b.tool_name); });
      toolSel.innerHTML = '<option value="">Select a tool…</option>' + all.map(function (t) { return '<option value="' + esc(t.tool_id) + '">' + esc(t.tool_name) + '</option>'; }).join('');
      var pre = parseInt(qs.get('tool'), 10);
      if (pre && all.some(function (t) { return t.tool_id === pre; })) toolSel.value = String(pre);
      loadRecent();
    }).catch(function (err) {
      toolSel.innerHTML = '<option value="">Could not load tools</option>'; toolSel.disabled = true;
      alertBox.className = 'alert error'; alertBox.textContent = 'The tool list could not be loaded: ' + App.errMsg(err); alertBox.hidden = false;
    });
    toolSel.addEventListener('change', function () { fieldErr('tool', ''); loadRecent(); });

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (busy) return;
      alertBox.hidden = true; fieldErr('tool', ''); fieldErr('any', '');
      var toolId = parseInt(toolSel.value, 10);
      var helpfulEl = form.querySelector('input[name="helpful"]:checked');
      var helpful = helpfulEl && helpfulEl.value !== '' ? parseInt(helpfulEl.value, 10) : null;
      var text = comment.value.trim();
      var ok = true;
      if (!toolId) { fieldErr('tool', 'Choose the tool this feedback is about.'); ok = false; }
      if (!rating && helpful === null && !text) { fieldErr('any', 'Add a star rating, a helpful vote, or a comment.'); ok = false; }
      if (text.length > MAX) { fieldErr('comment', 'Comments are limited to ' + MAX + ' characters.'); ok = false; } else fieldErr('comment', '');
      if (!ok) { var first = form.querySelector('.field-error:not(:empty)'); if (first) first.scrollIntoView({ block: 'center', behavior: 'smooth' }); return; }

      var body = { tool_id: toolId };
      if (rating) body.rating = rating;
      if (helpful !== null) body.helpful = helpful;
      if (text) body.comment = text;
      var u = App.getUser(); if (u) body.user_id = u.user_id;
      if (sessionId) body.session_id = sessionId;

      busy = true; var btn = $('#fb-submit'); App.setBusy(btn, true, 'Sending…');
      API.submitFeedback(body).then(function (res) {
        var fid = res.feedback_id != null ? res.feedback_id : (res.data && res.data.feedback_id);
        alertBox.className = 'alert success';
        alertBox.textContent = 'Thank you! Your feedback was recorded' + (fid != null ? ' (reference #' + fid + ')' : '') + '.';
        alertBox.hidden = false;
        App.toast('success', 'Feedback submitted.');
        rating = 0; paintStars(); comment.value = ''; updateCounter();
        var none = form.querySelector('input[name="helpful"][value=""]'); if (none) none.checked = true;
        loadRecent();
      }).catch(function (err) {
        alertBox.className = 'alert error'; alertBox.textContent = 'Your feedback was not saved: ' + App.errMsg(err); alertBox.hidden = false;
      }).then(function () { busy = false; App.setBusy(btn, false); });
    });
  }

  function boot() { initHistory(); initSaved(); initFeedback(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
