# Evidence boundaries

Captured September 23, 2026. These files contain sanitized test/deployment output; no credential values, personal roster, cookies, identity tokens or footage are included.

- `unit-tests.txt`: 15 passing local cryptographic/HTTP authorization tests against synthetic identities. The Telegram key used for positive test identities exists only inside the test process; production resolves only Telegram's fixed JWKS endpoint.
- `build.txt`: v0.1.1 `npm run build`; exact original PDF checksum and Wrangler dry-run. This command does not publish a Worker.
- `dependency-audit.txt`: installed dependency audit result.
- `browser-results.json`: actual local Wrangler Worker plus Chromium at desktop/iPad/phone/narrow-phone viewport sizes. Synthetic signed sessions exercise real protected endpoints. Only the explicit popup/error section substitutes SDK callbacks; it cannot authenticate a forged identity.
- `live-domain-check.json`: real Chromium request to the connected custom domain. It was serving v0.1.0, with sign-in unavailable and protected routes rejected. This verifies the shell and denial boundary only.
- `cloudflare-inventory.json`: read-only Worker binding names/types, domain mapping and deployment/version IDs. No binding values or API credentials are recorded.

Local screenshots are in `/home/astro/Projects/bmes-controls/.local/browser-runs/run-5EvPe8/screenshots/`. They contain synthetic app sessions, not staff identities. They were visually inspected at desktop and narrow-phone sizes; automated layout and accessibility checks cover all four sizes.

The existing Git integration performed the v0.1.0 deployment. The inventory here predates publication of v0.1.1; it is not evidence that the new version is live. Addam subsequently clarified that he is waiting for the build-ready signal, and the verified update is ready for the existing Git build. No manual deployment, webhook update, database migration, remote bot change or production repair was performed in this scoped app work.
