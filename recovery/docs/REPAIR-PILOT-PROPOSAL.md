> Historical preparation record. For the current October 9 candidate and accepted
> observation milestone, use [REPAIR-ACTIVATION-BRIEF.md](REPAIR-ACTIVATION-BRIEF.md) and
> [REPAIR-READINESS-CHECKPOINT.md](REPAIR-READINESS-CHECKPOINT.md). Old blockers and
> paths below are historical; do not run an old pilot or replenish its allowance.

# Sentry repair pilot — preparation result, October 7, 2026

**Execution update, 23:48 UTC:** the separately approved observation installation
is now installed but **integration is BLOCKED**. Sentry cannot connect to
Watchtower TCP/22; zero normal Sentry reports were accepted. Both observation
policies are disabled and all new reporting credentials/grants are revoked.
Fourteen local recording windows covered natural rollover on all four cameras;
this does not prove receiver integration or recovery. Read
`OBSERVATION-INTEGRATION-RESULT.md` and `OBSERVATION-INTEGRATION-CHECKPOINT.md`
for current hashes, accounts, rollback and the reporting-path blocker. The
preparation/review observations below retain their original historical context.
Camera-stop, repair, model invocation and pilot delivery remain unapproved.

Prepared for Addam / Digital Dropkick by Vega. **SOURCE PREPARATION COMPLETE;
LIVE ACTIVATION NOT AUTHORIZED.** No repair, induced fault, model invocation,
notification, live deployment, permission change, operational-state change,
recorder/Gateway restart or production database write was performed in this task.

The recommendation is one **camera-1 manual-recording start**, after a separately
approved camera-1 recording-stop fault. No whole-recorder restart is proposed.
This package does not establish that a repair has worked on the real recorder.

**Next milestone: observation-only installation and integration, followed by a new
review.** Use `OBSERVATION-ONLY-INSTALLATION-SCOPE.md`. Camera-stop testing, model
invocation, action grants and pilot delivery are excluded from that installation.

Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
Branch: `prepare/sentry-repair-pilot-20261007`.
Source preparation commit: `fd685fb386e8f0e603afcabc31974aa31d65d0cb`;
the following handoff commit corrects the prepared reporting SSH account to the
verified Watchtower account, uses the effective systemd oneshot timeout, and adds
their synthetic regression tests. The Desktop
export manifest records that final commit and every exported file checksum.
Parent checkpoint: `32626fc5a68e653a24997fa9ae56eebae58ad20f`.
Installed Phase 3.1 remains `d612f73316bc3d2ed3c317afa85db170f09105b7` on both hosts.
Original checkout `/home/astro/Projects/bmes-controls` is clean at
`91035608d1997da5ddd9909f5ebe38b00966ebd7`; it was not changed. Nothing was pushed.

Review-correction source commit: `5f989ae65be03fb9d057ec2ccfa830bdf190e9fa`, following
pre-review head `990c0105e204b6916616a64ae64da344cd995063`. The review export is
`/home/astro/Desktop/BMES-Sentry-Repair-Review-20261007/`; its manifest records the
final documentation commit. `REPAIR-PILOT-REVIEW-CHANGED-FILES.txt` lists this review's
exact scope. The original preparation export is retained unchanged.

## Four review corrections

| Finding | Corrected behavior and regression evidence |
|---|---|
| Receiver timestamp precision | The Sentry v3 path stores real UTC arrival time to microsecond precision. Same-second fractional observations now pass the existing `observed <= received` gate. No sender-time clamping, replay allowance or future-time tolerance was added. Test exercises the patched authenticated receiver through the independent verifier. |
| Structured worker receipt and pilot outcome | The fixed-action receipt retains job/incident/lease/system/deployment/action/policy/allowance identity, whether start was attempted, reason and action timestamps. Watchtower validates and stores it durably; late correlated receipts are retained as unaccepted. Status and notifications distinguish recording health from PASS / NOT_DEMONSTRATED / UNKNOWN / FAIL / CANCELLED. |
| Old optional playback rejected negative reports | Structurally valid old playback remains measurement data, with original recording time and warning counts. It cannot support positive recording or recovery. Two real zero-growth/recording-false windows can still reach detection when the optional playable clip is old. Future/malformed media and stale reports remain rejected. |
| Pilot degradation/recovery routing | The future filter pins the real `blue_moon_portable` group, complete expected member set, Sentry deployment timestamp and approved event window. A healthy transition is paired with its whole preceding pilot-only chain using durable history. Missing/mixed/network history or a prior staff delivery preserves ordinary recovery delivery. Tests apply the actual delivery patch to isolated source-derived code, including restart/window expiry. |

Only the new pilot ledger gains a `repair_receipts` table; no production schema or old
pilot state was modified. A successful API receipt alone remains insufficient. A pilot
PASS requires both a confirmed attempted action and timely independent post-action
recording proof. Self-recovery/preflight skip can resolve recording health while the
repair pilot is **NOT_DEMONSTRATED**. Uncertain remote execution stays UNKNOWN and is
not retried. The status result is deterministically derived from retained receipts,
jobs and independent verification, so restarting the process does not change it.

Live read-only recheck at **20:44 UTC** confirmed both installed Phase 3.1 manifests
and state hashes unchanged, disabled markers present, repairs paused, empty action/
notification lists, and neither new root installed. Sentry remains SETUP with the
same state-change timestamp; normal Sentry reports remain zero. Recording samples
below are the earlier 17:34 observations, not new observations from this review.

## Current capability and actual readiness gap

| Capability | Verified current state | Prepared / still required |
|---|---|---|
| Real recording measurements | All four expected cameras grew and decoded in read-only observations. Phase 3.1 collector/runtime is installed but disabled; no recurring collector timer. | Additive v3 collector samples active raw MKVs, exports measurements only, accepts explicit negative/unknown evidence. Source-tested; not installed. |
| Authenticated normal intake | Existing HMAC receiver preserves full payloads at Watchtower loopback `127.0.0.1:8792/field/report`. Production Sentry report count remains **0**. Its Sentry reporting-secret file is **absent**. | Prepared fixed SSH relay to this existing receiver; requires new scoped reporting key and HMAC secret provisioned in the window. No new listener/firewall route. |
| Deterministic assessment | Normal `blue-field-policy.json` has **no Sentry camera mapping**. Installed receiver/guard use legacy checks and can infer health from incomplete flags. | Sentry-only receiver validation/replay patch and guard hook; strict shared evaluator; fresh growth plus actual decoded samples. No production schema migration needed. |
| Checklist/readiness | Sentry remains **SETUP**, cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`; seven PASS, growth 2/3/4 manually PENDING, 0/2 confirmations. | Only four technical growth rows are projected. Human hardware/live-view/Telegram checks and two distinct eligible humans remain required. |
| Dispatch/action/deadline | Durable controller, independent watchdog, cancellation, outbox and constrained worker exist as source and earlier disabled components. Whole upgrade is not established as installed. | Prepared camera-1 fixed action, separate one-action worker allowance, separate diagnostic reservation and normal-evidence adapter. Install into NEW roots/state only. |
| Post-action proof | Earlier pilot decoded the same older completed clips before/after; it demonstrated diagnosis, not recovery. | New gate rejects old clips even when freshly decoded alongside fresh growth. All four must supply new-segment samples after the action receipt boundary. |
| Owner delivery | Existing Watchtower credential destination matches the single enabled Addam administrator and a private-chat ID; historical notifier sends succeeded. One eligible staff route also exists. | New pilot messages/outbox use Addam's existing route. Prepared explicit owner-only filter for solely Sentry application/observability events inside an approved window. Mixed/other incidents keep existing routing. No test messages sent. |

**Cause of the gap:** the successful pilot used deliberately isolated observation
and pilot intake databases, not the normal `blue_field_reports/blue_field_current`
tables. No normal collector/key/mapping was connected. The installed guard returns
`no_report` before `sync_readiness`, so it never replaces those manual checklist
entries. This is an unconnected production evidence path, not proof of failed
recording or a stale-cycle defect. The completed pilot cannot backfill a current PASS.

The normal intended path is:

`Sentry read-only collector → HMAC envelope over forced-command SSH → existing
Watchtower loopback receiver → blue_field_reports/current → deterministic guard
and four recording checklist rows → read-only incident source → durable controller
→ isolated diagnostic → one fixed action → independent recording verifier → owner
outbox`. Separate watchdog scheduling enforces escalation even if diagnosis hangs.

The web bridge must use the updated strict evaluator and access the prepared
`recovery.normal_evidence` module. Its live import path and small service refresh
are deployment integration steps, not something this source-only task performed.
The normal Telegram checklist still permits existing manual check cycling; no
employee control was redesigned. The new technical feed must be fresh at approval.
Native deployment still requires all ten checks and two distinct eligible humans.
At 17:49Z there was one enabled admin and no confirmer; confirmations remained zero.
The second human must be arranged through the established access process.

### Existing staff commands — preserved

The current Sentry instruction file is
`/home/bmess-ii/clawd/memory/staff-keywords.md`; its hash stayed unchanged.
These are the inspected conversational instructions, not newly executed command tests.

| Phrase | Current prescribed behavior |
|---|---|
| Home | Stop the paging listener and create `/tmp/sentry_motion_paused`; keep recording. |
| Away | Wait 30s, clear that pause marker, start the listener and prove recording writes; do not run the older `after_hours_start` path. |
| Sale | Keep recording, turn paging off, show the Firefox live view and prove writes. |
| Sale over | Keep recording and paging off while packing; Away is the separate arming instruction. |
| Set up | Bring up recorder/live grid/Sentry 2G and verify disk writes, with firewall on. |
| Taken down | Treat packing/offline as expected and pause failure pages; do not purge recordings. |

The exact older phrase **Sale off** is absent from that inspected file, so its live
alias behavior remains unverified. This task neither removes it nor silently maps it
to another action. None of these phrases is used as the recovery executor.

## Inventory, recording policy, storage and new observations

Sentry is `bmess2`; recorder account **bmess-ii**, UID 1000, home `/home/bmess-ii`.
Recorder directory `/home/bmess-ii/agentdvr`. Watchtower runtime account is
**ddk-watchtower**, UID 999, home `/opt/ddk-watchtower`.
Watchtower has **no ddropkick account**. The prepared reporting relay therefore
uses its already supplied non-root `astro` account with a new forced-command-only
key. Sentry action SSH continues to use its verified `ddropkick` account.
No account or home directory was created, renamed or given new rights.

The installed Agent DVR UI and configuration identify **build 7390**. Read-only
`/q.json?cmd=editobject&ot=2&oid=N` forms establish the actual enum:
Detect=0, Alert=1, Manual=2, Disabled=3, Group Alert=4, Group Detect=5, Constant=6.
The current API/UI expose `record` and `recordstop`; execution of those controls
remains a maintenance-window test. Do not substitute newer API features solely
because they appear in the current public documentation.

| Camera | Configured / expected / active / observed | Installed mode | Encoder | Final growth window | New bytes | Active sample frames / timestamp warnings |
|---|---|---|---|---:|---:|---:|
| 1 | yes / yes / yes / yes | Manual (2) | Raw Record | 35.005s | 4,980,736 | 51 / 0 |
| 2 | yes / yes / yes / yes | Manual (2) | Raw Record | 35.005s | 3,670,016 | 35 / 1 |
| 3 | yes / yes / yes / yes | Manual (2) | Raw Record | 35.005s | 4,718,592 | 58 / 1 |
| 4 | yes / yes / yes / yes | Detect (0) | Raw Live | 35.006s | 1,048,576 | 15 / 0 |

All four reported recording in the inspected runtime. All have zero configured
recording prebuffer and a 900-second maximum segment setting. Global schedule
entries are empty despite schedule-enabled flags. Recent completed segments were
902–903 seconds. Camera 4 is **not Disabled** and is not configured as Constant.
Its current recording and long clips do not prove continuous recording through
quiet periods, a restart or future staff-command changes. The inspected status
does not independently establish a persistent manual override. The documented
staff intent is to keep recording; owner confirmation of the required recording
policy, especially camera 4, remains necessary. No mode was changed to obtain PASS.

Recording storage remained the expected root ext4 LVM volume
`/dev/mapper/ubuntu--vg-ubuntu--lv`, UUID `e520a194-0f1e-4bdb-a220-8ef24188e322`.
At the final measurement: total 499,694,788,608 bytes; available 387,325,771,776
bytes (77.5125%). Storage identity digest:
`3a54d325177c8bb5f9cd2dcae1c5ab559418af0e78367139979810a50373e2c3`.
Static v3 inventory digest, excluding mutable manual-recording run state:
`3faac86c0822d044516bbe04060552ae6b567866d16fc52b88b25af33d23efb9`.
Association uses the recorder's camera ID, configured storage/directory and
`AgentFile.ObjectId` index rows, not guessed filenames or modification times.

Final prepared collector probe ended **2026-10-07 17:34:33.785Z**, elapsed **37.426s**.
It ran source in memory under the recorder account, with an external 90s timeout,
single-thread decoding and low priority; nothing was installed or sent to an intake.
Measurement digest `a0abef64dcde4e91af5527c1e1dc4a1edac0755f9d89dd407e95d0b5cf555457`.
These observations were of a healthy-running recorder, **not after a repair**.

An earlier 30s active-file probe decoded 30/35/56/16 frames, with timestamp warning
counts 0/1/0/2, while the recorder still held write handles. Prepared v3 source then
passed a 32.721s run and the final 37.426s run. A 35s collection target was selected
because a nominal 30s global window can leave individual cameras fractionally
under 30s after index-read overhead. All final camera intervals exceeded 35s.
Warnings remain counted; timestamp warnings are permitted for sampled playability.
Corruption, missing parameter sets, truncated container and unclassified decoder
diagnostics cannot produce a passing active sample. No fault-free timeline is claimed.

General [Agent DVR recording documentation](https://www.ispyconnect.com/docs/agent/editing-cameras#recording)
distinguishes raw playback during recording from encoded recordings requiring
finalization. Here, actual local decoding established active-MKV playability.
The [official API reference](https://www.ispyconnect.com/docs/agent/api) and
[API schema](https://ispysoftware.github.io/Agent_API/)
were used as references; the installed forms and command assets determined this proposal.

## Exact proposed fault, action and acceptance rule

**Target:** camera ID 1 / object type 2 only, already in Manual mode. Baseline must
show all four expected cameras recording with fresh authenticated measurements,
current deployment/cycle/inventory/storage binding and valid human deployment.
Onsite Addam or a named operator must have the local recorder UI and rollback terminal.
No other recording-affecting command may run during the causal test window.

**Fault injection, PROPOSED, not executed:** on Sentry, as non-root `ddropkick`:

```sh
curl --noproxy '*' --fail --silent --show-error --max-time 7 'http://127.0.0.1:8090/command/recordStop?ot=2&oid=1'
```

This requests a normal stop of camera 1's manual recording; it does not stop the
recorder service, disable the camera, change its mode/schedule, delete video or
alter cameras 2–4. Normal file closure is expected, not forced truncation. The pilot
must verify the actual effect. If recording resumes by itself before dispatch,
record **self-recovered / repair pilot not demonstrated** and do not re-induce it.

**Only permitted automatic action, PROPOSED:** `start_camera1_recording` maps to
`GET http://127.0.0.1:8090/command/record?ot=2&oid=1`. The fixed executor is proposed
at `/home/ddropkick/bmes-repair-pilot/recovery/worker.py`, running as `ddropkick`.
No sudo or recorder restart is required for that loopback API action. The API
password is currently unset; do not change authentication/networking for the pilot.
Protect executor/config as root-owned; give its account write access only to the
new worker state. The model cannot supply a URL, camera ID, command or shell.

Controller dispatch requires two fresh, non-overlapping **at least 30s** windows
with zero camera-1 byte growth and explicit runtime `recording=false`, plus positive
evidence for cameras 2–4. Missing evidence, a network failure or a process flag alone
is not this repairable fault. Immediately before its fixed API request, the worker
rechecks camera 1 online, recording false and mode Manual. A changed precondition
is retained as `action_attempted=false`; it does not become a successful repair.

The worker reserves its single allowance durably before external I/O. Duplicate
delivery returns retained state. A timeout/crash/ambiguous result remains UNKNOWN
and consumes the allowance. Another job ID or process restart cannot replenish it.
The controller's incident deadline is immutable. No automatic repeat is proposed.
The future controller's `worker_allowance_id` must match the separately provisioned
worker allowance. Bare `success`, mismatched or contradictory receipts cannot pass.
The controller records valid late receipts for audit without accepting their outcome.

**Recovery boundary B:** Watchtower's local time when it receives/records completion
of the attempted action. This is later than execution and deliberately conservative.
For every camera, acceptance requires: valid fresh signed v3 evidence; the correct
Sentry deployment/cycle/static inventory/storage; positive actual byte growth in a
window starting after **B+2s**; a distinct camera-associated raw MKV whose recorder
index creation time is after **B+2s**; zero prebuffer; bounded decoding that produces
positive video frames from a verified opening keyframe. Clip timestamps are recording
index/media timing, not inspection time or mtime. No old clip can meet this rule.

Cameras 2–4 must also retain positive sampled recording evidence throughout the
window: an observation before B, subsequent observations with no gap over 180s,
and no observed stopped/unknown camera among those three. This is sampled continuity,
not certification of every frame. Failed samples/permissions/clock or inventory
changes withdraw confidence; model success or HTTP success cannot replace evidence.

**Timing resolution:** a segment started during the API call can precede B and is
therefore excluded. Wait for natural rollover, at most the observed ~903s under
normal operation, then decode the new active segment. There is no need to wait for
that new segment to close another 15 minutes later. No segment-duration change or
forced finalization is proposed. If active decode, rollover or timing proof fails,
escalate under the original deadline; do not substitute old video or extend time.

Both hosts reported NTP synchronization. The live window must additionally verify
relative clock uncertainty ≤2s; synchronization status alone is not that measurement.
Actual camera-start latency and API success response semantics have not been measured
because issuing the action is forbidden in this preparation phase.

## Proposed bounded policy — inactive

| Setting | Proposal / reason |
|---|---|
| Collection | 35s growth target, 30s after completion before next run; no overlapping unit. 90s oneshot start timeout plus at most 2s child cleanup, 40% CPU, 512MiB, one-thread decodes, Nice=10. Observed prepared run 37.426s without the future systemd CPU cap. |
| Freshness | Report ≤180s; sampled segment age ≤1200s; no future report; exact cycle/inventory/storage; monotonic receiver rejection of duplicate/older reports in one SQL transaction. |
| Detection | Two ≥30s zero-growth windows, gap ≤120s; positive other-camera evidence; first failed window anchors incident time. |
| Diagnostic / action | One new durable diagnostic allowance, ≤60s; one fixed action attempt, controller lease ≤15s, local status+start API budgets 3s+7s. Neither allowance reuses Phase 3.1. |
| Deadline | Resolution and deadline escalation at first failed window +**1800s**; independent sweep every 5s. Verification can recheck at 30s intervals without resetting expiry. |
| Timing budget | Conservative example: 210s detection +60 diagnosis +15 action +903 rollover +120 next collection +10 reporting +30 verification +5 sweep =1353s. 1800s leaves 447s margin. This is a proposed budget, not measured repair latency. |
| Recording interruption | Only camera 1 is intentionally interrupted. Plan roughly 1–5 minutes; **300s fault-injection abort threshold** with onsite manual restore. This is not a guaranteed maximum if the recorder/API itself fails. Cameras 2–4 must continue. |
| Delivery | Addam DM only for the pilot; 5s request timeout, three attempts per notice, 30s retry spacing. Failure retained; bounded delivery-failed notice on the same owner route, no recursive failure storm. Telegram acceptance is not human acknowledgment. |
| Unknown / late / cancel | Escalate uncertainty; no automatic retry. Late proof cannot make the new pilot PASS after deadline. Cancellation retains history and rejects late completion. A command already issued cannot be undone by cancellation. |

One failed notification does not prevent local escalation. If Telegram is unavailable,
the independent outbox/audit remains visible via `recovery.cli status`; the operator
must watch that console during the maintenance pilot. No second delivery channel is
claimed. The old notifier may separately notify Addam of the same topology event.

The prepared messages in `recovery/pilot_messages.py` cover problem, independently
verified recording and unresolved/needs-help outcomes. They include incident/delivery
IDs and the fixed deadline. The resolved message explicitly identifies pilot PASS or
NOT_DEMONSTRATED; it no longer delegates that distinction to manual audit inspection.
The new owner route references existing host-local files:
`/etc/ddk-watchtower/telegram_bot_token` and `/etc/ddk-watchtower/telegram_chat_id`.
Neither their contents nor a recipient ID is copied into this package. There was no
new test send. Historical owner delivery succeeded; live pilot delivery remains to test.

The later approved `owner_only_window` must contain `approved`, UTC `starts_at` and
`expires_at` (at most one hour apart), the actual `deployment_state_changed_at`, and
the complete topology `expected_systems` list. Keep the original window record until
its event chain is settled; a paired recovery may arrive after expiry. The filter
never cancels the existing owner outbox. Legacy topology clearing remains a monitoring
notice, not the new controller's independent repair-pilot PASS. No routing exception
is installed or enabled in the observation-only milestone.

## Source changes, tests and installation boundary

`REPAIR-PILOT-CHANGED-FILES.txt` lists the exact changed paths. Main changes:

- `active_video.py`, `normal_collector.py`, `normal_evidence.py`, `normal_transport.py`:
  bounded active-file decode, typed v3 positive/negative/unknown reports, independent
  post-boundary proof, continuity, existing receiver transport and disabled-first checks.
- `adapters.py`, `core.py`, `worker.py`: persistent-fault source, strict repair proof,
  fixed camera-1 action, durable global one-action allowance, timeout/cancel protection,
  structured receipts through `repair_receipt.py`, explicit pilot outcome, owner
  destination-file reference and notification deadline information.
- `diagnostic_contract.py`, `openclaw_gateway.mjs`: allowlisted advisory action and
  separate future diagnostic root; existing tool-free session and strict correlation
  remain. No model call occurred.
- `staged/sentry-*.patch`, `staged/sentry_normal_guard.py`: Sentry-only normal receiver,
  readiness/guard and owner-only event routing hooks. They remain source-only.
- New disabled/proposed configs and systemd templates; synthetic receiver/proof/action
  tests. No timer, receiver patch or runtime source was installed.

Validation after review: **185 recovery Python tests**, **12 fake-SDK Node tests**, **15 bridge
Python tests plus the JS→Python HTTP integration**, **27 application Node tests**,
and `npm run build` dry-run pass. `git diff --check` passes. All these commands were
rerun for this review; no dependencies or runtimes were upgraded. The receiver patch was actually applied
to a source-derived isolated handler and exercised with synthetic HMAC reports.
The staff patch was also applied with zero fuzz and its actual delivery function
executed against synthetic routing/delivery history. Guard compatibility is unchanged.

Coverage includes duplicate/replayed reports, malformed/future/stale/unbound evidence,
old playable video plus fresh bytes, other-camera gaps, unavailable agents, hung jobs,
false success, failed actions, late/unknown outcomes, cancellation before the API,
process restart, immutable deadlines, one-shot budgets, failed delivery and disabled
no-side-effect behavior. Real-host checks establish read-only recording measurements
and active-format capability only. They do not establish a real fault/recovery or new
authenticated production report arrival.

Final 17:40–17:41Z audits: Phase 2/3/3.1 state hashes, consumed reservations, source
hashes, recorder configuration, Sentry service PIDs, Gateway PID and revoked-key hash
were unchanged. Watchtower long-running service PIDs were unchanged; its existing
monitoring timer naturally moved from running to waiting without restarting.
Production Sentry reports remain zero. Both Phase 3.1 roots remain DISABLED,
repair-paused, with empty action/notification routes. No temporary access was added.

## Maintenance rollout and rollback proposal — DO NOT RUN during preparation

This describes the eventual overall sequence. **Stop after observation integration
and return its report.** The detailed installation boundary is in
`OBSERVATION-ONLY-INSTALLATION-SCOPE.md`; later steps here need separate repair-pilot
approval after that integration passes.

Use NEW roots: Watchtower `/opt/ddk-watchtower/bmes-repair-pilot`; Sentry diagnostic /
collector `/home/bmess-ii/bmes-repair-pilot`; Sentry action worker
`/home/ddropkick/bmes-repair-pilot`. Never reuse `bmes-phase31` state, invocation files,
old helpers or private keys. Preserve its original unknown reservation sentinel,
successful diagnostic records and retained open isolated incident/deadline.

1. After the owner block below is approved, re-audit hosts, clocks, recorder modes,
   inventory, actual accounts, service hashes, current cycle, routes and all stop files.
   Abort on drift. Pin a new deployment ID/current `changed_at`, cycle UUID, four-slot
   mapping, disk and static inventory digests in both collector and evidence policy.
   Do not change operational state from a script; use the normal human workflow.
2. Back up the current receiver, field guard, staff alert source, evidence policy,
   service definitions and SQLite using its backup API to a root-only, timestamped
   host-local directory. Save hashes. Do not restore an old whole DB during rollback.
   Receiver base hash `845ba94515532e4345d96c95c67dfaee4078a34c1161700bab5812ba72926841`;
   guard `e4d1dc7c6180eb0600690946b2353da81e3996841a0e5f9802c7e335d9f4e8e5`;
   staff alerts `25d55c521c749489635a7a2f2f6d261596fca322617c89cbeb93fe8dfd711a74`.
3. Install the reviewed source/modules into new disabled roots; stage patched copies
   of receiver and guard off-path with `patch --fuzz=0`, compile and compare hashes
   before atomic replacement. The Sentry-only normal policy starts disabled. Set
   Watchtower Python import paths to the new reviewed modules for receiver/monitoring
   and update the bridge's strict evaluator dependency. Preserve other system policy.
   **Pending maintenance actions:** existing receiver restart and bridge module/service
   refresh after backup/compatibility checks; no recorder, Gateway, Telegram bot,
   network or camera restart/configuration change is proposed.
4. For observation, provision only the new text HMAC secret on the two hosts and
   the new forced-command report key with expiry/cleanup. The report key uses
   `astro@Watchtower`, forced to the fixed loopback relay as `ddk-watchtower`. Diagnostic
   and action keys are excluded until a later approval; they would use `ddropkick@Sentry`,
   forced to the restricted diagnostic relay as `bmess-ii` and fixed worker as `ddropkick`. No PTY, forwarding,
   arbitrary command, default identity or widened sudo rule. Existing scoped session
   access is retained; no `operator.admin` workaround is part of this package.
5. With action/model/notification dispatch still disabled, enable only approved
   read-only observation and authenticated intake. Confirm real 202 arrivals and
   digest/field preservation; prove replay rejection and freshness withdrawal with
   isolated fixtures, not forged production data. Compare the four technical checks,
   test expiry withdrawal, stop observation and return the integration report. Sentry
   stays SETUP, human checks/confirmations untouched; no recurring timer is enabled.
6. Only after integration passes and later pilot approval: complete independent human
   checks and two eligible confirmations through normal workflow; rebind the resulting
   DEPLOYED timestamp. Before any fault, verify the owner-only event filter on isolated current
   source fixtures, inspect pending delivery queues, approve its exact ≤1h UTC window
   and the Addam route, and arrange its expiry cleanup. Never mute all BMES alerts:
   network/mixed/other-system events keep their existing policy. Obtain two healthy
   baseline reports and open an independent status console/onsite rollback terminal.
7. Create fresh UUIDs and empty incident/worker/diagnostic allowance state. Activate
   only the approved roles in the new unit templates: source, sweep, diagnose,
   dispatch, verify and notify. Give the diagnostic and worker one allowance each;
   worker expiry cannot outlive the maintenance window. Perform the single approved
   camera-1 fault. Stop at 300s and restore manually if the pilot has not resumed
   recording. Save before/after evidence, correlated acceptance, worker receipt,
   model result, immutable deadline and notification delivery state.
8. Reapply action/model stop controls after the one allowance; keep independent
   observation/deadline/outbox monitoring through the incident. Conclude PASS only
   on the new evidence rule before the fixed deadline; label self-recovery/unknown
   appropriately. Disable new execution and remove only newly granted keys at end.
   Keep every ledger and original deadline. Do not run a second pilot automatically.

The source package intentionally contains no approved deployment binding, credentials,
fresh allowances or live enable command. Those values depend on the actual window
and legitimate deployment transition. Authenticated new-route arrival, constrained
SSH execution, startup timing, full service wiring and real post-action proof remain
maintenance-window integration checks. A source test is not a substitute for them.

The three existing application targets are
`/opt/ddk-watchtower/app/field_report_receiver.py`,
`/opt/ddk-watchtower/app/blue_field_guard.py`, and
`/opt/ddk-watchtower/app/blue_staff_alerts.py`.
The receiver unit is `ddk-watchtower-field-receiver.service`; the existing
`ddk-watchtower.service` is a scheduled oneshot pipeline that imports the guard and
staff code. It does not need a recorder/Gateway restart. Preserve existing Python
path entries when adding `/opt/ddk-watchtower/bmes-repair-pilot` for those units and
the bridge. Confirm the bridge's exact installed service/import path during disabled
installation; it has not been proven by this preparation's source tests.

The future forced-command grants must accept exactly these command identifiers and
execute fixed argv as the indicated account; they must reject every other original
command. They are separately scoped grants, not a general shell or sudo permission:

| SSH grant | Identifier | Fixed executable and arguments |
|---|---|---|
| `astro@Watchtower`, report key | `bmes-sentry-recording-report-v1` | As `ddk-watchtower`, with cwd `/opt/ddk-watchtower/bmes-repair-pilot`: `/usr/bin/python3 -B -m recovery.normal_transport relay --policy normal-evidence.json` |
| `ddropkick@Sentry`, diagnostic key | `bmes-repair-pilot-diagnostic-v1` | As `bmess-ii`: `/usr/bin/python3 -B /home/bmess-ii/bmes-repair-pilot/recovery/diagnostic_worker.py --config /home/bmess-ii/bmes-repair-pilot/diagnostic.json --state /home/bmess-ii/bmes-repair-pilot/diagnostic-state` |
| `ddropkick@Sentry`, action key | `bmes-repair-pilot-action-v1` | As `ddropkick`: `/usr/bin/python3 -B /home/ddropkick/bmes-repair-pilot/recovery/worker.py --config /home/ddropkick/bmes-repair-pilot/worker.json --state /home/ddropkick/bmes-repair-pilot/state` |

The Watchtower invocation reservation belongs under `pilot-state/invocation/`, which
must exist before diagnosis and remain inside the unit's sole writable state root.
Every code/config/forced-command wrapper is root-owned and not runtime-writable.
No grant or sudoers rule was created during preparation. Host-key verification must
be populated and tested under the actual service accounts before dispatch.

**Immediate action stop during a future pilot**, on the respective hosts:

```sh
# Watchtower: stops further repairs while its independent watchdog can continue.
sudo -u ddk-watchtower touch /opt/ddk-watchtower/bmes-repair-pilot/pilot-state/PAUSE_REPAIRS
# Sentry: blocks the constrained action worker before any next API action.
touch /home/ddropkick/bmes-repair-pilot/state/PAUSE_REPAIRS
```

**Cancel a known incident on Watchtower** (replace only the incident UUID):

```sh
cd /opt/ddk-watchtower/bmes-repair-pilot
sudo -u ddk-watchtower /usr/bin/python3 -B -m recovery.cli --config pilot.json --state pilot-state cancel --incident INCIDENT_UUID
sudo -u ddk-watchtower /usr/bin/python3 -B -m recovery.cli --config pilot.json --state pilot-state status
```

The approved controller operator list must contain its actual runtime account for
these owner-operated local commands. Cancellation does not reverse a request already
accepted by the DVR; it rejects late results, retains history and prevents another
automatic action. No staff command or staff role is used for this control.

**Independent recording rollback:** after inspecting actual current recording state,
the onsite operator can use camera 1's existing Record button, or on Sentry:

```sh
curl --noproxy '*' --fail --silent --show-error --max-time 7 'http://127.0.0.1:8090/command/record?ot=2&oid=1'
```

This is an explicitly authorized manual restore, not an automatic retry of an unknown
remote action. Verify new bytes/video afterward. If the API fails, retain UNKNOWN and
contact Addam; do not escalate to an unapproved recorder restart. No footage rollback,
camera-mode change or storage cleanup is required by the selected action.

**Full new-component disable** once the operator has taken ownership:

```sh
# Watchtower (root-owned release marker):
sudo touch /opt/ddk-watchtower/bmes-repair-pilot/DISABLED
sudo touch /opt/ddk-watchtower/bmes-repair-pilot/OBSERVATION_DISABLED
# Sentry:
sudo touch /home/bmess-ii/bmes-repair-pilot/DISABLED
sudo touch /home/bmess-ii/bmes-repair-pilot/OBSERVATION_DISABLED
sudo touch /home/ddropkick/bmes-repair-pilot/DISABLED
```

Full disable halts new processing, including watchdog/notifier work in that release;
it does not cancel an API request already underway or resolve an incident. Prefer
repair pause plus explicit ownership while deadline/outbox work must continue.
These paths do not exist as activated components today. No rollback is currently
needed on either host because nothing was deployed in preparation.

For a later software rollback, stop only the new pilot/collector timers, retain all
state and receipts, revoke only its new keys, restore saved source/config/drop-ins
with hash guards and restart only the approved receiver/bridge components. Do not
remove the owner-only routing exception while a pilot-generated unresolved event
could newly fan out to staff; hand that event to Addam and resolve its routing first.
Do not restore the old database over newer observations/approvals. Existing recorder,
Gateway, Telegram workflow, storage and footage stay in place.

Exact new-timer stop commands for that future installation (markers above first):

```sh
# Watchtower:
sudo systemctl stop bmes-repair-pilot@source.timer bmes-repair-pilot@sweep.timer bmes-repair-pilot@diagnose.timer bmes-repair-pilot@dispatch.timer bmes-repair-pilot@verify.timer bmes-repair-pilot@notify.timer
# Sentry:
sudo systemctl stop sentry-evidence-proposed.timer
```

Do not delete the release or its state. Stopping timers prevents new starts; already
running requests retain their original leases/deadlines. The full-disable markers
fence results, and the onsite operator takes responsibility for unresolved recording.
Do not run these future commands against an earlier Phase 2/3/3.1 release.

Local source rollback today: from a clean worktree, switch back to
`pilot/sentry-phase31-20261006`; the preparation commits remain on their own branch.
Do not reset, amend, delete or rerun the completed pilot history.

## Owner decisions, separated by milestone

**Next, complete observation integration:** the first approved installation/window
was executed and closed with a reporting-path blocker, documented in
`OBSERVATION-INTEGRATION-RESULT.md`. Resolve the Sentry → Watchtower TCP/22 path
through the existing authorized network process, then obtain a fresh supervised
observation window and fresh expiring report-only credentials. Do not reuse the
closed window. Prove authenticated arrival, timestamp preservation, normal
evaluation and expiry/resumption before considering the later test.

**Later, after integration passes:** the following repair-pilot decisions remain together:

1. **Window and operator:** approve a 45-minute maintenance slot with UTC start/end
   and a named onsite person able to restore camera 1 at the 300s abort threshold.
   Include the receiver/bridge integration refresh and scoped credential provisioning.
2. **Authority:** approve exactly one camera-1 `recordStop` fault, one fixed `record`
   recovery attempt, the independent manual restore, and one NEW restricted diagnostic
   allowance. No whole-recorder restart, other camera repair, second attempt or old
   Phase 3.1 allowance reuse.
3. **Readiness/policy:** state whether all four cameras must record continuously,
   including quiet periods, and resolve camera 4's Detect/manual-state policy. Complete
   current technical/human readiness and obtain the second eligible human through the
   existing access process. No SETUP repair exception or manufactured confirmation.
4. **Limits:** approve or replace the proposed 1800s fixed deadline, 300s injected-fault
   abort threshold, one-action/one-model budgets, evidence limits and delivery retries.
   Values remain PROPOSED and inactive.
5. **Delivery:** approve Addam's existing Watchtower DM route, the owner-only Sentry
   event window, retained delivery-failure behavior and console supervision. No new
   staff-wide delivery is requested; existing mixed/other incident routes remain.

Next task: **resolve the documented reporting-path conflict and complete a separately
approved fresh observation window**. Camera-stop testing follows successful
integration review and a separate explicit approval; do not combine those authorities.
Safe resume command now:

```sh
cd /home/astro/Projects/bmes-recovery-20260927
git status --short --branch
python3 -m unittest discover -s recovery/tests -q
```

Read this file and `REPAIR-PILOT-CHECKPOINT.md` before any live action. The earlier
`PHASE3.1-CHECKPOINT.md` remains the authoritative completed diagnostic history.
