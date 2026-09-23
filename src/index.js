import { HttpError, LOGIN_COOKIE, SESSION_COOKIE, settings, cookie, setCookie, sameOrigin, requireUser, signLocal, verifyLocal, verifyTelegram } from './auth.js';
import { LINKS, unavailableSystems, observedSystems } from './catalog.js';
import { watchtower } from './watchtower.js';

const VERSION = '0.3.0';
const PUBLIC_ASSETS = new Set(['/', '/index.html', '/app.js', '/watchtower-panel.js', '/telegram-login.js', '/style.css', '/favicon.svg']);
const CSP = "default-src 'none'; script-src 'self' https://oauth.telegram.org; style-src 'self'; img-src 'self' data:; connect-src 'self' https://oauth.telegram.org; frame-src https://oauth.telegram.org; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'";

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', ...headers } });
}

async function readJson(request) {
  if (!request.headers.get('Content-Type')?.toLowerCase().startsWith('application/json')) throw new HttpError(415, 'json_required');
  if (!request.body) throw new HttpError(400, 'invalid_request');
  const reader = request.body.getReader(); const chunks = []; let length = 0;
  try {
    while (true) {
      const { done, value } = await reader.read(); if (done) break;
      length += value.length;
      if (length > 16000) { await reader.cancel(); throw new HttpError(413, 'request_too_large'); }
      chunks.push(value);
    }
    const bytes = new Uint8Array(length); let offset = 0;
    for (const part of chunks) { bytes.set(part, offset); offset += part.length; }
    return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes));
  } catch (error) { if (error instanceof HttpError) throw error; throw new HttpError(400, 'invalid_request'); }
}

async function route(request, env, verifyIdentity, bridgeTransport) {
  const url = new URL(request.url); const path = url.pathname; const config = settings(env);
  if (path === '/api/health' && request.method === 'GET') return json({ app: 'bmes-controls', version: VERSION, status: 'serving', deviceHealth: 'not_reported' });
  if (path === '/api/config' && request.method === 'GET') return json({ version: VERSION, signInAvailable: Boolean(config && config.origin === url.origin), clientId: config?.clientId || null });
  if (path === '/api/auth/challenge' && request.method === 'POST') {
    if (!config) throw new HttpError(503, 'sign_in_unavailable');
    sameOrigin(request, config);
    const nonce = crypto.randomUUID();
    const token = await signLocal(config, 'bmes-login', { nonce }, 300);
    return json({ nonce, clientId: config.clientId }, 200, { 'Set-Cookie': setCookie(LOGIN_COOKIE, token, 300) });
  }
  if (path === '/api/auth/telegram' && request.method === 'POST') {
    if (!config) throw new HttpError(503, 'sign_in_unavailable');
    sameOrigin(request, config);
    const login = await verifyLocal(config, 'bmes-login', cookie(request, LOGIN_COOKIE));
    const body = await readJson(request);
    const user = await verifyIdentity(body?.idToken, config, login.nonce);
    const session = await signLocal(config, 'bmes-session', { sub: user.id }, 1800);
    const response = json({ role: user.role });
    response.headers.append('Set-Cookie', setCookie(SESSION_COOKIE, session, 1800));
    response.headers.append('Set-Cookie', setCookie(LOGIN_COOKIE, '', 0));
    return response;
  }
  if (path === '/api/auth/logout' && request.method === 'POST') {
    if (!config) throw new HttpError(503, 'sign_in_unavailable');
    sameOrigin(request, config);
    const response = json({ signedOut: true });
    response.headers.append('Set-Cookie', setCookie(SESSION_COOKIE, '', 0));
    response.headers.append('Set-Cookie', setCookie(LOGIN_COOKIE, '', 0));
    return response;
  }
  if (path.startsWith('/api/')) {
    const user = await requireUser(request, config);
    if (path === '/api/watchtower' && request.method === 'GET') return json(await watchtower(env, user, { command: 'describe' }, bridgeTransport));
    if (path === '/api/watchtower/actions' && request.method === 'POST') {
      sameOrigin(request, config);
      return json(await watchtower(env, user, await readJson(request), bridgeTransport));
    }
    if (path === '/api/systems' && request.method === 'GET') {
      let systems = unavailableSystems(user);
      let backend = { state: 'not_connected', message: 'Watchtower has not supplied a verified report. Recording and overnight alerts remain unverified.' };
      try {
        const report = await watchtower(env, user, { command: 'overview' }, bridgeTransport);
        systems = observedSystems(user, report);
        backend = { state: 'connected', observedAt: report.observedAt, message: 'Watchtower supplied these recorded states. Check each report for current evidence; overnight alerts remain unverified.' };
      } catch (error) {
        if (error instanceof HttpError && error.status === 403) throw error;
      }
      return json({ version: VERSION, role: user.role, systems, links: LINKS, backend });
    }
    // No current role, including administrator, can invoke unfinished controls.
    if (request.method !== 'GET') throw new HttpError(403, 'action_not_available');
    throw new HttpError(404, 'not_found');
  }
  if (path === '/setup-guide.pdf') {
    await requireUser(request, config);
    if (!['GET', 'HEAD'].includes(request.method)) throw new HttpError(405, 'method_not_allowed');
    return env.ASSETS.fetch(request);
  }
  // System pages share the public sign-in shell. Every report and command
  // still requires the existing server session, role and system checks.
  if (/^\/systems\/(argus|sentry|ranger)\/?$/.test(path) && ['GET', 'HEAD'].includes(request.method)) {
    return env.ASSETS.fetch(new Request(new URL('/', url), request));
  }
  if (PUBLIC_ASSETS.has(path) && ['GET', 'HEAD'].includes(request.method)) return env.ASSETS.fetch(request);
  throw new HttpError(404, 'not_found');
}

// Tests can exercise the full HTTP exchange with locally signed identities.
// The production export always uses Telegram's fixed JWKS verifier; no binding
// or client request can override that verifier.
export function createApp(verifyIdentity = verifyTelegram, bridgeTransport) { return {
  async fetch(request, env) {
    let response;
    try { response = await route(request, env, verifyIdentity, bridgeTransport); }
    catch (error) {
      const data = { error: error instanceof HttpError ? error.code : 'request_failed' };
      if (error instanceof HttpError && /^TG_[A-Z_]{1,32}$/.test(error.diagnostic || '')) data.diagnostic = error.diagnostic;
      response = json(data, error instanceof HttpError ? error.status : 500);
    }
    const result = new Response(response.body, response);
    result.headers.set('Cache-Control', 'no-store');
    result.headers.set('Content-Security-Policy', CSP);
    result.headers.set('X-Content-Type-Options', 'nosniff');
    result.headers.set('Referrer-Policy', 'no-referrer');
    result.headers.set('X-Frame-Options', 'DENY');
    result.headers.set('Cross-Origin-Opener-Policy', 'same-origin-allow-popups');
    result.headers.set('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
    result.headers.set('Strict-Transport-Security', 'max-age=31536000');
    return result;
  }
}; }

export default createApp();
