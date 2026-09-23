const $ = id => document.getElementById(id);
let loggedIn = false;
let loginOptions;
let sdkPromise;
const names = ['Argus', 'Sentry', 'Ranger'];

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
    let action;
    if (loggedIn && system.chat?.url) { action = node('a', `Open ${system.name} chat ↗`, 'primary card-action'); action.href = system.chat.url; action.target = '_blank'; action.rel = 'noopener noreferrer'; }
    else { action = node('button', loggedIn ? 'Chat link not verified' : 'Sign in to open chat', 'primary card-action'); action.disabled = true; }
    card.append(action, node('p', loggedIn ? system.chat ? 'Opens the verified Telegram bot. This link does not run a system check.' : system.chatReason : 'Use your authorized Telegram account to continue.', 'card-note'));
    if (loggedIn) card.append(node('p', system.controls.reason, 'controls-note'));
    $('systems').append(card);
  }
}
function signedOut() {
  loggedIn = false; $('signin').hidden = false; $('resources').hidden = true; $('logout').hidden = true; $('refresh').hidden = true; $('role').textContent = '';
  render(names.map((name, i) => ({ name, number: `0${i + 1}` })));
}
async function api(path, options = {}) {
  const res = await fetch(path, { ...options, credentials: 'same-origin', cache: 'no-store', headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers } });
  let data; try { data = await res.json(); } catch { throw new Error('connection_failed'); }
  if (!res.ok) throw new Error(data.error || 'connection_failed'); return data;
}
async function refresh() {
  $('refresh').disabled = true;
  try {
    const data = await api('/api/systems'); loggedIn = true;
    $('signin').hidden = true; $('resources').hidden = false; $('logout').hidden = false; $('refresh').hidden = false;
    $('role').textContent = ({ admin: 'Administrator', station: 'Shared station', viewer: 'Staff viewer' })[data.role] || 'Staff';
    $('watchtower').href = data.links.watchtower.url; $('guide').href = data.links.guide.url;
    $('connection-title').textContent = 'Live status not connected'; $('connection-message').textContent = data.backend.message;
    $('version').textContent = `Controls v${data.version}`; render(data.systems);
  } catch (error) {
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
}
async function finishLogin(result) {
  if (!result?.id_token) { message('Sign-in was not completed. Try again.'); $('login').disabled = false; return; }
  try { await api('/api/auth/telegram', { method: 'POST', body: JSON.stringify({ idToken: result.id_token }) }); await refresh(); }
  catch (error) { message(error.message === 'not_authorized' ? 'This Telegram account is not authorized for Blue Moon. Contact Addam.' : 'Telegram sign-in could not be verified. Try again.'); }
  finally { $('login').disabled = false; prepareLogin().catch(() => {}); }
}
$('login').addEventListener('click', () => {
  if (!loginOptions || !window.Telegram?.Login) { message('Telegram sign-in is not ready. Reload and try again.'); return; }
  $('login').disabled = true; message('Complete sign-in in the Telegram window.');
  try { window.Telegram.Login.auth(loginOptions, finishLogin); } catch { message('Telegram could not open. Allow the sign-in window and try again.'); }
  $('login').disabled = false;
});
$('logout').addEventListener('click', async () => { try { await api('/api/auth/logout', { method: 'POST' }); signedOut(); await prepareLogin(); message('You are signed out.'); } catch { message('Sign-out could not be confirmed. Reconnect and try again.'); $('signin').hidden = false; } });
$('refresh').addEventListener('click', refresh);
signedOut();
try {
  const config = await api('/api/config');
  if (config.signInAvailable) { await refresh(); await loadSdk(); await prepareLogin(); $('login').disabled = false; }
  else message('Sign-in is not available yet. Contact Addam for access.');
} catch { message('Sign-in could not load. Check your connection and reload this page.'); }
