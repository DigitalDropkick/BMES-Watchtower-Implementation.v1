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

## Owner login trial — 14:24 UTC, still blocked

Addam registered the domain through BotFather's classic Domain control and reported approving the Telegram request and seeing his profile picture inside the Telegram popup. He then clarified that the BMES cards still say “Sign in to open chat”; retries briefly open a white popup and report “Sign-in was not completed.” This supersedes the initial interpretation that website sign-in had succeeded. A genuine authenticated BMES session and app command are still unverified.

Fresh anonymous Chromium verification at 14:24:49 UTC confirmed that the deployed v0.2.1 popup now opens Telegram's phone/approval form for the correct domain and Watchtower bot, without “Bot domain invalid.” The served form uses `oauth-old.css`, `/js/oauth.js` and `/auth/request` and `/auth/login` calls with `bot_id` and `origin`. Telegram's legacy SDK accepts an object result; the app currently accepts only a signed OIDC token string. No private identity payload was captured. This is a confirmed protocol discrepancy and a likely explanation of the owner-side failure, pending the actual return-format/configuration check.

The owner has been asked to open BotFather's management mini app using its Open button and check for Login Widget/Web Login, distinct from the chat's Domain button. Domain registration was also applied to the three system bots by the owner; BMES itself still uses only Watchtower for identity. No bot handler, webhook, service, secret, or role was changed during this diagnosis. Live unsigned `/api/systems` and `/api/watchtower` still return 401. Watchtower Telegram, field receiver, heartbeat and the controls bridge remain active; the bridge reports zero restarts. These service checks do not prove bot replies or camera coverage.

At 10:35 EDT the owner found **Login Widget → Switch to OpenID Connect Login**, whose confirmation explicitly states that it permanently disables the legacy website-login method. This is the missing migration setting for the already deployed OIDC verifier. The owner was instructed to apply it only to Watchtower, register the exact origin and trailing-slash redirect, and retain RS256. Saving this configuration and completing a genuine BMES session still require verification.

A compatibility draft begun during diagnosis is preserved in local branch `fix/telegram-widget-login`, commit `a868057`, clearly marked WIP. It is incomplete, untested, unpushed and not installed. Main has returned to the existing v0.2.1 code. No production service, credential or access rule was changed by that draft. Do not deploy it as a release.

The owner switched Watchtower to OpenID Connect and registered the browser origin and redirect URLs. Telegram now completes its approval flow, but the app rejects server verification. A private comparison of the owner-provided Desktop credential file confirmed the public client ID matches the deployed configuration; no secret was printed, copied into source or installed. v0.2.2 adds fixed diagnostic codes for signature/key/claim/nonce failures, retaining all existing verification and authorization checks. It does not claim successful staff login.

## Signed Telegram ID format repair — v0.2.3

v0.2.2 was pushed as `21f4d56` and its connected Cloudflare build succeeded. Live verification at 14:51 UTC matched the app asset; unsigned system requests and a malformed identity were rejected with 401. Addam's next genuine attempt displayed `TG_PROFILE_ID`, proving that the production verifier had already accepted the RS256 signature, issuer, audience, timestamps, required claims and nonce before rejecting the profile ID representation.

v0.2.3 accepts the signed numeric `id` as either a positive safe integer or its exact canonical decimal string. It continues to reject whitespace, leading zeros, exponent/decimal forms, negative/fractional/unsafe numbers, objects and booleans. It never substitutes the opaque `sub` or a username. Roster membership, revocation and system/role checks remain unchanged. All 25 tests and the build pass, including a full signed-string-ID HTTP login/session/scoped-read test and denial cases. The complete browser checks also pass with zero reported accessibility violations or page errors; evidence is `docs/evidence/browser-v0.2.3.json`. Actual owner acceptance remains the next check after the connected deployment.


## Watchtower transport repair — v0.2.4

Addam confirmed genuine BMES sign-in on v0.2.3 and opened the correct Argus Telegram chat. The subsequent command-center screenshot showed only the selector and reconnect button with `watchtower_connection_failed`; this is not successful command acceptance.

The installed bridge is active with zero restarts, its public unsigned path returns 401, and the relevant database columns exist. Reproduction inside the installed Cloudflare workerd 2026-09-21 runtime proved that `redirect: error` throws before making a request. Earlier Node transport tests accepted that option and missed this runtime difference. The new runtime regression failed with the same 503 before the fix, then passed after changing to manual redirect handling with an explicit refusal of all 3xx responses. Signed requests are never forwarded to a redirect destination.

- [x] Correct only the Worker transport; no host service, route, secret, database, bot or camera change.
- [x] 26 Worker/client/runtime tests pass, including actual HMAC validation, five redirect statuses receiving no follow-up, and staff mutation denial before transport.
- [x] 15 Python bridge/installer tests pass. The existing native integration now runs its JS adapter inside workerd, reaches the real Python fixture over HTTP, and passes scoped reads, native setup, idempotency and evidence-gate denial with synthetic identities/disposable data.
- [x] Build passes; original guide hash unchanged. Browser checks pass at four widths and through the existing command workflows with zero accessibility violations or page errors; these are local/emulated tests.
- [x] Review code diff and preserve the earlier documentation/evidence work and unshipped legacy-login draft branch.
- [x] Push `688cbd0` through the authorized main/Git connection. Cloudflare build succeeded; v0.2.4 live at 15:11:50 UTC, version `4fd297c5-ff8a-411a-9571-e1b139826517`. Four deployed assets match source; unsigned APIs/PDF and forged login still return 401.
- [x] Owner refreshed to v0.2.4 and confirmed the commands appear, System overview returns a timestamped report, and selected-system statistics display correctly and change as he clicks through. Camera and recipient evidence remain separate acceptance checks.

Local browser evidence: `.local/browser-runs/run-VZyHWl/`. Sanitized records: `docs/evidence/browser-v0.2.4.json` and `verification-v0.2.4.json`. Application rollback is through the connected Git build or Cloudflare previous version; v0.2.3 retains working identity but has the known command transport defect. The production bridge backup/rollback locations remain unchanged.

Read-only production inspection under the bridge service account also passed the installed snapshot function for all three BMES cases and the exact delivery/history queries. Recorded states were Argus DEPLOYED, Sentry DEPLOYED and Ranger TRANSIT. All three lack current strict recording proof (Argus/Sentry have no field report in this table; Ranger’s report is from September 21). This is not proof that cameras are offline or recording has stopped. The app action-receipt table still had zero rows at inspection. No production operation, roster, service, route, secret or database change was made during this repair. Staff enrollment instructions are in `docs/STAFF-ACCESS.md`; actual new IDs and approved roles/scopes have not yet been supplied.


## Per-system question pages — v0.3.0, LOCAL ONLY

Addam requested system-specific pages with preset questions/actions and answers in the webapp, then explicitly instructed: build and save locally on the Acer, do not push or deploy. That hold supersedes all earlier deployment authorization for this change. Do not publish automatically when devices appear online; wait for Addam to resume the release.

- [x] Add `/systems/argus`, `/systems/sentry`, `/systems/ranger` using the existing authenticated API and strict role/system checks. Primary home-card actions now open these pages; Telegram remains a secondary link.
- [x] Three preset questions use the real Watchtower system report, readiness checklist and strict submitted-evidence review. Results and expandable request steps appear in the page. They do not claim to contact the case’s conversational agent or run a new camera scan.
- [x] Keep administrative operations separate and collapsed, with existing confirmation, current-state, evidence and two-person gates. Viewer/station scope is unchanged.
- [x] Verify routing, reload, selected-report refresh, switching systems, clearing previous results after failed reconnect, reconnect recovery, cancellation without a state change, sign-out clearing and out-of-scope page/API denial.
- [x] 27 Worker/client/runtime tests, build and browser tests pass. Original guide hash unchanged. Four home viewports and desktop/320px system-page views pass accessibility/overflow checks; real Worker handlers reach the Python/native fixture with synthetic users and disposable data.
- [x] Preserve and locally checkpoint the prior v0.2.4 acceptance and staff-access notes. No deployment or production configuration, secret, bot, recorder or database change.
- [ ] Future owner-authorized release and physical-device acceptance after all systems are available.
- [ ] Direct conversational-agent question/reply integration and any new case-side command sequences require a separate verified adapter and permission review. Read-only Sentry inspection found a token-authenticated loopback gateway with chat-completions enabled and a listener; no model request was sent and no case connection was installed. Argus/Ranger interfaces remain unverified.

Final local browser evidence: `.local/browser-runs/run-MpMibP/`; sanitized results: `docs/evidence/browser-v0.3.0-local.json` and `verification-v0.3.0-local.json`. The currently published release remains v0.2.4 from `688cbd0`; the new v0.3.0 pages must not be described as live in the staff training sheet.

## Authorized v0.3.0 publication and staff enrollment

Addam explicitly requested enrolling one additional approved numeric Telegram sender, then pushing and confirming publication. Enrolled as a viewer for Argus/Sentry/Ranger; no administrative or approval role was granted. Existing staff rows and rules are preserved.

- [x] Consistent Watchtower SQLite backup with quick_check=ok at `/opt/bmes-controls-bridge/backups/staff-access-20260923T164955Z/`; one row added, existing five rows unchanged. No service restart.
- [x] Protected app roster backup at `.local/access-backups/20260923T164614Z/`; schema and assigned scope validated; Cloudflare AUTHORIZED_USERS_JSON update succeeded through existing authentication. No other secret or code binding changed by this operation. Actual staff sign-in remains a human acceptance check.
- [x] Re-run 27 tests and dry-run build; both pass. Initial sandbox prevented the local runtime test from starting; same suite passed outside the sandbox.
- [x] Re-run browser tests: `.local/browser-runs/run-PZTgBY/`; four home viewports and desktop/320px system pages pass, including role scope, actual fixture results, denied mutations, cancellation, outage/reconnect and logout. No page errors, overflow or automated accessibility violations.
- [x] Review source diff. No code changes needed after this verification.
- [ ] Confirm connected Git build and deployed source hashes; final live evidence is saved under `/home/astro/BMES-run/`.
- [ ] Actual new staff login/report and direct Telegram conversation acceptance. Case-side enrollment is separate from web access; unreachable cases remain explicit follow-up items.

No native production operation, camera scan, notification delivery or human approval was simulated. Roll back enrollment by reverting only the added roster/config entries using the protected records; do not restore the whole database over newer monitoring data.

Sentry sender configuration: added only the approved ID to `channels.telegram.allowFrom`, preserving explicit owner and group rules. Host-local backup: `/home/bmess-ii/.openclaw/backups/staff-access-20260923T165313Z/`. No manual service restart. Argus (`bmesecurity-SER`) and Ranger (`bmess-iii`) report offline in the existing tailnet inventory; their local bot allowlists remain pending reachable hosts. All three systems are included in the new user’s web report scope.
