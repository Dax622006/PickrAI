/*!
 * dashboard.js — Dashboard (/) and Analytics (/analytics)
 *
 * Backend: GET /api/analytics -> { success, analytics: {
 *   summary{total_tools, average_tool_rating, total_recommendation_sessions, total_saved_bookmarks, total_feedback_submissions, free_plan_tools_count, free_plan_percentage},
 *   category_distribution[{category, tool_count, avg_rating, free_options_count}],
 *   pricing_distribution{pricing_breakdown[{pricing_type,count}], total_tools, tools_with_free_plan, free_plan_percentage},
 *   capability_distribution[{feature_name, supported_tools_count, penetration_percentage}],
 *   most_recommended_tools[{tool_id, tool_name, category, times_recommended, avg_rank, avg_match_score}],
 *   most_saved_tools[{tool_id, tool_name, category, total_saves}],
 *   most_common_task_categories[{category, request_count}],
 *   average_recommendation_score, feedback_metrics{rating_breakdown[{rating,count}], sentiment{...}},
 *   recommendation_trend[{session_date, session_count}] (newest first) } }
 * Charts are drawn only from returned data; empty datasets show an empty state instead of a chart.
 */
(function () {
  'use strict';
  var App = window.App, API = window.API, Charts = window.Charts, $ = App.$, esc = App.esc;

  function kpi(label, value, sub) {
    return '<div class="kpi"><div class="kpi-label">' + esc(label) + '</div><div class="kpi-value">' + esc(value) + '</div><div class="kpi-sub">' + esc(sub || '') + '</div></div>';
  }
  function kpiRow(a) {
    var s = a.summary || {};
    return kpi('AI tools', App.fmtInt(s.total_tools), 'in the catalog') +
      kpi('Avg. tool rating', App.fmtRating(s.average_tool_rating), 'out of 5') +
      kpi('Recommendation sessions', App.fmtInt(s.total_recommendation_sessions), 'requests served') +
      kpi('Saved bookmarks', App.fmtInt(s.total_saved_bookmarks), 'across all profiles') +
      kpi('Feedback received', App.fmtInt(s.total_feedback_submissions), 'submissions') +
      kpi('Tools with a free plan', App.fmtInt(s.free_plan_tools_count), (s.free_plan_percentage != null ? s.free_plan_percentage + '% of catalog' : ''));
  }
  function empty(msg) { return '<p class="muted" style="margin:0;padding:12px 0">' + esc(msg) + '</p>'; }
  function rankList(items, name, sub, val) {
    return '<ol class="rank-list">' + items.map(function (t, i) {
      return '<li><span class="n">' + (i + 1) + '</span><span style="min-width:0"><button type="button" class="name" data-action="details" data-tool-id="' + esc(t.tool_id) + '">' + esc(name(t)) + '</button><small>' + esc(sub(t)) + '</small></span><span class="val">' + esc(val(t)) + '</span></li>';
    }).join('') + '</ol>';
  }

  function fail(root, err, retry) {
    root.innerHTML = App.errorState(err, 'data-retry');
    var b = root.querySelector('[data-retry]'); if (b) b.addEventListener('click', retry);
  }

  /* ============================== DASHBOARD ============================== */
  function initDashboard() {
    var kpis = $('#dash-kpis');
    if (!kpis) return;

    $('#hero-form').addEventListener('submit', function (e) {
      e.preventDefault();
      var v = $('#hero-task').value.trim();
      if (!v) { $('#hero-task').focus(); $('#hero-error').textContent = 'Describe a task first, for example “summarize a long PDF”.'; return; }
      location.href = '/recommend?task=' + encodeURIComponent(v);
    });
    $('#hero-task').addEventListener('input', function () { $('#hero-error').textContent = ''; });

    function load() {
      kpis.innerHTML = App.skeletons(6, 108);
      ['dash-recent', 'dash-popular', 'dash-top', 'dash-cats'].forEach(function (id) { $('#' + id).innerHTML = App.skeletons(1, 160); });

      API.analytics().then(function (res) {
        var a = API.pick(res, 'analytics') || {};
        kpis.innerHTML = kpiRow(a);

        var cats = a.category_distribution || [];
        var cEl = $('#dash-cats');
        if (cats.length) Charts.hbars(cEl, cats.map(function (c) { return { label: c.category, value: c.tool_count, sub: '★ ' + App.fmtRating(c.avg_rating) }; }), { format: function (v) { return v + ' tools'; } });
        else cEl.innerHTML = empty('No tool categories available.');

        var rec = a.most_recommended_tools || [];
        $('#dash-popular').innerHTML = rec.length
          ? rankList(rec, function (t) { return t.tool_name; }, function (t) { return t.category + ' · avg match ' + App.fmtScore(t.avg_match_score) + '%'; }, function (t) { return t.times_recommended + '×'; })
          : empty('No recommendations have been made yet — tools appear here once people start using the Studio.');
      }).catch(function (err) {
        fail(kpis, err, load);
        ['dash-popular', 'dash-cats'].forEach(function (id) { $('#' + id).innerHTML = empty('Unavailable: ' + App.errMsg(err)); });
      });

      API.history({ limit: 5 }).then(function (res) {
        var h = API.list(res, 'history'), el = $('#dash-recent');
        el.innerHTML = h.length ? '<div class="session-list">' + h.map(function (s) {
          return '<a class="session" href="/result?session=' + esc(s.session_id) + '" style="text-decoration:none;color:inherit"><div><h3>' + esc(s.task_description) + '</h3><div class="meta">' +
            (s.detected_category ? '<span class="badge accent">' + esc(s.detected_category) + '</span>' : '') + '<span class="badge">' + App.fmtInt(s.items_count) + ' tools</span>' +
            '<span class="faint" style="font-size:.8rem">' + esc(App.fmtDate(s.created_at)) + '</span></div></div><span aria-hidden="true">→</span></a>'; }).join('') + '</div>'
          : App.stateHtml('empty', 'No sessions yet', 'Your recommendation requests will be listed here.', '<a class="btn btn-primary btn-sm" href="/recommend">Get a recommendation</a>');
      }).catch(function (err) { $('#dash-recent').innerHTML = App.errorState(err); });

      API.tools().then(function (res) {
        var t = API.list(res, 'tools').slice().sort(function (a, b) { return (b.rating || 0) - (a.rating || 0) || a.tool_name.localeCompare(b.tool_name); }).slice(0, 5);
        $('#dash-top').innerHTML = t.length ? rankList(t, function (x) { return x.tool_name; }, function (x) { return x.category + ' · ' + x.pricing_type; }, function (x) { return '★ ' + App.fmtRating(x.rating); }) : empty('No tools found.');
      }).catch(function (err) { $('#dash-top').innerHTML = empty('Unavailable: ' + App.errMsg(err)); });
    }
    load();
  }

  /* ============================== ANALYTICS ============================== */
  function initAnalytics() {
    var root = $('#analytics-root');
    if (!root) return;

    function card(title, sub, id, extraClass) {
      return '<section class="card chart-card ' + (extraClass || '') + '" aria-labelledby="' + id + '-h"><div><h2 id="' + id + '-h" style="margin:0">' + esc(title) + '</h2>' + (sub ? '<div class="muted" style="font-size:.82rem">' + esc(sub) + '</div>' : '') + '</div><div class="chart" id="' + id + '"></div></section>';
    }

    function load() {
      root.innerHTML = '<div class="kpi-grid">' + App.skeletons(6, 108) + '</div><div class="grid cols-2" style="margin-top:16px">' + App.skeletons(4, 260) + '</div>';
      $('#an-refresh').disabled = true;
      API.analytics().then(function (res) {
        var a = API.pick(res, 'analytics');
        if (!a) throw new Error('The server returned no analytics data.');
        draw(a);
      }).catch(function (err) { fail(root, err, load); }).then(function () { $('#an-refresh').disabled = false; });
    }

    function draw(a) {
      root.innerHTML =
        '<div class="kpi-grid">' + kpiRow(a) + '</div>' +
        '<div class="dash-grid" style="margin-top:16px">' +
          card('Recommendation activity', 'Sessions per day', 'an-trend', 'span-7') +
          card('Pricing models', 'Share of catalog by pricing type', 'an-pricing', 'span-5') +
          card('Tools by category', 'Count per category with average rating', 'an-cats', 'span-6') +
          card('Capability coverage', 'Tools supporting each capability', 'an-caps', 'span-6') +
          card('Most recommended tools', 'By number of recommendation appearances', 'an-rec', 'span-4') +
          card('Most saved tools', 'By number of bookmarks', 'an-saved', 'span-4') +
          card('Most requested task types', 'Detected from user requests', 'an-tasks', 'span-4') +
          card('User feedback', 'Star ratings and helpfulness votes', 'an-fb', 'span-12') +
        '</div>';

      // trend (API returns newest first)
      var trend = (a.recommendation_trend || []).slice().reverse();
      if (trend.length) {
        Charts.line($('#an-trend'), trend.map(function (t) { return { label: App.fmtDay(t.session_date), value: t.session_count }; }), { label: 'Recommendation sessions per day' });
        if (trend.length === 1) $('#an-trend').insertAdjacentHTML('beforeend', '<p class="faint" style="margin:6px 0 0;font-size:.8rem">Only one day of activity so far — the line fills in as more days are recorded.</p>');
        var avg = Number(a.average_recommendation_score);
        if (avg) $('#an-trend').insertAdjacentHTML('beforeend', '<div class="stat-split" style="margin-top:12px"><div><strong>' + App.fmtScore(avg) + '%</strong><span>Avg. match score</span></div><div><strong>' + App.fmtInt((a.summary || {}).total_recommendation_sessions) + '</strong><span>Total sessions</span></div><div><strong>' + trend.length + '</strong><span>Active days</span></div></div>');
      } else $('#an-trend').innerHTML = empty('No recommendation sessions recorded yet.');

      var p = (a.pricing_distribution || {}).pricing_breakdown || [];
      if (p.length) {
        Charts.donut($('#an-pricing'), p.map(function (x) { return { label: x.pricing_type, value: x.count }; }), { center: (a.pricing_distribution.free_plan_percentage != null ? a.pricing_distribution.free_plan_percentage + '%' : ''), centerLabel: 'free plan', label: 'Pricing distribution' });
      } else $('#an-pricing').innerHTML = empty('No pricing data available.');

      var cats = a.category_distribution || [];
      if (cats.length) Charts.hbars($('#an-cats'), cats.map(function (c) { return { label: c.category, value: c.tool_count, sub: '★ ' + App.fmtRating(c.avg_rating) }; }), { format: function (v) { return v + ' tools'; } });
      else $('#an-cats').innerHTML = empty('No category data available.');

      var caps = a.capability_distribution || [];
      if (caps.length) Charts.hbars($('#an-caps'), caps.map(function (c) { return { label: App.pretty(c.feature_name), value: c.supported_tools_count, sub: c.penetration_percentage + '%' }; }), { format: function (v) { return v + ' tools'; } });
      else $('#an-caps').innerHTML = empty('No capability data available.');

      var rec = a.most_recommended_tools || [];
      $('#an-rec').innerHTML = rec.length ? rankList(rec, function (t) { return t.tool_name; }, function (t) { return t.category + ' · avg rank ' + t.avg_rank; }, function (t) { return t.times_recommended + '×'; }) : empty('Nothing has been recommended yet.');

      var sv = a.most_saved_tools || [];
      $('#an-saved').innerHTML = sv.length ? rankList(sv, function (t) { return t.tool_name; }, function (t) { return t.category; }, function (t) { return t.total_saves + (t.total_saves === 1 ? ' save' : ' saves'); }) : empty('No tools have been saved yet.');

      var tk = a.most_common_task_categories || [];
      if (tk.length) Charts.hbars($('#an-tasks'), tk.map(function (t) { return { label: t.category, value: t.request_count }; }), { format: function (v) { return v + (v === 1 ? ' request' : ' requests'); } });
      else $('#an-tasks').innerHTML = empty('No requests recorded yet.');

      var fm = a.feedback_metrics || {}, sent = fm.sentiment || {}, total = Number(sent.total_feedback) || 0;
      if (total > 0) {
        var byRating = {}; (fm.rating_breakdown || []).forEach(function (r) { byRating[r.rating] = r.count; });
        $('#an-fb').innerHTML = '<div class="grid cols-2"><div id="an-fb-chart"></div><div class="stack"><div class="stat-split"><div><strong>' + App.fmtInt(total) + '</strong><span>Submissions</span></div>' +
          '<div><strong>' + (sent.avg_feedback_rating != null ? App.fmtRating(sent.avg_feedback_rating) : '–') + '</strong><span>Avg. rating</span></div>' +
          '<div><strong>' + App.fmtInt(sent.helpful_count) + ' / ' + App.fmtInt(sent.unhelpful_count) + '</strong><span>Helpful / not</span></div></div>' +
          '<p class="muted" style="margin:0;font-size:.85rem">Votes are counted only where a user gave one; a submission may contain a rating, a vote, a comment, or any combination.</p></div></div>';
        Charts.columns($('#an-fb-chart'), [1, 2, 3, 4, 5].map(function (n) { return { label: n + '★', value: byRating[n] || 0 }; }), { label: 'Feedback by star rating' });
      } else $('#an-fb').innerHTML = App.stateHtml('empty', 'No feedback yet', 'Ratings and votes appear here once people submit feedback.', '<a class="btn btn-sm" href="/feedback">Leave feedback</a>');
    }

    $('#an-refresh').addEventListener('click', load);
    load();
  }

  function boot() { initDashboard(); initAnalytics(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
