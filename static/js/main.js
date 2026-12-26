/*!
 * main.js — shared UI layer used by every page.
 * Exposes window.App: DOM helpers, toasts, modals, profile (user_id), bookmarks,
 * compare tray, tool/recommendation card renderers and the tool-details dialog.
 * Page-specific behaviour lives in recommendation.js, tools.js, comparison.js,
 * library.js (history / saved / feedback) and dashboard.js (dashboard / analytics).
 */
(function (global) {
  'use strict';

  var API = global.API;
  var doc = document;

  /* ------------------------------------------------------------------ *
   * Small helpers
   * ------------------------------------------------------------------ */
  function $(sel, root) { return (root || doc).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); }

  var ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  /** Escape any value for safe interpolation into an HTML string. */
  function esc(v) { return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) { return ESC[c]; }); }

  function safeUrl(u) {
    try {
      var url = new URL(String(u || ''), global.location.origin);
      return (url.protocol === 'http:' || url.protocol === 'https:') ? url.href : '';
    } catch (e) { return ''; }
  }

  function store(kind) {
    return kind === 'session' ? 'sessionStorage' : 'localStorage';
  }
  /** Storage that never throws (private mode, blocked cookies...). */
  function getStore(key, kind) {
    try { var raw = global[store(kind)].getItem(key); return raw == null ? null : JSON.parse(raw); } catch (e) { return null; }
  }
  function setStore(key, value, kind) {
    try {
      if (value === null || value === undefined) global[store(kind)].removeItem(key);
      else global[store(kind)].setItem(key, JSON.stringify(value));
      return true;
    } catch (e) { return false; }
  }

  function num(v, fallback) { var n = Number(v); return isFinite(n) ? n : (fallback === undefined ? 0 : fallback); }
  function fmtScore(v) { return isFinite(Number(v)) && v !== null && v !== '' ? Number(v).toFixed(1) : '–'; }
  function fmtRating(v) { return isFinite(Number(v)) && v !== null && v !== '' ? Number(v).toFixed(1) : '–'; }
  function fmtInt(v) { return num(v).toLocaleString(); }
  function pct(v) { return Math.max(0, Math.min(100, num(v))); }

  /** SQLite CURRENT_TIMESTAMP is UTC ("YYYY-MM-DD HH:MM:SS"). */
  function parseDbDate(s) {
    if (!s) return null;
    var d = new Date(String(s).replace(' ', 'T') + (/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? '' : 'Z'));
    return isNaN(d.getTime()) ? null : d;
  }
  function fmtDate(s) {
    var d = parseDbDate(s);
    if (!d) return s ? String(s) : '–';
    return d.toLocaleString(undefined, { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  }
  /** Day-only strings ("YYYY-MM-DD") are calendar dates: format them in UTC so they never shift a day. */
  function fmtDay(s) {
    var d = parseDbDate(String(s) + ' 00:00:00');
    return d ? d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', timeZone: 'UTC' }) : String(s);
  }

  function pretty(name) {
    var s = String(name == null ? '' : name).replace(/_/g, ' ').trim();
    return s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
  }
  /** Split "a; b, c" style text into trimmed items. Accepts strings or arrays of strings. */
  function splitList(v, seps) {
    var re = seps || /;|\n/;
    var items = [];
    [].concat(v == null ? [] : v).forEach(function (s) {
      String(s).split(re).forEach(function (p) { p = p.trim(); if (p) items.push(p); });
    });
    return items;
  }
  function csv(v) { return splitList(v, /,/); }

  function initials(name) {
    var parts = String(name || '').trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return '?';
    return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase();
  }

  function debounce(fn, ms) {
    var t; return function () { var a = arguments, self = this; clearTimeout(t); t = setTimeout(function () { fn.apply(self, a); }, ms); };
  }

  function errMsg(err, fallback) {
    return (err && err.message) ? err.message : (fallback || 'Something went wrong.');
  }

  /* ------------------------------------------------------------------ *
   * Toasts
   * ------------------------------------------------------------------ */
  function toast(type, message, ms) {
    var root = $('#toasts');
    if (!root) return;
    var el = doc.createElement('div');
    el.className = 'toast ' + (type || 'info');
    el.innerHTML = '<span class="t-icon" aria-hidden="true">' + (type === 'success' ? '✓' : type === 'error' ? '!' : 'i') + '</span><span>' + esc(message) + '</span>';
    root.appendChild(el);
    setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, ms || (type === 'error' ? 6500 : 3800));
  }

  /* ------------------------------------------------------------------ *
   * Modal (focus-trapped, ESC / backdrop to close)
   * ------------------------------------------------------------------ */
  var modalStack = [];
  function openModal(opts) {
    var returnFocus = doc.activeElement;
    var backdrop = doc.createElement('div');
    backdrop.className = 'modal-backdrop';
    var titleId = 'modal-title-' + Date.now();
    backdrop.innerHTML =
      '<div class="modal ' + (opts.size || '') + '" role="dialog" aria-modal="true" aria-labelledby="' + titleId + '">' +
        '<div class="modal-head"><div id="' + titleId + '">' + (opts.titleHtml || '<h2>' + esc(opts.title || '') + '</h2>') + '</div>' +
        '<button type="button" class="btn btn-ghost btn-icon" data-modal-close aria-label="Close dialog">✕</button></div>' +
        '<div class="modal-body"></div>' +
      '</div>';
    var modal = $('.modal', backdrop);
    var body = $('.modal-body', backdrop);
    if (typeof opts.body === 'string') body.innerHTML = opts.body; else if (opts.body) body.appendChild(opts.body);

    function close() {
      if (!backdrop.parentNode) return;
      backdrop.parentNode.removeChild(backdrop);
      doc.body.style.overflow = modalStack.length > 1 ? 'hidden' : '';
      modalStack = modalStack.filter(function (m) { return m !== api; });
      doc.removeEventListener('keydown', onKey, true);
      if (returnFocus && returnFocus.focus) { try { returnFocus.focus(); } catch (e) { /* element may be gone */ } }
      if (opts.onClose) opts.onClose();
    }
    function onKey(e) {
      if (modalStack[modalStack.length - 1] !== api) return;
      if (e.key === 'Escape') { e.stopPropagation(); close(); return; }
      if (e.key === 'Tab') {
        var f = $$('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])', modal)
          .filter(function (n) { return n.offsetParent !== null; });
        if (!f.length) return;
        var first = f[0], last = f[f.length - 1];
        if (e.shiftKey && doc.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && doc.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    }
    backdrop.addEventListener('mousedown', function (e) { if (e.target === backdrop) close(); });
    backdrop.addEventListener('click', function (e) { if (e.target.closest('[data-modal-close]')) close(); });
    doc.addEventListener('keydown', onKey, true);
    doc.body.appendChild(backdrop);
    doc.body.style.overflow = 'hidden';
    var api = { el: backdrop, modal: modal, body: body, close: close };
    modalStack.push(api);
    var focusTarget = $('[autofocus]', modal) || $('[data-modal-close]', modal);
    if (focusTarget) focusTarget.focus();
    return api;
  }

  /* ------------------------------------------------------------------ *
   * State blocks
   * ------------------------------------------------------------------ */
  function skeletons(n, h) {
    var out = '';
    for (var i = 0; i < (n || 3); i++) out += '<div class="skeleton" style="min-height:' + (h || 150) + 'px" aria-hidden="true"></div>';
    return out;
  }
  function stateHtml(kind, title, message, actionHtml) {
    var icon = kind === 'error' ? '⚠️' : kind === 'empty' ? '🗂️' : '✨';
    return '<div class="state ' + (kind === 'error' ? 'error' : '') + '" role="' + (kind === 'error' ? 'alert' : 'status') + '">' +
      '<div class="icon" aria-hidden="true">' + icon + '</div><h3>' + esc(title) + '</h3>' +
      (message ? '<p>' + esc(message) + '</p>' : '') + (actionHtml || '') + '</div>';
  }
  function errorState(err, retryAttr) {
    return stateHtml('error', 'Something went wrong', errMsg(err),
      retryAttr ? '<button type="button" class="btn btn-sm" ' + retryAttr + '>Try again</button>' : '');
  }
  function setBusy(btn, busy, label) {
    if (!btn) return;
    if (busy) {
      btn.dataset.label = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = '<span class="spinner" aria-hidden="true"></span> ' + esc(label || 'Working…');
    } else {
      btn.disabled = false;
      if (btn.dataset.label) btn.innerHTML = btn.dataset.label;
    }
  }

  /* ------------------------------------------------------------------ *
   * Profile (user_id). A profile is a row in `users` (username + hashed password).
   * Login is kept in a server session cookie; the user is also cached here for the UI.
   * ------------------------------------------------------------------ */
  var USER_KEY = 'airs.user';
  var user = getStore(USER_KEY);
  if (!user || !user.user_id) user = null;

  function getUser() { return user; }
  function setUser(u) {
    user = u && u.user_id ? { user_id: u.user_id, name: u.name || ('User ' + u.user_id), email: u.email || null, username: u.username || u.name } : null;
    setStore(USER_KEY, user);
    savedIds = null; savedPromise = null;
    renderUserChip();
    doc.dispatchEvent(new CustomEvent('user:changed', { detail: user }));
  }
  function renderUserChip() {
    var a = $('#user-avatar'), n = $('#user-name');
    if (!a || !n) return;
    a.textContent = user ? initials(user.name) : '?';
    n.textContent = user ? user.name : 'Set up profile';
  }

  /** Quietly confirm the browser's login session with the server (once per tab session). */
  function verifyUser() {
    if (!$('#user-chip')) return Promise.resolve();            /* admin pages have no user profile */
    if (!user) return Promise.resolve();
    return API.me().then(function (res) {
      var u = API.pick(res, 'user');
      if (u && u.user_id === user.user_id) {
        user = { user_id: u.user_id, name: u.name, email: u.email || null, username: u.username || u.name };
        setStore(USER_KEY, user); renderUserChip();
      } else { setUser(null); }
    }, function (err) {
      if (err && err.status === 401) { setUser(null); toast('error', 'Your session has ended. Please log in again.'); }
      /* network errors: keep the profile and try again later */
    });
  }

  function profileModal() {
    return new Promise(function (resolve) {
      var done = false;
      function finish(v) { if (!done) { done = true; resolve(v); } }
      var m;
      function view() {
        if (user) {
          m.body.innerHTML =
            '<div class="row"><span class="avatar" style="width:46px;height:46px;font-size:1rem" aria-hidden="true">' + esc(initials(user.name)) + '</span>' +
            '<div><strong>' + esc(user.username || user.name) + '</strong><div class="muted">Signed in · user ID <span class="mono">' + esc(user.user_id) + '</span></div></div></div>' +
            '<p class="muted" style="margin:0">Your profile links your recommendation history, saved tools and feedback to your account.</p>' +
            '<div class="row"><a class="btn" href="/saved">Saved tools</a><a class="btn" href="/history">My history</a>' +
            '<button type="button" class="btn btn-danger" data-act="logout">Log out</button></div>';
          return;
        }
        m.body.innerHTML =
          '<div class="seg" role="group" aria-label="Profile mode"><button type="button" data-mode="new" aria-pressed="true">Create profile</button><button type="button" data-mode="login" aria-pressed="false">Log in</button></div>' +
          '<form id="profile-form" novalidate class="stack">' +
            '<div class="field"><label for="pf-user">Username</label><input class="input" id="pf-user" maxlength="30" autocomplete="username" autocapitalize="off" spellcheck="false" placeholder="e.g. priya_sharma" autofocus><div class="field-error" data-err="username"></div></div>' +
            '<div class="field" id="pf-email-field"><label for="pf-email">Email</label><input class="input" id="pf-email" type="email" maxlength="254" autocomplete="email" autocapitalize="off" spellcheck="false" placeholder="you@example.com"><div class="field-error" data-err="email"></div></div>' +
            '<div class="field"><label for="pf-pass">Password</label><input class="input" id="pf-pass" type="password" maxlength="128" autocomplete="new-password" placeholder="At least 6 characters"><div class="field-error" data-err="password"></div></div>' +
            '<div class="alert error" id="pf-alert" hidden></div>' +
            '<div class="row" style="justify-content:flex-end"><button type="button" class="btn btn-ghost" data-modal-close>Cancel</button><button type="submit" class="btn btn-primary" id="pf-submit" data-label="Create profile">Create profile</button></div>' +
          '</form>';
      }
      var pending = null;   // set while we wait for the emailed code

      function signedIn(res, isNew) {
        var u = API.pick(res, 'user');
        if (!u) throw new Error('The server did not return your profile.');
        setUser(u);
        toast('success', isNew ? 'Profile created. Welcome, ' + u.name + '!' : 'Welcome back, ' + u.name + '!');
        m.close();
      }
      function codeView(res, isNew) {
        pending = { id: res.pending_id, isNew: isNew };
        m.body.innerHTML =
          '<form id="code-form" novalidate class="stack">' +
            '<p class="muted" style="margin:0">We sent a 6-digit code to <strong>' + esc(res.email) + '</strong>. It expires in 10 minutes. Check spam if you don’t see it.</p>' +
            '<div class="field"><label for="pf-code">Verification code</label><input class="input mono" id="pf-code" inputmode="numeric" maxlength="6" autocomplete="one-time-code"></div>' +
            '<div class="alert error" id="pf-alert" role="alert" hidden></div>' +
            '<div class="row between"><button type="button" class="btn btn-ghost" data-act="resend">Resend code</button>' +
            '<div class="row"><button type="button" class="btn btn-ghost" data-act="back">Back</button><button type="submit" class="btn btn-primary" id="pf-submit" data-label="Verify">Verify</button></div></div>' +
          '</form>';
        $('#pf-code', m.body).focus();
      }
      function submitCode(form) {
        var alertBox = $('#pf-alert', form), btn = $('#pf-submit', form), code = $('#pf-code', form).value.replace(/\s+/g, '');
        alertBox.hidden = true;
        if (!/^\d{6}$/.test(code)) { alertBox.textContent = 'Enter the 6-digit code.'; alertBox.hidden = false; return; }
        setBusy(btn, true, 'Verifying…');
        API.verifyCode(pending.id, code).then(function (res) { signedIn(res, pending.isNew); }).catch(function (err) {
          alertBox.textContent = errMsg(err); alertBox.hidden = false;
          setBusy(btn, false);
        });
      }

      m = openModal({ title: user ? 'Your profile' : 'Set up your profile', size: 'sm', body: '', onClose: function () { finish(user); } });
      view();
      var af = $('[autofocus]', m.body); if (af) af.focus();

      function mode() { var b = $('[data-mode][aria-pressed="true"]', m.body); return b ? b.getAttribute('data-mode') : 'new'; }

      m.body.addEventListener('click', function (e) {
        var modeBtn = e.target.closest('[data-mode]');
        if (modeBtn) {
          $$('[data-mode]', m.body).forEach(function (b) { b.setAttribute('aria-pressed', String(b === modeBtn)); });
          var isNew = modeBtn.getAttribute('data-mode') === 'new', sub = $('#pf-submit', m.body);
          sub.dataset.label = isNew ? 'Create profile' : 'Log in'; sub.textContent = sub.dataset.label;
          $('#pf-pass', m.body).setAttribute('autocomplete', isNew ? 'new-password' : 'current-password');
          $('#pf-email-field', m.body).hidden = !isNew;
          $$('.field-error', m.body).forEach(function (n) { n.textContent = ''; });
          $('#pf-alert', m.body).hidden = true;
          $('#pf-user', m.body).focus();
        }
        var resend = e.target.closest('[data-act="resend"]');
        if (resend) {
          resend.disabled = true;
          API.resendCode(pending.id).then(function () { toast('success', 'A new code is on its way.'); }, function (err) { toast('error', errMsg(err)); })
            .then(function () { resend.disabled = false; });
        }
        if (e.target.closest('[data-act="back"]')) { view(); $('#pf-user', m.body).focus(); }
        if (e.target.closest('[data-act="logout"]')) {
          API.logout().catch(function () {}).then(function () { setUser(null); view(); toast('success', 'You have been logged out.'); });
        }
      });

      /* live "username already exists" hint while creating a profile */
      var availTimer = null;
      m.body.addEventListener('input', function (e) {
        if (e.target.id !== 'pf-user' || mode() !== 'new') return;
        var v = e.target.value.trim(), out = $('[data-err="username"]', m.body);
        clearTimeout(availTimer); out.textContent = '';
        if (v.length < 3) return;
        availTimer = setTimeout(function () {
          API.request('GET', '/users/username-available', { params: { username: v } }).then(function (res) {
            if ($('#pf-user', m.body).value.trim() !== v) return;
            if (res.valid === false) out.textContent = 'Use 3-30 letters, numbers, dot, dash or underscore.';
            else if (res.available === false) out.textContent = 'Username already exists. Please choose a different one.';
          }).catch(function () {});
        }, 350);
      });

      m.body.addEventListener('submit', function (e) {
        e.preventDefault();
        if (e.target.id === 'code-form') { submitCode(e.target); return; }
        var form = e.target, alertBox = $('#pf-alert', form), btn = $('#pf-submit', form);
        var username = $('#pf-user', form).value.trim(), password = $('#pf-pass', form).value, isNew = mode() === 'new';
        var emailField = $('#pf-email-field', form), email = emailField.hidden ? undefined : $('#pf-email', form).value.trim();
        $$('.field-error', form).forEach(function (n) { n.textContent = ''; });
        alertBox.hidden = true;
        if (!username) { $('[data-err="username"]', form).textContent = 'Please enter a username.'; return; }
        if (!password) { $('[data-err="password"]', form).textContent = 'Please enter a password.'; return; }
        if (isNew && !/^[A-Za-z0-9_.-]{3,30}$/.test(username)) { $('[data-err="username"]', form).textContent = 'Use 3-30 letters, numbers, dot, dash or underscore.'; return; }
        if (isNew && password.length < 6) { $('[data-err="password"]', form).textContent = 'Password must be at least 6 characters.'; return; }
        if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { $('[data-err="email"]', form).textContent = 'Please enter a valid email address.'; return; }
        setBusy(btn, true, isNew ? 'Creating…' : 'Logging in…');
        (isNew ? API.register(username, password, email) : API.login(username, password, email)).then(function (res) {
          if (res.role === 'admin') { toast('success', 'Signed in as administrator.'); location.href = res.redirect || '/admin'; return; }
          if (res.verification_required) { codeView(res, isNew); return; }
          if (res.email_required) {
            setBusy(btn, false);
            emailField.hidden = false;
            alertBox.textContent = 'Add your email to finish signing in. We will send it a code.'; alertBox.hidden = false;
            $('#pf-email', form).focus();
            return;
          }
          signedIn(res, isNew);
        }).catch(function (err) {
          if (err && err.status === 409 && err.code !== 'EMAIL_TAKEN') $('[data-err="username"]', form).textContent = 'Username already exists. Please choose a different one.';
          else { alertBox.textContent = errMsg(err); alertBox.hidden = false; }
          if (err && err.code === 'EMAIL_TAKEN') $('[data-err="username"]', form).textContent = '';
          else $('#pf-pass', form).value = '';
          setBusy(btn, false);
        });
      });
    });
  }

  /** Resolve with the current user, opening the profile dialog first if none exists. */
  function requireUser() {
    if (user) return Promise.resolve(user);
    return profileModal().then(function (u) { return u || null; });
  }

  /* ------------------------------------------------------------------ *
   * Bookmarks (saved tools)
   * ------------------------------------------------------------------ */
  var savedIds = null, savedPromise = null;
  function loadSaved() {
    if (!user) { savedIds = new Set(); return Promise.resolve(savedIds); }
    if (savedIds) return Promise.resolve(savedIds);
    if (savedPromise) return savedPromise;
    var uid = user.user_id;
    savedPromise = API.saved(uid).then(function (res) {
      if (!user || user.user_id !== uid) return new Set();
      savedIds = new Set(API.list(res, 'saved_tools').map(function (t) { return Number(t.tool_id); }));
      return savedIds;
    }).catch(function () { savedIds = new Set(); return savedIds; }).then(function (s) { savedPromise = null; return s; });
    return savedPromise;
  }
  function isSaved(id) { return !!(savedIds && savedIds.has(Number(id))); }

  function toggleSave(toolId, btn) {
    toolId = Number(toolId);
    return requireUser().then(function (u) {
      if (!u) return null;
      return loadSaved().then(function () {
        var wasSaved = isSaved(toolId);
        setBusy(btn, true, wasSaved ? 'Removing…' : 'Saving…');
        var op = wasSaved ? API.removeSaved(u.user_id, toolId) : API.saveTool(u.user_id, toolId);
        return op.then(function () {
          if (wasSaved) savedIds.delete(toolId); else savedIds.add(toolId);
          toast('success', wasSaved ? 'Removed from saved tools.' : 'Saved to your tools.');
          return !wasSaved;
        }, function (err) {
          if (!wasSaved && err && err.status === 409) { savedIds.add(toolId); toast('success', 'Already in your saved tools.'); return true; }
          if (wasSaved && err && err.status === 404) { savedIds.delete(toolId); return false; }
          toast('error', errMsg(err, 'Could not update saved tools.'));
          return wasSaved;
        }).then(function (state) {
          setBusy(btn, false);
          refreshToolButtons();
          doc.dispatchEvent(new CustomEvent('saved:changed', { detail: { toolId: toolId, saved: state } }));
          return state;
        });
      });
    });
  }

  /* ------------------------------------------------------------------ *
   * Compare tray (kept in localStorage; max 5 tools; backend allows up to 10)
   * ------------------------------------------------------------------ */
  var CMP_KEY = 'airs.compare', CMP_MAX = 5;
  function cmpGet() {
    var v = getStore(CMP_KEY);
    return Array.isArray(v) ? v.filter(function (x) { return x && x.id; }).slice(0, CMP_MAX) : [];
  }
  function cmpSet(list) { setStore(CMP_KEY, list); renderTray(); refreshToolButtons(); doc.dispatchEvent(new CustomEvent('compare:changed', { detail: list })); }
  function cmpHas(id) { return cmpGet().some(function (x) { return Number(x.id) === Number(id); }); }
  function cmpToggle(id, name) {
    var list = cmpGet(), i = list.findIndex(function (x) { return Number(x.id) === Number(id); });
    if (i >= 0) { list.splice(i, 1); cmpSet(list); toast('info', (name || 'Tool') + ' removed from comparison.'); return false; }
    if (list.length >= CMP_MAX) { toast('error', 'You can compare up to ' + CMP_MAX + ' tools at a time.'); return false; }
    list.push({ id: Number(id), name: name || ('Tool ' + id) });
    cmpSet(list);
    toast('success', (name || 'Tool') + ' added to comparison.');
    return true;
  }
  function cmpRemove(id) { cmpSet(cmpGet().filter(function (x) { return Number(x.id) !== Number(id); })); }
  function cmpClear() { cmpSet([]); }

  function renderTray() {
    var list = cmpGet(), badge = $('#nav-compare-count'), root = $('#compare-tray-root');
    if (badge) { badge.textContent = list.length; badge.hidden = list.length === 0; }
    if (!root) return;
    if (!list.length || doc.body.dataset.page === 'compare') { root.innerHTML = ''; return; }
    root.innerHTML = '<div class="tray" role="region" aria-label="Comparison tray"><strong>' + list.length + ' selected</strong>' +
      '<div class="compare-picks">' + list.map(function (t) { return '<span class="pick">' + esc(t.name) + '<button type="button" data-cmp-remove="' + esc(t.id) + '" aria-label="Remove ' + esc(t.name) + ' from comparison">✕</button></span>'; }).join('') + '</div>' +
      '<a class="btn btn-primary btn-sm" ' + (list.length < 2 ? 'aria-disabled="true" href="#" title="Select at least 2 tools"' : 'href="/compare?ids=' + list.map(function (t) { return t.id; }).join(',') + '"') + '>Compare' + (list.length < 2 ? ' (pick 1 more)' : '') + '</a>' +
      '<button type="button" class="btn btn-ghost btn-sm" data-cmp-clear>Clear</button></div>';
  }

  function refreshToolButtons() {
    $$('[data-action="save"]').forEach(function (b) {
      var on = isSaved(b.dataset.toolId);
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
      if (!b.disabled) b.innerHTML = on ? '★ Saved' : '☆ Save';
    });
    $$('[data-action="compare"]').forEach(function (b) {
      var on = cmpHas(b.dataset.toolId);
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', String(on));
      b.innerHTML = on ? '✓ In compare' : '⇄ Compare';
    });
  }

  /* ------------------------------------------------------------------ *
   * Renderers
   * ------------------------------------------------------------------ */
  function pricingBadge(t) {
    var p = t.pricing_type || '';
    var cls = p === 'Free' ? 'success' : p === 'Freemium' ? 'accent' : p === 'Paid' ? 'warn' : '';
    return p ? '<span class="badge ' + cls + '">' + esc(p) + '</span>' : '';
  }
  function ratingHtml(r) {
    return '<span class="rating-inline" title="Average rating">★ ' + fmtRating(r) + '<span>/ 5</span></span>';
  }
  function actionButtons(id, name, extra) {
    return '<button type="button" class="btn btn-sm" data-action="save" data-tool-id="' + esc(id) + '" aria-pressed="false">☆ Save</button>' +
      '<button type="button" class="btn btn-sm" data-action="compare" data-tool-id="' + esc(id) + '" data-tool-name="' + esc(name) + '" aria-pressed="false">⇄ Compare</button>' + (extra || '');
  }

  function toolCard(t) {
    var id = t.tool_id, name = t.tool_name || ('Tool ' + id), site = safeUrl(t.website);
    return '<article class="tool-card" data-tool-id="' + esc(id) + '">' +
      '<header><div class="row" style="gap:12px;flex-wrap:nowrap"><div class="tool-logo" aria-hidden="true">' + esc(name.charAt(0).toUpperCase()) + '</div>' +
      '<div><h3><button type="button" data-action="details" data-tool-id="' + esc(id) + '">' + esc(name) + '</button></h3>' +
      '<div class="muted" style="font-size:.8rem">' + esc(t.category || '') + (t.subcategory ? ' · ' + esc(t.subcategory) : '') + '</div></div></div>' + ratingHtml(t.rating) + '</header>' +
      '<p class="desc">' + esc(t.description || 'No description available.') + '</p>' +
      '<div class="meta">' + pricingBadge(t) + (t.difficulty ? '<span class="badge">' + esc(t.difficulty) + '</span>' : '') +
      csv(t.platform).slice(0, 3).map(function (p) { return '<span class="badge">' + esc(p) + '</span>'; }).join('') + '</div>' +
      '<footer>' + actionButtons(id, name, '<button type="button" class="btn btn-sm btn-ghost" data-action="details" data-tool-id="' + esc(id) + '">Details</button>' +
        (site ? '<a class="btn btn-sm btn-ghost" href="' + esc(site) + '" target="_blank" rel="noopener noreferrer">Visit ↗</a>' : '')) + '</footer></article>';
  }

  var BREAKDOWN = [
    ['nlp_score', 'Text similarity'], ['capability_score', 'Capability match'], ['task_fit_score', 'Task fit'],
    ['input_output_score', 'Input/output fit'], ['preference_score', 'Preference & budget'], ['rating_score', 'Rating']
  ];
  function scoreColor(v) { return v >= 80 ? 'var(--success)' : v >= 60 ? 'var(--accent)' : 'var(--warning)'; }

  /**
   * Recommendation card. `rec` is the normalized shape used by the Studio/Result pages:
   * { rank, tool_id, tool_name, match_score, reasons[], score_breakdown{}, rating, pricing_type, category, ... }
   * ctx: { sessionId }
   */
  function recCard(rec, ctx) {
    ctx = ctx || {};
    var id = rec.tool_id, name = rec.tool_name || ('Tool ' + id), site = safeUrl(rec.website), score = pct(rec.match_score);
    var bd = rec.score_breakdown || {};
    var reasons = Array.isArray(rec.reasons) ? rec.reasons : splitList(rec.reasons);
    var bars = BREAKDOWN.filter(function (b) { return bd[b[0]] != null; }).map(function (b) {
      var v = Math.max(0, Math.min(1, num(bd[b[0]])));
      return '<div class="bar-row"><div class="bar-label"><span>' + b[1] + '</span><span>' + Math.round(v * 100) + '%</span></div><div class="bar" role="img" aria-label="' + b[1] + ' ' + Math.round(v * 100) + ' percent"><i style="width:' + (v * 100) + '%"></i></div></div>';
    }).join('');
    return '<article class="rec-card ' + (Number(rec.rank) === 1 ? 'top' : '') + '" data-tool-id="' + esc(id) + '">' +
      '<div class="rank" aria-label="Rank ' + esc(rec.rank) + '">#' + esc(rec.rank) + '</div>' +
      '<div class="rec-body"><div class="rec-head"><div style="min-width:0">' +
        '<h3><button type="button" class="btn-link" style="all:unset;cursor:pointer" data-action="details" data-tool-id="' + esc(id) + '">' + esc(name) + '</button></h3>' +
        '<div class="meta row" style="gap:6px">' + (rec.category ? '<span class="badge accent">' + esc(rec.category) + '</span>' : '') + pricingBadge(rec) +
          (rec.difficulty ? '<span class="badge">' + esc(rec.difficulty) + '</span>' : '') + (rec.rating != null ? ratingHtml(rec.rating) : '') + '</div></div>' +
        '<div class="score-ring" style="--p:' + score + ';--c:' + scoreColor(score) + '" role="img" aria-label="Match score ' + fmtScore(rec.match_score) + ' out of 100"><div><span><strong>' + Math.round(score) + '</strong><small>match</small></span></div></div></div>' +
      (rec.description ? '<p class="muted" style="margin:0">' + esc(rec.description) + '</p>' : '') +
      (reasons.length ? '<div><p class="section-label">Why this tool</p><ul class="reasons">' + reasons.map(function (r) { return '<li>' + esc(r) + '</li>'; }).join('') + '</ul></div>' : '') +
      (bars ? '<details class="more"><summary>Score breakdown</summary><div class="breakdown">' + bars + '</div></details>' : '') +
      '<div class="rec-actions">' + actionButtons(id, name,
        '<button type="button" class="btn btn-sm btn-ghost" data-action="vote" data-helpful="1" data-tool-id="' + esc(id) + '" data-session-id="' + esc(ctx.sessionId || '') + '" title="Mark this recommendation as helpful">👍 Helpful</button>' +
        '<button type="button" class="btn btn-sm btn-ghost" data-action="vote" data-helpful="0" data-tool-id="' + esc(id) + '" data-session-id="' + esc(ctx.sessionId || '') + '" title="Mark this recommendation as not helpful">👎 Not helpful</button>' +
        '<a class="btn btn-sm btn-ghost" href="/feedback?tool=' + esc(id) + (ctx.sessionId ? '&session=' + esc(ctx.sessionId) : '') + '">✎ Review</a>' +
        '<button type="button" class="btn btn-sm btn-ghost" data-action="details" data-tool-id="' + esc(id) + '">Details</button>' +
        (site ? '<a class="btn btn-sm btn-primary" href="' + esc(site) + '" target="_blank" rel="noopener noreferrer">Open tool ↗</a>' : '')) + '</div>' +
      '</div></article>';
  }

  /* ------------------------------------------------------------------ *
   * Tool details dialog
   * ------------------------------------------------------------------ */
  function openTool(id) {
    var m = openModal({ title: 'Loading tool…', body: '<div class="skeleton" style="min-height:260px"></div>' });
    Promise.all([
      API.tool(id),
      API.alternatives(id, 4).then(function (r) { return API.list(r, 'alternatives'); }, function () { return null; }),
      API.toolFeedback(id).then(function (r) { return API.list(r, 'feedback'); }, function () { return null; }),
      loadSaved()
    ]).then(function (r) {
      var t = API.pick(r[0], 'tool');
      if (!t) throw new Error('The server returned no data for this tool.');
      var alts = r[1], fb = r[2], site = safeUrl(t.website);
      var caps = Array.isArray(t.active_capabilities) ? t.active_capabilities : [];
      var strengths = splitList(t.strengths), limits = splitList(t.limitations), uses = csv(t.use_cases);
      var rated = (fb || []).filter(function (f) { return f.rating != null; });
      var avg = rated.length ? rated.reduce(function (s, f) { return s + Number(f.rating); }, 0) / rated.length : null;

      $('#' + m.modal.getAttribute('aria-labelledby'), m.modal).innerHTML = '<h2>' + esc(t.tool_name) + '</h2><div class="muted" style="font-size:.85rem">' + esc(t.category || '') + (t.subcategory ? ' · ' + esc(t.subcategory) : '') + '</div>';
      m.body.innerHTML =
        '<p style="margin:0">' + esc(t.description || '') + '</p>' +
        '<dl class="kv">' +
          kv('Rating', '★ ' + fmtRating(t.rating) + ' / 5') + kv('Pricing', t.pricing_type) + kv('Free plan', t.free_plan ? 'Yes' : 'No') + kv('Difficulty', t.difficulty) +
          kv('Platforms', csv(t.platform).join(', ')) + kv('Inputs', csv(t.input_types).join(', ')) + kv('Outputs', csv(t.output_types).join(', ')) + kv('Best for', csv(t.best_for).join(', ')) +
        '</dl>' +
        (caps.length ? '<div><p class="section-label">Capabilities</p><div class="chips">' + caps.map(function (c) { return '<span class="badge accent">' + esc(pretty(c)) + '</span>'; }).join('') + '</div></div>' : '') +
        flags(t) +
        (strengths.length ? '<div><p class="section-label">Strengths</p><ul class="reasons">' + strengths.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('') + '</ul></div>' : '') +
        (limits.length ? '<div><p class="section-label">Limitations</p><ul>' + limits.map(function (s) { return '<li class="muted">' + esc(s) + '</li>'; }).join('') + '</ul></div>' : '') +
        (uses.length ? '<div><p class="section-label">Use cases</p><div class="chips">' + uses.map(function (u) { return '<span class="badge">' + esc(u) + '</span>'; }).join('') + '</div></div>' : '') +
        '<div><p class="section-label">Alternatives</p>' + (alts === null ? '<p class="muted" style="margin:0">Alternatives could not be loaded.</p>' : alts.length ? '<div class="chips">' + alts.map(function (a) {
          return '<button type="button" class="chip" data-alt="' + esc(a.tool_id) + '">' + esc(a.tool_name) + ' <span class="faint">' + fmtScore(a.similarity_score) + '% similar</span></button>'; }).join('') + '</div>' : '<p class="muted" style="margin:0">No alternatives found.</p>') + '</div>' +
        '<div><p class="section-label">Community feedback</p>' + (fb === null ? '<p class="muted" style="margin:0">Feedback could not be loaded.</p>' : !fb.length ? '<p class="muted" style="margin:0">No feedback yet — be the first to <a href="/feedback?tool=' + esc(t.tool_id) + '">review this tool</a>.</p>' :
          '<p class="muted" style="margin:0 0 8px">' + fb.length + ' review' + (fb.length === 1 ? '' : 's') + (avg != null ? ' · average ★ ' + avg.toFixed(1) : '') + '</p><ul class="stack" style="list-style:none;padding:0">' +
          fb.slice(0, 3).map(function (f) { return '<li class="card flat" style="padding:12px"><div class="row between"><span class="rating-inline">' + (f.rating != null ? '★ ' + esc(f.rating) : '') + '</span><span class="faint" style="font-size:.78rem">' + esc(fmtDate(f.created_at)) + '</span></div>' + (f.comment ? '<p style="margin:6px 0 0">' + esc(f.comment) + '</p>' : '') + '</li>'; }).join('') + '</ul>') + '</div>' +
        '<div class="row">' + actionButtons(t.tool_id, t.tool_name, '<a class="btn btn-sm btn-ghost" href="/feedback?tool=' + esc(t.tool_id) + '">✎ Give feedback</a>' + (site ? '<a class="btn btn-sm btn-primary" href="' + esc(site) + '" target="_blank" rel="noopener noreferrer">Visit website ↗</a>' : '')) + '</div>';
      refreshToolButtons();
      m.body.addEventListener('click', function (e) {
        var alt = e.target.closest('[data-alt]');
        if (alt) { m.close(); openTool(alt.getAttribute('data-alt')); }
      });
    }).catch(function (err) {
      $('#' + m.modal.getAttribute('aria-labelledby'), m.modal).innerHTML = '<h2>Could not load tool</h2>';
      m.body.innerHTML = stateHtml('error', 'Tool unavailable', errMsg(err), '<button type="button" class="btn btn-sm" data-retry-tool="' + esc(id) + '">Try again</button>');
      m.body.addEventListener('click', function (e) { if (e.target.closest('[data-retry-tool]')) { m.close(); openTool(id); } });
    });
  }
  function kv(label, value) {
    return value ? '<div><dt>' + esc(label) + '</dt><dd>' + esc(value) + '</dd></div>' : '';
  }
  function flags(t) {
    var defs = [['multimodal', 'Multimodal'], ['web_search', 'Web search'], ['file_analysis', 'File analysis'], ['automation', 'Automation'], ['collaboration', 'Collaboration'], ['api_available', 'API available']];
    var on = defs.filter(function (d) { return Number(t[d[0]]) === 1; });
    return on.length ? '<div><p class="section-label">Platform features</p><div class="chips">' + on.map(function (d) { return '<span class="badge success">✓ ' + d[1] + '</span>'; }).join('') + '</div></div>' : '';
  }

  /* ------------------------------------------------------------------ *
   * Quick helpful / not-helpful vote (POST /api/feedback)
   * ------------------------------------------------------------------ */
  function vote(btn) {
    var toolId = Number(btn.dataset.toolId), helpful = Number(btn.dataset.helpful);
    var sessionId = parseInt(btn.dataset.sessionId, 10);
    var body = { tool_id: toolId, helpful: helpful };
    if (user) body.user_id = user.user_id;
    if (sessionId > 0) body.session_id = sessionId;
    var group = $$('[data-action="vote"][data-tool-id="' + toolId + '"]', btn.closest('.rec-card') || doc);
    group.forEach(function (b) { b.disabled = true; });
    API.submitFeedback(body).then(function () {
      toast('success', helpful ? 'Thanks — marked as helpful.' : 'Thanks — we recorded that this was not helpful.');
      group.forEach(function (b) { b.classList.toggle('is-active', b === btn); });
    }, function (err) {
      toast('error', errMsg(err, 'Could not send feedback.'));
      group.forEach(function (b) { b.disabled = false; });
    });
  }

  /* ------------------------------------------------------------------ *
   * Global event delegation for data-action buttons
   * ------------------------------------------------------------------ */
  doc.addEventListener('click', function (e) {
    var t = e.target.closest('[data-action], [data-cmp-remove], [data-cmp-clear], #user-chip, #nav-toggle, .tray a[aria-disabled="true"]');
    if (!t) return;
    if (t.id === 'user-chip') { profileModal(); return; }
    if (t.id === 'nav-toggle') {
      var links = $('#nav-links'), open = links.classList.toggle('open');
      t.setAttribute('aria-expanded', String(open));
      return;
    }
    if (t.matches('.tray a[aria-disabled="true"]')) { e.preventDefault(); toast('info', 'Pick at least two tools to compare.'); return; }
    if (t.hasAttribute('data-cmp-remove')) { cmpRemove(t.getAttribute('data-cmp-remove')); return; }
    if (t.hasAttribute('data-cmp-clear')) { cmpClear(); return; }
    var action = t.dataset.action, id = t.dataset.toolId;
    if (action === 'details') openTool(id);
    else if (action === 'save') toggleSave(id, t);
    else if (action === 'compare') cmpToggle(id, t.dataset.toolName);
    else if (action === 'vote') vote(t);
  });

  /* ------------------------------------------------------------------ *
   * Theme (light / dark). The initial theme is applied by an inline script in <head> (no flash).
   * ------------------------------------------------------------------ */
  function currentTheme() { return doc.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark'; }
  function applyTheme(theme, persist) {
    doc.documentElement.setAttribute('data-theme', theme);
    if (persist) { try { global.localStorage.setItem('airs.theme', theme); } catch (e) { /* storage blocked: theme still applies for this page */ } }
    var meta = doc.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'light' ? '#faf8fd' : '#09060f');
    var btn = $('#theme-toggle');
    if (btn) {
      var next = theme === 'light' ? 'dark' : 'light';
      btn.setAttribute('aria-label', 'Switch to ' + next + ' mode');
      btn.setAttribute('title', 'Switch to ' + next + ' mode');
      btn.firstElementChild.textContent = theme === 'light' ? '☾' : '☀';
    }
    doc.dispatchEvent(new CustomEvent('theme:changed', { detail: theme }));
  }

  /* ------------------------------------------------------------------ *
   * Init
   * ------------------------------------------------------------------ */
  function init() {
    applyTheme(currentTheme(), false);
    var tbtn = $('#theme-toggle');
    if (tbtn) tbtn.addEventListener('click', function () { applyTheme(currentTheme() === 'light' ? 'dark' : 'light', true); });
    renderUserChip();
    renderTray();
    verifyUser().then(function () { return loadSaved(); }).then(refreshToolButtons);
    doc.addEventListener('user:changed', function () { loadSaved().then(refreshToolButtons); });
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', init); else init();

  global.App = {
    $: $, $$: $$, esc: esc, safeUrl: safeUrl, getStore: getStore, setStore: setStore,
    num: num, fmtScore: fmtScore, fmtRating: fmtRating, fmtInt: fmtInt, fmtDate: fmtDate, fmtDay: fmtDay, pct: pct, pretty: pretty, splitList: splitList, csv: csv, debounce: debounce, errMsg: errMsg,
    toast: toast, openModal: openModal, skeletons: skeletons, stateHtml: stateHtml, errorState: errorState, setBusy: setBusy,
    getUser: getUser, setUser: setUser, requireUser: requireUser, profileModal: profileModal,
    loadSaved: loadSaved, isSaved: isSaved, toggleSave: toggleSave, refreshToolButtons: refreshToolButtons,
    compare: { get: cmpGet, set: function (list) { cmpSet((list || []).slice(0, CMP_MAX)); }, has: cmpHas, toggle: cmpToggle, remove: cmpRemove, clear: cmpClear, max: CMP_MAX },
    toolCard: toolCard, recCard: recCard, openTool: openTool, pricingBadge: pricingBadge
  };
})(window);
