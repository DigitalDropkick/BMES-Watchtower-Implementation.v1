import { setupControls } from './watchtower-panel.js';
const $ = id => document.getElementById(id);
let loggedIn = false;
let loginOptions;
let sdkPromise;
let challengeExpiresAt = 0;
let loginPending = false;
let popupTimeout;
let sessionRevision = 0;
const names = ['Argus', 'Sentry', 'Ranger'];
const controls = setupControls(api, () => { signedOut(); message('Your access changed or your session expired. Sign in again.'); }, refresh);

function node(tag, text, className) { const el = document.createElement(tag); if (text) el.textContent = text; if (className) el.className = className; return el; }
function message(text) { $('auth-message').textContent = text; }
function render(systems) {
  $('systems').replaceChildren();
  for (const system of systems) {
    const card = node('article', null, 'system-card'); card.setAttribute('aria-label', system.name);
    const top = node('div', null, 'card-head'); top.append(node('span', `CASE ${system.number}`, 'case-number'), node('span', system.name[0], 'case-symbol'));
    const heading = node('h2', system.name);
    card.append(top, heading, node('p', system.site || 'Sign in to access this system', 'site'), node('span', system.status?.label || 'Status not verified', 'pill'));
    const checks = node('dl', null, 'checks');
    for (const [label, result] of [['Recording', system.recording || 'Not verified'], ['Overnight alerts', system.overnight || 'Not verified']]) { const row = node('div'); row.append(node('dt', label), node('dd', result)); checks.append(row); }
    card.append(checks);
    if (system.status?.observedAt) card.append(node('p', `Watchtower report: ${new Date(system.status.observedAt).toLocaleString()}. Recorded state is not proof of camera health.`, 'card-note'));
    let action;
    if (loggedIn && system.chat?.url) { action = node('a', `Open ${system.name} chat ↗`, 'primary card-action'); action.href = system.chat.url; action.target = '_blank'; action.rel = 'noopener noreferrer'; }
    else { action = node('button', loggedIn ? 'Chat link not verified' : 'Sign in to open chat', 'primary card-action'); action.disabled = true; }
    card.append(action, node('p', loggedIn ? system.chat ? 'Opens the verified Telegram bot. This link does not run a system check.' : system.chatReason : 'Use your authorized Telegram account to continue.', 'card-note'));
    if (loggedIn) card.append(node('p', system.controls.reason, 'controls-note'));
    $('systems').append(card);
  }
}
function signedOut() {
  sessionRevision++;
  controls.clear();
  $('connection-title').textContent = 'Live status not connected';
  $('connection-message').textContent = 'Sign in to request an authorized Watchtower report.';
  loggedIn = false; $('signin').hidden = false; $('resources').hidden = true; $('logout').hidden = true; $('refresh').hidden = true; $('role').textContent = '';
  render(names.map((name, i) => ({ name, number: `0${i + 1}` })));
}
async function api(path, options = {}) {
  const res = await fetch(path, { ...options, credentials: 'same-origin', cache: 'no-store', headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers } });
  let data; try { data = await res.json(); } catch { throw new Error('connection_failed'); }
  if (!res.ok) throw new Error(data.error || 'connection_failed'); return data;
}
async function refresh() {
  const revision = sessionRevision;
  $('refresh').disabled = true;
  try {
    const data = await api('/api/systems'); if (revision !== sessionRevision) return; loggedIn = true;
    $('signin').hidden = true; $('resources').hidden = false; $('logout').hidden = false; $('refresh').hidden = false;
    $('role').textContent = ({ admin: 'Administrator', station: 'Shared station', viewer: 'Staff viewer' })[data.role] || 'Staff';
    $('watchtower').href = data.links.watchtower.url; $('guide').href = data.links.guide.url;
    $('connection-title').textContent = data.backend.state === 'connected' ? 'Watchtower report received' : 'Live status not connected'; $('connection-message').textContent = data.backend.message;
    $('version').textContent = `Controls v${data.version}`; render(data.systems); controls.setSystems(data.systems, data.role);
  } catch (error) {
    if (revision !== sessionRevision) return;
    signedOut();
    if (['sign_in_required', 'not_authorized'].includes(error.message)) message(error.message === 'not_authorized' ? 'This Telegram account is not authorized for Blue Moon. Contact Addam for access.' : 'Sign in to open your system chats and setup guide.');
    else message(error.message === 'sign_in_unavailable' ? 'Sign-in is not available yet. Contact Addam for access.' : 'The app could not be reached. Try again when your connection returns.');
  } finally { $('refresh').disabled = false; }
}
function loadSdk() {
  if (!sdkPromise) sdkPromise = new Promise((resolve, reject) => { const script = document.createElement('script'); script.src = 'https://oauth.telegram.org/js/telegram-login.js?6'; script.onload = resolve; script.onerror = () => reject(new Error('telegram_unavailable')); document.head.append(script); });
  return sdkPromise;
}
async function prepareLogin() {
  const challenge = await api('/api/auth/challenge', { method: 'POST' });
  loginOptions = { client_id: Number(challenge.clientId), scope: ['profile'], nonce: challenge.nonce, lang: 'en' };
  challengeExpiresAt = Date.now() + 240_000;
}
async function finishLogin(result) {
  clearTimeout(popupTimeout);
  if (!loginPending) return;
  try {
    if (!result?.id_token) { message('Sign-in was not completed. Try again.'); return; }
    await api('/api/auth/telegram', { method: 'POST', body: JSON.stringify({ idToken: result.id_token }) }); await refresh();
  }
  catch (error) { message(error.message === 'not_authorized' ? 'This Telegram account is not authorized for Blue Moon. Contact Addam.' : 'Telegram sign-in could not be verified. Try again.'); }
  finally {
    loginPending = false;
    if (!loggedIn) { try { await prepareLogin(); } catch { loginOptions = null; } }
    $('login').disabled = false;
  }
}
$('login').addEventListener('click', () => {
  if (loginPending) return;
  if (Date.now() >= challengeExpiresAt) {
    $('login').disabled = true; message('Refreshing sign-in…');
    prepareLogin().then(() => message('Sign-in is ready. Tap Sign in with Telegram to continue.')).catch(() => message('Sign-in could not refresh. Check your connection and try again.')).finally(() => { $('login').disabled = false; });
    return;
  }
  if (!loginOptions || !window.Telegram?.Login) { message('Telegram sign-in is not ready. Reload and try again.'); return; }
  $('login').disabled = true; loginPending = true; message('Complete sign-in in the Telegram window.');
  popupTimeout = setTimeout(() => { loginPending = false; $('login').disabled = false; challengeExpiresAt = 0; message('Sign-in timed out. You can try again.'); }, 120_000);
  try { window.Telegram.Login.auth(loginOptions, finishLogin); }
  catch { clearTimeout(popupTimeout); loginPending = false; $('login').disabled = false; message('Telegram could not open. Allow the sign-in window and try again.'); }
});
$('logout').addEventListener('click', async () => {
  $('logout').disabled = true;
  try { await api('/api/auth/logout', { method: 'POST' }); }
  catch { signedOut(); message('Sign-out could not be confirmed. Reconnect and tap Sign out again.'); $('logout').hidden = false; $('logout').disabled = false; return; }
  signedOut(); message('You are signed out.');
  try { await prepareLogin(); } catch { loginOptions = null; challengeExpiresAt = 0; }
  $('logout').disabled = false;
});
$('refresh').addEventListener('click', refresh);
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && !loggedIn && !loginPending && loginOptions && Date.now() >= challengeExpiresAt) {
    $('login').disabled = true; prepareLogin().catch(() => { loginOptions = null; }).finally(() => { $('login').disabled = false; });
  }
});
signedOut();
try {
  const config = await api('/api/config');
  if (config.signInAvailable) { await refresh(); await loadSdk(); await prepareLogin(); $('login').disabled = false; }
  else message('Sign-in is not available yet. Contact Addam for access.');
} catch { message('Sign-in could not load. Check your connection and reload this page.'); }
