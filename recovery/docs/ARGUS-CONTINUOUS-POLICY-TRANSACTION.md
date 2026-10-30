# Argus recording-policy transaction — preparation only

This helper changes the six current baseline views 11–16 from Detect (0) to
Constant (6). It does not stop recording, invoke a diagnostic, grant repair
authority, configure notifications, or alter expected inventory. The physical
grouping remains five sources: 11, 12+13, 14, 15, 16. No live setting request was
made during this source preparation.

The installed Agent DVR 7190 command implementation was inspected from its actual
CoreLogic assembly. `recordConstant` sets only `detector.recordmode=6`; it does
not persist that setting. For an already active camera, `switchOn` calls Enable,
which clears `_restart`, writes the already-true `settings.active`, and schedules
the recorder's normal object save five seconds later. The helper therefore checks
all six runtime views as online, connected, not connecting, and recording before
each request. It sends exactly one `recordConstant` per view and one `switchOn`
for view 11 after another fresh check. It waits at most ten seconds for on-disk
confirmation. There is no recorder restart or raw object-file replacement.

The static binary evidence pins Agent executable SHA256
`408209c1287cbb555ac9bd662e9198306ca4f7fe8197b3b896e5b7fe3b0749b5`
including its embedded CoreLogic.dll implementation (offset 30,956,608,
length 20,495,360, independently pinned SHA256
`0b87785114841b082506649ceae3c2a71e7cfb74368525e37ea60f5975efc5c1`)
and machine-identity digest
`d3133250ed98803ab86cbf969b919816513540699a2932e204f2d418e9143bd6`.
The plan also pins boot identity, recorder PID/start ticks, helper source hash,
recorder configuration hash, and the entire object configuration with only those
six mode fields normalized. It requires all six original detector-enabled and
forced-recording flags to be true, preserving them. Other settings, inventory,
storage, schedules, microphones and views must compare exactly.
Executable hashing precedes each settings/status read window. Both configuration
files are read again after runtime status; any byte change during that window
refuses the snapshot without retry. Unit PID, process start ticks, boot identity
and executable metadata are also checked again before returning the snapshot.
Boot identity uses a 64-byte procfs read and canonical UUID validation. The first
actual prepare attempt exposed Linux rejecting the generic 8 MiB procfs read with
`ENOMEM`, before any plan or camera mutation. That failed preparation remains
retained; the corrected reader has a regression on the actual local procfs path.
The corrected source also passed one in-memory read-only snapshot/precondition
rehearsal as root on Argus: all six views were connected, not connecting and
recording, with Detect mode unchanged. It created no plan, claim or remote file;
the installed helper remained unchanged. A fresh prepare after corrected
installation remains required before any setting request.

Natural counters are **not silently ignored**. A persistence update to, for
example, `settings.usedbytes` causes `static_objects_drift_including_counters`.
The result remains incomplete. Only hashes and selected nonsecret metadata are
retained; this helper does not save raw configuration or a raw backup. A later
operator cannot reconstruct arbitrary original settings from those hashes alone.
Known numeric `settings.usedbytes` changes are described in the private checkpoint
without being accepted. A successful result lists the actual six persisted mode
changes and confirms all remaining object fields, including counters, compared
exactly; recorder configuration is unchanged.
The inverse needs only the six fixed original modes and original detector flags.
The helper does not accept a guessed volatile-field exception or export
configuration values.

Each phase has a create-only durable claim. Every request has a fsynced
`unknown_before_request` event before HTTP transmission and a separate acceptance
event only on a valid reply. Timeouts, malformed replies, false success, drift,
and missing persistence halt the sequence without retry. A process restart cannot
reuse that phase's claim. Configuration and HTTP response secrets are never
written to the journal. Read-only checkpoint events retain hashes and selected
numeric/boolean runtime facts. The whole command has a sixty-second alarm; an
external timeout should also be used.

The API cannot atomically lock an independent operator's settings changes.
Reserve a period with no concurrent recorder-setting edits. Fresh state checks
reduce, but cannot eliminate, a change between the last read and the API write.
If a camera is reconnecting or actual status is uncertain, leave this portion
blocked. Never use `switchOn` on an inactive or reconnecting camera merely to
obtain persistence.

## Parent-reviewed execution commands

Install only the reviewed helper into a root-owned, non-writable source directory
on Argus. The audit parent must already be root-owned and not group/world writable;
the fresh leaf is created mode 0700. Replace the values below with the retained
authorization-record SHA and the exact plan SHA printed by prepare. Do not put
credentials or the full owner conversation in the plan.

```sh
sudo /usr/bin/timeout --kill-after=2s 65s /usr/bin/python3 -B \
  /opt/bmes-argus-policy/argus_continuous_policy.py prepare \
  --audit-dir /var/lib/bmes-argus-policy/NEW-UNUSED-ID \
  --authorization-sha256 AUTHORIZATION_RECORD_SHA256

sudo /usr/bin/timeout --kill-after=2s 65s /usr/bin/python3 -B \
  /opt/bmes-argus-policy/argus_continuous_policy.py apply \
  --audit-dir /var/lib/bmes-argus-policy/NEW-UNUSED-ID \
  --approve-plan-sha256 EXACT_PREPARED_PLAN_SHA256
```

Prepare creates no recorder setting change. Its apply validity is ten minutes;
expiry is rechecked throughout the transaction, and its remaining duration is
also frozen into a monotonic limit so a clock step back cannot extend it.
Root must review the candidate and plan before apply. Runtime health flags are
prerequisites only; they are not recording evidence. After a verified setting
transaction, independently collect bounded growth and decoding evidence, preserve
sample warnings and unknowns, and compare all six views. Previous views 12/13
zero-growth observations remain retained even though the later independent
30.071-second audit measured 524,288/262,144 new bytes in their recorder-owned files.

## Separate inverse, only when needed

Rollback is a new durable phase, never an automatic response or retry. It reads
the same attempt's request journal, checks actual current modes, and uses only
`recordOnDetectOn` on views this attempt actually changed to 6. That command sets
mode 0 and detector-enabled=true, so original true detector flags are mandatory.
It uses the same fresh guards and one idempotent `switchOn` for view 11 to save.
If actual live and disk modes are already original, rollback makes no API change. Unknown
original results remain unknown in their original ledger; observing the current
mode does not rewrite the prior execution history.

```sh
sudo /usr/bin/timeout --kill-after=2s 65s /usr/bin/python3 -B \
  /opt/bmes-argus-policy/argus_continuous_policy.py rollback \
  --audit-dir /var/lib/bmes-argus-policy/NEW-UNUSED-ID \
  --approve-plan-sha256 EXACT_PREPARED_PLAN_SHA256
```

Rollback does not expire the ability to restore solely because the prepare
ten-minute apply period ended. It still requires the same boot/PID, source,
inventory/storage/settings and healthy runtime guards. Drift blocks it; do not
relax those checks or substitute a whole-recorder restart. Stop further commands
after an uncertain result, inspect the durable ledger and actual recorder state,
and coordinate any separately required restoration. Retain the private audit.

## Isolated validation

`python3 -m unittest recovery.tests.test_argus_continuous_policy -v` executes the
actual transaction engine with synthetic external I/O. It verifies exact calls,
lost and failed replies, false success, duplicate claims, expiry, identity and
source drift, unhealthy/reconnecting views, unexpected settings/counters,
bounded persistence, partial/unknown rollback and preservation of other views.
It does not prove live mode mutation or post-change recording continuity.
