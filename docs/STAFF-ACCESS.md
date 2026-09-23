# Add staff access

The quickest meeting-time path is to give Addam/the operator each person's **numeric Telegram ID, approved role, and allowed systems** (Argus, Sentry, Ranger). An @username or display name is not sufficient. Confirm the numeric ID belongs to the intended person. No password, bot token or Telegram login code is required.

Roles retain their existing meaning:

- `viewer`: read reports and open the authorized system chats and setup guide.
- `station`: the existing shared-station role, with read-only commands and explicitly assigned systems.
- `admin`: native readiness and state-changing commands with explicit confirmation and the existing evidence/two-person gates. Grant only with Addam's explicit approval; ordinary staff should remain viewers.

There is no self-enrollment or staff-management button in this release. BotFather does not enroll staff, and the app's current login registration does not need to change when adding a user.

## Operator procedure

1. Receive the exact approved ID/role/system assignment. Inspect the current record in both stores before changing it. An existing different role or disabled entry needs an explicit decision; do not silently re-enable or promote it.
2. Make a fresh, consistent SQLite backup on Watchtower and a protected backup of the current local app roster. Keep backups host-local, outside Git/source bundles, with restrictive permissions. Record only paths and aggregate results in the public task notes.
3. Update only the approved row in `blue_telegram_users` in `/opt/ddk-watchtower/data/watchtower.db`, in a transaction, preserving all other rows. The bridge reads the current enabled flag and role on every request. Do not run a schema/seed routine or restart the Telegram process to enroll someone. The installed bot has a users listing, but no verified enrollment command was found; do not invent a chat command.
4. Add the same ID and role to the protected app roster at `.local/authorized-users.json`, with `tenant: bmes`, `enabled: true`, and the approved systems. Preserve every existing entry and validate the exact JSON structure against `src/auth.js` before installation. The bridge independently checks the central role; mismatches reject access.
5. With the specific roster update authorized, update only Cloudflare runtime secret `AUTHORIZED_USERS_JSON` on Worker `bmes-controls` using protected file input. Never paste the roster into Git, browser source, a command argument, chat or logs. A runtime-secret update publishes a same-code Worker version; preserve the latest app code, other secrets and bindings. No application rebuild, domain or BotFather change is needed.
6. Have the actual staff member sign in at `https://control.bluemoonestatesales.net`, confirm the displayed role and visible systems, then open Watchtower command center → System overview. A real timestamped scoped report is the acceptance check. Do not manufacture their session or approval for testing.
7. If they need Telegram notifications, separately follow the existing bot activation/subscription process with that person. App enrollment and opening a bot chat do not prove notification delivery. Do not send `/start` as them or assume receipt.

Updating one store is a partial operation: record which store changed and reconcile the other before calling enrollment complete. On failure, restore only the affected prior roster row/entry, not an older whole production database. Revocation should disable the person in both stores; central revocation blocks bridge commands immediately, and the Worker checks its roster on each protected request.

Existing production bridge backup and guarded rollback: `/opt/bmes-controls-bridge/backups/20260923T133040Z/`, documented in `bridge/README.md`. That historical installation backup does not replace a fresh backup before a new roster change.
