# Watchtower command bridge

The app verifies Telegram identity; this adapter verifies the Worker's HMAC and checks the same user's current Watchtower role again. It uses only the authorized BMES systems. It does not fabricate Telegram updates, activate subscriptions by pretending someone sent `/start`, or send messages. All request bodies, signatures, identity tokens and secrets are excluded from logs.

Read commands are overview, per-case report, checklist, history, setup-evidence review and an administrator-only aggregate delivery report. A review executes a sequence of actual database/evidence reads and returns timestamps and findings. It does not count as a human approval.

Operational commands call the installed `blue_readiness.py` functions: begin setup, record a manual hardware/live-view/Telegram check, confirm your own readiness, deploy through the existing two-distinct-person gate, teardown, transit and unknown. Viewer/station accounts cannot invoke them. No account can manually force recording evidence to PASS. Confirmation/deployment also require fresh strict camera/playback/storage proof, fresh network evidence and independent live-view checks. This prevents the installed legacy field guard's recording-to-live-view inference from granting web approval. Existing bot code is not replaced.

Each state change requires explicit UI confirmation and the exact state/setup cycle that the user reviewed. The adapter serializes native helper commits into one SQLite transaction with the action receipt. A duplicate request returns that receipt; an audit-write failure rolls back the operation. Receipt IDs are owned by the actual verified actor. Existing SQL tables, confirmations, recordings and alert subscriptions are preserved.

## Existing infrastructure change to review

- New service: `bmes-controls-bridge.service`, listening only on `127.0.0.1:8795` on Watchtower.
- Existing host: `watchtower.digital-dropkick.com`; one additional authenticated path `/controls/v1/rpc` in its Caddy route, shown in `Caddy.route`.
- Existing database: add only table `bmes_controls_actions` for atomic action receipts. Take a consistent backup before creating it; do not restore an old whole database on rollback.
- Dedicated bridge credential: `/etc/bmes-controls-bridge/bridge_secret`, delivered with systemd `LoadCredential`. Use the same value in Cloudflare runtime secret `WATCHTOWER_BRIDGE_SECRET`. No existing credentials are changed or reused.
- Public Worker variable: `WATCHTOWER_BRIDGE_URL=https://watchtower.digital-dropkick.com/controls/v1/rpc`. The Worker refuses another destination or redirects.
- Git remains the Worker deployment path. The bridge route requires a specific exception to Addam's earlier no-existing-route-change boundary. Do not install it before that approval.

No Watchtower timer, Telegram control process, field receiver, recorder, camera, webhook, DNS record, or notification policy is restarted or altered. Caddy needs a validated graceful reload for its one new path. Existing routes remain intact.

## Validation and provenance

`npm run test:bridge` runs disposable SQLite/HTTP tests plus the actual JS signing adapter against the Python server and the supplied original Watchtower functions. Tests never use production users, databases or device evidence. `tests/fixtures/blue_readiness.py` is the supplied original implementation, SHA256 `0452bd24a348278e5556e7cda354c9f5f88b6decdccecb6c17a97d65bef09624`, kept for regression tests; production imports its installed source instead.

`vendor/blue_field_evidence.py` is the supplied strict evidence evaluator, SHA256 `53a83e65acaea3f4d261b71da7e4ac51901d84add079f639a8bcaff315cf423b`. The adapter uses its read/evaluate functions only. It does not install the central correction into existing services or call its invalidation function.

Real staff sign-in, genuine bot destinations and real camera evidence still require hands-on acceptance. A successful local command or HTTP response proves neither a recording nor notification receipt.

## Production record and rollback

Addam approved this specific new bridge, route, backup and dedicated Worker secret on September 23. Installed at 13:30 UTC on Watchtower; signed public health returned 200, unsigned requests 401, a replay 409 and an invalid identity 403 at 13:31 UTC. No production state-changing command was executed. Existing Telegram, field receiver, heartbeat and Caddy PIDs and activation times were unchanged; the monitoring timer remained active.

- Source staging: `/home/astro/bridge-review-20260923T132429Z/` on Watchtower. The installer and rollback script remain there.
- Installed source: `/opt/bmes-controls-bridge/current`, a managed symlink into `releases/`.
- Consistent SQLite/configuration backup and rollback record: `/opt/bmes-controls-bridge/backups/20260923T133040Z/`. Database and Caddy backup are host-local and protected; do not export them into Git or a source bundle.
- Dedicated credential: `/etc/bmes-controls-bridge/bridge_secret`; nonce ledger: `/var/lib/bmes-controls-bridge/requests.db`.
- Migration: additive `bmes_controls_actions` table only. Preserve its receipts when rolling back.
- Installed readiness file SHA256: `fa27d5c233d2bf6320c0678dbb164a1cf8e4b23ff31ec27466654f4468ec5f07`. Its full Python AST matches the supplied fixture: SHA256 `5c80b796d6ad5641aef285e7610bd3cb414cddb09b06800467102f8f3811aba8`. The installer rejects executable changes; comment/formatting differences are allowed.

Rollback preflight on Watchtower (read-only):

```sh
sudo python3 /home/astro/bridge-review-20260923T132429Z/rollback.py --record /opt/bmes-controls-bridge/backups/20260923T133040Z/record.json
```

Add `--apply` only when rolling back is intended. It validates the saved Caddy hash, refuses concurrent configuration changes, validates the original config, gracefully reloads Caddy, and stops/disables only `bmes-controls-bridge.service`. It retains code, keys, receipts, backups and the current production database. Never restore the old whole database over newer events or approvals. Roll the Worker source back through its existing Git build, separately, if needed.
