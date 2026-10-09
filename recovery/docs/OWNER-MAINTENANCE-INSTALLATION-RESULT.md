# Sentry single-owner exception: installed disabled

Completed October 9, 2026 by Vega. Addam's explicit exception is implemented, tested
and recorded using his existing administrator identity. **No second approver is needed
for this maintenance test.** Ordinary deployment and all other systems retain their
existing approval policy. **The live pilot has not started.**

No camera setting/stop/start, recording collection, model call, new notification,
role/confirmation/state change, access grant or timer installation occurred. Recording
and existing monitoring continue. Only the separately authorized disabled source and
import integration changed; receiver and bridge were briefly refreshed.

## Authorization and enforcement

The existing finite maintenance lease was reused. A new owner path waives only the
two-human and DEPLOYED prerequisites for one Sentry SETUP pilot. Existing diagnostic
exceptions and consumed allowances were not broadened or reset.

Root-owned `maintenance/OWNER-AUTHORIZATION.json` records the actual instruction,
reason, fixed scope and later-live-approval requirement. Addam's existing enabled admin
ID was privately matched to the established owner destination. This is a record of his
real instruction, not a fabricated Telegram confirmation. IDs and private authorization
contents are excluded from the export; only hashes and nonsecret bindings are retained.

| Binding | Value |
|---|---|
| Pilot | `a185c65b-8496-4993-935b-edbddbdd26ec` |
| Authorization | `7e3af07d-ca92-4da3-8d25-779cb754bf07` |
| Record SHA256 | `79e09ffe513ede4ddb23351d4f1056eadf1532cac4d910eaab7c5dd981ad8574` |
| Record time | `2026-10-09T18:12:52.683077+00:00` |
| System / state | `sentry-ser5` / actual SETUP |
| State timestamp | `2026-10-07T00:26:18Z` |
| Cycle | `4527399c-cf39-4aed-ab6a-6956b4dc573f` |
| Candidate | `b1c6932c831f1ee9ebc3328e77d60c6e25835d04` |
| Prepared scope | Four cameras; one Camera1 manual-recording fault; at most one fixed Camera1 start and one isolated diagnostic |
| Future limits | At most 2700s maintenance; fault+1800s resolution; fault+300s takeover if positive growth has not resumed |
| Current start / expiry | None; preparation has not started the clock |

Activation needs a separate fresh approval from the same owner, explicitly confirming
live scope and recording-restoration readiness. The root-only entrypoint exclusively
reserves this pilot before creating its fixed lease. A crash retains the reservation;
restart cannot renew it. Absolute and host-monotonic deadlines both apply. Expiry,
revocation, reboot, changed authorization, owner-role loss or SETUP/cycle drift fences
new work. Human confirmation records and ordinary deployment remain untouched.

Source/controller/diagnostic/action/verifier checks retain all-four authenticated fresh
evidence, inventory/storage/cycle binding, the fixed Camera1 action, one-shot budgets,
independent watchdog and post-action growth/new media. Old playable clips cannot prove
recovery. Self-recovery and uncertain execution retain their actual outcomes. Pending
delivery is retained when eligibility is lost. A delivered action cannot be undone;
its original timeout applies and uncertain execution is never automatically repeated.

## Exact installed revision and files

Worktree `/home/astro/Projects/bmes-observation-demo-20261008`, branch
`install/sentry-repair-disabled-20261009`, parent
`fbb1cd3d34cac4df102e1e6f5f6512bc4dcc6565`.
Source commit `b1c6932c831f1ee9ebc3328e77d60c6e25835d04` contains the implementation/tests.
The following documentation commit is identified in Desktop `EXPORT-MANIFEST.json`.
No push or merge occurred.

Archive: `bmes-recovery-repair-pilot-b1c6932c831f.tar.gz`.
SHA256: `01000e96596e90aff28bb159603846fa7174b3a39824b54e4d49ea7d5fb7d9e0`.
All 50 runtime files plus RELEASE.json match. `INSTALLED-SOURCE-HASHES.json` contains
actual per-file hashes, ownership and modes.

| Host/role | Installed root | Actual account |
|---|---|---|
| Watchtower | `/opt/ddk-watchtower/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04` | ddk-watchtower UID 999/GID 988 |
| Sentry collector/diagnostic | `/home/bmess-ii/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04` | bmess-ii UID 1000/GID 1000 |
| Sentry fixed worker | `/home/ddropkick/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04` | ddropkick UID 1001/GID 1001 |

Source/config is root-owned; only designated state directories are runtime-writable.
Root/state DISABLED, repair-pause and OBSERVATION_DISABLED markers are present. All
runtime configs are disabled; host-bound owner policies remain PROPOSED. There is no
activation, maintenance lease, live approval, fault, temporary SSH directory or new
controller/diagnostic/action ledger. Proposed units are files only, not installed units.
The earlier 90c9933 candidate roots are also retained disabled.

Watchtower's changed existing files:

| File | Purpose / installed SHA256 |
|---|---|
| `/opt/ddk-watchtower/app/blue_readiness.py` | Fresh Sentry technical gate; `36a8f274f0ae71e0b43992343139774a3130fc1bd7be705ec7f6c7e598e3cf4c` |
| `/opt/ddk-watchtower/app/sentry_readiness_gate.py` | App-local bootstrap without bot restart; `cc2e57ebb32d4c5c97605bdc205671c86da8a4d4936340dcfaa587ab8838349b` |
| `/opt/ddk-watchtower/app/blue_staff_alerts.py` | Reviewed owner-route hook, inactive with no approved routing window; `6d07012c576f9a3b805f430d426e12857c82eaae76a662562ae78feaf0d81264` |
| `/etc/ddk-watchtower/blue-field-policy.json` | Candidate import root only; normal mode disabled, no enabled owner override; `5beb70caf343f654d52faadd2910f143807b16edbaca8b261797af4b4c92b392` |
| Receiver/monitor `40-sentry-repair-candidate.conf` | Candidate PYTHONPATH; `046803656cec24b10e8667eddd6d717b7e529502a9e3ae9553d1b85621468aa4` |
| Bridge `40-sentry-repair-candidate.conf` | Candidate plus app PYTHONPATH; `a31d840378fce7f5b3f111cc4d797a7687726a2acb56952e0d1ce2f9e963e553` |

Drop-ins are under `/etc/systemd/system/` for `ddk-watchtower.service`,
`ddk-watchtower-field-receiver.service` and `bmes-controls-bridge.service`. Bridge
dynamic native imports also require `/opt/ddk-watchtower/app`; this was reproduced,
corrected and tested. Receiver and bridge refreshes completed. Recorder/Gateway/bot
were not restarted. The scheduled monitor retains its timer and reads the new path on
its next scheduled process. Existing receiver/guard source and sampler were preserved.

## Verification and preservation

- **305 recovery Python tests passed, including 15 focused owner/import cases.** They
  cover inactive preparation; separate live approval; maximum window; admin/cycle
  binding; expiry/reboot/restart/crash; revocation; other-system/action rejection;
  unchanged human/state records; technical proof; old-media rejection; bridge imports.
- **13 fake-SDK Node tests, 15 bridge Python tests and JS→Python HTTP integration passed.**
  These use synthetic identities/reports/approvals/DBs/API/SDK seams, not live model,
  camera or delivery actions. Previous frontend tests/build cover untouched behavior.
- Local archive staging, 50 file hashes, 29 imports, disabled entrypoints with no state
  changes and marker rollback passed for all three roles. All 50 installed hashes and
  29 imports also passed under the three actual host accounts.
- Signed actual bridge health returned HTTP200/databaseReadable; receiver port 8792
  listens. Actual bridge native gate reports four recording unknowns. The health check
  retains its normal bridge nonce only; it changes no human/operational records.
- Final 18:14–18:15Z checks: SETUP/cycle unchanged; six manual PASS rows unchanged;
  four technical PENDING; confirmations 0/2; report count 32 unchanged. Notification
  outbox contents/counts 70/26, staff deliveries 23 and controls actions 0 unchanged.
- Recorder PID 1767/configuration and bot PID 1147226 unchanged. Prior roots/ledgers,
  consumed observation bytes, budgets, access-key hashes and owner TCP/22 grant preserved.
  Existing monitoring timer remains active. No client outside Sentry/Watchtower changed.
- Original checkout remains clean at `91035608d1997da5ddd9909f5ebe38b00966ebd7`; older
  recovery worktree remains clean at `76b237a56694280b8df54283b44e0e91a9c4421c`.

The accepted 910.413222s sampled observation remains closed and is not post-action proof.
No new recording-health claim is made. Live API effect/causal recovery, new scoped
transports, real capped baseline, clock-error bound and owner delivery remain unverified
until the separately authorized pilot.

## Stop, revocation and rollback

Everything is already disabled; no repair incident is underway. These commands only
reinforce the current stop markers:

```sh
# Watchtower, connected as astro:
sudo touch /opt/ddk-watchtower/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04/DISABLED /opt/ddk-watchtower/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04/maintenance/OBSERVATION_DISABLED
# Sentry, connected as ddropkick:
sudo touch /home/bmess-ii/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04/DISABLED /home/bmess-ii/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04/maintenance/OBSERVATION_DISABLED /home/ddropkick/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04/DISABLED /home/ddropkick/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04/worker-state/PAUSE_REPAIRS
```

Permanent revocation uses this command as root from EACH exact candidate directory:

```sh
sudo /usr/bin/python3 -B -m recovery.owner_maintenance revoke --policy maintenance/owner-policy.json
```

It exclusively writes REVOKED. Do not remove the marker to reuse this ID. A future
active pilot also needs its scoped cleanup/manual-takeover procedure; a disable cannot
undo an HTTP action already delivered. The activation brief retains the fixed Camera1
manual-restore command. No repair rollback is needed now.

Root-only backup directories on both hosts:
`/var/backups/bmes-repair-install-20261009-1743` and
`/var/backups/bmes-owner-install-20261009`. Watchtower SQLite backup-API copies are
audit-only; never restore them over later reports, approvals or human work.

Guarded software rollback on Watchtower as astro:

```sh
# Restore prior disabled 90c9933 import/policy wiring first:
sudo -n /usr/bin/python3 -B /var/backups/bmes-owner-install-20261009/rollback.py
# Only if full rollback of this task's app/import changes is wanted:
sudo -n /usr/bin/python3 -B /var/backups/bmes-repair-install-20261009-1743/rollback-v2.py
```

Both check current/backup hashes and require four technical PENDING rows. They restore
software/policy/drop-ins only, refreshing receiver/bridge; never DBs or candidate audit
state. Stop on a failed guard. Local source rollback is switching the clean worktree
back to its retained parent; never reset/amend completed pilot history.

## Remaining concrete steps

1. Addam separately authorizes the live scope and freshly confirms working Camera1
   restore access, with the onsite helper/remote desktop available. The earlier answer
   remains recorded but does not activate this window.
2. The scope covers one Camera1 stop, at most one fixed start, one new diagnostic,
   Addam-only messages, at most 45min and the 1800s/300s limits. Camera4 remains Detect;
   the proposed Constant change needs explicit authority and new inventory binding.
   Scene/placement remains separate human evidence, not a deployment confirmation.
3. Vega rechecks source/admin/SETUP/cycle, prepares root cleanup before scoped
   credentials, verifies disabled handshakes/clock bound, explicitly activates the one
   lease and obtains fresh capped all-four baseline evidence. No fault until all gates
   pass; no second window or retry. Finish disabled and revoke only new access.

No access/login action is required to finish this preparation. The later live scope
and fresh readiness decision are the remaining owner steps. Normal deployment stays
outside this exception.
