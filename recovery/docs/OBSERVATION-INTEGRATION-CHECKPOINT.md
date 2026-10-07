# Observation integration checkpoint — October 7, 2026

**AUTHORIZED EXECUTION CLOSED. INTEGRATION BLOCKED. NO REPAIR PILOT AUTHORITY.**
Read `OBSERVATION-INTEGRATION-RESULT.md` for the self-contained execution report.

## Resume and revisions

- Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
- Branch: `prepare/sentry-repair-pilot-20261007`.
- Approved and installed observation candidate: `dccbc06fbb30a942a92835d9d273e9065dce8723`.
- Included correction source: `5f989ae65be03fb9d057ec2ccfa830bdf190e9fa`.
- The following documentation commit records this execution; `git log -1` and the new export's `EXPORT-MANIFEST.json` give its exact full ID. No push or merge.
- Original checkout remains clean at `91035608d1997da5ddd9909f5ebe38b00966ebd7`.
- Redacted export: `/home/astro/Desktop/BMES-Sentry-Observation-Integration-20261007/`.
- Private logs/helpers: `.local/observation-integration/`. Never export that directory wholesale or rerun its staging/window helpers.

## Observed result

Window: **23:26:52.246683–23:56:52.246683 UTC**, absolute 1800s limit, not extended.
Watchtower reporting was disabled/revoked at **23:29:38.080616 UTC** after Sentry's
connection to `100.96.25.43:22` timed out before authentication. Tailscale ping worked;
Watchtower's host SSH firewall rule covered the source, but a bounded header-only
capture observed no matching SYN on its Tailscale interface. Exact path/policy cause
remains unverified. No networking change or alternate transport was attempted.

**Zero authenticated normal Sentry reports accepted.** Live report IDs/digests/arrival
precision, positive normal evaluation and the >180s expiry/fresh-resumption sequence
remain unproven. Synthetic handler tests passed and are not live acceptance.

Independent local work completed: **14 windows over 956.607s**, all four cameras with
positive measured growth and playable active raw-MKV samples across natural rollover.
Cameras 1/2/3 rolled inside measured growth intervals; camera 4 rolled between windows.
Each collection took **36.626–36.874s**, with at least 30s between runs and the original
90s hard bound. Maximum child-process RSS: **81,020 KiB**. Active warning categories
were all zero; older completed-clip warning sample counts remain in the report.
A separate 1.906s playback check at 23:47:53 UTC decoded **30/20/30/20 frames**, all four
files held open by recorder PID **1767**. This is sampled recording observation,
not repair, recovery or proof of a clean continuous timeline.

The Sentry collector was disabled at **23:46:28.088504 UTC**. Both one-time shutdown
processes have exited. Relative host-clock offset was bounded at measurement time
to **−0.064657 to +0.068410 seconds**; repeat that preflight before any future pilot.

## Installed and preserved state

- Sentry root `/home/bmess-ii/bmes-repair-pilot`: root-owned source, runtime `bmess-ii` UID1000; admin SSH `ddropkick`. Existing recorder `/home/bmess-ii/agentdvr` unchanged.
- Watchtower root `/opt/ddk-watchtower/bmes-repair-pilot`: root-owned source, runtime `ddk-watchtower` UID999; admin SSH `astro`.
- Corrected receiver and guard patches installed. Reviewed bridge evaluator installed in `/opt/bmes-controls-bridge/releases/16b6e92ed2bc9ab5/vendor/blue_field_evidence.py`.
- Actual bridge unit `bmes-controls-bridge.service`, account `ddk-watchtower`. Receiver unit `ddk-watchtower-field-receiver.service` uses that same account.
- New import drop-ins on those two services and `ddk-watchtower.service`; PYTHONPATH points to the new Watchtower root. Only receiver and bridge restarted. Existing monitoring timer, Telegram bot, recorder and Gateway were not restarted.
- Normal policy adds only the four Sentry slots and bound v3 policy. Other systems/policy and staff commands unchanged. Owner-route patch NOT installed.
- Both roots/state DISABLED and repair-pause markers remain; observation configs are disabled and OBSERVATION_DISABLED/OBSERVATION_CLOSED present. No new model/action allowance, incident ledger or recurring unit.
- New report private/public key, both HMAC files, forced grant and sudoers rule removed. Authorized-keys files and Sentry known_hosts exactly restored. Root-only revocation metadata/backups retained.
- Sentry remains **SETUP**, cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, unchanged since `2026-10-07T00:26:18Z`; confirmations **0/2**.
- Four technical recording rows are **PENDING**, source `recording_evidence`; all six human/live-view/Telegram rows remain PASS and byte-for-byte unchanged. No cached recording PASS remains.
- Notification delivery records and attempts unchanged: owner outbox49, topology25, staff22. Controls actions0. No new pilot send, model call, camera stop or repair.
- Phase3.1 files match current preflight hashes (30 Sentry, 34 Watchtower). Phase2/3 manifests, state/ledger/reservation checks match prior audit. Preserve consumed budgets, original unknown sentinel, retained isolated incident and original deadlines. Never run old pilot helpers.

## Tests and rollback

Before replacement: **6 receiver + 8 receipt/outcome + 7 routing + 20 supporting
regressions passed; full recovery suite 185 passed**. Actual-account dependency and
bridge imports, off-path receiver definition checks and zero-fuzz patch application
passed. The execution report records exact installed hashes. No dependency upgrade.

Backups on each host: `/var/backups/bmes-observation-20261007T2325Z` (root-only).
Watchtower has consistent SQLite backup-API copies plus original app/policy/bridge
and applicable units/drop-ins. Do not restore an old database over later work.

Observation is already stopped. Idempotent stop/revoke commands:

```sh
ssh sentry 'sudo -n /usr/bin/python3 -B /home/bmess-ii/bmes-repair-pilot/cleanup_observation.py'
ssh astro@100.96.25.43 'sudo -n /usr/bin/python3 -B /opt/ddk-watchtower/bmes-repair-pilot/cleanup_observation.py'
```

A collecting read-only run may finish within its bound; sender/relay markers fence
new intake, and accepted data would remain audit history. No repair incident exists.
Keep strict disabled/expiry evaluation installed so recording confidence stays PENDING.

Optional operator software rollback, **prepared but not executed**, after approval
for its brief receiver/bridge restarts:

```sh
ssh astro@100.96.25.43 'sudo -n /usr/bin/python3 -B /opt/ddk-watchtower/bmes-repair-pilot/rollback_observation.py'
```

It checks the same SETUP cycle, disabled/closed state, four PENDING rows and all
installed/backup hashes. It restores only the four changed app/evaluator/policy files,
removes only the three import drop-ins, and refreshes receiver/bridge. No database,
recorder, Gateway, Telegram bot, staff role or old pilot state is restored or deleted.

## Next exact task

Resolve the Sentry → Watchtower TCP/22 conflict through the existing authorized
network process. Confirm bounded TCP reachability under `bmess-ii` before another
credential grant. A networking/access-policy change is outside this closed scope.
Then obtain a **fresh supervised observation window and fresh expiring reporting
credentials**; do not reset/reuse this window. Recheck SETUP/cycle, hashes and backups;
prove authenticated arrival, digests/subsecond timestamps, normal technical evaluation,
rollover and >180s expiry/fresh resumption. Close and revoke again.

Camera-stop testing remains unapproved until that integration passes review. Future
camera-4 continuous policy, legitimate DEPLOYED readiness/second eligible human,
one-action/one-model allowance, fixed deadline, manual restore and owner delivery
remain separate decisions. No staff or deployment approval bypass is authorized.

Safe resume:

```sh
cd /home/astro/Projects/bmes-recovery-20260927
git status --short --branch
git log -2 --oneline
cat recovery/docs/OBSERVATION-INTEGRATION-CHECKPOINT.md
```
