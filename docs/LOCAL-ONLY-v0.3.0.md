# v0.3.0 — local checkpoint only

**Do not push, merge to main or deploy.** Addam explicitly placed this work on hold for publication until the systems are available and he resumes the release. Existing live v0.2.4 is unaffected.

Branch: `feature/system-control-pages` in `/home/astro/Projects/bmes-controls` on the Acer.

The primary case buttons open per-system pages with three Watchtower questions: system status, recorded setup checks, and available recording evidence. Results stay in the page. Existing permitted native operations remain behind explicit administrator confirmation. Telegram is a secondary link. These are Watchtower-backed reads/operations, not a conversational-agent relay or a fresh camera scan.

Validation: 27 app/runtime tests, `npm run build` (dry-run only), and browser checks passed. Desktop and 320px page navigation, preset results, refresh/reload, access scope, cancellation, simulated outage/reconnect and sign-out passed with synthetic identities and disposable SQLite. No live operations were exercised. Evidence is in `docs/evidence/*v0.3.0-local.json`; screenshots are in `.local/browser-runs/run-MpMibP/screenshots/`.

Commands for later local verification: `npm test`, `npm run build`, `npm run test:browser`. `npm run dev` serves the local shell; it does not bypass Telegram or grant production access. Do not install production secrets into test fixtures.

Pending: verified direct agent transports for Argus/Sentry/Ranger, real device acceptance, and explicit permission to publish. Do not expose an agent gateway or change Telegram polling/webhooks to bypass that integration work.

Rollback: production needs none because this branch was not published. Keep this branch and use a separate clean checkout of main/688cbd0 to inspect the live baseline; do not reset or discard these changes. Production bridge backups remain at the paths in `bridge/README.md`.
