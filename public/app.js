import { setupControls } from './watchtower-panel.js';
import { createTelegramLogin } from './telegram-login.js';
const $ = id => document.getElementById(id);
let loggedIn = false;
let loginOptions;
const telegramLogin = createTelegramLogin();
let challengeExpiresAt = 0;
let loginPending = false;
let popupTimeout;
let sessionRevision = 0;
const pageSystemId = location.pathname.match(/^\/systems\/(argus|sentry|ranger)\/?$/)?.[1] || null;
let pageInitialized = false;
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
    if (loggedIn) { action = node('a', `Open ${system.name} controls →`, 'primary card-action'); action.href = `/systems/${system.id}`; }
    else { action = node('button', 'Sign in to open controls', 'primary card-action'); action.disabled = true; }
    card.append(action, node('p', loggedIn ? 'Preset questions, recorded evidence and permitted actions. Results stay in this app.' : 'Use your authorized Telegram account to continue.', 'card-note'));
    if (loggedIn && system.chat?.url) {
      const chat = node('a', `Open ${system.name} chat ↗`, 'quiet card-chat'); chat.href = system.chat.url; chat.target = '_blank'; chat.rel = 'noopener noreferrer'; card.append(chat);
    }
    if (loggedIn) card.append(node('p', system.controls.reason, 'controls-note'));
    $('systems').append(card);
  }
}
function renderPage(systems) {
  if (!pageSystemId) return;
  const system = systems.find(item => item.id === pageSystemId);
  $('systems').hidden = true; $('resources').hidden = true; $('home-system-label').hidden = true;
  $('system-navigation').hidden = false; $('system-tabs').replaceChildren();
  for (const item of systems) {
    const link = node('a', item.name, 'system-tab'); link.href = `/systems/${item.id}`;
    if (item.id === pageSystemId) link.setAttribute('aria-current', 'page');
    $('system-tabs').append(link);
  }
  if (!system) {
    controls.clear(); $('system-workspace').hidden = true;
    $('page-title').textContent = 'System not assigned'; $('page-intro').textContent = 'This system is not included in your account’s access. Choose an assigned system or contact Addam.';
    document.title = 'System not assigned · Blue Moon'; return;
  }
  $('page-title').textContent = `${system.name} controls`;
  $('page-intro').textContent = 'Ask a preset question, review the evidence and see the result here.';
  document.title = `${system.name} controls · Blue Moon`;
  $('system-workspace').hidden = false;
  $('system-chat').textContent = `Open ${system.name} in Telegram ↗`; $('system-chat').href = system.chat.url;
  if (!pageInitialized) { pageInitialized = true; controls.openSystem(system.id); }
}
function signedOut() {
  sessionRevision++;
  pageInitialized = false;
  controls.clear();
  $('system-navigation').hidden = true; $('system-workspace').hidden = true; $('systems').hidden = false; $('home-system-label').hidden = false;
  $('page-title').textContent = 'System control room.'; $('page-intro').textContent = 'Choose a system for reports, guided commands and its Telegram chat.'; document.title = 'Blue Moon · System controls';
  $('connection-title').textContent = 'Live status not connected';
  $('connection-message').textContent = 'Sign in to request an authorized Watchtower report.';
  loggedIn = false; $('signin').hidden = false; $('resources').hidden = true; $('logout').hidden = true; $('refresh').hidden = true; $('role').textContent = '';
  render(names.map((name, i) => ({ name, number: `0${i + 1}` })));
}
async function api(path, options = {}) {
  const res = await fetch(path, { ...options, credentials: 'same-origin', cache: 'no-store', headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers } });
  let data; try { data = await res.json(); } catch { throw new Error('connection_failed'); }
  if (!res.ok) { const error = new Error(data.error || 'connection_failed'); if (/^TG_[A-Z_]{1,32}$/.test(data.diagnostic || '')) error.diagnostic = data.diagnostic; throw error; } return data;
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
    $('version').textContent = `Controls v${data.version}`; render(data.systems);
    if (controls.setSystems(data.systems, data.role)) pageInitialized = false;
    renderPage(data.systems);
  } catch (error) {
    if (revision !== sessionRevision) return;
    signedOut();
    if (['sign_in_required', 'not_authorized'].includes(error.message)) message(error.message === 'not_authorized' ? 'This Telegram account is not authorized for Blue Moon. Contact Addam for access.' : 'Sign in to open your system chats and setup guide.');
    else message(error.message === 'sign_in_unavailable' ? 'Sign-in is not available yet. Contact Addam for access.' : 'The app could not be reached. Try again when your connection returns.');
  } finally { $('refresh').disabled = false; }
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
  catch (error) { message(error.message === 'not_authorized' ? 'This Telegram account is not authorized for Blue Moon. Contact Addam.' : `Telegram sign-in could not be verified.${error.diagnostic ? ` Reference: ${error.diagnostic}.` : ''} Try again.`); }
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
  if (!loginOptions) { message('Telegram sign-in is not ready. Reload and try again.'); return; }
  $('login').disabled = true; loginPending = true; message('Complete sign-in in the Telegram window.');
  popupTimeout = setTimeout(() => { telegramLogin.close(); loginPending = false; $('login').disabled = false; challengeExpiresAt = 0; message('Sign-in timed out. You can try again.'); }, 120_000);
  try { telegramLogin.auth(loginOptions, finishLogin); }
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
$('refresh').addEventListener('click', async () => { await refresh(); if (loggedIn && pageSystemId) await controls.refreshSystem(); });
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && !loggedIn && !loginPending && loginOptions && Date.now() >= challengeExpiresAt) {
    $('login').disabled = true; prepareLogin().catch(() => { loginOptions = null; }).finally(() => { $('login').disabled = false; });
  }
});
signedOut();
try {
  const config = await api('/api/config');
  if (config.signInAvailable) { await refresh(); await prepareLogin(); $('login').disabled = false; }
  else message('Sign-in is not available yet. Contact Addam for access.');
} catch { message('Sign-in could not load. Check your connection and reload this page.'); }
