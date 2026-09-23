# v0.3.0 — local checkpoint and release authorization

**Publication authorized September 23, 2026.** This document originally recorded Addam's local-only hold. He subsequently explicitly requested adding the approved staff ID, pushing to GitHub, and confirming publication before the meeting. That later instruction releases the hold for the tested Watchtower-backed pages. Direct agent connections remain deferred.

Branch: `feature/system-control-pages` in `/home/astro/Projects/bmes-controls` on the Acer.

The primary case buttons open per-system pages with three Watchtower questions: system status, recorded setup checks, and available recording evidence. Results stay in the page. Existing permitted native operations remain behind explicit administrator confirmation. Telegram is a secondary link. These are Watchtower-backed reads/operations, not a conversational-agent relay or a fresh camera scan.

Validation: 27 app/runtime tests, `npm run build` (dry-run only), and browser checks passed. Desktop and 320px page navigation, preset results, refresh/reload, access scope, cancellation, simulated outage/reconnect and sign-out passed with synthetic identities and disposable SQLite. No live operations were exercised. Evidence is in `docs/evidence/*v0.3.0-local.json`; screenshots are in `.local/browser-runs/run-MpMibP/screenshots/`.

Commands for later local verification: `npm test`, `npm run build`, `npm run test:browser`. `npm run dev` serves the local shell; it does not bypass Telegram or grant production access. Do not install production secrets into test fixtures.

Pending: verified direct agent transports for Argus/Sentry/Ranger and real device acceptance. Do not expose an agent gateway or change Telegram polling/webhooks to bypass that integration work. Publication evidence is recorded separately under `/home/astro/BMES-run/` after the connected Git build completes.

Rollback: preserve this branch. For a published app regression, revert the page change through the same Git build to the v0.2.4 code baseline `688cbd0`; preserve the newly approved runtime roster. Production bridge backups remain at the paths in `bridge/README.md`. Staff enrollment has fresh host-local database/configuration backups; restore only the affected entry when reverting enrollment, never the whole older database.
