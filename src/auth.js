import { createRemoteJWKSet, jwtVerify, SignJWT } from 'jose';

const telegramKeys = createRemoteJWKSet(new URL('https://oauth.telegram.org/.well-known/jwks.json'), { timeoutDuration: 5000 });
const encoder = new TextEncoder();
export const SESSION_COOKIE = '__Host-bmes_session';
export const LOGIN_COOKIE = '__Host-bmes_login';
export const SYSTEM_IDS = ['argus', 'sentry', 'ranger'];
const ROLES = ['admin', 'station', 'viewer'];

export class HttpError extends Error {
  constructor(status, code, diagnostic) { super(code); this.status = status; this.code = code; this.diagnostic = diagnostic; }
}

function telegramDiagnostic(error) {
  if (error instanceof HttpError && error.diagnostic) return error.diagnostic;
  if (error?.code === 'ERR_JWT_CLAIM_VALIDATION_FAILED') {
    const claim = ['iss', 'aud', 'exp', 'iat', 'sub', 'id', 'nonce'].includes(error.claim) ? error.claim.toUpperCase() : 'CLAIM';
    return `TG_${error.reason === 'missing' ? 'MISSING' : 'INVALID'}_${claim}`;
  }
  return ({ ERR_JOSE_ALG_NOT_ALLOWED: 'TG_ALGORITHM', ERR_JWS_SIGNATURE_VERIFICATION_FAILED: 'TG_SIGNATURE',
    ERR_JWKS_NO_MATCHING_KEY: 'TG_KEY_NOT_FOUND', ERR_JWKS_TIMEOUT: 'TG_KEYS_TIMEOUT', ERR_JWKS_INVALID: 'TG_KEYS_INVALID',
    ERR_JWT_EXPIRED: 'TG_EXPIRED', ERR_JWS_INVALID: 'TG_TOKEN_FORMAT', ERR_JWT_INVALID: 'TG_TOKEN_FORMAT' })[error?.code] || 'TG_VERIFICATION_FAILED';
}

export function settings(env) {
  let origin;
  try {
    const url = new URL(env.APP_ORIGIN);
    if (url.protocol !== 'https:' || url.username || url.password || url.origin !== env.APP_ORIGIN) return null;
    origin = url.origin;
  } catch { return null; }
  if (!/^[1-9][0-9]{4,15}$/.test(env.TELEGRAM_CLIENT_ID || '') || encoder.encode(env.SESSION_SECRET || '').length < 32) return null;
  let users;
  try { users = JSON.parse(env.AUTHORIZED_USERS_JSON); } catch { return null; }
  if (!users || Array.isArray(users) || typeof users !== 'object' || Object.keys(users).length === 0) return null;
  for (const [id, user] of Object.entries(users)) {
    if (!/^[1-9][0-9]{0,15}$/.test(id) || !user || user.tenant !== 'bmes' || !ROLES.includes(user.role) ||
      typeof user.enabled !== 'boolean' || !Array.isArray(user.systems) || !user.systems.length ||
      user.systems.some(id => !SYSTEM_IDS.includes(id)) || new Set(user.systems).size !== user.systems.length) return null;
  }
  return { origin, users, key: encoder.encode(env.SESSION_SECRET), clientId: env.TELEGRAM_CLIENT_ID };
}

export function cookie(request, name) {
  const entries = (request.headers.get('Cookie') || '').split(';').map(s => s.trim()).filter(s => s.startsWith(name + '='));
  return entries.length === 1 ? entries[0].slice(name.length + 1) : null;
}

export function setCookie(name, value, maxAge) {
  return `${name}=${value}; Path=/; Max-Age=${maxAge}; HttpOnly; Secure; SameSite=Lax`;
}

export function sameOrigin(request, config) {
  if (new URL(request.url).origin !== config.origin || request.headers.get('Origin') !== config.origin) throw new HttpError(403, 'origin_denied');
}

export function authorizedUser(config, id) {
  const user = Object.hasOwn(config.users, id) ? config.users[id] : null;
  if (!user || user.enabled !== true) throw new HttpError(403, 'not_authorized');
  return { id, tenant: 'bmes', role: user.role, systems: [...user.systems] };
}

export async function signLocal(config, type, claims, seconds) {
  return new SignJWT(claims).setProtectedHeader({ alg: 'HS256', typ: type }).setIssuer('bmes-controls')
    .setAudience(config.origin).setIssuedAt().setExpirationTime(Math.floor(Date.now() / 1000) + seconds).sign(config.key);
}

export async function verifyLocal(config, type, token) {
  if (!token || token.length > 8192) throw new HttpError(401, 'sign_in_required');
  try {
    const { payload } = await jwtVerify(token, config.key, { algorithms: ['HS256'], typ: type, issuer: 'bmes-controls', audience: config.origin, requiredClaims: ['exp', 'iat'] });
    return payload;
  } catch { throw new HttpError(401, 'sign_in_required'); }
}

export async function requireUser(request, config) {
  if (!config) throw new HttpError(503, 'sign_in_unavailable');
  if (new URL(request.url).origin !== config.origin) throw new HttpError(403, 'origin_denied');
  const payload = await verifyLocal(config, 'bmes-session', cookie(request, SESSION_COOKIE));
  if (typeof payload.sub !== 'string') throw new HttpError(401, 'sign_in_required');
  return authorizedUser(config, payload.sub);
}

// The resolver argument exists for isolated cryptographic tests. No request or
// environment variable can replace the production Telegram JWKS endpoint.
export async function verifyTelegram(token, config, nonce, keys = telegramKeys) {
  if (typeof token !== 'string' || token.length > 12000) throw new HttpError(401, 'invalid_telegram_identity', 'TG_TOKEN_FORMAT');
  try {
    const { payload } = await jwtVerify(token, keys, {
      algorithms: ['RS256'], issuer: 'https://oauth.telegram.org', audience: config.clientId,
      requiredClaims: ['exp', 'iat', 'sub', 'id', 'nonce'], maxTokenAge: '5 minutes', clockTolerance: 15
    });
    if (payload.nonce !== nonce || !nonce) throw new HttpError(401, 'invalid_telegram_identity', 'TG_NONCE_MISMATCH');
    // Telegram may encode the signed profile ID as a JSON number or decimal
    // string. Normalize only exact positive safe integers, never opaque sub,
    // rounded numbers, whitespace, alternate notation or a displayed username.
    const id = typeof payload.id === 'number' && Number.isSafeInteger(payload.id) && payload.id > 0
      ? String(payload.id) : payload.id;
    if (typeof id !== 'string' || !/^[1-9][0-9]{0,15}$/.test(id) || !Number.isSafeInteger(Number(id)) || String(Number(id)) !== id) {
      throw new HttpError(401, 'invalid_telegram_identity', 'TG_PROFILE_ID');
    }
    return authorizedUser(config, id);
  } catch (error) {
    if (error instanceof HttpError && error.status === 403) throw error;
    throw new HttpError(401, 'invalid_telegram_identity', telegramDiagnostic(error));
  }
}
