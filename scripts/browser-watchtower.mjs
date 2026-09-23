// Browser → actual Worker handlers → actual signed Python HTTP → native
// Watchtower functions. All identities, evidence and SQLite files are synthetic.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createInterface } from 'node:readline';
import assert from 'node:assert/strict';
import AxeBuilder from '@axe-core/playwright';
import { createApp } from '../src/index.js';
import { settings, signLocal, SESSION_COOKIE } from '../src/auth.js';

export async function checkWatchtower(browser, browserEnv, output) {
  const child = spawn('python3', ['bridge/tests/start_fixture.py', '--browser'], { stdio: ['pipe', 'pipe', 'inherit'] });
  const ended = once(child, 'exit');
  const lines = createInterface({ input: child.stdout });
  const results = [];
  try {
    const [line] = await Promise.race([once(lines, 'line'), ended.then(() => { throw new Error('Command fixture stopped before ready'); })]);
    const { port } = JSON.parse(line);
    const env = { ...browserEnv, WATCHTOWER_BRIDGE_SECRET: 'synthetic-bridge-test-key-never-used-in-production-12345', WATCHTOWER_BRIDGE_URL: 'https://watchtower.digital-dropkick.com/controls/v1/rpc' };
    const app = createApp(undefined, (_url, options) => fetch(`http://127.0.0.1:${port}/controls/v1/rpc`, options));
    const base = env.APP_ORIGIN;
    async function contextFor(id, viewport) {
      const context = await browser.newContext({ ignoreHTTPSErrors: true, viewport });
      await context.addCookies([{ name: SESSION_COOKIE, value: await signLocal(settings(env), 'bmes-session', { sub: id }, 1800), url: base, secure: true, httpOnly: true, sameSite: 'Lax' }]);
      // Only the bridge endpoint moves to Node for its loopback transport seam;
      // the production handlers still verify the session, origin, role and HMAC.
      const handle = async route => {
        const incoming = route.request();
        const response = await app.fetch(new Request(incoming.url(), { method: incoming.method(), headers: await incoming.allHeaders(), ...(incoming.method() === 'POST' ? { body: incoming.postData() } : {}) }), env);
        await route.fulfill({ status: response.status, headers: Object.fromEntries(response.headers), body: await response.text() });
      };
      await context.route(base + '/api/watchtower**', handle);
      await context.route(base + '/api/systems', handle);
      return context;
    }
    const ready = async page => {
      await page.goto(base); await page.locator('#open-controls').click();
      await page.waitForFunction(() => document.getElementById('command-message').textContent.includes('Connected to Watchtower'));
    };
    const command = (page, text) => page.locator('#command-grid').getByRole('button', { name: text });
    const complete = async page => {
      try { await page.waitForFunction(() => document.getElementById('command-message').textContent === 'Watchtower returned the result below.', null, { timeout: 15000 }); }
      catch { throw new Error('Command did not complete: ' + await page.locator('#command-message').innerText()); }
    };
    const readState = (page, system = 'sentry') => page.evaluate(async system => {
      const response = await fetch('/api/watchtower/actions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ command: 'system_status', system }) });
      return (await response.json()).data.system;
    }, system);
    for (const [id, name] of [['101', 'viewer'], ['102', 'station']]) {
      const context = await contextFor(id, { width: 390, height: 844 });
      try {
        const page = await context.newPage(); await ready(page);
        assert.equal(await page.locator('.command-button').count(), 5);
        assert.equal(await page.locator('.command-approval, .command-change, .command-coverage').count(), 0);
        if (name === 'station') assert.equal(await page.locator('#command-system option').count(), 1);
        await command(page, /READ ONLY System overview/).click(); await complete(page);
        assert.equal(await page.locator('.system-report').count(), name === 'station' ? 1 : 3);
        const denied = await page.evaluate(async () => (await fetch('/api/watchtower/actions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ command: 'teardown', system: 'sentry', confirmed: true }) })).status);
        assert.equal(denied, 403);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        results.push({ commandRole: name, actualBackendRead: 'pass', forcedMutationDenied: 'pass', systemScope: 'pass' });
      } finally { await context.close(); }
    }
    for (const [name, viewport] of Object.entries({ desktop: { width: 1440, height: 1080 }, phone: { width: 390, height: 844 } })) {
      const system = name === 'desktop' ? 'sentry' : 'argus';
      const context = await contextFor('104', viewport);
      try {
        const page = await context.newPage(); const errors = []; page.on('pageerror', error => errors.push(error.message));
        await ready(page); assert.equal(await page.locator('.command-button').count(), 13);
        await page.locator('#command-system').selectOption(system);
        const before = await readState(page, system);
        await command(page, /CHANGES STATE Begin setup/).click();
        await page.locator('#command-confirm').waitFor({ state: 'visible' });
        assert.equal(await page.locator('#confirm-run').isDisabled(), true);
        await page.locator('#confirm-cancel').click();
        assert.equal((await readState(page, system)).cycleId, before.cycleId, 'Cancel must not execute an operation');
        await command(page, /CHANGES STATE Begin setup/).click();
        await page.locator('#command-confirm').waitFor({ state: 'visible' });
        const dialogAxe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
        assert.deepEqual(dialogAxe.violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), [], 'Command confirmation accessibility');
        await page.screenshot({ path: `${output}/screenshots/${name}-command-confirm.png`, fullPage: true });
        await page.locator('#confirm-acknowledge').check(); await page.locator('#confirm-run').click(); await complete(page);
        const after = await readState(page, system); assert.equal(after.state, 'SETUP'); assert.equal(after.checks.length, 10);
        await page.locator(`.system-card[aria-label="${system === 'sentry' ? 'Sentry' : 'Argus'}"]`).getByText('Recorded: setup', { exact: true }).waitFor();
        assert.equal(await page.locator('#command-system').inputValue(), system, 'Card refresh must preserve the selected case');
        assert.notEqual(after.cycleId, before.cycleId);
        await command(page, /CHANGES STATE Record a manual check/).click();
        await page.locator('#command-confirm').waitFor({ state: 'visible' });
        await page.locator('#manual-check').selectOption('hardware_complete');
        await page.locator('#manual-result').selectOption('PASS');
        await page.locator('#confirm-acknowledge').check(); await page.locator('#confirm-run').click(); await complete(page);
        assert.equal((await readState(page, system)).checks.find(check => check.check_key === 'hardware_complete').status, 'PASS');
        await command(page, /APPROVAL GATE Confirm readiness/).click();
        await page.locator('#command-confirm').waitFor({ state: 'visible' });
        await page.locator('#confirm-acknowledge').check(); await page.locator('#confirm-run').click();
        await page.waitForFunction(() => document.getElementById('command-message').textContent.includes('Approval is blocked: fresh camera'));
        assert.equal((await readState(page, system)).confirmations, 0);
        await command(page, /READ ONLY Review setup evidence/).click(); await complete(page);
        assert.match(await page.locator('#command-output').innerText(), /does not record a human confirmation/);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
        assert.deepEqual(axe.violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), [], 'Command results accessibility');
        await page.screenshot({ path: `${output}/screenshots/${name}-command-results.png`, fullPage: true });
        await page.locator('#logout').click(); await page.locator('#signin').waitFor({ state: 'visible' });
        assert.equal(await page.locator('#command-panel').isVisible(), false);
        assert.equal(await page.locator('#command-output').innerText(), '');
        assert.deepEqual(errors, []);
        results.push({ commandViewport: name, nativeSetup: 'pass', manualCheck: 'pass', cancelNoMutation: 'pass', missingEvidenceApprovalDenied: 'pass', logoutClearsResults: 'pass', accessibilityViolations: 0, pageErrors: errors });
      } finally { await context.close(); }
    }
    for (const [name, viewport] of Object.entries({ desktop: { width: 1440, height: 1080 }, smallPhone: { width: 320, height: 740 } })) {
      const context = await contextFor('104', viewport);
      try {
        const page = await context.newPage(); const errors = []; page.on('pageerror', error => errors.push(error.message));
        await page.goto(base);
        await page.getByRole('link', { name: 'Open Sentry controls →', exact: true }).click();
        await complete(page);
        assert.equal(new URL(page.url()).pathname, '/systems/sentry');
        assert.equal(await page.locator('h1').innerText(), 'Sentry controls');
        assert.equal(await page.locator('#resources').isVisible(), false);
        assert.equal(await page.locator('#command-grid .command-button').count(), 3);
        assert.equal(await page.locator('#command-output .system-report h3').innerText(), 'Sentry');
        assert.equal(await page.locator('#command-system-field').isVisible(), false);
        assert.equal(await page.locator('#operation-grid').isVisible(), false, 'Administrative actions start collapsed');
        assert.equal(await page.locator('#system-chat').getAttribute('href'), 'https://t.me/BMESS_ii_bot');
        await command(page, /What recording evidence is available/).click(); await complete(page);
        assert.match(await page.locator('#command-output').innerText(), /does not record a human confirmation/);
        await command(page, /What setup checks are recorded/).click(); await complete(page);
        assert.equal(await page.locator('#command-output .system-report h3').innerText(), 'Sentry');
        const before = await readState(page, 'sentry');
        await page.locator('#system-operations summary').click();
        await page.locator('#operation-grid').getByRole('button', { name: /Begin teardown/ }).click();
        await page.locator('#command-confirm').waitFor({ state: 'visible' });
        assert.match(await page.locator('#confirm-title').innerText(), /Sentry/);
        await page.locator('#confirm-cancel').click();
        assert.equal((await readState(page, 'sentry')).revision, before.revision, 'System-page cancellation must not change the case');
        await page.locator('#system-operations summary').click();
        await page.getByRole('link', { name: 'Ranger', exact: true }).click(); await complete(page);
        assert.equal(await page.locator('h1').innerText(), 'Ranger controls');
        assert.equal(await page.locator('#command-output .system-report h3').innerText(), 'Ranger');
        assert.equal(await page.locator('#command-output .system-report').count(), 1);
        assert.equal(await page.locator('#system-chat').getAttribute('href'), 'https://t.me/BmessIII_Bot');
        await page.reload(); await complete(page);
        assert.equal(await page.locator('#command-output .system-report h3').innerText(), 'Ranger', 'Reload preserves the system route');
        await page.locator('#refresh').click(); await complete(page);
        assert.equal(await page.locator('#command-output .system-report h3').innerText(), 'Ranger', 'Refresh updates the selected report');
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
        assert.deepEqual(axe.violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })), [], 'System-page accessibility');
        await page.screenshot({ path: `${output}/screenshots/${name}-system-page.png`, fullPage: true });
        const failConnection = async route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'watchtower_connection_failed' }) });
        await context.route(base + '/api/watchtower', failConnection);
        await page.locator('#command-reconnect').click();
        await page.waitForFunction(() => document.getElementById('command-message').textContent.includes('could not be reached'));
        assert.equal(await page.locator('#command-output').isVisible(), false, 'Failed reconnection clears previous results');
        await context.unroute(base + '/api/watchtower', failConnection);
        await page.locator('#command-reconnect').click(); await complete(page);
        await page.locator('#logout').click(); await page.locator('#signin').waitFor({ state: 'visible' });
        assert.equal(await page.locator('#command-panel').isVisible(), false);
        assert.equal(await page.locator('#system-workspace').isVisible(), false);
        assert.equal(await page.locator('#command-output').innerText(), '');
        assert.deepEqual(errors, []);
        results.push({ systemPageViewport: name, cardNavigation: 'pass', actualPresetReports: 'pass', systemSwitchAndReload: 'pass', selectedReportRefresh: 'pass', simulatedDisconnectClearsResultsAndReconnects: 'pass', administrativeCancelNoMutation: 'pass', logoutClearsSystemData: 'pass', accessibilityViolations: 0, pageErrors: errors });
      } finally { await context.close(); }
    }
    const stationPageContext = await contextFor('102', { width: 390, height: 844 });
    try {
      const page = await stationPageContext.newPage();
      await page.goto(base + '/systems/sentry'); await complete(page);
      assert.equal(await page.locator('#system-tabs a').count(), 1);
      assert.equal(await page.locator('#operation-grid .command-button').count(), 0);
      assert.equal(await page.locator('#system-operations').isVisible(), false);
      await page.goto(base + '/systems/argus');
      await page.getByRole('heading', { name: 'System not assigned', exact: true }).waitFor();
      assert.equal(await page.locator('#command-panel').isVisible(), false);
      assert.equal(await page.locator('#system-workspace').isVisible(), false);
      const denied = await page.evaluate(async () => (await fetch('/api/watchtower/actions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ command: 'system_status', system: 'argus' }) })).status);
      assert.equal(denied, 403);
      results.push({ systemPageStationScope: 'pass', outOfScopeDeepLinkHidden: 'pass', outOfScopeApiDenied: 'pass' });
    } finally { await stationPageContext.close(); }
    return results;
  } finally { lines.close(); child.stdin.end('stop\n'); await ended; }
}
