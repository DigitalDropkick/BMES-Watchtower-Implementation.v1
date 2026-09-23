# Bring the staff controls online

The existing Cloudflare Git connection owns deployment. Do not make another Worker, change the existing dashboard, or run a parallel manual deploy.

1. The domain **`control.bluemoonestatesales.net`** is already connected to `bmes-controls`, verified through Cloudflare's read-only API and Chromium on September 23. Use that exact spelling and singular `control`. Do not create another route or domain. The connected Git build published v0.1.1 at 12:34 UTC; v0.1.2 updates its presentation to the requested dark interface.
2. Under **Settings → Variables and Secrets**, add two **Secret** entries:

   | Name | Value source on Addam's workstation |
   | --- | --- |
   | `SESSION_SECRET` | `/home/astro/Projects/bmes-controls/.local/session-secret.txt` |
   | `AUTHORIZED_USERS_JSON` | `/home/astro/Projects/bmes-controls/.local/authorized-users.json` |

   These local files are ignored by Git and have mode 600. Open them in a local text editor, paste the values into Cloudflare, and save through the dashboard. Do not paste them into chat, Git, a build command, or browser application source. The roster preserves the roles read from Watchtower on September 23; it grants no new approval role. If local files are unavailable, generate a new random signing key and export/review the actual Watchtower roster; do not invent staff IDs. Adding secrets publishes a new Worker version; the separate permission question for these two entries is still pending as of 13:35 UTC.
3. The source sets public variables `APP_ORIGIN=https://control.bluemoonestatesales.net`, `TELEGRAM_CLIENT_ID=8923469311`, and `WATCHTOWER_BRIDGE_URL=https://watchtower.digital-dropkick.com/controls/v1/rpc`. The dedicated `WATCHTOWER_BRIDGE_SECRET` was installed with Addam's specific bridge approval at 13:31 UTC. Secrets are runtime bindings, not build variables. Other existing dashboard variables are preserved through `keep_vars: true`.
4. In Telegram, open verified **@BotFather → the existing @DDKWatchtowerBot → Login Widget → Allowed URLs**. Add `https://control.bluemoonestatesales.net` and save. Confirm its Client ID is `8923469311`. Keep RS256 signing (the documented default). The app uses Telegram's Login library and public signing keys; it does not need the bot token or Client Secret. Do not change the bot webhook, polling, commands or menu.
5. Use the latest reviewed commit on `main` in the existing Git connection. Confirm the connected build succeeds and `/api/health` reports the same version as `package.json`. Open `https://control.bluemoonestatesales.net` in the iPad browser. Sign in with an authorized account. Open each system chat and the setup PDF. Sign out before handing an individually authenticated device to somebody else.

## Confirm the boundary

- A direct unsigned request to `/api/systems` or `/setup-guide.pdf` must fail. Missing setup returns 503; a configured but unsigned request returns 401; an authenticated unenrolled/revoked account returns 403.
- Test one real authorized viewer and the station account. Both get read-only Watchtower commands and cannot approve or change state. Administrators keep the native approval rules; an individual cannot supply two distinct confirmations.
- Test a real unauthorized Telegram account. Knowing the URL, changing a displayed name, or posting a made-up user ID cannot grant access.
- All status is marked not verified until an authenticated live backend is actually connected. Opening a chat does not run an automated camera check.

## If login does not complete

- **Sign-in unavailable:** confirm the custom domain, exact APP_ORIGIN, runtime secret names, valid roster JSON and a signing key of at least 32 bytes. The default workers.dev hostname is intentionally not the staff login origin.
- **Telegram cannot authorize:** verify BotFather allowed origin and Login Widget Client ID; keep RS256. Allow the Telegram sign-in popup in Safari. Do not change webhook ownership to solve login.
- **Not authorized:** check the person is using the expected individually enrolled Telegram account. Keep the existing company iPad account and existing viewer/station roles.
- **Expired/cancelled popup:** retry; the app renews a short-lived server challenge. A fresh login must not reuse another browser's challenge.

Keep approved account changes synchronized between the existing Watchtower roster and this app's runtime roster. The bridge rechecks Watchtower role/enabled status for every command and rejects mismatches; it never adds users or changes roles.
