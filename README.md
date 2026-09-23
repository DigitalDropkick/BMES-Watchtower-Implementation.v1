# BMES controls

Private Blue Moon staff web app. Repository: https://github.com/DigitalDropkick/BMES-Watchtower-Implementation.v1. Local project: `/home/astro/Projects/bmes-controls`.

The app provides three case cards, verified chat links where available, and the original six-step setup PDF. Telegram OIDC identity is cryptographically checked on the Worker. An independent server-side roster controls access and system scope. No account can invoke unfinished controls. Live status is explicitly unconnected; a Telegram link is not an action integration.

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
npm run build
npm run dev
```

`npm run deploy` / `npx wrangler deploy` is documented for the authorized Cloudflare build. It is not run by the build command or tests.

## Enable real sign-in after the first Cloudflare build

Until configuration is complete, the public shell runs with an honest unavailable message, and protected APIs reject access. There is no development login bypass.

In **Workers & Pages → bmes-controls → Settings → Variables and Secrets**:

- Set `APP_ORIGIN` to the actual HTTPS origin selected by Addam, with no trailing slash or path. No domain is guessed or provisioned here. Wrangler uses `keep_vars: true` and leaves this variable undeclared so the dashboard value survives later Git builds.
- Keep `TELEGRAM_CLIENT_ID` as `8923469311` only when BotFather confirms the Login Widget Client ID for the verified `@DDKWatchtowerBot`. This bot ID was obtained through `getMe` on Watchtower.
- Add secret `SESSION_SECRET`: a cryptographically random value of at least 32 bytes. Never put it in source, public assets, build logs or chat.
- Add secret `AUTHORIZED_USERS_JSON`: the reviewed server-only roster. A private local copy exported from the live Watchtower roles is at `.local/authorized-users.json` on Addam's workstation; it is ignored by Git. Do not paste its contents into this repository or the browser bundle.

Roster schema (synthetic example, **not** an enrolled user):

```json
{"123456":{"tenant":"bmes","role":"viewer","enabled":true,"systems":["sentry"]}}
```

Only `admin`, `station`, and `viewer` are accepted, reflecting the inspected live roster. This release gives all roles read-only navigation; it adds no reviewer grants. Existing three staff viewers and shared station retain their roles. The app reads its secret roster on every protected request; revoking or restricting a user takes effect without waiting for their 30-minute session to expire. Watchtower and this roster are separate stores: approved changes must be reflected in both until a real synchronization adapter exists.

In the existing bot's **BotFather → Login Widget → Allowed URLs**, Addam registers the exact app origin. This is an external setup gate; this project does not change Telegram webhooks, polling ownership or the bot's menu. The new Telegram Login library returns a signed ID token; the server verifies Telegram's fixed public JWKS, RS256 signature, issuer, audience, lifetime, nonce and numeric Telegram `id`, then checks the roster. Bot tokens and Telegram Client Secret are not needed for this library flow. No phone or messaging permission is requested.

Signing sessions use Secure/HttpOnly/SameSite cookies. Auth endpoints require the configured origin. Tokens, cookies and profiles are not logged or stored in localStorage. Sign-out removes this browser's cookie; an independently stolen cookie expires within 30 minutes or can be invalidated by roster revocation/key rotation. A signed login challenge protects browser session binding; it is not a globally stored replay ledger.

## Verified links and limits

- Watchtower: https://t.me/DDKWatchtowerBot — `getMe` from installed service, 2026-09-23.
- Sentry: https://t.me/BMESS_ii_bot — `getMe` from installed case configuration, 2026-09-23.
- Argus/Ranger: disabled until identity is verified; no guessed usernames are exposed.
- `/setup-guide.pdf`: original owner-supplied six-step guide, checksum validated by build. Requires authentication even though the file is packaged as an asset (`run_worker_first: true`). This document's red recording indicators are staff cues, not measured recording proof.

There is no live backend binding in this release. Every card says recording and overnight alerts are not verified. Offline/in-transit observations from the earlier handoff are not presented as current. Start sale, End sale, arming and approvals have no active endpoints. No existing domain, Worker, guide site, recorder, motion pipeline or Telegram webhook is changed by this source.

## Acceptance and rollback

`npm test` covers signed and forged identity, unknown/revoked accounts, issuer/audience/nonce/expiry checks, tenant and system scope, station restrictions, protected guide, insecure origin, CSRF, cookie tampering and missing configuration. These use synthetic identities; they do not prove an employee has logged in or received a notification.

After Addam connects the deployment and configures sign-in: test a real authorized viewer and the shared station on the iPad; test a real unauthorized Telegram account; confirm direct unauthenticated `/api/systems` and `/setup-guide.pdf` requests fail; open Sentry/Watchtower and the PDF; verify no camera health is invented. Phone/iPad acceptance remains a human test.

For a bad app build, use Cloudflare's previous deployment/version rollback for **bmes-controls only**, or revert the offending Git commit and let the same connected build publish it. A first deployment has no earlier version to restore; keep sign-in disabled if setup is incomplete. No database migration or production-data backup is required by this stateless app; the source commit and original supplied guide are its recovery material. Existing production services and data are unaffected.

References: [Telegram Login](https://core.telegram.org/bots/telegram-login), [Cloudflare assets binding](https://developers.cloudflare.com/workers/static-assets/binding/), [Workers Builds configuration](https://developers.cloudflare.com/workers/ci-cd/builds/configuration/).
