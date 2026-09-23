# Evidence boundaries

Captured September 23, 2026. These files contain sanitized test/deployment output; no credential values, personal roster, cookies, identity tokens or footage are included.

- `unit-tests.txt`: 15 passing local cryptographic/HTTP authorization tests against synthetic identities. The Telegram key used for positive test identities exists only inside the test process; production resolves only Telegram's fixed JWKS endpoint.
- `build.txt`: v0.1.1 `npm run build`; exact original PDF checksum and Wrangler dry-run. This command does not publish a Worker.
- `dependency-audit.txt`: installed dependency audit result.
- `browser-results.json`: actual local Wrangler Worker plus Chromium at desktop/iPad/phone/narrow-phone viewport sizes. Synthetic signed sessions exercise real protected endpoints. Only the explicit popup/error section substitutes SDK callbacks; it cannot authenticate a forged identity.
- `live-domain-check.json`: real Chromium request to the connected custom domain. It was serving v0.1.0, with sign-in unavailable and protected routes rejected. This verifies the shell and denial boundary only.
- `cloudflare-inventory.json`: read-only Worker binding names/types, domain mapping and deployment/version IDs. No binding values or API credentials are recorded.

Local screenshots are in `/home/astro/Projects/bmes-controls/.local/browser-runs/run-5EvPe8/screenshots/`. They contain synthetic app sessions, not staff identities. They were visually inspected at desktop and narrow-phone sizes; automated layout and accessibility checks cover all four sizes.

`live-domain-v0.1.1.json` and `deployment-v0.1.1.json` add proof of the later v0.1.1 connected Git deployment from `db47d9c`: Cloudflare version `e36501bc-328b-47ba-a00c-c10e07bb4c28`, live shell 200, sign-in still unavailable and protected resources denied. Earlier unversioned records remain historical evidence of v0.1.0.

The `*-v0.1.2` files and `browser-v0.1.2.json` verify the dark interface requested next. Four viewports and all 15 security tests pass, as does the dry-run build. Screenshots are under `.local/browser-runs/run-J6C0fB/screenshots/`. These are local acceptance records; the post-push deployment result is recorded separately under `/home/astro/BMES-run/` so recording a deployment does not itself trigger another build.

No manual deployment, webhook update, database migration, remote bot change or production repair was performed in this scoped app work.
