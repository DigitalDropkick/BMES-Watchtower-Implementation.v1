const label = value => String(value || '').replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase());
const when = value => value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleString() : 'Not recorded';
const errors = {
  watchtower_not_connected: 'The Watchtower connection is not configured yet.',
  watchtower_connection_failed: 'Watchtower could not be reached. The outcome of a submitted change is not confirmed.',
  watchtower_redirect_refused: 'The Watchtower address returned an unexpected redirect. The connection was stopped; contact Addam.',
  watchtower_command_unavailable: 'Watchtower could not complete this command. Refresh the system report before trying another change.',
  administrator_required: 'This command requires the existing administrator role.',
  system_changed_refresh_before_acting: 'The case changed while you were reviewing it. Refresh its report before continuing.',
  fresh_recording_evidence_required: 'Approval is blocked: fresh camera, playback and storage evidence is missing or failed.',
  fresh_network_evidence_required: 'Approval is blocked: a fresh successful Watchtower network observation is required.',
  active_setup_cycle_required: 'Approval requires the case to be in SETUP with an active checklist.',
  independent_live_view_check_required: 'Approval is blocked: the live-view checks need independent verification. Recording activity is not proof of live viewing.',
  existing_watchtower_gate_blocked_command: 'Watchtower blocked this command because its existing readiness or approval requirements are not met.',
  active_coverage_begin_setup_denied: 'This case is deployed. Begin setup is blocked while coverage is active.',
  operational_commands_unavailable: 'Operational commands have not been enabled on the bridge.',
  invalid_manual_check: 'That check cannot be changed manually. Recording evidence must come from the field reporter.',
  request_id_conflict: 'This request conflicts with a previous command. Refresh the report before continuing.'
};
function el(tag, text, cls) { const n = document.createElement(tag); if (text) n.textContent = text; if (cls) n.className = cls; return n; }

export function setupControls(api, sessionInvalid, refreshCards = () => {}) {
  const panel = document.getElementById('command-panel');
  const open = document.getElementById('open-controls');
  const message = document.getElementById('command-message');
  const grid = document.getElementById('command-grid');
  const operationGrid = document.getElementById('operation-grid');
  const operations = document.getElementById('system-operations');
  const output = document.getElementById('command-output');
  const selector = document.getElementById('command-system');
  const dialog = document.getElementById('command-confirm');
  let systems = [], catalog = [], busy = false, pending = null, originButton = null, epoch = 0, role = '', pageSystem = null;
  const questions = {
    system_status: ['What is this system’s status?', 'Read its recorded state, network observation and current evidence status.'],
    checklist: ['What setup checks are recorded?', 'View the checklist and recorded confirmations for this system.'],
    review_setup: ['What recording evidence is available?', 'Review submitted camera, playback and storage evidence, including any missing proof.']
  };
  const name = id => systems.find(s => s.id === id)?.name || label(id);
  const status = text => { message.textContent = text; };
  function failed(error) {
    if (['sign_in_required', 'not_authorized', 'role_changed_sign_in_again'].includes(error.message)) { sessionInvalid(); return; }
    status(errors[error.message] || 'The command could not be confirmed. Refresh the system report before trying another change.');
  }
  function setBusy(value) {
    busy = value; selector.disabled = value;
    for (const button of [...grid.querySelectorAll('button'), ...operationGrid.querySelectorAll('button')]) button.disabled = value || button.dataset.available !== 'true';
    document.getElementById('command-reconnect').disabled = value;
  }
  function row(target, title, value) {
    const item = el('div', null, 'report-row'); item.append(el('dt', title), el('dd', value)); target.append(item);
  }
  function systemReport(system) {
    const section = el('section', null, 'system-report'); section.append(el('h3', name(system.id)));
    const details = el('dl');
    row(details, 'Recorded state', label(system.state)); row(details, 'State last changed', when(system.stateChangedAt));
    const probe = system.lastProbe;
    const age = probe ? (Date.now() - Date.parse(probe.observed_at)) / 1000 : Infinity;
    row(details, 'Last network probe', !probe ? 'Not available' : `${age > 480 || age < -30 || !Number.isFinite(age) ? 'Stale observation' : probe.success === 1 ? 'Succeeded' : 'Failed'} · ${when(probe.observed_at)}`);
    row(details, 'Recording evidence', system.recording.verified ? `Verified · ${when(system.recording.observedAt)}` : `Not verified · ${when(system.recording.observedAt)}`);
    row(details, 'Overnight alerts', 'Not verified');
    row(details, 'Human confirmations', `${system.confirmations} of 2 required`);
    section.append(details);
    if (system.recording.issues.length) {
      const list = el('ul', null, 'evidence-issues');
      for (const issue of system.recording.issues) list.append(el('li', issue));
      section.append(list);
    }
    if (system.checks.length) {
      const checks = el('details', null, 'report-checks'); checks.append(el('summary', 'View setup checklist'));
      const list = el('dl');
      for (const check of system.checks) row(list, label(check.check_key), `${check.status} · ${label(check.source)} · ${when(check.updated_at)}`);
      checks.append(list); section.append(checks);
    } else section.append(el('p', 'No active setup checklist.', 'card-note'));
    return section;
  }
  function renderResult(result) {
    output.replaceChildren();
    output.append(el('h3', catalog.find(c => c.id === result.command)?.label || 'Watchtower result'), el('p', `Observed by Watchtower · ${when(result.observedAt)}`, 'card-note'));
    const steps = el('ol', null, 'command-steps');
    for (const step of result.steps || []) steps.append(el('li', `${step.label} · ${when(step.completedAt)}`));
    if (pageSystem) {
      const details = el('details', null, 'report-checks'); details.append(el('summary', 'View request steps'), steps); output.append(details);
    } else output.append(steps);
    const data = result.data;
    if (data.system) output.append(systemReport(data.system));
    if (data.systems) for (const system of data.systems) output.append(systemReport(system));
    if (data.review) output.append(el('p', data.review.message, 'command-note'));
    if (data.events) {
      if (!data.events.length) output.append(el('p', 'No recorded state changes for these systems.'));
      const list = el('ol', null, 'command-steps');
      for (const event of data.events) list.append(el('li', `${name(event.scope.replace('blue_moon:', '').replace('-ser5', ''))}: ${label(event.old_state)} → ${label(event.new_state)} · ${when(event.changed_at)}`));
      output.append(list);
    }
    if ('enrolledRecipients' in data) {
      const details = el('dl'); row(details, 'Enrolled recipients', String(data.enrolledRecipients)); row(details, 'Activated recipients', String(data.activatedRecipients)); row(details, 'Last Telegram acceptance', when(data.lastAcceptedAt)); output.append(details, el('p', data.receipt, 'command-note'));
    }
    output.hidden = false;
  }
  async function run(payload, reveal = true) {
    const current = epoch;
    setBusy(true); status('Request submitted. Waiting for Watchtower…');
    try { const result = await api('/api/watchtower/actions', { method: 'POST', body: JSON.stringify(payload) }); if (current !== epoch) return; renderResult(result); status('Watchtower returned the result below.'); if (pageSystem && reveal) output.scrollIntoView({ block: 'start' }); if (result.data.system) refreshCards(); }
    catch (error) { if (current === epoch) failed(error); }
    finally { if (current === epoch) setBusy(false); }
  }
  async function choose(command, button) {
    if (busy) return;
    const current = epoch;
    const system = command.systemRequired ? selector.value : undefined;
    if (command.kind === 'read') return run({ command: command.id, ...(system ? { system } : {}) });
    setBusy(true); status('Reading the current case before requesting a change…');
    try {
      const report = await api('/api/watchtower/actions', { method: 'POST', body: JSON.stringify({ command: 'system_status', system }) });
      if (current !== epoch) return;
      const snapshot = report.data.system;
      pending = { command: command.id, system, requestId: crypto.randomUUID(), expected: { state: snapshot.state, cycleId: snapshot.cycleId, revision: snapshot.revision }, confirmed: true };
      originButton = button;
      document.getElementById('confirm-title').textContent = `${command.label}: ${name(system)}`;
      document.getElementById('confirm-description').textContent = `${command.description} Current recorded state: ${label(snapshot.state)}. The server will recheck the case and your permissions.`;
      document.getElementById('manual-check-fields').hidden = command.id !== 'set_check';
      document.getElementById('confirm-acknowledge').checked = false;
      document.getElementById('confirm-run').disabled = true;
      dialog.showModal(); status('Review the command before continuing.');
    } catch (error) { if (current === epoch) failed(error); }
    finally { if (current === epoch) setBusy(false); }
  }
  async function connect() {
    const current = epoch;
    setBusy(true); status('Checking the authenticated Watchtower connection…'); grid.replaceChildren(); operationGrid.replaceChildren(); operations.hidden = true; output.hidden = true; output.replaceChildren();
    try {
      const data = await api('/api/watchtower'); if (current !== epoch) return; catalog = data.commands;
      for (const command of catalog) {
        if (pageSystem && !command.systemRequired) continue;
        const button = el('button', null, `command-button command-${command.kind}`);
        button.type = 'button'; button.dataset.available = String(command.enabled); button.disabled = !command.enabled;
        const question = pageSystem && questions[command.id];
        button.append(el('span', ({ read: 'READ ONLY', change: 'CHANGES STATE', approval: 'APPROVAL GATE', coverage: 'COVERAGE CHANGE' })[command.kind], 'command-kind'), el('strong', question ? question[0] : command.label), el('span', command.enabled ? question ? question[1] : command.description : command.reason, 'command-description'));
        button.addEventListener('click', () => choose(command, button));
        if (pageSystem && command.kind !== 'read') { operationGrid.append(button); operations.hidden = false; }
        else grid.append(button);
      }
      status(`Connected to Watchtower · ${when(data.observedAt)}. Commands are limited to your existing role.`);
      return true;
    } catch (error) { if (current === epoch) { catalog = []; failed(error); } return false; }
    finally { if (current === epoch) setBusy(false); }
  }
  open.addEventListener('click', async () => { panel.hidden = false; open.setAttribute('aria-expanded', 'true'); panel.scrollIntoView({ block: 'start' }); document.getElementById('command-title').focus(); await connect(); });
  document.getElementById('close-controls').addEventListener('click', () => { if (pageSystem) { location.assign('/'); return; } panel.hidden = true; open.setAttribute('aria-expanded', 'false'); open.focus(); });
  document.getElementById('command-reconnect').addEventListener('click', async () => { const current = epoch; if (await connect() && current === epoch && pageSystem) await run({ command: 'system_status', system: pageSystem }, false); });
  document.getElementById('confirm-acknowledge').addEventListener('change', event => { document.getElementById('confirm-run').disabled = !event.target.checked; });
  document.getElementById('confirm-cancel').addEventListener('click', () => { pending = null; dialog.close(); });
  dialog.addEventListener('cancel', () => { pending = null; });
  dialog.addEventListener('close', () => { originButton?.focus(); });
  document.getElementById('confirm-run').addEventListener('click', () => {
    if (!pending || !document.getElementById('confirm-acknowledge').checked) return;
    const payload = pending; pending = null;
    if (payload.command === 'set_check') { payload.check = document.getElementById('manual-check').value; payload.status = document.getElementById('manual-result').value; }
    dialog.close(); run(payload);
  });
  return {
    async openSystem(id) {
      if (!systems.some(system => system.id === id)) return;
      const current = epoch;
      pageSystem = id; selector.value = id; panel.hidden = false;
      document.getElementById('command-title').textContent = `${name(id)} questions & controls`;
      document.getElementById('command-system-field').hidden = true;
      document.getElementById('close-controls').textContent = 'All systems';
      if (await connect() && current === epoch) await run({ command: 'system_status', system: id }, false);
    },
    async refreshSystem() { if (pageSystem && !busy) await run({ command: 'system_status', system: pageSystem }, false); },
    setSystems(next, nextRole) {
      const selected = selector.value;
      const changed = Boolean(role && (role !== nextRole || systems.map(s => s.id).join(',') !== next.map(s => s.id).join(',')));
      if (changed) this.clear();
      role = nextRole; systems = next; selector.replaceChildren();
      for (const system of next) { const option = el('option', system.name); option.value = system.id; selector.append(option); }
      if (next.some(system => system.id === selected)) selector.value = selected;
      return changed;
    },
    clear() { epoch++; busy = false; role = ''; systems = []; catalog = []; pending = null; pageSystem = null; dialog.close(); panel.hidden = true; output.hidden = true; output.replaceChildren(); grid.replaceChildren(); operationGrid.replaceChildren(); operations.hidden = true; operations.open = false; document.getElementById('command-system-field').hidden = false; document.getElementById('command-title').textContent = 'Command center'; document.getElementById('close-controls').textContent = 'Close controls'; open.setAttribute('aria-expanded', 'false'); }
  };
}
