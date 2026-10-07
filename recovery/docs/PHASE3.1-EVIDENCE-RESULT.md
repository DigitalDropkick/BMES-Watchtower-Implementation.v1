# Phase 3 evidence and diagnostic result — PASS

Completed October 7, 2026, at approximately 10:21 a.m. Eastern / 14:21 UTC.
Addam / Digital Dropkick · Vega · Watchtower and Sentry only.

**All four expected cameras showed measured recording growth and playable samples.
One evidence-backed diagnostic completed successfully. Execution is disabled again,
temporary access is revoked, and its invocation allowance is consumed.**

The model returned `no_fault_observed`, proposed no repair and cited the exact supplied
recording evidence. Fresh independent measurements after the diagnostic were consistent
with that result. This proves evidence-backed dispatch and diagnosis. **No repair or
recording recovery was performed or demonstrated.**

## Inventory, storage and what was actually measured

The authoritative baseline is Sentry's existing recorder configuration, reconciled with
the previously approved four-camera inventory. Expected, configured, active,
recording-enabled and observed cameras are all **1, 2, 3 and 4**. Camera 4 was not excluded.
Its record-mode value remains 0; cameras 1–3 remain 2. Camera IDs are associated with
recordings through the recorder's configured media locations and recording index.
The collector checks real file sizes, identity and rollover, then actually decodes video.
Footage, recording filenames, camera endpoints and credentials remained on Sentry.

Recording storage remains the same root ext4 LVM mount on
`/dev/mapper/ubuntu--vg-ubuntu--lv`, filesystem UUID
`e520a194-0f1e-4bdb-a220-8ef24188e322`. Disk identity and inventory matched throughout.

Total space: **499,694,788,608 bytes**.
Available before the diagnostic: **392,019,197,952 bytes
(78.4517%)**; afterward:
**391,990,083,584 bytes (78.4459%)**.
No cleanup, storage-layout or retention change was performed. The higher free space
than September's historical observation was not attributed to a cause.

Both pilot measurement intervals lasted approximately 30 seconds:

- Before: `2026-10-07T14:16:44.346594+00:00`–`2026-10-07T14:17:14.374042+00:00`.
- After: `2026-10-07T14:17:53.342662+00:00`–`2026-10-07T14:18:23.371322+00:00`.

| Camera | Expected / configured / enabled / observed | New bytes before | New bytes after | Decoded frames at opening / middle / end | Opening keyframe | Samples with diagnostics |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| 1 | Yes / Yes / Yes / Yes | 4,456,448 | 4,194,304 | 50 / 49 / 49 | 0.039 s | 0 |
| 2 | Yes / Yes / Yes / Yes | 3,407,872 | 2,621,440 | 36 / 34 / 37 | 1.806 s | 3 |
| 3 | Yes / Yes / Yes / Yes | 4,456,448 | 4,194,304 | 57 / 60 / 58 | 0.175 s | 1 |
| 4 | Yes / Yes / Yes / Yes | 786,432 | 1,048,576 | 15 / 14 / 16 | 1.506 s | 2 |

Each decoded sample was two seconds long. Frame counts and warning counts happened to
match in the before/after reads of the same completed clips. Playback was freshly
checked both times; these are not newly completed post-diagnostic clips. Separately,
new recording bytes were measured over each interval.

| Camera | Completed recording start, UTC | End estimated from measured duration, UTC | Pre-test decode, UTC | Post-test decode, UTC |
| --- | --- | --- | --- | --- |
| 1 | 13:58:36.929745 | 14:13:40.522745 | 14:16:47.567987 | 14:17:56.661696 |
| 2 | 13:53:53.221270 | 14:08:57.144270 | 14:16:51.559980 | 14:18:00.658325 |
| 3 | 14:00:36.501298 | 14:15:40.244298 | 14:16:55.445892 | 14:18:04.553975 |
| 4 | 13:54:42.551104 | 14:09:46.077104 | 14:16:56.671769 | 14:18:05.842957 |

All table times are October 7 UTC. Recording starts come from the recorder's index;
completion estimates use actual measured clip duration. Observation/arrival times:

| Evidence | Observed, UTC | Authenticated arrival, UTC |
| --- | --- | --- |
| Baseline | 14:17:14.457566 | 14:17:16.142082 |
| Post-test | 14:18:23.443611 | 14:18:25.647622 |

Baseline digest cited by the model:
`646e69ab692aab53c8ddd71ee298f053485f09510fdd06c4001827286c0f8d9f`.
Post-test digest:
`1f18c3021aefa3426a1a9a97f535ea8236c7e94312c85514559f4ca481184fdd`.

An earlier 60-second observation from `01:53:01.810762Z` to `01:54:01.843384Z`
measured **693,668 new bytes and one natural file rollover on camera 4**. Its new segment
started at `01:53:16.131095Z`; playback evidence came from an earlier completed clip.
All four cameras passed that observation too. Two other 60-second observations also
passed, with camera 4 adding 786,432 bytes each. This resolves the earlier short-window
camera-4 uncertainty for the measured intervals; it does not prove continuous overnight
coverage or every frame of every recording.

## Collector correction, reporting and limits

The earlier collector sampled only the first two seconds of a completed file. Some real
files begin with video packets before their first independently decodable keyframe;
an inspected opening keyframe was 5.349 seconds into its file. Zero decoded frames were
correctly rejected, but that fixed opening test did not describe the later playable video.

The corrected measurement version 2 locates the first keyframe within a bounded ten-second
opening inspection and actually decodes two seconds there, at the middle and near the end.
It exports exact sample offsets, decoded frame counts and warning counts. Missing timing,
missing keyframes, permissions failures, no files, zero growth or failed decoding remain
unknown/insufficient. The strict intake validates all required fields, camera/disk/inventory
binding and freshness, and rejects malformed, stale, replayed or future reports.
Historical version-1 compatibility remains; this pilot requires version 2.

Some samples emitted decode diagnostics; earlier local investigation identified timestamp
warnings among them. The measured portions were playable. This is not a claim that the
pre-keyframe opening, every frame or all timestamps are fault-free. No encoder/GOP setting,
recording file or camera configuration was altered to obtain a passing baseline.

The additive collector runs on demand as Sentry's recorder account in a transient,
read-only unit with lowered priority, 40% CPU quota, 512 MB memory cap and a 90-second
measurement limit. The rollover wait was a single bounded foreground operator process.
All collection processes have finished; no recurring collector/model timer was installed.

Only signed nonsecret measurements were exported over authenticated operator SSH to
Watchtower's isolated intake under its actual UID 999. Existing HMAC keys were reused
in place from protected Phase 3 roots. No key was copied/exported/rotated. Compatibility
was rehearsed with isolated fixtures; the production receiver/database and notification
path were not used, patched or restarted. Production Sentry field-report count remains zero.
The independent evaluator is deterministic and separate from the diagnostic model.

There are three historical observation reports in `evidence/observation.sqlite3` and
two fresh pilot reports in `evidence/pilot.sqlite3`. Earlier observations use a distinct
observation identity; pilot reports bind to the actual SETUP cycle and inventory:
`sentry-setup-4527399c-cf39-4aed-ab6a-6956b4dc573f-c90403be9351`.
They do not assert that Sentry is operationally DEPLOYED.

## Authorized exception and diagnostic proof

The normal diagnostic gate initially blocked while Watchtower recorded SETUP. Addam then
explicitly authorized bypassing that prerequisite for this one diagnostic. The implemented
exception is narrower than operational deployment approval:

- One existing SETUP cycle and unchanged state timestamp; no TRANSIT or changed-cycle use.
- Owner authorization in root-protected configuration; dispatch validity is limited to
  one hour, with enough remaining time for the complete 60-second job.
- Only the Phase 3.1 one-shot diagnostic transport; repairs, action lists and notification
  routes remain empty/disabled. It cannot serve as recovery verification.
- Fresh, complete version-2 recording evidence and existing isolated-session safeguards
  remain mandatory. `pilot-diagnose` and the pre-transport verifier both enforce them.
- Production checklist, staff roles, two-person approvals and operational state are unchanged.

Exception validity: `2026-10-07T13:44:37.570004Z` through
`2026-10-07T14:44:37.570004Z`. It is already inoperative:
both roots/configs are disabled, the allowance is consumed and temporary SSH access revoked.
The exception was recorded once in the append-only diagnostic audit.

The installed dispatcher authenticated from Watchtower UID 999 to the Sentry relay before
activation and obtained a disabled handshake without consuming a model call. Pre/post
session checks confirmed the same session UUID
`5a113577-b29f-424e-baf9-3c4444108a7d`, session key
`agent:main:subagent:bmes-recovery-diagnostics`, read-only permission, send denied,
zero tools/notices, no parent or delivery recipient, and no active run afterward.
Only operator.read/write was used; credentials and Gateway were not changed.

**Diagnostic PASS — exactly one new invocation.**

- Job/run: `44ec0d45-cecc-48f8-a981-3af3274eeb2d`.
- Dispatch started `2026-10-07T14:17:19.034475Z`.
- Correlated acceptance recorded `2026-10-07T14:17:21.162528Z`.
- Schema-valid result completed `2026-10-07T14:17:47.768182Z`.
- Fixed deadline `2026-10-07T14:18:19.013819Z`; approximately 28.7 seconds elapsed.
- Classification `no_fault_observed`; proposed action `null`; citation matches the baseline.
- Both durable ledgers agree. Watchtower independently revalidated the stored result.
- Zero repair jobs, zero repair attempts, zero notification records. No retry occurred.

The controller's write-once reservation intentionally retains its initial `unknown`
sentinel; final success is in the correlated job/result and Sentry run records. Preserve
all of them. The isolated pilot incident remains retained as open with its original
elapsed deadline, while its only job is done. It is not a production incident or a claim
of recovery; no scheduler is running against it.

Independent post-test evidence again passed all four cameras. This corroborates the
model's limited recording observation; it is not maintenance-window recovery proof.

## Exact changes, tests and current state

Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
Branch: `pilot/sentry-phase31-20261006`. No push, merge or publication.
Original checkout `/home/astro/Projects/bmes-controls` remains untouched at
`91035608d1997da5ddd9909f5ebe38b00966ebd7`.

Runtime commits:

- `ffd544592efa5fbad77a829c325e552bd228243d`: measured opening keyframe evidence,
  version-2 validation, separate Phase 3.1 paths and installed stop-resolver checks.
- `d612f73316bc3d2ed3c317afa85db170f09105b7`: owner-authorized diagnostic-only SETUP exception with strict
  cycle/time/evidence checks and an explicit audit event. **Currently installed.**

Source and documentation changed since the previous handoff:

```text
recovery/adapters.py
recovery/cli.py
recovery/core.py
recovery/deploy/phase3_install.py
recovery/deploy/phase3_window.py
recovery/docs/PHASE3.1-CHECKPOINT.md
recovery/evidence_ingest.py
recovery/openclaw_gateway.mjs
recovery/recording_evidence.py
recovery/tests/openclaw_gateway.test.mjs
recovery/tests/test_evidence_ingest.py
recovery/tests/test_phase3_controls.py
recovery/tests/test_recording_evidence.py
recovery/docs/PHASE3.1-EVIDENCE-RESULT.md
```

Additive installation roots:

- Sentry: `/home/bmess-ii/bmes-phase31`.
- Watchtower: `/opt/ddk-watchtower/bmes-phase31`.

Each root has 16 source/template files listed by exact path and hash in `RELEASE.json`.
The exception updated only `recovery/core.py`, `recovery/adapters.py`, `recovery/cli.py`
and that manifest. Their prior versions are retained under
`rollback-before-setup-exception/` in each root (path separators replaced by `__`).

Generated host-local files/directories:

| Host | Relative to its Phase 3.1 root | Current purpose/state |
| --- | --- | --- |
| Both | `DISABLED`, `observation-evidence-policy.json`, `evidence-policy.json` | Root stop and separate observation/pilot measurement policies |
| Sentry | `observation-collector-policy.json`, `collector-policy.json` | Recording measurement bindings |
| Sentry | `diagnostic.json` | Disabled; approval false, tool-free-session approval false, one-shot true |
| Sentry | `diagnostic-state/DISABLED`, `diagnostic-state/PAUSE_REPAIRS`, `diagnostic-state/diagnostics.sqlite3` | Disabled; one successful run retained |
| Watchtower | `pilot.json` | Disabled; no repairs/routes; bounded owner exception retained for audit |
| Watchtower | `evidence/observation.sqlite3`, `evidence/pilot.sqlite3` | Three observation reports and two pilot reports |
| Watchtower | `pilot-state/DISABLED`, `pilot-state/PAUSE_REPAIRS`, `pilot-state/invocation.json`, `pilot-state/recovery.sqlite3`, `pilot-state/pilot-diagnose.lock` | Disabled; consumed allowance and audit retained |
| Watchtower | `ssh/id_ed25519_diagnostic`, `ssh/id_ed25519_diagnostic.pub` | New private key remained host-local; remote grant revoked |

A short-lived source-restricted forced-command line was temporarily appended to Sentry's
`/home/ddropkick/.ssh/authorized_keys`, then removed exactly. Its original hash was restored.
No sudoers, staff permissions, provider credentials or production receiver config changed.
An earlier partial observation setup left two unused inert policy files beneath
`/home/bmess-ii/bmes-phase3/phase31-observation-20261006/`; they are not loaded.

Local ignored operator helpers, sanitized observations, receipts and audits are under
`.local/phase31/`. This includes `update_disabled.py`, `prepare_pilot.py`,
`run_pilot_once.py`, `revoke_diagnostic_key.py`, `read_only.py`, `collect_report.py` and
`post-pilot-preservation-comparison.json`. Never rerun the consumed pilot helper.

**Validation: 144 Python recovery tests and 11 Node Gateway tests passed.** Coverage
includes duplicate incidents, unavailable/hung agents, unsuccessful repairs, false success,
fixed deadlines and retries, late results, cancellation, failed delivery, restart durability,
disabled side effects, delayed-keyframe decoding, real-report schema/replay/freshness,
and the exception's expiry/cycle/repair-isolation checks. Tests use synthetic footage/events
and mocked external actions; those results are separate from the real measurements above.
Compilation and Git whitespace checks passed. No production dependencies/runtimes upgraded.

Final read-only audit around 14:21 UTC confirmed the old Phase 2 and Phase 3 manifests,
configuration and consumed durable records unchanged. The synthetic connection test was
not repeated. Recorder configuration, Gateway processes and inspected production source
hashes were unchanged. Recorder and Gateway were not restarted. The alert listener stopped
normally at 11:00:01 UTC under its pre-existing 7 a.m. cron rule, before the pilot; that
scheduled transition was inspected read-only. Watchtower's existing timer remained active.
Staff commands home, away, sale and sale off were not invoked or modified by this work.
Both disabled entrypoints were exercised again after completion and changed no state bytes.

## Disable, rollback and an incident already underway

All new diagnostic components are already disabled. To reassert stops through the named
host's existing operator account:

Watchtower:

```sh
sudo -n /usr/bin/touch /opt/ddk-watchtower/bmes-phase31/DISABLED /opt/ddk-watchtower/bmes-phase31/pilot-state/DISABLED /opt/ddk-watchtower/bmes-phase31/pilot-state/PAUSE_REPAIRS
```

Sentry:

```sh
sudo -n /usr/bin/touch /home/bmess-ii/bmes-phase31/DISABLED /home/bmess-ii/bmes-phase31/diagnostic-state/DISABLED /home/bmess-ii/bmes-phase31/diagnostic-state/PAUSE_REPAIRS
```

No diagnostic is underway. Stops prevent further dispatch and fence returned results;
they cannot prove that an already accepted remote model computation stopped. Preserve
its original deadline and uncertain outcome without retry if completion is unknown.
Here, the result is known and successful. The allowance and audit must never be reset.
A manually started read-only collector has its own bounded lifetime and is not cancelled
by diagnostic stops; none is running now.

Default rollback is to leave these roots disabled. To withdraw the additive installation,
first verify no Phase 3.1 operation is running and archive each new root, preserving all
ledgers/configuration. These optional commands were not executed:

Watchtower:

```sh
sudo -n /bin/sh -c 'test ! -e /opt/ddk-watchtower/bmes-phase31.archived-20261007 && mv -- /opt/ddk-watchtower/bmes-phase31 /opt/ddk-watchtower/bmes-phase31.archived-20261007'
```

Sentry:

```sh
sudo -n /bin/sh -c 'test ! -e /home/bmess-ii/bmes-phase31.archived-20261007 && mv -- /home/bmess-ii/bmes-phase31 /home/bmess-ii/bmes-phase31.archived-20261007'
```

Temporary remote access is already revoked. No recorder/Gateway restart, production DB
restore or credential rotation is required. Preserve the older Phase 2/3 roots and ledgers.

## Remaining decisions and next concrete milestone

**No further owner decision is needed to finish this diagnostic phase.** The temporary
exception achieved only this one diagnostic; it did not complete operational deployment.
At 14:20:56 UTC Watchtower still recorded SETUP, seven PASS checks and recording-growth
checks 2/3/4 PENDING. At 14:33:00 UTC the approval read showed 0/2 confirmations and only one enabled
administrator, no confirmers. These recorded operational checks are separate from the
passing isolated evidence. Staff/approval records were never fabricated or changed.

Before full operational deployment, complete the normal workflow and arrange a second
eligible human through the approved access process. Existing Telegram buttons are
Sentry → CHECKLIST → verified checks → CONFIRM READY by each eligible person → admin DEPLOY.
Check buttons cycle PENDING → PASS → FAIL → PENDING. Staff-permission changes still require
explicit authorization; the diagnostic exception does not authorize them.

The next engineering milestone is one separately approved repair pilot in a maintenance
window. Before activation, choose the exact permitted repair, prerequisites, expected
recording interruption and rollback; approve fixed resolution/escalation deadlines,
attempt limits and notification recipients/delivery. Those business settings remain
inactive. Then collect a fresh normal-deployment-bound baseline, run only that approved
repair, and require fresh independent recording evidence afterward. A model success
report must never substitute for recording proof. Any additional diagnostic invocation
also needs a new explicit allowance and separate durable state.

Resume/checkpoint: `recovery/docs/PHASE3.1-CHECKPOINT.md`.
This report contains no credentials, footage or raw conversations.
