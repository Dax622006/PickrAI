/*!
 * admin.js — administrator sign-in (/admin/login) and overview (/admin).
 * API: POST /api/admin/login | POST /api/admin/logout | GET /api/admin/overview  (401 when not signed in)
 */
(function () {
  'use strict';
  var App = window.App, API = window.API, $ = App.$, esc = App.esc;

  /* ------------------------------ login ------------------------------ */
  var form = $('#admin-login-form');
  if (form) {
    var alertBox = $('#al-alert'), busy = false;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (busy) return;
      var u = $('#al-user').value.trim(), p = $('#al-pass').value;
      alertBox.hidden = true;
      if (!u || !p) { alertBox.textContent = 'Enter your username and password.'; alertBox.hidden = false; return; }
      busy = true; App.setBusy($('#al-submit'), true, 'Signing in…');
      API.request('POST', '/admin/login', { body: { username: u, password: p } }).then(function () {
        location.href = '/admin';
      }).catch(function (err) {
        $('#al-pass').value = '';
        alertBox.textContent = App.errMsg(err); alertBox.hidden = false;
        busy = false; App.setBusy($('#al-submit'), false);
      });
    });
    return;
  }

  /* ----------------------------- overview ----------------------------- */
  var root = $('#admin-root');
  if (!root) return;

  function table(headers, rows, empty) {
    if (!rows.length) return '<p class="muted" style="margin:0;padding:8px 0">' + esc(empty) + '</p>';
    return '<div class="table-wrap"><table class="data-table"><thead><tr>' + headers.map(function (h) { return '<th scope="col">' + esc(h) + '</th>'; }).join('') + '</tr></thead><tbody>' +
      rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + c + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div>';
  }
  function kpi(label, value) { return '<div class="kpi"><div class="kpi-label">' + esc(label) + '</div><div class="kpi-value">' + esc(App.fmtInt(value)) + '</div></div>'; }

  function load() {
    root.innerHTML = '<div class="skeleton" style="min-height:200px" aria-busy="true"></div>';
    API.request('GET', '/admin/overview').then(function (res) {
      var o = API.pick(res, 'overview');
      if (!o) throw new Error('The server returned no admin data.');
      var k = o.kpis || {};
      root.innerHTML =
        '<div class="kpi-grid">' + kpi('Registered users', k.total_users) + kpi('Recommendation sessions', k.total_recommendation_sessions) + kpi('Feedback received', k.total_feedback_submissions) + '</div>' +
        '<section class="card" style="margin-top:20px"><h2>Registered users</h2>' + table(['ID', 'Username', 'Joined', 'Sessions', 'Saved', 'Feedback'],
          (o.users || []).map(function (u) { return [esc(u.user_id), esc(u.username), esc(App.fmtDate(u.created_at)), esc(u.sessions), esc(u.saved), esc(u.feedback)]; }), 'No users yet.') + '</section>' +
        '<section class="card" style="margin-top:20px"><h2>Recent feedback</h2>' + table(['When', 'Tool', 'User', 'Rating', 'Helpful', 'Comment'],
          (o.feedback || []).map(function (f) { return [esc(App.fmtDate(f.created_at)), esc(f.tool_name), esc(f.user_name || 'Anonymous'), f.rating != null ? '★ ' + esc(f.rating) : '–', f.helpful == null ? '–' : (Number(f.helpful) ? 'Yes' : 'No'), esc(f.comment || '')]; }), 'No feedback yet.') + '</section>' +
        '<section class="card" style="margin-top:20px"><h2>Recent sessions</h2>' + table(['When', 'Request', 'Category', 'Tools', 'User'],
          (o.sessions || []).map(function (s) { return [esc(App.fmtDate(s.created_at)), esc(s.task_description), esc(s.detected_category || '–'), esc(s.items_count), esc(s.user_name || 'Anonymous')]; }), 'No sessions yet.') + '</section>';
    }).catch(function (err) {
      if (err && err.status === 401) { location.href = '/admin/login'; return; }
      root.innerHTML = App.errorState(err, 'data-retry');
      var b = root.querySelector('[data-retry]'); if (b) b.addEventListener('click', load);
    });
  }

  $('#admin-refresh').addEventListener('click', load);
  $('#admin-logout').addEventListener('click', function () {
    API.request('POST', '/admin/logout', { body: {} }).catch(function () { /* session is cleared server-side either way */ }).then(function () { location.href = '/'; });
  });
  load();
})();
