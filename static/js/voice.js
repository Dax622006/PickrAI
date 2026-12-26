/*!
 * voice.js — speech-to-text for text fields, using the browser's Web Speech API.
 *
 * Markup: <button type="button" data-voice-for="FIELD_ID">  plus an optional
 *         <element data-voice-status="FIELD_ID"> for the "Listening…" message.
 * Tap to start, tap again (or press Esc) to stop. Words appear in the field as
 * you speak and are inserted at the cursor, so typed text is kept.
 *
 * Supported in Chrome, Edge and Safari; needs https or localhost. The browser
 * may send audio to its own speech service to transcribe it.
 */
(function () {
  'use strict';

  var Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  var active = null; // the one running session, if any

  var ERRORS = {
    'not-allowed': 'Microphone access is blocked. Allow it from the address bar, then try again.',
    'service-not-allowed': 'Voice input is turned off in this browser or device settings.',
    'audio-capture': 'No microphone was found.',
    'network': 'The browser could not reach its speech service. Check your connection, or try Chrome or Edge.',
    'no-speech': 'No speech was heard. Tap the mic and try again.',
    'language-not-supported': 'This voice input language is not supported by your browser.'
  };

  function notify(type, message) {
    if (window.App && window.App.toast) window.App.toast(type, message);
  }

  // The recommender works on English text, so fall back to English for other locales.
  function language() {
    var l = navigator.language || '';
    return /^en/i.test(l) ? l : 'en-IN';
  }

  function paint(s, on) {
    s.button.classList.toggle('listening', on);
    s.button.setAttribute('aria-pressed', on ? 'true' : 'false');
    s.button.setAttribute('aria-label', on ? 'Stop voice input' : 'Start voice input');
    s.button.title = on ? 'Stop voice input' : 'Voice input';
    if (s.status) s.status.textContent = on ? 'Listening… speak now. Tap the mic again to stop.' : '';
  }

  /** Stop and ignore anything that arrives afterwards; the field keeps its current text. */
  function cancel() {
    if (!active) return;
    var s = active;
    active = null;
    paint(s, false);
    try { s.rec.abort(); } catch (e) { /* already stopped */ }
  }

  /** Stop listening but still accept the last words being transcribed. */
  function finish() {
    if (!active) return;
    paint(active, false);
    try { active.rec.stop(); } catch (e) { cancel(); }
  }

  function start(button, field) {
    cancel();

    var from = typeof field.selectionStart === 'number' ? field.selectionStart : field.value.length;
    var to = typeof field.selectionEnd === 'number' ? field.selectionEnd : from;
    var before = field.value.slice(0, from), after = field.value.slice(to);
    var limit = field.maxLength > 0 ? field.maxLength : Number(field.getAttribute('data-voice-max')) || Infinity;

    var rec = new Recognition();
    rec.lang = language();
    rec.interimResults = true;
    // Chrome on Android repeats earlier words in continuous mode.
    rec.continuous = !/Android/i.test(navigator.userAgent);

    var s = {
      rec: rec, button: button, field: field,
      status: document.querySelector('[data-voice-status="' + field.id + '"]')
    };

    rec.onresult = function (e) {
      if (active !== s) return;
      var said = '';
      for (var i = 0; i < e.results.length; i++) said += ' ' + e.results[i][0].transcript;
      said = said.replace(/\s+/g, ' ').trim();
      if (!said) return;

      var lead = before && !/\s$/.test(before) ? ' ' : '';
      var tail = after && !/^\s/.test(after) ? ' ' : '';
      var room = limit - before.length - after.length - lead.length - tail.length;
      var full = said.length >= room;
      if (full) said = said.slice(0, Math.max(0, room));

      field.value = before + lead + said + tail + after;
      var caret = before.length + lead.length + said.length;
      field.setSelectionRange(caret, caret);
      field.scrollTop = field.scrollHeight;
      field.dispatchEvent(new Event('input', { bubbles: true })); // updates counter / clears errors

      if (full) { notify('info', 'Character limit reached.'); cancel(); }
    };
    rec.onerror = function (e) {
      if (active !== s || e.error === 'aborted') return;
      notify('error', ERRORS[e.error] || 'Voice input stopped unexpectedly.');
    };
    rec.onend = function () {
      if (active !== s) return;
      active = null;
      paint(s, false);
    };

    active = s;
    paint(s, true);
    field.focus();
    try { rec.start(); } catch (e) { cancel(); notify('error', 'Voice input could not be started.'); }
  }

  document.addEventListener('click', function (e) {
    var button = e.target.closest('[data-voice-for]');
    if (!button) return;
    var field = document.getElementById(button.getAttribute('data-voice-for'));
    if (!field) return;
    if (!Recognition) { notify('info', 'Voice input is not supported in this browser. Try Chrome, Edge or Safari.'); return; }
    if (active && active.button === button) {
      if (button.classList.contains('listening')) finish(); else cancel();
      return;
    }
    start(button, field);
  });

  // Typing, submitting, resetting, picking an example or leaving the tab ends the session.
  document.addEventListener('input', function (e) { if (active && e.isTrusted && e.target === active.field) cancel(); });
  document.addEventListener('submit', cancel, true);
  document.addEventListener('reset', cancel, true);
  document.addEventListener('click', function (e) { if (e.target.closest('[data-example]')) cancel(); }, true);
  document.addEventListener('keydown', function (e) {
    if (!active) return;
    if (e.key === 'Escape') { e.preventDefault(); cancel(); }
  });
  document.addEventListener('visibilitychange', function () { if (document.hidden) cancel(); });
})();
