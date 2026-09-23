// Local-only acceptance against the actual Wrangler Worker. Synthetic signed
// sessions exercise authorization/UI; they do not prove real Telegram login.
import { chromium } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync, mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { settings, signLocal, SESSION_COOKIE } from '../src/auth.js';
import assert from 'node:assert/strict';
import { checkWatchtower } from './browser-watchtower.mjs';

const env = JSON.parse(readFileSync(process.env.BMES_BROWSER_ENV, 'utf8'));
const base = env.APP_ORIGIN;
assert.equal(new URL(base).hostname, '127.0.0.1', 'Browser test must stay on loopback');
assert.equal(new URL(base).protocol, 'https:');
const output = process.env.BMES_BROWSER_OUTPUT;
const config = settings(env);
assert.ok(config, 'Synthetic configuration must be valid');
mkdirSync(output + '/screenshots', { recursive: true });
const executablePath = process.env.BMES_CHROME_PATH || (existsSync('/usr/bin/google-chrome') ? '/usr/bin/google-chrome' : undefined);
const browser = await chromium.launch({ executablePath, headless: true });
const results = [];
try {
  for (const [name, viewport] of Object.entries({ desktop: { width: 1440, height: 1080 }, ipad: { width: 834, height: 1194 }, phone: { width: 390, height: 844 }, smallPhone: { width: 320, height: 740 } })) {
    const context = await browser.newContext({ viewport, ignoreHTTPSErrors: true });
    const page = await context.newPage(); const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(base); await page.waitForSelector('.system-card');
    await page.waitForFunction(() => !document.getElementById('auth-message').textContent.includes('Checking'));
    assert.equal(await page.locator('.system-card').count(), 3);
    assert.equal(await page.locator('#resources').isVisible(), false);
    const unauthorized = await context.request.get(base + '/api/systems'); assert.equal(unauthorized.status(), 401);
    const guideDenied = await context.request.get(base + '/setup-guide.pdf'); assert.equal(guideDenied.status(), 401);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.screenshot({ path: `${output}/screenshots/${name}-signed-out.png`, fullPage: true });
    const signedOutAccessibility = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
    assert.deepEqual(signedOutAccessibility.violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), [], 'Signed-out accessibility violations');
    const token = await signLocal(config, 'bmes-session', { sub: '101' }, 1800);
    await context.addCookies([{ name: SESSION_COOKIE, value: token, url: base, secure: true, httpOnly: true, sameSite: 'Lax' }]);
    await page.reload(); await page.waitForSelector('#resources:not([hidden])');
    assert.equal(await page.locator('.system-card').count(), 3);
    assert.equal(await page.getByRole('link', { name: /Open Sentry chat/ }).getAttribute('href'), 'https://t.me/BMESS_ii_bot');
    assert.equal(await page.getByRole('link', { name: /Open Argus chat/ }).getAttribute('href'), 'https://t.me/Bluemoonsecuritybot');
    assert.equal(await page.getByRole('link', { name: /Open Ranger chat/ }).getAttribute('href'), 'https://t.me/BmessIII_Bot');
    assert.equal(await page.locator('#watchtower').getAttribute('href'), 'https://t.me/DDKWatchtowerBot');
    assert.equal(await page.locator('.pill').filter({ hasText: 'Status not verified' }).count(), 3);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const guide = await context.request.get(base + '/setup-guide.pdf'); assert.equal(guide.status(), 200); assert.ok(guide.headers()['content-type'].includes('application/pdf'));
    await page.screenshot({ path: `${output}/screenshots/${name}-signed-in.png`, fullPage: true });
    const accessibility = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
    assert.deepEqual(accessibility.violations.map(v => ({ id: v.id, impact: v.impact, nodes: v.nodes.map(n => n.target) })), [], 'Accessibility violations');
    await page.getByRole('button', { name: 'Sign out', exact: true }).click();
    await page.waitForSelector('#signin:not([hidden])');
    assert.equal((await context.request.get(base + '/api/systems')).status(), 401);
    assert.deepEqual(errors, []);
    results.push({ viewport: name, shell: 'pass', authorization: 'pass', signedInCards: 'pass', guide: 'pass', horizontalOverflow: false, logout: 'pass', accessibilityViolations: accessibility.violations.length, pageErrors: errors });
    await context.close();
  }
  const station = await browser.newContext({ ignoreHTTPSErrors: true });
  await station.addCookies([{ name: SESSION_COOKIE, value: await signLocal(config, 'bmes-session', { sub: '102' }, 1800), url: base, secure: true, httpOnly: true, sameSite: 'Lax' }]);
  const page = await station.newPage(); await page.goto(base); await page.waitForSelector('#resources:not([hidden])');
  assert.equal(await page.locator('.system-card').count(), 1); assert.equal(await page.locator('#role').innerText(), 'Shared station');
  assert.equal((await station.request.post(base + '/api/approve')).status(), 403);
  results.push({ stationScope: 'pass', stationApprovalDenied: 'pass' }); await station.close();

  // Only this error-handling section simulates popup windows/messages.
  // The production popup parser and local Worker still process every result.
  const recovery = await browser.newContext({ ignoreHTTPSErrors: true });
  await recovery.addInitScript(() => {
    window.open = url => {
      window.testPopupCount = (window.testPopupCount || 0) + 1; window.testPopupUrl = url;
      if (window.testPopupBlocked) return null;
      const popup = { closed: false, close() { this.closed = true; }, focus() {} };
      window.testPopupCallback = value => {
        const event = new MessageEvent('message', { origin: 'https://oauth.telegram.org', data: { event: 'auth_result', ...(value?.id_token ? { result: value.id_token } : { error: 'popup_closed' }) } });
        Object.defineProperty(event, 'source', { value: popup }); window.dispatchEvent(event);
      };
      return popup;
    };
  });
  const loginPage = await recovery.newPage();
  await loginPage.clock.install();
  await loginPage.goto(base);
  await loginPage.waitForFunction(() => !document.getElementById('login').disabled);
  await loginPage.locator('#login').click();
  assert.equal(new URL(await loginPage.evaluate(() => window.testPopupUrl)).searchParams.get('origin'), base);
  assert.equal(await loginPage.locator('#login').isDisabled(), true);
  await loginPage.evaluate(() => window.testPopupCallback(null));
  await loginPage.waitForFunction(() => !document.getElementById('login').disabled);
  assert.match(await loginPage.locator('#auth-message').innerText(), /not completed/);
  await loginPage.evaluate(() => { window.testPopupBlocked = true; });
  await loginPage.locator('#login').click();
  assert.match(await loginPage.locator('#auth-message').innerText(), /Allow the sign-in window/);
  assert.equal(await loginPage.locator('#login').isDisabled(), false);
  await loginPage.evaluate(() => { window.testPopupBlocked = false; });
  await loginPage.locator('#login').click();
  await loginPage.clock.fastForward(121_000);
  assert.match(await loginPage.locator('#auth-message').innerText(), /timed out/);
  assert.equal(await loginPage.locator('#login').isDisabled(), false);
  const attempts = await loginPage.evaluate(() => window.testPopupCount);
  await loginPage.locator('#login').click();
  await loginPage.waitForFunction(() => document.getElementById('auth-message').textContent.includes('Sign-in is ready'));
  assert.equal(await loginPage.evaluate(() => window.testPopupCount), attempts, 'Challenge refresh must wait for a fresh user gesture before opening a popup');
  await loginPage.locator('#login').click();
  await loginPage.evaluate(() => window.testPopupCallback({ id_token: 'forged-identity', user: { id: 101, role: 'admin' } }));
  await loginPage.waitForFunction(() => !document.getElementById('login').disabled);
  assert.match(await loginPage.locator('#auth-message').innerText(), /could not be verified/);
  assert.equal((await recovery.request.get(base + '/api/systems')).status(), 401);
  results.push({ simulatedPopupMessages: true, explicitTelegramOrigin: 'pass', cancelledSignIn: 'pass', blockedPopup: 'pass', popupTimeoutAndRetry: 'pass', forgedBrowserIdentityDenied: 'pass' });

  await recovery.addCookies([{ name: SESSION_COOKIE, value: await signLocal(config, 'bmes-session', { sub: '101' }, 1800), url: base, secure: true, httpOnly: true, sameSite: 'Lax' }]);
  await loginPage.reload(); await loginPage.waitForSelector('#resources:not([hidden])');
  await recovery.route(base + '/api/auth/logout', route => route.abort('internetdisconnected'));
  await loginPage.locator('#logout').click();
  await loginPage.waitForFunction(() => document.getElementById('auth-message').textContent.includes('Sign-out could not be confirmed'));
  assert.equal(await loginPage.locator('#resources').isVisible(), false);
  assert.equal(await loginPage.locator('#logout').isVisible(), true);
  await recovery.unroute(base + '/api/auth/logout');
  await loginPage.locator('#logout').click();
  await loginPage.waitForFunction(() => document.getElementById('auth-message').textContent === 'You are signed out.');
  assert.equal((await recovery.request.get(base + '/api/systems')).status(), 401);
  results.push({ simulatedNetworkFailure: true, interruptedLogoutAndRetry: 'pass' });
  await recovery.close();
  results.push(...await checkWatchtower(browser, env, output));
} finally { await browser.close(); }
const report = { observedAt: new Date().toISOString(), appVersion: JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')).version, environment: 'Local Wrangler shell/auth; command API uses actual Worker handlers and Python HTTP through a loopback-only transport seam; synthetic sessions and disposable SQLite; Chromium emulation, not physical-device acceptance', results };
writeFileSync(output + '/browser-results.json', JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify(report, null, 2));
