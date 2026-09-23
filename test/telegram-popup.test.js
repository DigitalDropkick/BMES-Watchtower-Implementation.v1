import test from 'node:test';
import assert from 'node:assert/strict';
import { createTelegramLogin } from '../public/telegram-login.js';

function fixture() {
  const listeners = new Set(); const timers = new Set(); const popups = [];
  const browser = {
    location: { href: 'https://control.example.test/?private=never-in-redirect' },
    open(url) { const popup = { url, closed: false, close() { this.closed = true; }, focus() {} }; popups.push(popup); return popup; },
    addEventListener(_name, handler) { listeners.add(handler); }, removeEventListener(_name, handler) { listeners.delete(handler); },
    setInterval(callback) { timers.add(callback); return callback; }, clearInterval(callback) { timers.delete(callback); }
  };
  return { browser, popups, listeners, timers, deliver(event) { for (const listener of [...listeners]) listener(event); } };
}

test('Telegram popup supplies explicit origin, nonce and profile-only scope without private URL data', () => {
  const f = fixture(); const login = createTelegramLogin(f.browser);
  login.auth({ client_id: 123456, nonce: 'server-challenge' }, () => {});
  const url = new URL(f.popups[0].url);
  assert.equal(url.origin, 'https://oauth.telegram.org'); assert.equal(url.pathname, '/auth');
  assert.equal(url.searchParams.get('origin'), 'https://control.example.test');
  assert.equal(url.searchParams.get('redirect_uri'), 'https://control.example.test/');
  assert.equal(url.searchParams.get('response_type'), 'post_message');
  assert.equal(url.searchParams.get('scope'), 'openid profile'); assert.equal(url.searchParams.get('nonce'), 'server-challenge');
  assert.ok(!url.href.includes('private')); login.close(); assert.equal(f.timers.size, 0);
});

test('Only the exact Telegram popup can return an identity; result is single-use and cleaned up', () => {
  const f = fixture(); const login = createTelegramLogin(f.browser); const results = [];
  login.auth({ client_id: 123456, nonce: 'challenge' }, value => results.push(value));
  const popup = f.popups[0]; const data = { event: 'auth_result', result: 'must-still-be-server-verified' };
  f.deliver({ origin: 'https://evil.example', source: popup, data });
  f.deliver({ origin: 'https://oauth.telegram.org', source: {}, data });
  f.deliver({ origin: 'https://oauth.telegram.org', source: popup, data: '{invalid json' });
  assert.deepEqual(results, []);
  f.deliver({ origin: 'https://oauth.telegram.org', source: popup, data: JSON.stringify(data) });
  f.deliver({ origin: 'https://oauth.telegram.org', source: popup, data });
  assert.deepEqual(results, [{ id_token: data.result }]);
  assert.equal(popup.closed, true); assert.equal(f.timers.size, 0); assert.equal(f.listeners.size, 0);
});

test('Closed and blocked popups recover; a superseded popup cannot finish a new sign-in', () => {
  const f = fixture(); const login = createTelegramLogin(f.browser); const results = [];
  login.auth({ client_id: 123456, nonce: 'first' }, value => results.push(value));
  const old = f.popups[0];
  login.auth({ client_id: 123456, nonce: 'second' }, value => results.push(value));
  assert.equal(old.closed, true);
  f.deliver({ origin: 'https://oauth.telegram.org', source: old, data: { event: 'auth_result', result: 'stale' } });
  assert.deepEqual(results, []);
  f.popups[1].closed = true; for (const timer of [...f.timers]) timer();
  assert.deepEqual(results, [null]); assert.equal(f.listeners.size, 0);
  f.browser.open = () => null;
  assert.throws(() => login.auth({ client_id: 123456, nonce: 'third' }, () => {}), /blocked/);
});
