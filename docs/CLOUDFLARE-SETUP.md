# Bring the staff controls online

The existing Cloudflare Git connection owns deployment. Do not make another Worker, change the existing dashboard, or run a parallel manual deploy.

1. The domain **`control.bluemoonestatesales.net`** is already connected to `bmes-controls`, verified through Cloudflare's read-only API and Chromium on September 23. Use that exact spelling and singular `control`. Do not create another route or domain. The connected Git build published v0.1.1 at 12:34 UTC; v0.1.2 updates its presentation to the requested dark interface.
2. Under **Settings → Variables and Secrets**, add two **Secret** entries:

   | Name | Value source on Addam's workstation |
   | --- | --- |
   | `SESSION_SECRET` | `/home/astro/Projects/bmes-controls/.local/session-secret.txt` |
   | `AUTHORIZED_USERS_JSON` | `/home/astro/Projects/bmes-controls/.local/authorized-users.json` |

   **Installed with Addam's explicit approval at 13:43 UTC. Do not replace them as part of routine setup.** These local files are ignored by Git and have mode 600. For an authorized recovery, use a local editor and Cloudflare's secret fields; never paste values into chat, Git, a build command or browser source. The roster was rechecked against the actual Watchtower membership/roles immediately before activation. Adding secrets publishes a new Worker version; that exception to Git-only publication was explicitly approved.
3. The source sets public variables `APP_ORIGIN=https://control.bluemoonestatesales.net`, `TELEGRAM_CLIENT_ID=8923469311`, and `WATCHTOWER_BRIDGE_URL=https://watchtower.digital-dropkick.com/controls/v1/rpc`. The dedicated `WATCHTOWER_BRIDGE_SECRET` was installed with Addam's specific bridge approval at 13:31 UTC. Secrets are runtime bindings, not build variables. Other existing dashboard variables are preserved through `keep_vars: true`.
4. In Telegram, open verified **@BotFather's management mini app → the existing @DDKWatchtowerBot → Login Widget**. If it shows a single legacy domain field, the required **Switch to OpenID Connect Login** control is below it. Its confirmation permanently disables this bot's legacy website-login method; the owner must review any other legacy website login before confirming. The BMES app already expects OIDC. In the OIDC settings, set **Trusted Origins** to `https://control.bluemoonestatesales.net`; put both `https://control.bluemoonestatesales.net` and `https://control.bluemoonestatesales.net/` under **Redirect URLs**. Leave native logins disabled. The owner completed this registration and confirmed real BMES login on September 23; do not repeat the migration or change it for staff enrollment. Confirm its public Client ID is `8923469311`; keep RS256. The app uses Telegram's signed-token popup protocol and public signing keys; it does not need the bot token or Client Secret. Leave both secrets private. Only Watchtower is the BMES login bot; domain registration on the system bots is unnecessary. Do not change webhook, polling, commands or menu.
5. Use the latest reviewed commit on `main` in the existing Git connection. Confirm the connected build succeeds and `/api/health` reports the same version as `package.json`. Open `https://control.bluemoonestatesales.net` in the iPad browser. Sign in with an authorized account. Open each system chat and the setup PDF. Sign out before handing an individually authenticated device to somebody else.

## Confirm the boundary

- A direct unsigned request to `/api/systems` or `/setup-guide.pdf` must fail. Missing setup returns 503; a configured but unsigned request returns 401; an authenticated unenrolled/revoked account returns 403.
- Test one real authorized viewer and the station account. Both get read-only Watchtower commands and cannot approve or change state. Administrators keep the native approval rules; an individual cannot supply two distinct confirmations.
- Test a real unauthorized Telegram account. Knowing the URL, changing a displayed name, or posting a made-up user ID cannot grant access.
- All status is marked not verified until an authenticated live backend is actually connected. Opening a chat does not run an automated camera check.

## If login does not complete

- **Sign-in unavailable:** confirm the custom domain, exact APP_ORIGIN, runtime secret names, valid roster JSON and a signing key of at least 32 bytes. The default workers.dev hostname is intentionally not the staff login origin.
- **Telegram says “Bot domain invalid”:** register the exact origin in BotFather's Login Widget Allowed URLs. The live endpoint returned this until the owner-side registration is complete. Confirm the displayed Client ID is `8923469311`; keep RS256. No bot token or Cloudflare API key is needed.
- **Telegram says “origin required”:** use v0.2.1 or later, which explicitly supplies the app origin in the popup request. Allow the popup in Safari. Do not change webhook ownership to solve login.
- **Telegram approval succeeds but BMES says “Sign-in was not completed”:** confirm Watchtower has been switched from the legacy widget to OpenID Connect in the management mini app. The classic Domain setting alone does not change the login protocol. A profile picture in Telegram's popup is not proof of an authenticated BMES session.
- **Not authorized:** check the person is using the expected individually enrolled Telegram account. Keep the existing company iPad account and existing viewer/station roles.
- **Expired/cancelled popup:** retry; the app renews a short-lived server challenge. A fresh login must not reuse another browser's challenge.

Keep approved account changes synchronized between the existing Watchtower roster and this app's runtime roster. The bridge rechecks Watchtower role/enabled status for every command and rejects mismatches; it never adds users or changes roles.
