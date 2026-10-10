> Current closure — October 10, 2026: pilot
> `61034f49-7ccf-4f14-8303-23ce82a8611a` is now **CLOSED and consumed**.
> The authorized tracked trial obtained two all-four recording baselines, then
> stopped before Camera1 fault because the relative-clock bound was 2.570818424s
> (limit 2s). Zero stops, repairs, model calls, pilot messages or manual restores.
> All new access is revoked; all three roles are disabled. All four technical rows
> returned to PENDING. Camera4 remains Constant; actual SETUP/human records persist.
> Read [REPLACEMENT-LIVE-RESULT-20261010.md](REPLACEMENT-LIVE-RESULT-20261010.md).
> Resume branch: `pilot/sentry-replacement-live-20261010`; installed source remains
> `737379ca322a9d3fcffa55561e12140c81984b31`. Do not reactivate this identity.
> Next is clock-measurement preparation/rehearsal and review of a new candidate
> and identity, before any separately authorized window and fresh readiness.
> The single-owner exception remains intended; no second approver is required.
> All preparation/activation instructions below are historical.

# Sentry replacement activation driver — installed review

**October 9, 2026: PREPARATION PASS; final candidate installed DISABLED. No replacement
maintenance clock started. No live test is scheduled or authorized by this result.**

The original policy-schema failure is corrected. The full driver now lives in the
release, and its actual policy checks run before claiming a window and before any
configuration write. The complete installed read-only rehearsal passed. The next
step is owner review, then a separately authorized window and fresh restoration
readiness. The single-owner exception remains the intended approach; a second
human approver is not required for this specific maintenance test.

## Exact candidate and identity

- Worktree: `/home/astro/Projects/bmes-observation-demo-20261008`.
- Branch: `prepare/sentry-replacement-driver-20261009`.
- Parent closed-attempt handoff: `ed7a267f9dd9c839dfd9a2a3801bf37b528aff5e`.
- Driver implementation: `f4cdc6cb37086f0607071a1df98861dbc4135c0a`.
- SQLite session correction: `03c7fa1a4a63c971fa7cba494545481d02bcdf08`.
- **Final installed source: `737379ca322a9d3fcffa55561e12140c81984b31`.**
- **Prepared pilot: `61034f49-7ccf-4f14-8303-23ce82a8611a`.**
- Prepared authorization: `6f1237c3-e761-4537-8734-757fd6f72d17`; SHA256
  `8775d2b85e1fa62c07de4451acd939fffa117d3675306a3bda89bd0f1fc5f3f4`.
- No start, expiry, live approval, ACCESS record, active lease, credential,
  diagnostic/action reservation, incident ledger or invocation allowance exists
  for this final identity. Ordinary deployment policy and confirmations are unchanged.
- Archive: `bmes-recovery-repair-pilot-737379ca322a.tar.gz`; SHA256
  `d1bfd64fc5d95eab442f992a3c37843346125ab7710c0dac429d15047c5c8e63`.

Each root below ends in that full final source commit:

| Role | Parent | Runtime account |
|---|---|---|
| Watchtower | `/opt/ddk-watchtower/repair-candidates/` | ddk-watchtower, UID 999/GID 988 |
| Collector/diagnostic | `/home/bmess-ii/repair-candidates/` | bmess-ii, UID 1000/GID 1000 |
| Fixed action worker | `/home/ddropkick/repair-candidates/` | ddropkick, UID 1001/GID 1001 |

All 60 source-file hashes matched on each root. Source/configuration is root-owned;
only scoped state directories are runtime writable. All release/observation/state
DISABLED and repair-pause markers remain present. Configurations are disabled/PROPOSED.

## What changed and why

`recovery/deploy/activation/` contains the tracked context/SSH transport, configuration
builder, shared validator, read-only preflight, inert installer, finite credential/
cleanup orchestration, runtime steps and driver. `recovery/deploy/package.py` now
ships these exact modules. `recovery/tests/test_replacement_activation.py` exercises
the shipped implementation. No old private attempt driver was changed or rerun.

The driver validates `normal_recording.runtime_source` against the installed candidate
path. It no longer expects the nonexistent `runtime_source_commit` field. It replaces
only the explicit new normal block, preserving unrelated policy and removing the old
closed observation lifecycle. The same validator constructs the real controller
`Policy`, checks worker/diagnostic policy correlation, fixed action and camera scope,
one-action limit, finite expiry, restricted session and existing owner-only delivery
route. A schema mismatch or changed policy hash fails before the first config write.
The normal policy is checked again immediately before the maintenance claim.
The final preflight rejects every unexpected state file, including the actual lowercase
`invocation.json`, so an existing or unfamiliar ledger cannot be mistaken for an unused
allowance. No ledger is removed or reset.

`rehearse` is read-only and cannot accept activation flags. `activate` requires a
separate approval file for the exact new pilot, explicit live approval and restoration
readiness no older than 240s; the host owner gate independently checks the actual
administrator, unchanged SETUP cycle/timestamp and single-use identity. The existing
45-minute absolute lease, 300s takeover threshold and 1800s resolution deadline remain.
Cleanup is armed on every role before access is granted; failed prerequisites never
reach Camera1 stop. Unknown stop/action execution is never automatically retried.
A local fault-intent receipt makes uncertain interruption require a manual recording
check. The existing independent controller/verification/notification safeguards remain.

The first disabled installed rehearsal found another preflight assumption: OpenClaw
2026.9.3 uses a per-agent SQLite session store here, not `sessions.json`. The final
candidate reads only the exact restricted session identity and corresponding window,
using SQLite read-only/query-only access. It matched the previously approved session;
no conversation was read, session created, model invoked or session budget reset.
That correction was exercised against the real host off-path before final staging.
The unused intermediate f4 candidate and pilot `978b7f03-1f83-4522-ac68-b74d41591de4`
remain disabled and explicitly REVOKED as preparation evidence. They never had a clock. The subsequent 03c7fa1 preparation and unused pilot
`21ed3808-e52d-4f31-8348-1a46516e45b6` are also retained disabled/REVOKED; the final
737379c package adds the generalized unused-state check. All preparation iterations
were reviewed while disabled, before any replacement maintenance clock.

## Actual installation and review

Before replacement, root-only host-local backups and a SQLite backup-API audit copy
were retained at `/var/backups/bmes-replacement-install-20261009-f4cdc6c`,
`/var/backups/bmes-replacement-install-20261009-03c7fa1` and
`/var/backups/bmes-replacement-install-20261009-737379c`. No database was restored.

On Watchtower, only the disabled policy's `runtime_source` and the three existing
`40-sentry-repair-candidate.conf` PYTHONPATH drop-ins changed. The field receiver and
bridge were briefly refreshed for each of the three disabled candidates; final refresh completed
at 21:24:29.439638Z. The scheduled legacy monitor was not restarted. Existing receiver,
guard, readiness, bridge and staff application source files were not patched in this
milestone. Camera recorder, Gateway and Telegram bot were not restarted.

Final important hashes:

| File | SHA256 |
|---|---|
| `/etc/ddk-watchtower/blue-field-policy.json` | `448aecf230cfed2815aa67e246d941d27fe73a22be4b24feaa947a84eb9d4667` |
| Monitor/receiver `40-sentry-repair-candidate.conf` | `d20baef321b9df1021ce6b420f27cbf2cf5b69a26399a66c3733ae9a6b6f54f2` |
| Bridge `40-sentry-repair-candidate.conf` | `44ada3dcee338a3b15f9547204b85dccd704ca2b2ffdda5a562aedbb8f803468` |

Root-owned fixed report/diagnostic wrappers were staged under
`/usr/local/libexec/bmes-rp-737379ca322a/` on the appropriate hosts. The fixed action
wrapper resides in the worker root's `maintenance/`. GNU env option ordering is
correct and tested. No corresponding SSH key, sudoers grant or HMAC was issued.
Finite controller unit definitions exist only under `/run/systemd/system`, stopped
and not boot-enabled, with the release stop condition intact. No collector timer
was installed or started. All exact source, config, wrapper, unit and wiring hashes
are in the export's JSON manifests.

Final service review:

- Actual bridge PYTHONPATH uses the final root plus `/opt/ddk-watchtower/app`.
  Signed local bridge health returned HTTP 200; its database is readable.
- The normal receiver still listens on loopback 8792. Receiver PID2205249 and bridge
  PID2205255 were active at review. Recorder PID1767 and Telegram bot PID1147226
  remain unchanged. Legacy monitoring timer remains active.
- The normal readiness evaluator returns false with all four fresh recording values
  UNKNOWN. All four stored technical rows are PENDING, without a cached recording PASS.
- The complete final installed `rehearse` command passed with central-policy hash
  shown above and inventory digest
  `99d179b9452cf558d223ca74d218ca2abdf6ce40a4ba4f9d96c7130b03c9caab`.

## Verification and preservation

**331 recovery Python tests passed (11.981s); 13 fake-gateway Node tests passed.**
There are 20 new focused driver tests, in addition to the prior six policy-preparation
regressions. Tests execute the actual config writer and host inventory entrypoint,
validate real schema/correlation rules, reject drift with zero partial writes, block
stale/wrong live approval, block unknown baselines, exercise fixed env/wrapper behavior,
read SQLite session identity without writes, and rehearse a complete driver sequence
with external effects mocked. Existing owner-expiry, worker/receipt, independent
recovery proof and bounded failure tests also passed. These are isolated tests, not
proof of real recording repair, model availability or notification delivery.

All 38 Python modules imported under each actual runtime account. Disabled controller
roles and observation entrypoints left candidate files/state unchanged. Actual disabled
report, diagnostic and worker entrypoints also returned disabled without ledger changes.
No new authenticated production reporting credential was issued: the future scoped
SSH handshakes must be repeated in the separately authorized live window.

The closed b1 attempt remains exactly preserved: 62 Watchtower, 61 Sentry and 59 worker
source/configuration/authorization/lease/closure file records match their published
hashes, ownership and modes. Earlier pilot roots, observation windows, unknown sentinel,
consumed budgets, reporting counts, audit tables and original authorized_keys match
before this task. The Tailscale grant was not changed.

Sentry remains SETUP, cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, state timestamp
`2026-10-07T00:26:18Z`, confirmations 0/2. Human readiness rows are unchanged; normal
Sentry report count remains32. **Camera4 remains Constant6; Camera1 remains Manual2.**
Recorder configuration hashes did not change. No new collection/playback, Camera1
stop/start, fault, repair, model invocation or pilot notification occurred. This task
therefore makes no new claim about recording continuity or recovery.

## Stop, rollback and next step

Everything is already disabled; no live incident needs restoration or cleanup.
To reinforce the current stop, run on Watchtower:

```sh
sudo touch /opt/ddk-watchtower/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31/DISABLED /opt/ddk-watchtower/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31/maintenance/OBSERVATION_DISABLED
```

On Sentry:

```sh
sudo touch /home/bmess-ii/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31/DISABLED /home/bmess-ii/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31/maintenance/OBSERVATION_DISABLED
sudo touch /home/ddropkick/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31/DISABLED /home/ddropkick/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31/worker-state/DISABLED /home/ddropkick/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31/worker-state/PAUSE_REPAIRS
```
Do not run maintenance cleanup on this unused identity: there are no credentials or
ACCESS manifest to clean up. Do not alter the closed b1 root or Camera4 setting.

If reverting the disabled software wiring is requested, the guarded host-local
rollback checks current hashes and requires all four recording rows PENDING. It
restores only saved policy/drop-ins and refreshes only receiver/bridge. On Watchtower:

```sh
sudo python3 /var/backups/bmes-replacement-install-20261009-737379c/rollback.py
sudo python3 /var/backups/bmes-replacement-install-20261009-03c7fa1/rollback.py
sudo python3 /var/backups/bmes-replacement-install-20261009-f4cdc6c/rollback.py
```

Run sequentially, stopping on any conflict. This returns to the original disabled b1
wiring. Keep new roots and stopped unit definitions as audit material; never restore
a whole database or authorized_keys file. Rollback was prepared and inspected, not
executed. No Camera4 rollback is needed or implied.

The next safe command on this workstation is another read-only rehearsal:

```sh
cd /home/astro/Projects/bmes-observation-demo-20261008
BMES_REVIEW_DIR=$(mktemp -d "$PWD/.local/replacement-rehearsal.XXXXXX")
python3 -B -m recovery.deploy.activation.driver rehearse --commit 737379ca322a9d3fcffa55561e12140c81984b31 --artifacts "$BMES_REVIEW_DIR"
```

**Remaining owner step:** review this disabled installation, select/authorize the
replacement live window and confirm working Camera1 restoration access immediately
before activation. Remote operation still needs an onsite restore helper; an onsite
owner can serve personally. No second approver is needed under this scoped exception.
The replacement live scope must identify the final candidate/new pilot, retain the
45/300/1800s bounds, one Camera1 stop, at most one fixed start and one isolated
diagnostic, independent all-four evidence and the existing private owner delivery
route. Camera4 is already configured; do not repeat its change. Fresh scoped access,
clock bounds, cleanup controls and resource-capped baseline must pass before the stop.
No recurring operation or second attempt is authorized by this preparation.
