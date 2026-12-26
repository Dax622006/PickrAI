/*!
 * api.js — thin client for the Flask JSON API (all endpoints live under /api).
 *
 * Response contract handled here
 * ------------------------------
 * The backend (backend/utils/responses.py) returns one of:
 *   root-level : { success: true, tools: [...], count: 30 }
 *   nested     : { success: true, data: { ... } }          (e.g. GET /api/history/<id>)
 *   error      : { success: false, error: { code, message, details? } }
 *
 * normalize() makes every successful body readable BOTH ways:
 *   res.tools            (root-level field)          -> works for root-level responses
 *   res.data.tools       (nested field)              -> works for root-level AND nested responses
 *   res.items            (field inside nested data)  -> promoted to the root when not already taken
 * Nothing is removed from the original body, so existing callers keep working.
 */
(function (global) {
  'use strict';

  var BASE = '/api';
  var DEFAULT_TIMEOUT = 30000;

  /** Error type thrown for every failed request (HTTP, network, timeout, bad JSON, success:false). */
  function ApiError(message, opts) {
    opts = opts || {};
    var err = new Error(message || 'Request failed');
    err.name = 'ApiError';
    err.status = opts.status || 0;
    err.code = opts.code || 'ERROR';
    err.details = opts.details == null ? null : opts.details;
    err.isNetwork = !!opts.isNetwork;
    err.isTimeout = !!opts.isTimeout;
    return err;
  }

  function isPlainObject(v) {
    return v !== null && typeof v === 'object' && !Array.isArray(v);
  }

  /**
   * Make root-level and nested payloads interchangeable (see header comment).
   * Pure function: returns a new object, never mutates `body`.
   */
  function normalize(body) {
    if (!isPlainObject(body)) {
      // Bare array / primitive: expose it as `data` so res.data is always defined.
      return { success: true, data: body };
    }
    var out = {};
    var k;
    for (k in body) { if (Object.prototype.hasOwnProperty.call(body, k)) out[k] = body[k]; }

    var nested = body.data;
    if (isPlainObject(nested)) {
      // nested -> also readable from the root (never overwrite an existing root field)
      for (k in nested) {
        if (Object.prototype.hasOwnProperty.call(nested, k) && !(k in out)) out[k] = nested[k];
      }
    } else if (nested === undefined) {
      // root-level -> also readable as res.data.<field>
      var alias = {};
      for (k in body) {
        if (Object.prototype.hasOwnProperty.call(body, k) && k !== 'success' && k !== 'error') alias[k] = body[k];
      }
      out.data = alias;
    }
    return out;
  }

  function buildQuery(params) {
    if (!params) return '';
    var parts = [];
    Object.keys(params).forEach(function (key) {
      var val = params[key];
      if (val === undefined || val === null || val === '') return;
      parts.push(encodeURIComponent(key) + '=' + encodeURIComponent(val));
    });
    return parts.length ? '?' + parts.join('&') : '';
  }

  function errorFromBody(body, status) {
    var e = body && body.error;
    if (isPlainObject(e)) return ApiError(e.message || 'Request failed', { status: status, code: e.code, details: e.details });
    if (typeof e === 'string') return ApiError(e, { status: status });
    if (body && typeof body.message === 'string') return ApiError(body.message, { status: status });
    return null;
  }

  var STATUS_TEXT = {
    400: 'The request was not valid.',
    401: 'You need to sign in to do that.',
    403: 'You do not have permission to do that.',
    404: 'The requested resource was not found.',
    405: 'That action is not supported by the server.',
    409: 'That conflicts with existing data.',
    413: 'The request was too large.',
    422: 'The submitted data could not be processed.',
    429: 'Too many requests. Please slow down and try again.',
    500: 'The server hit an unexpected error.',
    502: 'The server is temporarily unavailable.',
    503: 'The server is temporarily unavailable.'
  };

  /**
   * Core request helper.
   * @returns {Promise<object>} normalized success body (see normalize()).
   * @throws {ApiError}
   */
  function request(method, path, opts) {
    opts = opts || {};
    var url = BASE + path + buildQuery(opts.params);
    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var timeoutMs = opts.timeout || DEFAULT_TIMEOUT;
    var timedOut = false;
    var timer = controller ? setTimeout(function () { timedOut = true; controller.abort(); }, timeoutMs) : null;

    var init = { method: method, headers: { Accept: 'application/json' }, credentials: 'same-origin' };
    if (controller) init.signal = controller.signal;
    if (opts.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(opts.body);
    }

    return fetch(url, init).then(function (resp) {
      return resp.text().then(function (text) {
        var body = null;
        var parsed = false;
        if (text) {
          try { body = JSON.parse(text); parsed = true; } catch (e) { parsed = false; }
        }

        if (!resp.ok) {
          throw errorFromBody(body, resp.status) ||
            ApiError(STATUS_TEXT[resp.status] || ('Request failed (HTTP ' + resp.status + ').'), { status: resp.status });
        }
        if (!parsed) {
          throw ApiError('The server returned an unexpected (non-JSON) response.', { status: resp.status, code: 'BAD_RESPONSE' });
        }
        if (isPlainObject(body) && body.success === false) {
          throw errorFromBody(body, resp.status) || ApiError('The server reported a failure.', { status: resp.status });
        }
        return normalize(body);
      });
    }, function (err) {
      if (err && err.name === 'ApiError') throw err;
      if (timedOut) throw ApiError('The request timed out. Please try again.', { isTimeout: true, code: 'TIMEOUT' });
      throw ApiError('Could not reach the server. Check your connection and try again.', { isNetwork: true, code: 'NETWORK' });
    }).then(function (res) {
      if (timer) clearTimeout(timer);
      return res;
    }, function (err) {
      if (timer) clearTimeout(timer);
      throw err;
    });
  }

  /** Always-an-array accessor: tolerates root-level, nested, or missing fields. */
  function list(res, key) {
    if (!res) return [];
    var v = res[key];
    if (Array.isArray(v)) return v;
    if (res.data && Array.isArray(res.data[key])) return res.data[key];
    if (Array.isArray(res.data) && !key) return res.data;
    return [];
  }

  /** Object accessor with the same tolerance as list(). */
  function pick(res, key) {
    if (!res) return null;
    if (isPlainObject(res[key])) return res[key];
    if (res.data && isPlainObject(res.data[key])) return res.data[key];
    return null;
  }

  var API = {
    ApiError: ApiError,
    normalize: normalize,
    request: request,
    list: list,
    pick: pick,

    health: function () { return request('GET', '/health'); },

    // --- recommendations -------------------------------------------------
    /** body: { task, top_k, filters:{free_only,difficulty,pricing,category,platform}, user_id } */
    recommend: function (body) { return request('POST', '/recommend', { body: body, timeout: 60000 }); },
    history: function (params) { return request('GET', '/history', { params: params }); },
    session: function (id) { return request('GET', '/history/' + encodeURIComponent(id)); },

    // --- tools -----------------------------------------------------------
    /** params: category, subcategory, pricing, difficulty, platform, capability, search, limit, offset */
    tools: function (params) { return request('GET', '/tools', { params: params }); },
    searchTools: function (q) { return request('GET', '/tools/search', { params: { q: q } }); },
    tool: function (id) { return request('GET', '/tools/' + encodeURIComponent(id)); },
    alternatives: function (id, limit) { return request('GET', '/tools/' + encodeURIComponent(id) + '/alternatives', { params: { limit: limit } }); },
    toolFeedback: function (id) { return request('GET', '/tools/' + encodeURIComponent(id) + '/feedback'); },
    /** The backend parameter is `ids` (comma-separated), NOT `tools` / `tool_ids`. */
    compare: function (ids) { return request('GET', '/compare', { params: { ids: [].concat(ids).join(',') } }); },

    // --- users / bookmarks / feedback / analytics -------------------------
    register: function (username, password, email) { return request('POST', '/users/register', { body: { username: username, password: password, email: email } }); },
    login: function (username, password, email) { return request('POST', '/users/login', { body: { username: username, password: password, email: email } }); },
    verifyCode: function (pendingId, code) { return request('POST', '/users/verify', { body: { pending_id: pendingId, code: code } }); },
    resendCode: function (pendingId) { return request('POST', '/users/resend', { body: { pending_id: pendingId } }); },
    logout: function () { return request('POST', '/users/logout', { body: {} }); },
    me: function () { return request('GET', '/users/me'); },
    user: function (id) { return request('GET', '/users/' + encodeURIComponent(id)); },
    saved: function (userId) { return request('GET', '/saved-tools', { params: { user_id: userId } }); },
    saveTool: function (userId, toolId) { return request('POST', '/saved-tools', { body: { user_id: userId, tool_id: toolId } }); },
    removeSaved: function (userId, toolId) { return request('DELETE', '/saved-tools/' + encodeURIComponent(toolId), { params: { user_id: userId } }); },
    submitFeedback: function (body) { return request('POST', '/feedback', { body: body }); },
    analytics: function () { return request('GET', '/analytics'); }
  };

  global.API = API;
})(window);
