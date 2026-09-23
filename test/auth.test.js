import test from 'node:test';
import assert from 'node:assert/strict';
import { generateKeyPair, SignJWT } from 'jose';
import app from '../src/index.js';
import { settings, signLocal, verifyTelegram, authorizedUser, SESSION_COOKIE } from '../src/auth.js';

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
test('public shell works without secrets; all responses avoid caching', async () => {
  const r = await app.fetch(new Request(base), { ASSETS: { fetch: async () => new Response('<html>shell</html>') } });
  assert.equal(r.status, 200); assert.equal(r.headers.get('Cache-Control'), 'no-store'); assert.ok(r.headers.get('Content-Security-Policy').includes("frame-ancestors 'none'"));
  assert.equal((await call('/.dev.vars')).status, 404);
});
