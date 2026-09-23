# Scoped implementation record

2026-09-23 — scope narrowed to the separate bmes-controls Worker app. Addam confirmed using the existing private, initially empty `DigitalDropkick/BMES-Watchtower-Implementation.v1` repository. No separate competing repository/deployment was created. Local empty baseline was inspected before edits. Source is on main as explicitly requested.

- [x] Read recovery handoff; preserve earlier workspace and recovery bundle.
- [x] Verify Watchtower and Sentry bot identities with read-only getMe.
- [x] Read actual Watchtower roster; preserve admin/station/viewer scope.
- [x] Implement server Telegram OIDC checks, secure sessions and fail-closed authorization.
- [x] Build three large responsive case cards and authenticated original setup guide.
- [x] Keep live status unavailable; expose no fake action handlers.
- [x] Push runnable first version and immediately report exact build settings: `13cfdc888479a76e29182a702640b874fc87375a` on main, v0.1.0. The connected Cloudflare build succeeded and published version `bfa4f08d-df93-499a-ad15-dd2343d722a4` at 12:11 UTC. No manual deploy was run.
- [x] Verify Argus and Ranger public Telegram identities after Addam supplied the exact usernames. All four bot links are present in local v0.1.1.
- [x] Confirm Addam's connected domain through Cloudflare and a real Chromium request: `https://control.bluemoonestatesales.net`. Local v0.1.1 targets this exact origin.
- [x] Fifteen security/authorization tests pass, including full HTTP nonce-to-session exchange with synthetic signed Telegram identities and denial of forged/expired/duplicate sessions.
- [x] Original guide hash and Wrangler 4.136.3 dry-run build pass. Dependency audit: zero vulnerabilities.
- [x] Chromium checks pass at 1440, 834, 390 and 320 pixels wide: signed-out and signed-in layout, server authorization, scoped station navigation, guide access and logout. No horizontal overflow or page errors; automated WCAG checks reported zero violations after fixing small card-number contrast.
- [x] Simulated SDK cancellation, blocked popup, timeout/retry, forged callback identity and interrupted logout/retry checks pass. These do not prove a real Telegram login.
- [x] Review changes and document reproducible test commands, sanitized evidence, exact configuration gates, rollback and the physical-device acceptance script.
- [x] Addam clarified that he is waiting for the build-ready signal (“building when you say i can”). v0.1.1 was pushed as `db47d9c6cb21ee18f5471b197cadcd15a1b26e74`; the connected Git build succeeded. Cloudflare version `e36501bc-328b-47ba-a00c-c10e07bb4c28` was live at 12:35 UTC with the shell returning 200 and protected resources rejected until sign-in is configured. No separate manual deploy was run.
- [ ] Add the two runtime secrets and register BotFather allowed origin. Configuration inventory at 12:29 UTC contained only ASSETS and TELEGRAM_CLIENT_ID; no secrets or APP_ORIGIN were installed by this work.
- [ ] Complete actual staff and unauthorized-account sign-in tests on the physical iPad/phone. No employee identity, bot response, notification delivery, camera health or recording is claimed as verified.

Evidence is in `docs/evidence/`; per-feature implementation states are in `features.csv`. Full local screenshots and isolated browser-run logs are under `.local/browser-runs/run-5EvPe8/`. Failed initial checks were corrected: a local dotenv quoting issue prevented the test roster from parsing, and the first accessibility pass found low card-number contrast. The final isolated runner avoids the dotenv issue and all listed browser checks pass.

BotFather allowed-origin registration, Worker secrets, actual staff login and physical-device testing remain external gates. Addam owns the Cloudflare Git connection and routes. No manual deployment or webhook change is authorized by this narrowed task. No recorder, camera, database, remote bot handler, approval rule, or existing motion-alert service was changed. The older discovery files and recovery bundle remain intact.

## Dark interface update — v0.1.2

At Addam's request, changed the interface to navy/graphite panels, blue controls, stronger sans-serif headings and technical labels. Amber continues to identify unavailable status. Authentication and permissions are unchanged. Fifteen existing security tests, the dry-run build and all four browser viewport checks pass; automated accessibility reports zero violations. Desktop and phone screenshots were visually reviewed. Evidence: `docs/evidence/browser-v0.1.2.json`, `unit-tests-v0.1.2.txt`, `build-v0.1.2.txt`. Screenshots: `.local/browser-runs/run-J6C0fB/screenshots/`.

## Next authorized phase

Addam requested a bot command panel after the dark interface is served: list the relevant custom operations bot, show understandable color-coded commands and run their actual sequences through scoped app actions. Trace the existing source handlers and backend transport before exposing executable buttons. Addam confirmed the command panel targets `@DDKWatchtowerBot`. Preserve DD/BMES separation, existing approval rules, active recording and Telegram webhook/polling ownership.

## Functionality release — v0.2.0

The dark v0.1.2 build was pushed as `09a5fe6` and verified live through Chromium. Its Cloudflare version is `a7e2ce75-eb47-44d1-97dd-ff68bec40f04`. The work below follows Addam's functionality-first direction and specific approval to install the new Watchtower bridge and route.

- [x] Inspect installed bot handlers, database schemas, roles, native readiness functions and exact existing Caddy paths. No old-dashboard search resumed.
- [x] Implement dedicated signed bridge with replay rejection, current Watchtower role checks, BMES system scope and atomic/idempotent native operations.
- [x] Preserve viewer/station restrictions, two-distinct-person approval, automatic recording evidence and independent live-view checks. Existing staff roster has one administrator; no second approver was invented or enrolled.
- [x] Implement color-coded commands, scoped case selection, actual step/results display, explicit mutation confirmation and stale-state protection.
- [x] Connect case cards to actual backend reports; reset them to unverified when the response fails or contains unauthorized system data.
- [x] Fix a browser-discovered defect: card refresh reset the selected case. The selection is now retained and covered by the desktop/phone workflow checks.
- [x] Pass 20 Worker tests, 15 Python bridge/installer tests, real JS-to-Python/native-function integration, four shell viewports, desktop/phone command workflows and automated accessibility (zero violations). Tests use disposable databases and synthetic identities. Final local evidence: `docs/evidence/*v0.2.0*`; screenshots `.local/browser-runs/run-1QSjUE/screenshots/`.
- [x] Pass `npm run build` with Wrangler dry-run and original PDF hash. No dependency upgrades.
- [x] Install the specifically approved bridge at 13:30 UTC after a consistent database/config backup. Backup: `/opt/bmes-controls-bridge/backups/20260923T133040Z/` on Watchtower. Add only `bmes_controls_actions`; preserve existing rows and services.
- [x] Verify live signed health 200, unsigned 401, replay 409 and invalid identity 403. No real-user identity was fabricated and no production state-changing command was executed. Bot/field receiver/heartbeat/Caddy PIDs and activation times were unchanged; monitoring timer remained active.
- [x] Install the approved dedicated `WATCHTOWER_BRIDGE_SECRET` on bmes-controls. This configuration action published a Worker version with the same existing app code; the functionality code still follows Git deployment.
- [x] Run guarded rollback preflight on the actual host; it passed without applying rollback. Do not restore a whole old production database.
- [x] Push functionality release `026dc1665cba50369dac2534a5e712cd75dffa7f` to main. Connected Cloudflare build succeeded; v0.2.0, version `6f0f216f-cac9-4639-a801-ce1150eb6cdb`, verified live at 13:41 UTC. Asset hashes matched source.
- [x] Receive explicit approval for and install `SESSION_SECRET` and `AUTHORIZED_USERS_JSON` at 13:43 UTC after a fresh role/membership comparison. Live config enables sign-in; protected APIs/PDF, forged identities and forced admin requests return 401. No values entered Git/browser/chat.
- [ ] Addam completes BotFather Allowed URLs for `https://control.bluemoonestatesales.net` and confirms real authorized/unauthorized account behavior.
- [ ] Complete physical iPad/phone and real staff command acceptance. Actual camera health, notification recipient receipt and a human-approved production operation remain unverified.

Earlier browser attempts exposed test sequencing assumptions (a dialog was not awaited; a second setup correctly hit the existing active-cycle gate). The final tests wait for visible confirmation and use a separate disposable case per viewport. These failures were not counted as passes. Initial Cloudflare read returned an expired OAuth 401; the existing Wrangler login refreshed successfully and the approved secret operation then succeeded. No new account or paid service was created.

## Telegram popup repair — v0.2.1

The first actual production popup returned `origin required`. Inspection of Telegram's published SDK showed its `post_message` request included `redirect_uri` but omitted `origin`. A real read-only request with an explicit origin progressed to `Bot domain invalid`; changing the Referrer header did not resolve it. This was not treated as a successful login.

The app now uses a small local popup adapter for the same public protocol, supplying the exact origin, server nonce, profile-only scope and redirect URI without query parameters. It accepts messages only from `https://oauth.telegram.org` and the exact opened window, cleans up cancellation/timeouts, and forwards only the signed token to the unchanged server verifier. Three regression tests cover origin/nonce, wrong-origin/window spoofing, duplicate responses, cancellation and blocked popups. All 23 Worker/client tests pass. BotFather allowed-origin registration and real human acceptance remain separate, unverified gates.

Pushed as `5d9641adcfc65281019bd07e802b8838acd26620`. Cloudflare's connected build succeeded, version `1cce8599-d5e0-4de4-a427-5319727acb86`. Live Chromium verification at 13:56 UTC: shell 200, app 0.2.1, all four checked asset hashes match source, all three runtime secrets present, unsigned protected routes and forced admin mutation 401, no page errors. The actual popup includes the correct origin and nonce and now returns `Bot domain invalid`, not `origin required`. It has no sign-in form yet. This is a specific external BotFather registration gate, not completed login acceptance. Evidence: `docs/evidence/live-v0.2.1.json` and `deployment-v0.2.1.json`.

Next owner action: in @BotFather, choose @DDKWatchtowerBot → Login Widget → Allowed URLs and save `https://control.bluemoonestatesales.net`. Confirm Client ID `8923469311` and RS256. Then sign in on the actual staff device and start with read-only Watchtower reports. No Cloudflare API key or bot token is needed. Remaining operational proof requires actual field evidence, real recipient/device checks and the existing approval process; none is invented for the demonstration.
