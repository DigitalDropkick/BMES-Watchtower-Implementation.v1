import { HttpError } from './auth.js';

const BRIDGE_URL = 'https://watchtower.digital-dropkick.com/controls/v1/rpc';
const COMMANDS = new Set(['describe', 'overview', 'system_status', 'checklist', 'history', 'review_setup', 'delivery', 'begin_setup', 'set_check', 'confirm_ready', 'deploy', 'teardown', 'transit', 'unknown']);
const READS = new Set(['describe', 'overview', 'system_status', 'checklist', 'history', 'review_setup']);
const encoder = new TextEncoder();

export async function watchtower(env, user, input, transport = fetch) {
  if (!env.WATCHTOWER_BRIDGE_SECRET || encoder.encode(env.WATCHTOWER_BRIDGE_SECRET).length < 32 || env.WATCHTOWER_BRIDGE_URL !== BRIDGE_URL) {
    throw new HttpError(503, 'watchtower_not_connected');
  }
  if (!input || typeof input !== 'object' || !COMMANDS.has(input.command)) throw new HttpError(400, 'unknown_command');
  if (!READS.has(input.command) && user.role !== 'admin') throw new HttpError(403, 'administrator_required');
  if (input.system !== undefined && !user.systems.includes(input.system)) throw new HttpError(403, 'system_denied');
  // Identity, role and scope come only from the server's checked session/roster.
  const body = { actor: user, command: input.command };
  for (const key of ['system', 'requestId', 'expected', 'confirmed', 'check', 'status']) {
    if (input[key] !== undefined) body[key] = input[key];
  }
  const raw = JSON.stringify(body);
  if (encoder.encode(raw).length > 10000) throw new HttpError(413, 'request_too_large');
  const timestamp = String(Math.floor(Date.now() / 1000)); const nonce = crypto.randomUUID();
  const key = await crypto.subtle.importKey('raw', encoder.encode(env.WATCHTOWER_BRIDGE_SECRET), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const signed = encoder.encode(`POST\n/controls/v1/rpc\n${timestamp}\n${nonce}\n${raw}`);
  const signature = [...new Uint8Array(await crypto.subtle.sign('HMAC', key, signed))].map(byte => byte.toString(16).padStart(2, '0')).join('');
  let response;
  try {
    response = await transport(BRIDGE_URL, { method: 'POST', redirect: 'manual', signal: AbortSignal.timeout(15000),
      headers: { 'Content-Type': 'application/json', 'X-BMES-Time': timestamp, 'X-BMES-Nonce': nonce, 'X-BMES-Signature': signature }, body: raw });
  } catch { throw new HttpError(503, 'watchtower_connection_failed'); }
  // workerd does not implement redirect: 'error'. Refuse every redirect before
  // reading its body; signed requests must never be forwarded to another URL.
  if (response.redirected || (response.status >= 300 && response.status < 400)) {
    await response.body?.cancel();
    throw new HttpError(502, 'watchtower_redirect_refused');
  }
  const rawResponse = await response.text();
  if (rawResponse.length > 200000) throw new HttpError(502, 'invalid_watchtower_response');
  let data; try { data = JSON.parse(rawResponse); } catch { throw new HttpError(502, 'invalid_watchtower_response'); }
  if (!response.ok) {
    const allowed = new Set(['not_authorized', 'role_changed_sign_in_again', 'system_denied', 'administrator_required', 'operational_commands_unavailable', 'explicit_confirmation_required', 'system_changed_refresh_before_acting', 'active_coverage_begin_setup_denied', 'fresh_recording_evidence_required', 'fresh_network_evidence_required', 'active_setup_cycle_required', 'independent_live_view_check_required', 'invalid_manual_check', 'request_id_conflict', 'existing_watchtower_gate_blocked_command']);
    throw new HttpError([400, 403, 409, 503].includes(response.status) ? response.status : 503, allowed.has(data.error) ? data.error : 'watchtower_command_unavailable');
  }
  if (input.command === 'describe' && (data.service !== 'bmes-watchtower-bridge' || data.protocol !== 1 || !Array.isArray(data.commands))) throw new HttpError(502, 'invalid_watchtower_response');
  if (typeof data.observedAt !== 'string' || !Number.isFinite(Date.parse(data.observedAt)) || Math.abs(Date.now() - Date.parse(data.observedAt)) > 60000) throw new HttpError(502, 'stale_watchtower_response');
  return data;
}
