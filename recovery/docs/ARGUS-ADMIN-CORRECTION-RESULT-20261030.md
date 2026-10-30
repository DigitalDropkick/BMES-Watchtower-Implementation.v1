# Argus administrative correction — October 30, 2026

The corrected source is tested and packaged. New observation, diagnostics and
repairs remain disabled. This is not a live reporting or recovery result. Addam
chose to retain the boot-based baseline and conserve usage until the next reset;
do not reboot Argus or substitute late observations for its missing boot witness.

## Source and verification

Worktree: `/home/astro/Projects/bmes-argus-anthropic-20261030`.
Branch: `prepare/argus-anthropic-20261030`.
Corrected source: `7e24c20f71e64decce9184e0345561fb605947c1`, tree-identical to
independently reviewed `fa1196bf46e210e9ded2c62cdec9a7dc31913479`.
Prior documentation checkpoint `232b5526ce80d01fe8b9f8c05c50efefa861b2b6`
and the first administrative package206 remain preserved.

The correction places privileged Watchtower imports in a root-owned mirror of
the unchanged runtime73's319 files. Service-home source and database inspection
runs separately as UID999. Seven explicitly hash-pinned sidecars supply the
administrative preparation and cleanup; the service home is not made root-owned
and its permissions are not relaxed. See `ARGUS-WATCHTOWER-ROOT-SAFE-ADMIN.md`
for exact paths, trust boundaries and rollback.

- Full suite: **843 tests PASS**,25.507 seconds in the reviewed source worktree.
- Independent focused review: **75 tests PASS**,5.587 seconds.
- After merging into the primary worktree: the same **75 focused tests PASS**,
  5.855 seconds; Git tree comparison and whitespace validation passed.
- Independent archive check: all seven source files and embedded manifest match
  the reviewed Git source. These tests are local/synthetic; they do not prove
  live credential provisioning, watchdog execution or normal authenticated arrival.

Package: `Argus-Administrative-Tools-7e24c20f71e6.tar.gz`.
SHA256: `04521ad7768a3a0e9620d3ac58e9d20d0b050c47efd689f4b444122fea94f8e4`.
Tools manifest SHA256:
`d1160058395a51eb826e395306f39ce5f94dd363b78ee1da82865b212872be75`.
Root-safe Watchtower mirror manifest SHA256:
`28233aa8ae4847fe892d99e38288b961a990be8f2bb053f4e6d1d0a6bf93dad1`.
The unchanged runtime archive SHA256 is
`20626828d150db24bde104b5d769364cc7d574369393e5fa8521402cc1b681ef`.

## Argus: corrected installation paused before writes

The fresh audit found recorder restarts at23:05:04Z and23:06:49Z, changing PID911
to12976 within the same host boot. The actor/reason is unverified. This task did
not initiate either restart. Gateway remained PID7073.

Static view-definition hashes changed for slots11–16. Configured IDs, enabled
flags, source-address and stream-selection identities, and Constant6 recording
modes remain unchanged. The retained digest-only snapshot cannot identify the
underlying changed fields. No inventory binding was refreshed to accept drift.

All319 runtime73 hashes, existing package206 source, startup/sender configuration,
stop markers and credential absence matched. No corrected package, key, unit,
policy or camera change was made on Argus. The reviewed new package stays staged.
Reconcile this drift and recheck current source/state before later installation.
No rollback is required for the Argus portion.

## Watchtower execution

At23:38:01Z, the additive disabled installation passed:

- Root-owned319-file mirror:
  `/opt/bmes-argus-administration/runtime/73d0c5351480875b44b8f9ebbb908c8da29a9cdd`.
- Seven sidecars plus manifest:
  `/opt/bmes-argus-window-tools/7e24c20f71e64decce9184e0345561fb605947c1`.
- Root control marker:
  `/var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED`.
- Fixed wrappers `/usr/local/libexec/bmes-argus-recording-report-v1` and
  `/usr/local/libexec/bmes-argus-relay-root`. Their SHA256 values are respectively
  `c308848f4f4862696c2a3b9c43a73d4568a124a3030b7f9d690d26369cfaaa08` and
  `056dbeb33ae8d7fe24f857feadd1b43d0feaa684747be6b167283df9c50d678e`.

Actual root loader verification passed in0.186 seconds. Actual UID999 read-only
source/SQLite/control-marker proof passed in0.087 seconds:319 original runtime
files verified, no normal history, actual Argus DEPLOYED timestamp unchanged,
relay disabled and marker visible. The actual astro account used its existing
sudo access to the fixed wrapper; it returned disabled in0.016 seconds while stdin
remained open. This proves disabled rejection, not new-key authenticated arrival.

No plan, credential, grant, unit, report, observation window, normal-policy
activation, service restart or daemon reload occurred. The first installation
invocation rejected explicit directory metadata in the existing archive before
any write; the corrected bounded installer accepted only safe directory names
and still verified every one of the319 regular files. That failure is retained.

Audit/rollback directory:
`/var/backups/bmes-argus-observation/20261030T2335Z-admin7e24c20`.
All additions are inactive; leaving them with the stop marker present is the
default rollback. Do not restore a database or alter the service home. The final
host report records guarded removal details if uninstalling these exact additions
is later needed. Preserve the old runtime73, package206 and all earlier audit roots.

At23:41:48Z, normal source/policy/drop-ins, persistent service PIDs, confirmations,
setup-cycle hashes, operational states and existing authorized-key hash matched.
Argus's five normal tables and normal report count remained zero; notification
outbox137 and topology outbox44 were unchanged. The scheduled monitor continued
independently and was running during this read.

The full readiness-table hash changed. Comparing current rows with the retained
21:15Z SQLite audit found only `updated_at` changes in the four technical recording
rows; all remained PENDING, and manual rows matched that audit. Immediate preflight
retained only table hashes, so this is explicitly an older row-level comparison,
not a claim that every readiness byte stayed unchanged throughout installation.
No database writer was executed by this correction task.

## Exact remaining work and reboot boundary

The preparation helpers are not an end-to-end activation driver. The missing
local orchestration must bind a new plan, coordinate both prepared/armed roles,
verify an authenticated transport-only preflight, enable the exact normal policy,
launch the capped one-shot startup unit, and verify final closure/accounting and
current credential revocation. Its actual policy schemas and failure ordering
must be rehearsed before any live trial. See `ARGUS-NEXT-BOOT-EXECUTABLE-GAPS.md`.

Installation, synthetic checks and disabled-path verification need no reboot.
Proving the approved boot-based baseline does require a genuine future host boot:
the first passive witness must complete by boot+120 seconds, with the exact
five-minute cohort comparison afterward. Restarting only the recorder does not
satisfy this gate. The present boot is too old; no trial was started or consumed.
A reboot alone would not run a test because no boot launcher is enabled.

Addam prefers no reboot now. Preserve normal recording and wait for the next
normal power cycle after the missing orchestration is tested. Keep the original
900-second finite window, existing route authorization and owner Tailscale grants;
do not create a new identity, credential or claim merely to prepare a future run.
Broader source work and repeated test suites are deferred to conserve usage.

## Handoff

Redacted Desktop folder:
`/home/astro/Desktop/BMES-Argus-Admin-Correction-20261030/`.
The older integration and blocked-installation exports/ZIPs remain unchanged.
No raw camera configuration, source URLs, footage, database or credentials belong
in this export. The final export manifest records the exact handoff commit.

Resume with `git status --short --branch`, read this report and
`ARGUS-INTEGRATION-CHECKPOINT.md`, then implement/review the exact remaining local
orchestration. Do not repeat the completed full suite or actual-account milestone
without a relevant code change or new failure. No provider key or network grant
is currently requested from Addam.
