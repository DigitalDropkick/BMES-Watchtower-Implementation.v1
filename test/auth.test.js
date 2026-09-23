import test from 'node:test';
import assert from 'node:assert/strict';
import { generateKeyPair, SignJWT } from 'jose';
import app, { createApp } from '../src/index.js';
import { settings, signLocal, verifyTelegram, authorizedUser, SESSION_COOKIE, LOGIN_COOKIE } from '../src/auth.js';

const base = 'https://controls.example.test';
const roster = { '101': { tenant: 'bmes', role: 'viewer', enabled: true, systems: ['sentry'] }, '102': { tenant: 'bmes', role: 'station', enabled: true, systems: ['argus', 'sentry', 'ranger'] } };
function env(overrides = {}) { return { APP_ORIGIN: base, TELEGRAM_CLIENT_ID: '123456', SESSION_SECRET: 'synthetic-test-signing-key-not-production-123456', AUTHORIZED_USERS_JSON: JSON.stringify(roster), ASSETS: { fetch: async () => new Response('asset') }, ...overrides }; }
const pair = await generateKeyPair('RS256');
async function identity(claims = {}, opts = {}) {
  return new SignJWT({ id: 101, nonce: 'test-nonce', ...claims }).setProtectedHeader({ alg: 'RS256' }).setSubject('opaque-oidc-subject')
    .setIssuer(opts.issuer || 'https://oauth.telegram.org').setAudience(opts.audience || '123456').setIssuedAt(opts.iat || Math.floor(Date.now() / 1000)).setExpirationTime(opts.exp || '5m').sign(pair.privateKey);
}
async function session(config, id) { return signLocal(config, 'bmes-session', { sub: id }, 1800); }
async function call(path, options = {}, config = env()) { return app.fetch(new Request(base + path, options), config); }

test('Telegram signed identity is verified and scoped by server roster, not token role', async () => {
  const user = await verifyTelegram(await identity({ role: 'admin', systems: ['argus'] }), settings(env()), 'test-nonce', pair.publicKey);
  assert.equal(user.role, 'viewer'); assert.deepEqual(user.systems, ['sentry']);
});
test('unknown or disabled Telegram user is denied', async () => {
  await assert.rejects(verifyTelegram(await identity({ id: 999 }), settings(env()), 'test-nonce', pair.publicKey), { status: 403 });
  assert.throws(() => authorizedUser(settings(env({ AUTHORIZED_USERS_JSON: JSON.stringify({ '101': { ...roster['101'], enabled: false } }) })), '101'), { status: 403 });
});
test('wrong audience, issuer, nonce, stale and future identity are rejected', async () => {
  for (const options of [{ audience: 'other-client' }, { issuer: 'https://fake.example' }, { iat: Math.floor(Date.now() / 1000) - 400 }, { iat: Math.floor(Date.now() / 1000) + 120 }, { exp: Math.floor(Date.now() / 1000) - 60 }]) {
    await assert.rejects(verifyTelegram(await identity({}, options), settings(env()), 'test-nonce', pair.publicKey), { status: 401 });
  }
  await assert.rejects(verifyTelegram(await identity(), settings(env()), 'other-nonce', pair.publicKey), { status: 401 });
});
test('forged or client supplied identity is not accepted', async () => {
  await assert.rejects(verifyTelegram({ id: 101 }, settings(env()), 'test-nonce', pair.publicKey), { status: 401 });
  const fake = await generateKeyPair('RS256');
  await assert.rejects(verifyTelegram(await identity(), settings(env()), 'test-nonce', fake.publicKey), { status: 401 });
});
test('login diagnostics identify rejected checks without exposing identity, tokens or granting access', async () => {
  const worker = createApp((token, config, nonce) => verifyTelegram(token, config, nonce, pair.publicKey));
  const e = env();
  for (const [claims, diagnostic] of [[{ id: undefined }, 'TG_MISSING_ID'], [{ nonce: undefined }, 'TG_MISSING_NONCE'], [{ nonce: 'different-challenge' }, 'TG_NONCE_MISMATCH'], [{ id: '00101' }, 'TG_PROFILE_ID']]) {
    const challenge = await worker.fetch(new Request(base + '/api/auth/challenge', { method: 'POST', headers: { Origin: base } }), e);
    const { nonce } = await challenge.json();
    const token = await identity({ nonce, name: 'Private synthetic profile', ...claims });
    const response = await worker.fetch(new Request(base + '/api/auth/telegram', { method: 'POST', headers: { Origin: base, Cookie: challenge.headers.get('Set-Cookie').split(';')[0], 'Content-Type': 'application/json' }, body: JSON.stringify({ idToken: token }) }), e);
    assert.equal(response.status, 401); assert.equal(response.headers.get('Set-Cookie'), null);
    assert.deepEqual(await response.json(), { error: 'invalid_telegram_identity', diagnostic });
  }
  await assert.rejects(verifyTelegram(await identity(), settings(e), 'test-nonce', async () => { throw new Error('Private internal provider detail'); }), { status: 401, diagnostic: 'TG_VERIFICATION_FAILED' });
});
test('signed decimal-string Telegram ID preserves roster scope and rejects ambiguous or unsafe identifiers', async () => {
  const config = settings(env());
  const user = await verifyTelegram(await identity({ id: '101', role: 'admin', sub: 'opaque-subject' }), config, 'test-nonce', pair.publicKey);
  assert.equal(user.id, '101'); assert.equal(user.role, 'viewer'); assert.deepEqual(user.systems, ['sentry']);
  for (const id of ['', '0', '-101', '00101', '101.0', '1.01e2', ' 101', '101\n', '9007199254740992', true, [], {}, 101.5, 0, -1, 9007199254740992]) {
    await assert.rejects(verifyTelegram(await identity({ id }), config, 'test-nonce', pair.publicKey), { status: 401, diagnostic: 'TG_PROFILE_ID' });
  }
  await assert.rejects(verifyTelegram(await identity({ id: '999' }), config, 'test-nonce', pair.publicKey), { status: 403 });
  const revoked = settings(env({ AUTHORIZED_USERS_JSON: JSON.stringify({ '101': { ...roster['101'], enabled: false } }) }));
  await assert.rejects(verifyTelegram(await identity({ id: '101' }), revoked, 'test-nonce', pair.publicKey), { status: 403 });
});
test('missing or malformed configuration fails closed', async () => {
  for (const overrides of [{ SESSION_SECRET: '' }, { AUTHORIZED_USERS_JSON: '{}' }, { AUTHORIZED_USERS_JSON: '{' }, { APP_ORIGIN: 'http://unsafe.example' }, { APP_ORIGIN: base + '/' }, { AUTHORIZED_USERS_JSON: JSON.stringify({ '101': { ...roster['101'], tenant: 'other-client' } }) }]) {
    const e = env(overrides); assert.equal(settings(e), null);
    const response = await call('/api/systems', {}, e); assert.equal(response.status, 503); assert.equal((await response.json()).error, 'sign_in_unavailable');
  }
});
test('unauthorized API requests and protected guide are rejected on server', async () => {
  for (const path of ['/api/systems', '/api/admin', '/setup-guide.pdf']) assert.equal((await call(path)).status, 401);
  assert.equal((await call('/api/systems', { headers: { Authorization: 'Bearer pretend', 'X-User-Id': '101', 'X-Role': 'admin' } })).status, 401);
});
test('session is scoped, no full roster is exposed and no live health is invented', async () => {
  const e = env(); const token = await session(settings(e), '101');
  const r = await call('/api/systems', { headers: { Cookie: `${SESSION_COOKIE}=${token}` } }, e);
  assert.equal(r.status, 200); const data = await r.json();
  assert.deepEqual(data.systems.map(s => s.id), ['sentry']); assert.equal(data.systems[0].status.state, 'not_verified');
  assert.equal(data.systems[0].status.observedAt, null); assert.equal(data.backend.state, 'not_connected');
  assert.equal(JSON.stringify(data).includes('SESSION_SECRET'), false); assert.equal(JSON.stringify(data).includes('102'), false);
});
test('roster revocation takes effect even with a still-valid signed session', async () => {
  const token = await session(settings(env()), '101'); const e = env({ AUTHORIZED_USERS_JSON: JSON.stringify({ '101': { ...roster['101'], enabled: false } }) });
  assert.equal((await call('/api/systems', { headers: { Cookie: `${SESSION_COOKIE}=${token}` } }, e)).status, 403);
});
test('station cannot execute or approve unsupported actions; admin has no bypass', async () => {
  for (const role of ['station', 'admin']) {
    const e = env({ AUTHORIZED_USERS_JSON: JSON.stringify({ '102': { ...roster['102'], role } }) }); const token = await session(settings(e), '102');
    for (const path of ['/api/actions/start-sale', '/api/approve', '/api/arm']) assert.equal((await call(path, { method: 'POST', headers: { Cookie: `${SESSION_COOKIE}=${token}`, Origin: base } }, e)).status, 403);
  }
});
test('challenge and logout reject cross-origin requests; cookie has security attributes', async () => {
  for (const path of ['/api/auth/challenge', '/api/auth/logout']) {
    assert.equal((await call(path, { method: 'POST' })).status, 403);
    assert.equal((await call(path, { method: 'POST', headers: { Origin: 'https://other.example' } })).status, 403);
  }
  const response = await call('/api/auth/challenge', { method: 'POST', headers: { Origin: base } });
  assert.equal(response.status, 200); const c = response.headers.get('Set-Cookie');
  for (const flag of ['HttpOnly', 'Secure', 'SameSite=Lax', 'Path=/']) assert.ok(c.includes(flag));
});
test('session tampering, cross-origin reuse and login-cookie confusion are denied', async () => {
  const config = settings(env()); const token = await session(config, '101');
  assert.equal((await call('/api/systems', { headers: { Cookie: `${SESSION_COOKIE}=${token.slice(0, -3)}bad` } })).status, 401);
  const login = await signLocal(config, 'bmes-login', { sub: '101', nonce: 'x' }, 300);
  assert.equal((await call('/api/systems', { headers: { Cookie: `${SESSION_COOKIE}=${login}` } })).status, 401);
  const other = await app.fetch(new Request('https://other.example/api/systems', { headers: { Cookie: `${SESSION_COOKIE}=${token}` } }), env());
  assert.equal(other.status, 403);
});
test('expired and ambiguous duplicate sessions cannot access protected assets', async () => {
  const config = settings(env());
  const expired = await signLocal(config, 'bmes-session', { sub: '101' }, -60);
  assert.equal((await call('/setup-guide.pdf', { headers: { Cookie: `${SESSION_COOKIE}=${expired}` } })).status, 401);
  const valid = await session(config, '101');
  assert.equal((await call('/api/systems', { headers: { Cookie: `${SESSION_COOKIE}=${valid}; ${SESSION_COOKIE}=${valid}` } })).status, 401);
});
test('public shell works without secrets; all responses avoid caching', async () => {
  const r = await app.fetch(new Request(base), { ASSETS: { fetch: async () => new Response('<html>shell</html>') } });
  assert.equal(r.status, 200); assert.equal(r.headers.get('Cache-Control'), 'no-store'); assert.ok(r.headers.get('Content-Security-Policy').includes("frame-ancestors 'none'"));
  assert.equal((await call('/.dev.vars')).status, 404);
});

test('system deep links serve only the sign-in shell and cannot bypass protected APIs', async () => {
  const requested = [];
  const e = env({ ASSETS: { fetch: async request => { requested.push(new URL(request.url).pathname); return new Response('<html>public shell</html>'); } } });
  for (const path of ['/systems/argus', '/systems/sentry', '/systems/ranger/']) {
    const response = await call(path, {}, e);
    assert.equal(response.status, 200); assert.equal(await response.text(), '<html>public shell</html>');
    assert.equal(response.headers.get('Cache-Control'), 'no-store');
  }
  assert.deepEqual(requested, ['/', '/', '/']);
  assert.equal((await call('/systems/not-a-case', {}, e)).status, 404);
  assert.equal((await call('/systems/sentry', { method: 'POST' }, e)).status, 404);
  assert.equal((await call('/api/watchtower/actions', { method: 'POST', headers: { Origin: base, 'Content-Type': 'application/json' }, body: JSON.stringify({ command: 'system_status', system: 'sentry' }) }, e)).status, 401);
});

test('full HTTP login binds Telegram nonce, issues session, and enforces scoped reads', async () => {
  const testApp = createApp((token, config, nonce) => verifyTelegram(token, config, nonce, pair.publicKey));
  const e = env();
  const challenge = await testApp.fetch(new Request(base + '/api/auth/challenge', { method: 'POST', headers: { Origin: base } }), e);
  const { nonce } = await challenge.json(); const loginCookie = challenge.headers.get('Set-Cookie').split(';')[0];
  const post = token => new Request(base + '/api/auth/telegram', { method: 'POST', headers: { Origin: base, Cookie: loginCookie, 'Content-Type': 'application/json' }, body: JSON.stringify({ idToken: token }) });
  const rejected = await testApp.fetch(post(await identity({ nonce: 'different-browser' })), e); assert.equal(rejected.status, 401);
  assert.equal((await testApp.fetch(post(await identity({ nonce, id: 555 })), e)).status, 403);
  const accepted = await testApp.fetch(post(await identity({ nonce, id: '101' })), e); assert.equal(accepted.status, 200);
  const cookies = accepted.headers.getSetCookie(); assert.ok(cookies.some(s => s.startsWith(LOGIN_COOKIE + '=;') && s.includes('Max-Age=0')));
  const sessionCookie = cookies.find(s => s.startsWith(SESSION_COOKIE + '=')).split(';')[0];
  const read = await testApp.fetch(new Request(base + '/api/systems', { headers: { Cookie: sessionCookie } }), e);
  assert.equal(read.status, 200); assert.deepEqual((await read.json()).systems.map(s => s.id), ['sentry']);
});

test('oversized login, absent challenge and malformed JSON are rejected before identity is accepted', async () => {
  const e = env();
  const challenge = await call('/api/auth/challenge', { method: 'POST', headers: { Origin: base } }, e);
  const common = { method: 'POST', headers: { Origin: base, Cookie: challenge.headers.get('Set-Cookie').split(';')[0], 'Content-Type': 'application/json' } };
  assert.equal((await call('/api/auth/telegram', { ...common, body: 'x'.repeat(17000) }, e)).status, 413);
  assert.equal((await call('/api/auth/telegram', { ...common, body: '{' }, e)).status, 400);
  assert.equal((await call('/api/auth/telegram', { method: 'POST', headers: { Origin: base, 'Content-Type': 'application/json' }, body: '{}' }, e)).status, 401);
});
