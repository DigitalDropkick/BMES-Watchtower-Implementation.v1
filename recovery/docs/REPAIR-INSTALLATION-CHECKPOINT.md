# Sentry owner maintenance checkpoint — October 9, 2026

**COMPLETE: implementation, tests and authorized DISABLED installation.**
**LIVE PILOT NOT AUTHORIZED OR STARTED.** Vega finished host checks at 18:15Z.

## Resume

- Worktree: `/home/astro/Projects/bmes-observation-demo-20261008`.
- Branch: `install/sentry-repair-disabled-20261009`.
- Parent: `fbb1cd3d34cac4df102e1e6f5f6512bc4dcc6565`.
- Installed source: `b1c6932c831f1ee9ebc3328e77d60c6e25835d04`.
- Archive SHA256: `01000e96596e90aff28bb159603846fa7174b3a39824b54e4d49ea7d5fb7d9e0`.
- The following documentation commit contains this final checkpoint; resolve with
  `git log -2 --oneline`. Desktop EXPORT-MANIFEST.json records both full commits.
- Export: `/home/astro/Desktop/BMES-Owner-Maintenance-20261009/` and matching ZIP.
- Read OWNER-MAINTENANCE-INSTALLATION-RESULT.md, OWNER-MAINTENANCE-EXCEPTION.md
  and the updated REPAIR-ACTIVATION-BRIEF.md before resuming.

## Authority and inactive state

Addam authorized one single-owner exception because a second approver is unavailable.
Do not ask for another human for this specific test. Ordinary two-person deployment
policy remains unchanged. Private root-owned preparation records identify the existing
enabled Addam administrator, matched against the established owner destination.
No identity, role, confirmation or operational state was created.

- Pilot: `a185c65b-8496-4993-935b-edbddbdd26ec`.
- Authorization: `7e3af07d-ca92-4da3-8d25-779cb754bf07`.
- Record SHA256: `79e09ffe513ede4ddb23351d4f1056eadf1532cac4d910eaab7c5dd981ad8574`.
- Recorded: `2026-10-09T18:12:52.683077+00:00`.
- Actual SETUP timestamp: `2026-10-07T00:26:18Z`.
- Actual cycle: `4527399c-cf39-4aed-ab6a-6956b4dc573f`.
- Start/expiry: **not set**. No activation, maintenance lease, live approval, fault,
  action/diagnostic allowance, temporary key or new unit exists.

All candidate root/state disable and repair-pause markers remain. Normal observation
is disabled; no owner exception is enabled in that normal policy. The recorded waiver
only covers two-human/DEPLOYED eligibility for this Sentry candidate/cycle. Future live
approval plus fresh restoration readiness is mandatory; maximum validity is 2700s.
Expiry, revocation, reboot, state/cycle/admin drift fences work. Restart/crash cannot
renew activation or replenish allowances. All technical proof remains mandatory.

## Installed and verified

Each path below ends with the full installed source commit:

- Watchtower: `/opt/ddk-watchtower/repair-candidates/`, ddk-watchtower UID 999/GID 988.
- Sentry collector/diagnostic: `/home/bmess-ii/repair-candidates/`, bmess-ii UID 1000.
- Sentry fixed worker: `/home/ddropkick/repair-candidates/`, ddropkick UID 1001.

All 50 runtime hashes match; 29 imports pass per actual account. Disabled source,
sweep, diagnose, dispatch, verify, notify and observation entrypoints changed no state.
Earlier 90c9933 candidate roots remain disabled. Fresh-readiness helper, inactive
owner-route hook, normal-policy import root and three source-path drop-ins are installed.
Bridge additionally needs `/opt/ddk-watchtower/app`; its dynamic import problem was
reproduced, corrected and regression-tested. Receiver and bridge were briefly refreshed.
No recorder, Gateway or Telegram bot restart occurred.

Final signed bridge health 200; receiver listening; native gate four recording unknowns.
Six manual PASS, four technical PENDING, 0/2 confirmations and 32 normal reports remain.
Owner outbox contents/counts 70/26, staff deliveries 23 and controls actions 0 unchanged.

305 recovery tests pass, including 15 owner/import cases; also 13 fake-SDK Node tests,
15 bridge Python tests and JS→Python HTTP integration. These are synthetic, not live
fault/recovery/model/delivery proof. Archive staging/disabled entrypoints/rollback
passed for all three roles locally and imports passed on both hosts.

## Preservation and rollback

Recorder PID 1767/configuration and Telegram bot PID 1147226 unchanged. Prior roots,
ledgers, budgets, consumed observation bytes, access-key hashes and owner network
grant preserved. Accepted 910.413222s sampled observation remains closed. Never reuse
it as post-action proof. Original two checkouts remain clean. No push or merge.

Root-only backups on BOTH hosts:
`/var/backups/bmes-repair-install-20261009-1743` and
`/var/backups/bmes-owner-install-20261009`.
Watchtower SQLite backup-API copies are audit-only; never restore over newer work.
Exact guarded software rollback and marker commands are in the installation result.
No live repair rollback is needed; no camera action occurred.

Private audit/scripts: `.local/repair-install-20261009/`; never export wholesale.
Keep private authorization records/admin IDs, secrets, DBs and footage host-local.

## Next exact task

Wait for separate live-scope approval and fresh restoration-ready statement. Then
recheck source/admin/SETUP/cycle/inventory/storage, recording policy and coverage,
clock uncertainty ≤2s and finite time budget. Arm root cleanup before credentials;
prepare new immutable policies/allowances; explicitly activate the owner lease;
obtain fresh capped all-four evidence BEFORE any fault. Camera4 remains Detect;
Constant requires explicit authority, new inventory binding and fresh baseline.
Do not improvise changes after stopping Camera1. Finish disabled and revoke only new
access. No second approver is required for this exception.

```sh
cd /home/astro/Projects/bmes-observation-demo-20261008
git status --short --branch
git log -2 --oneline
python3 -B -m unittest discover -s recovery/tests -p test_owner_maintenance.py -v
```
