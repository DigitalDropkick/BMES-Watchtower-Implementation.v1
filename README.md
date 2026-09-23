# BMES controls

Private Blue Moon staff web app. Repository: https://github.com/DigitalDropkick/BMES-Watchtower-Implementation.v1. Local project: `/home/astro/Projects/bmes-controls`.

The app provides three case cards, individual system pages with preset Watchtower questions and in-page results, verified chat links, the original six-step setup PDF, and a scoped Watchtower command center. Telegram identity is cryptographically checked on the Worker. Server-side rosters control access, role and system scope. Timestamped case states appear only after Watchtower responds; recording and overnight status are never inferred from an open chat or a reachable app. Direct conversational-agent replies are not connected; Telegram remains available as a secondary link.

## Cloudflare Git build settings

| Setting | Value |
| --- | --- |
| Repository | `DigitalDropkick/BMES-Watchtower-Implementation.v1` |
| Production branch | `main` |
| Root directory | `/` (repository root) |
| Worker name | `bmes-controls` |
| Build command | `npm run build` |
| Deploy command | `npx wrangler deploy` |
| Node | `22` or newer (`24` tested locally) |
| Dependencies | npm; committed `package-lock.json` |

`npm run build` checks the original guide checksum and uses Wrangler's local `--dry-run`. It does not deploy. The connected Cloudflare build owns publication. No production routes are declared in Wrangler. Do not run a second manual deployment while the Git connection is in use.

```sh
npm ci
npm test
npm run test:bridge
npm run test:browser
npm run build
npm run dev
```

`npm run deploy` / `npx wrangler deploy` is documented for the authorized Cloudflare build. It is not run by the build command or tests.

`npm run test:browser` starts an isolated HTTPS Worker on loopback with synthetic users, runs Chromium checks, and stops that Worker. It leaves test evidence under `.local/browser-runs/`. Use an installed Chrome (`/usr/bin/google-chrome` is detected, or set `BMES_CHROME_PATH`); otherwise install the test browser with `npx playwright install chromium`. These checks include four viewport sizes, automated accessibility, protected assets, station scope and failed sign-in/sign-out recovery. They do not overwrite `.dev.vars` or use a production signing key. `npm run dev` by itself serves the public shell; real sign-in requires the configuration below.

## Enable real sign-in after the first Cloudflare build

Until configuration is complete, the public shell runs with an honest unavailable message, and protected APIs reject access. There is no development login bypass.

In **Workers & Pages → bmes-controls → Settings → Variables and Secrets**:

- `APP_ORIGIN` is `https://control.bluemoonestatesales.net`, the custom hostname Addam connected and the read-only Cloudflare API confirmed. This source makes no route or DNS changes. Change the checked-in value deliberately if the canonical address changes. Preview/default Worker URLs cannot accept this origin's login cookies.
- Keep `TELEGRAM_CLIENT_ID` as `8923469311` only when BotFather confirms the Login Widget Client ID for the verified `@DDKWatchtowerBot`. This bot ID was obtained through `getMe` on Watchtower.
- Add secret `SESSION_SECRET`: a cryptographically random value of at least 32 bytes. Never put it in source, public assets, build logs or chat.
- Add secret `AUTHORIZED_USERS_JSON`: the reviewed server-only roster. A private local copy exported from the live Watchtower roles is at `.local/authorized-users.json` on Addam's workstation; it is ignored by Git. Do not paste its contents into this repository or the browser bundle.

Roster schema (synthetic example, **not** an enrolled user):

```json
{"123456":{"tenant":"bmes","role":"viewer","enabled":true,"systems":["sentry"]}}
```

Only `admin`, `station`, and `viewer` are accepted, reflecting the inspected live roster. Viewers and the shared station retain read-only access. Existing administrators can use the native readiness operations, with explicit confirmation and all existing approval gates. No new administrator or reviewer is enrolled. The Worker checks its secret roster on every protected request; the bridge rechecks enabled status and role against Watchtower for every command. Approved roster changes must be reflected in both stores. See [staff enrollment instructions](docs/STAFF-ACCESS.md). A central revocation or role mismatch immediately rejects bridge commands and connected system reads even if a session remains valid.

In the existing bot's **BotFather → Login Widget → Allowed URLs**, Addam registers the exact app origin. This is an external setup gate; this project does not change Telegram webhooks, polling ownership or the bot's menu. The app uses Telegram's public `post_message` popup protocol with an explicit `origin`, a server nonce and `openid profile` scope. Live verification found the published SDK's request omitted an origin required by Telegram's current endpoint. The small local popup adapter accepts messages only from the exact opened Telegram window; it never trusts decoded browser profile data. The Worker verifies Telegram's fixed public JWKS, RS256 signature, issuer, audience, lifetime, nonce and numeric Telegram `id`, then checks the roster. Bot tokens and Telegram Client Secret are not needed for this popup flow. No phone or messaging permission is requested.

Signing sessions use Secure/HttpOnly/SameSite cookies. Auth endpoints require the configured origin. Tokens, cookies and profiles are not logged or stored in localStorage. Sign-out removes this browser's cookie; an independently stolen cookie expires within 30 minutes or can be invalidated by roster revocation/key rotation. A signed login challenge protects browser session binding; it is not a globally stored replay ledger.

## Verified links and limits

- Watchtower: https://t.me/DDKWatchtowerBot — `getMe` from installed service, 2026-09-23.
- Sentry: https://t.me/BMESS_ii_bot — `getMe` from installed case configuration, 2026-09-23.
- Argus: https://t.me/Bluemoonsecuritybot — Addam confirmed the mapping, and the exact public Telegram bot profile resolved on 2026-09-23.
- Ranger: https://t.me/BmessIII_Bot — Addam confirmed the mapping, and the exact public Telegram bot profile resolved on 2026-09-23. An older source reference had the wrong username and is not used.
- `/setup-guide.pdf`: original owner-supplied six-step guide, checksum validated by build. Requires authentication even though the file is packaged as an asset (`run_worker_first: true`). This document's red recording indicators are staff cues, not measured recording proof.

## Watchtower commands

The command center uses the real installed Watchtower readiness functions through a dedicated authenticated bridge. It does not pretend to send Telegram messages as a user. Blue buttons read reports/checklists/history; amber buttons record state/manual checks; purple buttons use the existing readiness approval gates; red buttons change coverage-related recorded states. Every mutation previews the selected case, requires explicit confirmation, rechecks state/revision and role, and records an atomic action receipt. Viewer/station accounts cannot bypass these checks by posting API requests.

Read-only commands: system overview, case report, checklist, recent activity and setup-evidence review. Administrators also get aggregate delivery reporting, begin setup, record an actual manual hardware/live-view/Telegram check, confirm their own readiness, approve deployment, teardown, transit and unknown. Confirm/deploy require current strict recording/playback/storage proof and network evidence. Two distinct confirmations remain required for deployment. The inspected roster has only one administrator; another eligible approver requires Addam's normal access-approval process. This work does not grant one or relax the gate.

The installed bridge is `bmes-controls-bridge.service` on Watchtower, with the only new public path `https://watchtower.digital-dropkick.com/controls/v1/rpc`. The Worker has a dedicated `WATCHTOWER_BRIDGE_SECRET`, and its destination is fixed. The bridge uses HMAC, short request validity, a replay ledger, role checks and BMES-only system names. See [bridge/README.md](bridge/README.md) for the source and production record.

Case cards show recorded state with a report timestamp, not a claim of current camera health. Recording is verified only when the supplied strict evidence evaluator accepts the actual report. Overnight arming remains unverified. Start sale, End sale, agent-plan approvals, notification sending and automatic repairs remain outside this release. No recorder, camera, existing Telegram handler, webhook or motion-alert pipeline is changed.

## Acceptance and rollback

`npm test` covers signed and forged identity, unknown/revoked accounts, issuer/audience/nonce/expiry checks, tenant and system scope, station restrictions, protected guide, insecure origin, CSRF, cookie tampering and missing configuration. These use synthetic identities; they do not prove an employee has logged in or received a notification.

After sign-in is configured and the v0.2.0 connected build succeeds: test a real authorized viewer and the shared station on the iPad; test a real unauthorized Telegram account; confirm direct unauthenticated `/api/systems` and `/setup-guide.pdf` requests fail; open all three chats, Watchtower and the PDF; run read-only commands and compare their observations. Phone/iPad acceptance remains a human test. Exact setup steps are in [docs/CLOUDFLARE-SETUP.md](docs/CLOUDFLARE-SETUP.md); a timed meeting test is in [docs/HANDS-ON-TEST.md](docs/HANDS-ON-TEST.md).

For a bad app build, revert its Git commit and let the same connected build publish it, or use Cloudflare's previous deployment/version rollback for **bmes-controls only**. The dark v0.1.2 baseline is commit `09a5fe6`, Cloudflare version `a7e2ce75-eb47-44d1-97dd-ff68bec40f04`; it does not expose bridge commands. Verify required runtime bindings after a version rollback.

The bridge installation backed up Watchtower's SQLite database and Caddy configuration on its host at `/opt/bmes-controls-bridge/backups/20260923T133040Z/`. It added only the action-receipt table; no existing data was migrated. The guarded rollback procedure is in [bridge/README.md](bridge/README.md). Do not restore the old whole database over newer monitoring or approval records. The earlier source bundle remains at `/home/astro/BMES-run/BMES-RECOVERY-BUNDLE.zip`; it is not a full production backup.

References: [Telegram Login](https://core.telegram.org/bots/telegram-login), [Cloudflare assets binding](https://developers.cloudflare.com/workers/static-assets/binding/), [Workers Builds configuration](https://developers.cloudflare.com/workers/ci-cd/builds/configuration/).
