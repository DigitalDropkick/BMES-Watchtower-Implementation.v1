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

The statement above describes the v0.1 releases. For v0.2.0, Addam specifically approved a new authenticated Watchtower bridge/path and its dedicated Worker secret. `bridge-live-v0.2.0.json` records signed health and denial checks, with no production operational command. The host-local installation backup is documented in `bridge/README.md`; existing bot/recording services were not restarted.

`unit-tests-v0.2.0.txt` contains 20 passing Worker tests. `bridge-tests-v0.2.0.txt` contains 15 passing Python checks and an actual JS-to-Python/native-function integration using disposable SQLite. `browser-v0.2.0.json` records four shell viewport sizes plus real command handler flows at desktop/phone sizes, with synthetic sessions, a loopback transport seam and no production data. `build-v0.2.0.txt` is a successful dry-run only. None of these is real Telegram staff acceptance or camera/recipient proof.

`popup-tests-v0.2.1.json` records the 23 passing Worker/client tests after fixing Telegram's explicit-origin request. `browser-v0.2.1.json` and `build-v0.2.1.txt` pass after that repair. The live configured v0.2.0 denial checks and post-push deployment records remain under `/home/astro/BMES-run/`. Runtime sign-in secrets were explicitly approved and installed at 13:43 UTC. The first real popup failure (`origin required`), subsequent endpoint response (`Bot domain invalid`) and owner-side registration gate are recorded in `docs/PROGRESS.md`; neither error was counted as a completed login.

`verification-v0.2.4.json` records 26 passing app/runtime tests, 15 Python tests, actual workerd-to-Python/native integration, build and browser checks. The new runtime regression failed before the redirect-option fix and passed afterward. `deployment-v0.2.4.json` and `live-v0.2.4.json` record the connected Git deployment, matching public assets, live denial checks and explicit owner acceptance of a timestamped Watchtower overview and system statistics. `bridge-readonly-v0.2.4.json` records read-only production schema/snapshot checks without impersonating a staff actor. It does not claim camera coverage, notification receipt or a production mutation.
