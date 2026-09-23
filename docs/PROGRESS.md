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
- [x] Addam clarified that he is waiting for the build-ready signal (“building when you say i can”). The reviewed v0.1.1 is ready for the authorized push to main; the connected Cloudflare build owns deployment. No separate manual deploy is run.
- [ ] Add the two runtime secrets and register BotFather allowed origin. Configuration inventory at 12:29 UTC contained only ASSETS and TELEGRAM_CLIENT_ID; no secrets or APP_ORIGIN were installed by this work.
- [ ] Complete actual staff and unauthorized-account sign-in tests on the physical iPad/phone. No employee identity, bot response, notification delivery, camera health or recording is claimed as verified.

Evidence is in `docs/evidence/`; per-feature implementation states are in `features.csv`. Full local screenshots and isolated browser-run logs are under `.local/browser-runs/run-5EvPe8/`. Failed initial checks were corrected: a local dotenv quoting issue prevented the test roster from parsing, and the first accessibility pass found low card-number contrast. The final isolated runner avoids the dotenv issue and all listed browser checks pass.

BotFather allowed-origin registration, Worker secrets, actual staff login and physical-device testing remain external gates. Addam owns the Cloudflare Git connection and routes. No manual deployment or webhook change is authorized by this narrowed task. No recorder, camera, database, remote bot handler, approval rule, or existing motion-alert service was changed. The older discovery files and recovery bundle remain intact.
