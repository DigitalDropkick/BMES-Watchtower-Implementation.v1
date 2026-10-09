# Sentry unattended observation — execution result

October 9, 2026 UTC / overnight October 8–9 Eastern. Vega for Addam.

**BLOCKED: network correction and SSH authentication passed; real recording-report
integration did not. Observation is closed and disabled on both hosts, temporary
reporting credentials are revoked, and the user-added TCP/22 grant is preserved.**

The first reporting preflight failed before the collector began its 35-second
measurement. Exactly one window was consumed. No automatic retry, second window,
camera stop/start, repair, BMES model invocation, new notification, staff-role or
operational-state change occurred. No new recording growth/playback measurement was
performed in this trial. Existing recording and monitoring stayed running.

## Scope, times and revisions

Authority: Addam's `BMES-UNATTENDED-LIVE-OBSERVATION-20261009.txt` and subsequent
instruction confirming the saved narrow grant/test and directing continuation.
Task acknowledged 2026-10-09T03:56:21Z; hard task stop 07:56:21Z. The task stopped
live work early at the one-window failure boundary; the four-hour maximum was not used.

- Worktree: `/home/astro/Projects/bmes-observation-demo-20261008`.
- Branch: `observe/sentry-unattended-20261009`.
- Parent: `5652c6d9b158b8bb752c6a03c9ff1beb1d258704`.
- Installed narrow overlay: `6602bb1d948aebf8afbd2aac2adad95c9f80570e`.
- Disabled installation checkpoint: `fe9ae6d` (full ID in export manifest).
- Corrected preparation/rollback: `49b22154e7d7f41106f566930e64ded66dd205c2`.
- Final report/export commit: `EXPORT-MANIFEST.json`; no push or merge.
- Window: `sentry-observation-20261009-0356`.
- Started **2026-10-09T04:12:32.830490+00:00**; fixed deadline **2026-10-09T04:42:32.830490+00:00**.
- Sentry first closure **2026-10-09T04:12:51.295611+00:00**, reason `close_requested`.
- Watchtower first closure **2026-10-09T04:12:54.142122+00:00**, reason `trial_finished_or_stopped`.

Original checkouts and completed Phase2/3/3.1 state were preserved. The prior Desktop
working-demo export and its three user-edited documents were not overwritten.

## Network and exact failure

The effective Watchtower filter now includes TCP port 22 for the exact pair
`100.122.49.102` (Sentry `bmess2`) → `100.96.25.43` (Watchtower
`vps-vii-watchtower`). A bounded socket probe ran as `bmess-ii`, UID1000, connected
in **0.144020s**, and read the OpenSSH banner. The later trial's SSH journal records
successful public-key authentication as `astro` from Sentry. Its reporting command
then failed before normal receiver intake.

The original forced-command wrapper was below `/opt/ddk-watchtower`, which is
`0750 ddk-watchtower:ddk-watchtower`. Ordinary SSH user `astro` cannot traverse that
ancestor. A direct actual-account executable-path check returned false; no matching
report-relay sudo invocation occurred. The implementation's initial runtime-account
import tests did not cover this separate SSH-account path. That omission caused
this trial's failure. Neither credentials nor the network grant needed widening.

The exact user-added grant was:

```json
{"src":["100.122.49.102"],"dst":["100.96.25.43"],"ip":["tcp:22"]}
```

Addam reports its acceptance test was saved. Its authoritative policy revision and
full editor test output were not independently retrieved; delivered permission and
actual authentication were independently verified. This task did not edit policy,
duplicate the grant, or remove it. Final delivered-filter verification still permits
that pair. A network rollback, if separately requested, belongs to the owner's
policy workflow and must remove only that exact grant/test, preserving other edits.

## Correction prepared and tested after closure

The outer fixed-command gate is now staged at:
`/usr/local/libexec/bmes-observation/sentry-observation-20261009-0356/report-ssh`.
It is root-owned and executable; the private relay remains inside the service root.
No private directory permissions, account groups or staff roles were changed.

An actual `astro` execution with an invalid original command reached the gate and
returned the required **126** before sudo. The actual `ddk-watchtower` account can
execute the private relay. The staged public wrapper has no authorized reporting
key or sudoers grant; policies are disabled. This is an account/path rejection-gate
check, not proof of a valid authenticated relay invocation or HTTP intake.

The corrected installer stages these wrappers and tests both accounts **before**
a window claim or credentials. The corrected runner additionally requires the whole
SSH → fixed gate → sudo → disabled relay path to return `disabled=true` before
observation is enabled. That new valid-route probe remains unperformed live because
the single trial had already closed and its credentials were revoked.

## Installed components and current state

| Component | Account / wiring | Current state |
|---|---|---|
| Sentry collector and lifecycle | `bmess-ii`; `/home/bmess-ii/bmes-repair-pilot` | Four-module overlay installed; observation disabled; no recurring collection |
| Watchtower evaluator/relay/lifecycle | `ddk-watchtower`; `/opt/ddk-watchtower/bmes-repair-pilot` | Same overlay; observation disabled; repairs disabled |
| Field receiver | `ddk-watchtower-field-receiver.service`, `ddk-watchtower`, `127.0.0.1:8792/field/report` | Active; one call-site change supplies policy to transactional state/window check |
| Bridge | `bmes-controls-bridge.service`, `ddk-watchtower`; `/opt/bmes-controls-bridge/current` → existing `16b6e92ed2bc9ab5` release | Active; import refresh only, bridge business source unchanged |
| Existing guard/timer | `ddk-watchtower.service` / `.timer` | Existing schedule continues; technical rows remain PENDING |
| Temporary cleanup services | Root, one on each host | Completed; now **inactive and disabled** |
| Public reporting gate | Root-owned path above | Staged, ungranted and inactive |
| Repairs / model / owner route / allowances | All prior roots | Disabled; no new action/model allowance or owner-route patch |

Only receiver and bridge were refreshed. Recorder PID **1767** and configuration
hashes are unchanged; recorder/Gateway/bot/host were not restarted. No dependency,
runtime or system-package upgrades occurred. The full recovery archive was not deployed.

Changed runtime files: `recovery/observation_window.py`, `recovery/normal_transport.py`,
`recovery/normal_evidence.py`, `recovery/staged/sentry_normal_guard.py`, and the
Watchtower receiver call site. Existing release metadata is retained as the base;
the new window's `INSTALLED.json` records this overlay. All actual hashes, including
window configuration/control files and cleanup units, are in
`UNATTENDED-INSTALLED-FILES.json`; do not mistake the old base manifest for this overlay.

New per-host directories are `<root>/observation-windows/sentry-observation-20261009-0356/`.
Root-only backups on each host: `/var/backups/sentry-observation-20261009-0356`.
Watchtower's database audit copy used SQLite's backup API. Never restore it over
later reports, manual checks or approvals.

## Acceptance and evidence

| Required result | Actual result |
|---|---|
| Effective permission / bounded connection as collector | **PASS**, plus real reporting-key SSH authentication |
| Automatic window closure and scoped revocation | **PASS observed**; independent Sentry watchdog closed on request; repeated cleanup preserved first event |
| Actual-account corrected wrapper path | **PASS**, rejection gate and private relay accessibility only |
| Real authenticated HTTP 202 | **BLOCKED**, zero accepted normal Sentry reports |
| Report IDs / digests / subsecond arrival correlation | **None**, no intake reached; isolated regression coverage passes |
| Four-camera growth and playable video / natural rollover | **Not performed** in this trial |
| Fresh → stale → fresh normal checklist | **Not demonstrated live**; all four remain PENDING |
| Human approvals / previous budgets / unrelated delivery | **Preserved**, verified by table/file hashes |

Expected/configured camera slots remain **1, 2, 3, 4**. Cameras 1–3 are Manual (2),
camera4 is Detect (0); no settings were changed. The intended continuous-recording
policy, especially camera4, still needs owner resolution before a repair pilot.
No new positive recording status is inferred from process/API/configuration state.

Preflight storage: **345,970,851,840 / 499,694,788,608 bytes available (69.2364%)**,
with the established volume and inventory digests unchanged. This was a storage
preflight, not a recording-growth measurement. Full host-local footage paths/indexes,
camera credentials and footage remain on Sentry.

Relative clock bound: Sentry minus Watchtower **[-0.051606, +0.085160] seconds**.
Preflight recorder load sampled for 5 seconds: **160.8% of one CPU**, 16 logical CPUs,
load1 **4.50**, available RAM **8,616,972,288 bytes**. Trial stop thresholds were
load1 >12.8 or recorder CPU >400% of one CPU over >=2s, plus recorder disappearance,
state/cycle loss, rejected/unknown delivery, timeout, disabled state or deadline.
No systemd CPUQuota/memory cap was asserted. The failed preflight took
**1.177235s**, child user/system CPU **0.136097 / 0.025665s**,
peak child RSS **23,464 KiB**. It never entered recording collection or playback.

## Verification and preservation

**228 recovery Python tests passed** after the correction. The focused lifecycle
suite contains 25 cases (including inherited receiver cases), plus five new wrapper
boundary cases. Cases cover fixed deadlines, duplicate claims, old closed state,
boot identity/restart fencing, authoritative state/cycle failure, transaction checks,
interrupted provisioning, idempotent cleanup, load stops and hung/orphan decoders.
The orphan test initially exposed a child holding pipes after its parent exited;
that was corrected and the full suite rerun successfully. No production failure
was manufactured. No real host reboot/disconnection experiment was performed.

Existing local demo tests continue to pass. The prior actual 181-second **synthetic**
demo remains available in the original Desktop export; it is not this live trial.
No unrelated Node/build suites were repeated because their code was unchanged;
retain the earlier reported results as historical evidence.

Final audits after >180 seconds from closure confirmed zero normal reports and
four technical PENDING rows. There was no positive live baseline whose expiry could
be proved. The same SETUP cycle remains `4527399c-cf39-4aed-ab6a-6956b4dc573f`,
with unchanged six human checks and 0/2 confirmations. All notification/outbox,
staff-delivery, confirmation and action table hashes match pretrial. All Phase2/3
policies/ledgers/reservations match retained audits; Phase3.1 hashes match for
30 Sentry / 34 Watchtower files. Old observation
WINDOW/SHUTDOWN/CLOSED/revocation records are byte-for-byte unchanged.

## Disable, rollback and next decision

No active observation process, key, HMAC file, forced-command grant or temporary
sudoers entry remains. Both root repair stops and old observation stops remain.
New window policies are disabled; first closure events remain immutable. Cleanup
attempts are appended. The only cleanup services are disabled/inactive; no collection
or model timer was installed. The user's network grant intentionally remains.

Idempotent observation close, if ever needed for this already-closed window:

```sh
cd /home/astro/Projects/bmes-observation-demo-20261008
python3 -B -m recovery.deploy.observation_operator close
```

Source rollback is prepared and **dry-run verified on both real hosts**. From the
same worktree, these commands only inspect the rollback plan:

```sh
ssh sentry 'sudo -n python3 -B - --directory /home/bmess-ii/bmes-repair-pilot/observation-windows/sentry-observation-20261009-0356' < recovery/deploy/observation_rollback.py
ssh astro@100.96.25.43 'sudo -n python3 -B - --directory /opt/ddk-watchtower/bmes-repair-pilot/observation-windows/sentry-observation-20261009-0356' < recovery/deploy/observation_rollback.py
```

Adding `--apply` inside the remote command restores only guarded saved source and
the disabled Sentry normal-policy section, then refreshes receiver/bridge on
Watchtower. It refuses source/policy drift, live credentials or cached technical PASS.
It does not restore a database or remove prior audits. Additive inert lifecycle source,
closed-window directories and the ungranted public gate are retained for audit.
Local source rollback: switch the clean worktree to `demo/sentry-observation-20261008`;
this does not roll back installed host files. Never reset or rerun consumed history.

**Only immediate owner decision:** authorize one fresh bounded observation window
for the corrected reporting route. No new server login is needed. The new approval
must use a fresh window identity and retain this consumed claim; do not rerun
`observation_trial` as it stands. Refresh live preflight/bindings/hashes, verify the
entire authenticated route while disabled, then attempt real intake/rollover/expiry
within that new allowance. This approval is required because the supplied scope says
"There is at most ONE live observation window" and prohibits restarting its allowance.

Camera-stop testing, repairs, model calls and new notification delivery remain outside
this scope and require a separate later decision after successful integration review.
