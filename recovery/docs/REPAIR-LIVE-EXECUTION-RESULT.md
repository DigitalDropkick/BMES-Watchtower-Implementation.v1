# Sentry maintenance execution — October9,2026

**Result: BLOCKED before the Camera1 fault. The single-use window is CLOSED.**
Camera4's approved Constant-mode change succeeded. Authenticated reporting, diagnostic
and action transports passed their disabled handshakes. An error in Vega's activation
orchestration then stopped preparation. Immediate cleanup disabled all three roots and
revoked all newly issued access. No Camera1 stop/start, recording collection, model
invocation or pilot notification occurred. No repair or recording recovery is proven.

## Actual timing and authority

Addam renewed restoration readiness while remote with an onsite helper. The installed
single-owner exception activated for pilot `a185c65b-8496-4993-935b-edbddbdd26ec` using
candidate `b1c6932c831f1ee9ebc3328e77d60c6e25835d04`.

| Event | UTC | Eastern |
|---|---|---|
| Maintenance activation | 20:29:10.259535 | 4:29:10 p.m. |
| Camera4 UI save confirmed | 20:30:19.879 | 4:30:19 p.m. |
| Configuration assertion stopped the driver | 20:30:24.352118 | 4:30:24 p.m. |
| All three immediate cleanup results retained | 20:30:29 | 4:30:29 p.m. |
| Original independent cleanup deadline | 21:13:10.259535 | 5:13:10 p.m. |
| Original absolute maintenance expiry | 21:14:10.259535 | 5:14:10 p.m. |

The original deadlines were not extended. Root cleanup services were independently
armed on all three roles before new credentials were granted. Immediate failure cleanup
ran successfully; the deadline-triggered cleanup path was not exercised by this trial.
The services subsequently exited on the retained CLOSED markers. No second window ran.

The maintenance identity is consumed and must never be reopened. No diagnostic/action
invocation ledger was created, but the prepared identifiers/configuration are retired
with this closed window. Do not reset the lease, delete CLOSED, or rerun its driver.

## What changed and what was measured

The actual Agent DVR7390 editor saved only Camera4's `detector.recordmode`, from Detect0
to Constant6. The host-local recorder JSON comparison found exactly that one setting
change. Camera1 remained Manual2; no legacy sale helper was used.

| Slot | Recording mode after closure | Post-close API flags | New growth/playback proof |
|---|---|---|---|
| 1 | Manual2 | online, recording | Not collected |
| 2 | Manual2 | online, recording | Not collected |
| 3 | Manual2 | online, recording | Not collected |
| 4 | Constant6 | online, recording | Not collected |

Those flags do not prove continuity, useful new frames or recovery. Recorder PID1767
remained unchanged. No recorder, Gateway, bridge, receiver or Telegram-bot restart was
performed in this attempt. Camera4 remains Constant as approved; automation shutdown
does not undo that intentional policy change. Physical scene/placement confirmation
remains separate from technical evidence and human deployment approval.

The refreshed inventory digest is
`99d179b9452cf558d223ca74d218ca2abdf6ce40a4ba4f9d96c7130b03c9caab`.
The recording-volume identity digest is
`3a54d325177c8bb5f9cd2dcae1c5ab559418af0e78367139979810a50373e2c3`.
This binding was prepared, but no fresh baseline/report was collected against it.
No accepted report IDs, report digests, collection timings, byte-growth intervals,
decode warnings or rollover results exist for this attempt. Existing normal Sentry
report count remained32. The temporary Sentry browser had CPU20% and512MiB caps on
its actual Snap scope, plus an independent150s cleanup; it closed after the UI save.
No footage or camera credentials left Sentry.

## Transport and exact failure

New scoped keys successfully exercised these fixed commands while disabled:

- `bmess-ii` on Sentry → `astro@100.96.25.43` → report relay as `ddk-watchtower`:
  `bmes-sentry-recording-report-v1`, reply disabled.
- `ddk-watchtower` → `ddropkick@100.122.49.102` → diagnostic relay as `bmess-ii`:
  `bmes-repair-pilot-diagnostic-v1`, authenticated disabled handshake.
- The same Watchtower account → `ddropkick` action worker:
  `bmes-repair-pilot-action-v1`, disabled result.

Each key rejected an unrelated command. Host keys were pinned, grants were restricted
to the source IP and fixed command, and expiry was bounded to this lease. A new HMAC
secret was transferred directly between hosts without being printed/exported. No HTTP
report was sent: transport authentication is not proof of authenticated intake or repair.
The existing Tailscale grant was used and was not modified.

The private activation driver's `runtime_steps.py`, WRITE_CONFIGS block, expected
`normal_recording.runtime_source_commit == <commit>`. The installed policy actually
and correctly uses `normal_recording.runtime_source == <absolute candidate path>`.
The candidate hashes and path were correct. This was Vega's orchestration error,
not production drift, a network failure or an unavailable agent.

Three new Watchtower candidate configuration files had been written before that check:
`pilot.json`, `maintenance/owner-routes.json`, and `maintenance/normal-evidence.json`.
The root stop marker remained present throughout; timers and work never started.
Cleanup changed the applicable configurations back to disabled. The central policy
was byte-for-byte unchanged, SHA256
`5beb70caf343f654d52faadd2910f143807b16edbaca8b261797af4b4c92b392`.

Review also found that simply merging the old and new normal-policy blocks would
retain the old closed `observation_window`. That was not applied. The local correction
now validates the actual runtime path and replaces only the explicit normal block,
retaining unrelated policy and excluding the old lifecycle/delivery references.

## Final disabled state and preservation

All roots retain their full source commit suffix:

- Watchtower: `/opt/ddk-watchtower/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04`;
  runtime `ddk-watchtower`, UID999/GID988; SSH login `astro`.
- Sentry collector/diagnostic: `/home/bmess-ii/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04`;
  runtime `bmess-ii`, UID1000/GID1000.
- Sentry action: `/home/ddropkick/repair-candidates/b1c6932c831f1ee9ebc3328e77d60c6e25835d04`;
  runtime/SSH login `ddropkick`, UID1001/GID1001.

All50 installed source hashes match. Release, observation and state stop/pause markers
are present; all three CLOSED receipts report credentials_revoked=true with no conflict.
Every new credential file and exact grant line is absent, including the new sudoers
rules. The original authorized_keys hashes match. Fixed root-owned wrappers remain
inert; no temporary browser, local CDP tunnel, collector or pilot timer remains active.
Exact installed source/configuration hashes are exported in INSTALLED-FILES-AFTER.json.

Sentry remains SETUP in cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, timestamp
`2026-10-07T00:26:18Z`; confirmations remain0/2. All four recording checks are PENDING,
with no cached recording PASS. Previous pilot roots, consumed budgets, observation
windows, source hashes, audit tables and original access compare unchanged. No old
database, confirmation, incident reservation or unknown sentinel was reset.

Root-only backups remain under `/var/backups/bmes-repair-live-20261009-1909/`, with
watchtower/sentry/worker subdirectories. The Watchtower database copy used SQLite's
backup API. Recorder configuration backups contain private data and stay on Sentry.

## Local correction and verification

No frozen attempt driver or installed b1 source was modified after the failure.
Local correction commit: `2efe1b57dc2d9e81eeaaf5bda2a5895534939931`.

- `recovery/deploy/maintenance_policy.py`: pure preparation/validation; no host writes
  or activation. Uses the real runtime_source schema, preserves other policy, rejects
  scope/source drift and lifecycle reuse, and prevents exporting host-local mappings.
- `recovery/tests/test_maintenance_policy_preparation.py`: six focused regressions.
- `recovery/deploy/package.py`: includes the helper in a disabled repair bundle.

Six focused tests passed. The full311-test Python recovery suite passed in22.607s.
A read-only in-memory rehearsal against the actual Watchtower policy passed without
changing that file or reopening the lease. All three role installations were rehearsed
in local temporary directories; all51 source hashes matched and31 Python files compiled.
These are preparation/synthetic checks, not live repair evidence.

Prepared archive: `bmes-recovery-repair-pilot-2efe1b57dc2d.tar.gz`;
SHA256 `c7c493d60debe86fa930ea7e4db8992183cc736bbf214ff428d06c7cc3640272`.
It is NOT installed or activated. A future activation driver must explicitly call the
new helper before writing configuration and before starting the clock. The old driver
is retained unchanged as evidence and remains prohibited from reuse.

## Rollback and next concrete milestone

No Camera1 restoration is needed: no Camera1 fault/action occurred. Automation is already
disabled and credentials revoked. Do not restore a database or whole authorized_keys
backup. Preserve the closed candidate and its receipts. Camera4's mode can be reverted
only through its normal recorder UI if the owner later requests that policy rollback;
do not run sale-mode helpers or replace the whole recorder configuration.

Next: prepare and validate a new activation driver using the corrected helper and a
new candidate/root/pilot identity. Validate the full normal-policy schema before any
production mutation; start from Camera4 already Constant and do not repeat that setting
change. Rehearse the exact disabled configuration/service/credential plan, then perform
guarded disabled installation under a new approved scope. Only after that preparation
is reviewed should Addam authorize a replacement single-owner maintenance window and
confirm restoration readiness. No second human approver is required for that exception.
Fresh all-four baseline, clock/resource/cleanup checks and all original fault/action/
diagnostic/delivery limits remain mandatory. This closed attempt grants no retry.

Worktree `/home/astro/Projects/bmes-observation-demo-20261008`;
branch `pilot/sentry-owner-live-20261009`. The export manifest records the final docs
commit. No push, merge, recurring activation or paid resource was used.
