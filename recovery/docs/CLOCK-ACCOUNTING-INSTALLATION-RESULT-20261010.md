# Disabled clock/accounting installation — execution result, October 10, 2026

**Section A completed. Candidate 4559a13 is installed DISABLED on all three roles.**
All five finite actual-account synthetic cases matched their declared outcomes;
standalone clock and full actual-policy driver rehearsals passed. No Section B
maintenance window, credentials, recording report, camera action, repair, model,
pilot notification or recurring operation was activated.

This report records two additional import-probe failures and their resolution;
they were not erased or counted as successful probes. The runtime and application
source in the approved package were not patched during installation.

## Identity, revisions and accounts

| Item | Exact value |
|---|---|
| Installed candidate | `4559a13fb59a05196a85a51da77db4a2acb99cc1` |
| Approved archive SHA256 | `e2b2e1de0a85aa34d7f62799477ca6b81f7cbeec090a03abc9104cf47d12233d` |
| Preserved starting handoff | `87bfc21dbd8f5cf5aeddf6ab3798cfe6ff7c8ab0` |
| Tracked synthetic harness/tests commit | `6f3c2adcfb5c86d46a18889d60680dda6f0abfce` |
| New prepared pilot, UNUSED | `57b6d732-bc42-4f0e-ad78-58656a98a13c` |
| Prepared authorization record | `07a47ccd-25c6-4d6a-9674-a5b520d616b5` |
| Authorization recorded, not readiness/activation | `2026-10-10T21:18:39.525587+00:00` |
| Preserved CLOSED pilot | `61034f49-7ccf-4f14-8303-23ce82a8611a` |
| Worktree | `/home/astro/Projects/bmes-observation-demo-20261008` |
| Branch | `install/sentry-clock-accounting-disabled-20261010` |

The following documentation-only commit is recorded in the export manifest. The
harness commit adds reproducible test tooling; it does **not** change the installed
candidate or silently replace the approved archive. No push, merge or runtime upgrade.
The original two checkouts and all prior completed history remain preserved.

| Host/role | New root | Runtime account |
|---|---|---|
| Watchtower | `/opt/ddk-watchtower/repair-candidates/4559a13fb59a05196a85a51da77db4a2acb99cc1` | `ddk-watchtower`, UID 999/GID 988 |
| Sentry collector | `/home/bmess-ii/repair-candidates/4559a13fb59a05196a85a51da77db4a2acb99cc1` | `bmess-ii`, UID 1000/GID 1000 |
| Sentry worker | `/home/ddropkick/repair-candidates/4559a13fb59a05196a85a51da77db4a2acb99cc1` | `ddropkick`, UID 1001/GID 1001 |

Existing administrative SSH used `astro@100.96.25.43` for Watchtower and the
`sentry` alias/ddropkick for Sentry. No new SSH access or general sudo grant was made.
The prepared authorization binds Addam's existing enabled administrator identity,
current SETUP cycle and exact candidate. Its record hash is
`27448a4cfd0fd7a6e396cb4e7dfc963ac264794c83797f69458dad74d018d83c` on all roles.
The actual owner identifier remains private. There is **no** live approval, readiness
timestamp, maintenance claim/lease, issued invocation allowance or action ledger.
The read-only driver constructs schema fixtures in memory; it does not issue budgets.

## Installation, backups and exact shared wiring

The archive hash and all 62 manifest file hashes were checked locally, during staging
and after installation on each role. The export
`INSTALLED-HASHES.json` records every packaged, generated and wiring file hash.
All packaged source remains root-owned and
non-writable by the runtime accounts. All40 packaged Python modules imported under
each actual runtime account before the shared wiring update. Disabled source/sweep/
diagnose/dispatch/verify/notify entrypoints and reporting/worker handshakes returned
disabled without changing candidate files. The existing isolated session identity
was readable; no session or model call was created.

Both hosts retain new root-only backups at:
`/var/backups/bmes-clock-install-20261010-4559a13/`.
Watchtower also retains its SQLite backup-API audit copy there, mode 0600. The archive,
prechange metadata, saved app/policy/drop-ins and rollback are host-local. No database
was restored or exported. The backups preserve the pre-installation 737379c wiring.

Only `normal_recording.runtime_source` changed inside the disabled shared policy.
A parsed comparison proves every other policy field equal. The existing owner
maintenance field was already present and disabled; it was not added or enabled.
Only the three approved 40-sentry drop-ins changed. Installed hashes:

| Shared path | Installed SHA256 |
|---|---|
| `/etc/ddk-watchtower/blue-field-policy.json` | `8d89efdef5829dac00c37d5cc7aeafe52508cbafad64314b4ef1c4e92e27b196` |
| `/etc/systemd/system/ddk-watchtower.service.d/40-sentry-repair-candidate.conf` | `fac5f0fffefedff98033472ac29106dd289685ee1a9770feaf78769ea050eafd` |
| `/etc/systemd/system/ddk-watchtower-field-receiver.service.d/40-sentry-repair-candidate.conf` | `fac5f0fffefedff98033472ac29106dd289685ee1a9770feaf78769ea050eafd` |
| `/etc/systemd/system/bmes-controls-bridge.service.d/40-sentry-repair-candidate.conf` | `e8562a40325ec5737b3fb0148b01d417c1c2968c3a40ec133758339841bac3b4` |

Receiver and bridge refresh completed at `2026-10-10T21:19:07.414912+00:00` after
candidate-module imports passed. No scheduled monitor, recorder, Gateway, Telegram
bot or host restart was issued. Daemon-reload registered the new paths. Candidate
controller unit definitions remain inert under `/run/systemd/system`, without
boot enablement or timer starts. No collector timer was installed or started.

Receiver `ddk-watchtower-field-receiver.service` remains on loopback 8792, runtime
`ddk-watchtower`, actual cwd `/` (unit WorkingDirectory is unset), reviewed PID 2332807.
Bridge `bmes-controls-bridge.service` is also `ddk-watchtower`, cwd
`/opt/bmes-controls-bridge/current` resolving to
`/opt/bmes-controls-bridge/releases/16b6e92ed2bc9ab5`, reviewed PID 2332819.
Its actual PYTHONPATH is the new Watchtower candidate plus `/opt/ddk-watchtower/app`.
Authenticated read-only bridge health returned HTTP 200/databaseReadable=true; receiver
listener check passed. Bridge/native readiness reports false with four fresh-recording
UNKNOWN values; the four stored technical rows remain PENDING. Health uses the existing
credential in place and retains an ordinary bridge nonce; no secret or report is sent
outside the host.

### Additional probe errors, preserved explicitly

After the all 40-per-account candidate imports had passed, an additional service-entrypoint
probe used an empty systemd WorkingDirectory as subprocess cwd and failed before
Python started. The local shell continued to the already-approved wiring operation;
this extra probe did **not** pass before refresh. Its failure is retained in
`additional-import-probe-failure.json`. No candidate import failure had occurred.

The corrected cwd probe also returned 1 for the receiver, without its success marker.
Source inspection then showed that the receiver unconditionally binds its HTTP server
at module import. A port conflict is the supported explanation, but that probe did
not retain the exact exception text; it must not be claimed as a captured OSError.
Importing this executable beside its running service was an unsuitable probe. The bridge
module imported successfully using its actual cwd. Inspection confirmed the receiver's
three final server-start statements. A separate source-derived probe omitted those
three statements in memory, loaded its definitions and candidate evaluators as the
actual account, and passed. No live source was altered. Existing server health,
source hashes and strict evaluator imports all pass. Both earlier probe failures
remain failures in the evidence; no additional service restart was used to resolve them.

## Five finite synthetic accounting cases on actual Sentry

Harness: `recovery/tests/rehearse_sentry_accounting.py`. Each case ran **once**, as
actual `bmess-ii` through a transient system unit, importing the exact installed
candidate's `held_command`, `capture`, `persist_accounting` or `cleanup_samples`
functions. No recording/reporting entrypoint was substituted. Payloads only allocate
4MiB, sleep, exit or deliberately ignore TERM until the unit timeout.

Every case verified actual UID/EUID 1000, nice 10, NoNewPrivileges 1 and a failed write
with EROFS inside a directory otherwise owned/writable by that account. Actual loaded
unit properties were CPUQuota 40%, MemoryMax 536870912, TimeoutStart 90s, TimeoutStop 2s,
KillMode control-group, ProtectSystem strict, ProtectHome read-only, PrivateTmp yes,
UMask 0077 and empty ReadWritePaths. The stderr receipt was opened by PID1; no writable
sandbox exception was added. Candidate source and pilot state stayed unchanged.

| Case | Actual outcome | Elapsed s | CPU at capture ns | Final CPU ns | Peak memory bytes at capture | Unit exit status |
|---|---|---:|---:|---:|---:|---|
| normal | PASS | 0.386610 | 71491000 | 79972000 | 15646720 | 0 |
| failed_child | EXPECTED_NEGATIVE | 0.354408 | 70854000 | 76338000 | 15814656 | 7 |
| missing_ack | EXPECTED_NEGATIVE | 5.305736 | 71025000 | 90788000 | 15904768 | 124 |
| hung_child | EXPECTED_NEGATIVE | 92.380994 | 65582000 | 65582000 | [not set] | 15 |
| retained_cleanup | PASS | 0.356671 | 69533000 | 75711000 | 15847424 | 0 |

- **normal:** child completion, complete-workload metrics fsync, separate durable ACK,
  terminal status/final CPU, then exact unit stop. All verified.
- **failed_child:** intentional child exit 7 retained. Accounting and ACK succeeded;
  the unit failed with exit-code 7. This is expected failure handling, not successful
  collection or recovery.
- **missing_ack:** accounting was saved but the ACK deliberately withheld. Wrapper
  exited 124 after its finite five-second handoff. The missing ACK remains absent.
- **hung_child:** no completion receipt; original 90s unit start timeout sent TERM.
  Journal shows SIGKILL of the remaining synthetic child **2.250454s after** the
  timeout notice, then timeout failure. Total supervision 92.380994s includes service
  scheduling and bookkeeping. Configured stop timeout stayed 2s; measured scheduler
  latency is retained, not clamped or represented as an exact 92.000s guarantee.
  MemoryPeak/MemoryCurrent were `[not set]` after forced termination and therefore
  remain **unknown**, `accounting_complete=false`, with `collection_ValueError`.
  No completion or success is invented.
- **retained_cleanup:** child and metric handoff finished, unit remained loaded
  active/exited, then the candidate cleanup function returned/stopped exactly
  `bmes-rp-4559a13fb59a-sample-34.service`. Other units were not selected.

Fixture unit suffixes 30–34 and their receipts are isolated in
`<Sentry collector root>/accounting-fixtures/<case>/`. They create no pilot sampling
ledger or allowance. The harness rejects existing receipt directories; do not rerun
these consumed fixture instances. All five units are now stopped/unloaded and all
fixture processes gone. Primary capture stops returned 0; retained cleanup succeeded.
The redundant final safety stops returned 5 because the units had already unloaded;
subsequent inactive/MainPID 0 checks confirmed cleanup. Those codes are retained.

Before/after per-case service identities and process start metadata prove no change
to recorder/Gateway, tailscaled or ssh. Wider final preservation checks cover
monitoring, Telegram, cameras, old roots, reports, human records and grants. These
are real-host **synthetic workload** tests, not recording or recovery proof.

## Finite clock and actual-policy rehearsal

The standalone clock CLI and the tracked full driver were run from the exact
hash-verified package matching the installed 62-file source. Each ran one finite
check against both hosts; no retry-until-pass, discarded samples, clock/time-service
change or relaxed 2s rule. Raw nanosecond timing, setup, samples, uncertainty and
protocol responses are retained.

| Check | UTC start | Sentry-minus-Watchtower interval s | Conservative bound s | Outcome |
|---|---|---|---:|---|
| Standalone exact-package CLI | 2026-10-10T21:24:14.543008+00:00 | [-0.12879778, 0.552669071] | 0.552669071 | PASS |
| Full installed-driver rehearsal | 2026-10-10T21:25:06.329898+00:00 | [-0.225563072, 0.439430744] | 0.439430744 | PASS |

The standalone midpoint estimate was 0.2119356455s with uncertainty half-width
0.3407334255s. The driver's estimate was 0.106933836s with half-width 0.332496908s.
These estimates are distinct from true offset; the gate uses the conservative bound.
All three samples per host are retained, including slower exchanges.

The full driver validated real installed policy, prepared owner bindings/current
SETUP cycle, all three unused states, stopped controls, existing restricted-session
identity, current recorder inventory/storage and proposed configuration schema.
No claim, key, allowance, config mutation or maintenance clock was created.
Inventory digest: `99d179b9452cf558d223ca74d218ca2abdf6ce40a4ba4f9d96c7130b03c9caab`.
A future live activation must repeat checks before claim and again immediately before
Camera1 stop. Today's rehearsal is not future readiness or fresh recording evidence.

## Verification, final state and remaining scope

**363 recovery Python tests PASS (11.944s)**: existing 356 plus seven new synthetic
harness-classification regressions. They reject wrong exits, missing accounting,
wrong limits, uncleaned/foreign units, early/late timeout and falsely relabeled
negative outcomes. Eight isolated tests of the final generated rollback script also
matched expected restore/block behavior: complete install, partial install, later
source drift, cached PASS, observation enabled, missing stop marker, later operational state
and later deployment cycle. Service calls
were mocked and paths remapped; the live rollback was not executed. Diff/whitespace
checks passed. No unrelated refactoring or dependency change.

Final checks establish:
- All62 source hashes per new role match; all controls/configurations remain disabled
  or PROPOSED, state directories contain only their stop markers, no active fixture
  or controller timer, no claims/leases/access records/credentials/invocation ledgers.
- Every retained 737379c closed-pilot file hash/mode/owner is unchanged. Older roots,
  prior trials, evidence, consumed budgets and revoked access also remain preserved.
- Sentry remains SETUP cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, timestamp
  `2026-10-07T00:26:18Z`; 0/2 human confirmations, six manual PASS and four technical
  PENDING. Manual rows and human/audit records are unchanged. Report count stays 34.
- Camera1 Manual2 and Camera4 Constant6 configuration hashes, recorder PID 1767,
  existing administrative key hashes, known-host pins and owner TCP/22 grant persist.
  The existing monitor timer, Telegram and unrelated policy stay active/unchanged.

**Section B remains unauthorized.** Next is owner review of this installation report.
A later live approval must name candidate 4559a13 and unused pilot 57b6d732; then complete
fresh source/state/policy/session checks and obtain an actual restoration-ready reply
under the 240s gate. No second maintenance approver is needed. Fresh scoped access,
all-four resource-capped recording baseline, independently armed cleanup and a fresh
clock bound remain prerequisites before any Camera1 stop. No readiness reply is
requested for this completed installation stage.

## Exact rollback and retained evidence

On Watchtower, using the existing administrative account:

```bash
ssh -T astro@100.96.25.43 'sudo -n /usr/bin/python3 /var/backups/bmes-clock-install-20261010-4559a13/rollback-checked.py'
```

Rollback SHA256: `1d5545d728717b4ddf3322dbafc136e38f888b3bdcc955055cf6f463222f0c5c`.
The initial rollback.py is retained as audit evidence; use rollback-checked.py.
The final review added current-state/cycle guards so a later deployment cannot be
judged against the old cycle's PENDING rows. This changes only the root-only rollback
helper, not the approved candidate or shared wiring. Neither rollback was executed.
It requires unchanged SETUP state/timestamp and cycle, new-root stop markers, disabled
normal policy and four technical PENDING rows. Each file must match this installation's saved before or installed after hash;
intervening work blocks rollback. It restores only the saved policy and three drop-ins,
then daemon-reloads and refreshes receiver/bridge. It never restores the database,
changes cameras, restarts other services or deletes evidence. New roots/fixture receipts
remain disabled audit artifacts. No rollback was needed or performed.

Private execution records: `.local/clock-install-20261010/`. Do not export wholesale.
Retainable Desktop export: `/home/astro/Desktop/BMES-Clock-Accounting-Installation-20261010/`
and same-name ZIP. It includes this report, checkpoint, manifest/hashes, selected raw
clock/accounting/failure/preservation receipts, harness/tests and rollback rehearsal.
No credentials, footage, raw conversations, recipient identity or database is included.
The host-local backups and original source package remain intact.
