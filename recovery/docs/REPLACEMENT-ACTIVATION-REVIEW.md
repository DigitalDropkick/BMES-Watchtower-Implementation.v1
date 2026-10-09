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
- **Final installed source: `03c7fa1a4a63c971fa7cba494545481d02bcdf08`.**
- **Prepared pilot: `21ed3808-e52d-4f31-8348-1a46516e45b6`.**
- Prepared authorization: `5f275cd2-c084-448c-8ef0-d40ef524f683`; SHA256
  `db9cec8f4286ed8bf4e5f00a4e492b32308df9d1590c26ed9c3a458bbb5a5807`.
- No start, expiry, live approval, ACCESS record, active lease, credential,
  diagnostic/action reservation, incident ledger or invocation allowance exists
  for this final identity. Ordinary deployment policy and confirmations are unchanged.
- Archive: `bmes-recovery-repair-pilot-03c7fa1a4a63.tar.gz`; SHA256
  `e18748fc4061f655b54744956916b649504b9aaa83472f78c3d285c83f54f324`.

Each root below ends in that full final source commit:

| Role | Parent | Runtime account |
|---|---|---|
| Watchtower | `/opt/ddk-watchtower/repair-candidates/` | ddk-watchtower, UID999/GID988 |
| Collector/diagnostic | `/home/bmess-ii/repair-candidates/` | bmess-ii, UID1000/GID1000 |
| Fixed action worker | `/home/ddropkick/repair-candidates/` | ddropkick, UID1001/GID1001 |

All60 source-file hashes matched on each root. Source/configuration is root-owned;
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

`rehearse` is read-only and cannot accept activation flags. `activate` requires a
separate approval file for the exact new pilot, explicit live approval and restoration
readiness no older than240s; the host owner gate independently checks the actual
administrator, unchanged SETUP cycle/timestamp and single-use identity. The existing
45-minute absolute lease,300s takeover threshold and1800s resolution deadline remain.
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
remain disabled and explicitly REVOKED as preparation evidence. They never had a clock.

## Actual installation and review

Before replacement, root-only host-local backups and a SQLite backup-API audit copy
were retained at `/var/backups/bmes-replacement-install-20261009-f4cdc6c` and
`/var/backups/bmes-replacement-install-20261009-03c7fa1`. Neither database was restored.

On Watchtower, only the disabled policy's `runtime_source` and the three existing
`40-sentry-repair-candidate.conf` PYTHONPATH drop-ins changed. The field receiver and
bridge were briefly refreshed for each disabled candidate; final refresh completed
at21:17:32.898442Z. The scheduled legacy monitor was not restarted. Existing receiver,
guard, readiness, bridge and staff application source files were not patched in this
milestone. Camera recorder, Gateway and Telegram bot were not restarted.

Final important hashes:

| File | SHA256 |
|---|---|
| `/etc/ddk-watchtower/blue-field-policy.json` | `00e7ed3abe2f5c3fb8309d9c7cccc254accf87c5d82be9a5fd7d841ebb6cae64` |
| Monitor/receiver `40-sentry-repair-candidate.conf` | `8e6f3d5652831972e8db30fb5d6ae37358c79862c2acb95d282ed73defb915c7` |
| Bridge `40-sentry-repair-candidate.conf` | `6b8d7eaa40a8bd558726d38fca4b71f05ead59c43fc9d4558add16f8c4576e54` |

Root-owned fixed report/diagnostic wrappers were staged under
`/usr/local/libexec/bmes-rp-03c7fa1a4a63/` on the appropriate hosts. The fixed action
wrapper resides in the worker root's `maintenance/`. GNU env option ordering is
correct and tested. No corresponding SSH key, sudoers grant or HMAC was issued.
Finite controller unit definitions exist only under `/run/systemd/system`, stopped
and not boot-enabled, with the release stop condition intact. No collector timer
was installed or started. All exact source, config, wrapper, unit and wiring hashes
are in the export's JSON manifests.

Final service review:

- Actual bridge PYTHONPATH uses the final root plus `/opt/ddk-watchtower/app`.
  Signed local bridge health returned HTTP200; its database is readable.
- The normal receiver still listens on loopback8792. Receiver PID2203601 and bridge
  PID2203607 were active at review. Recorder PID1767 and Telegram bot PID1147226
  remain unchanged. Legacy monitoring timer remains active.
- The normal readiness evaluator returns false with all four fresh recording values
  UNKNOWN. All four stored technical rows are PENDING, without a cached recording PASS.
- The complete final installed `rehearse` command passed with central-policy hash
  shown above and inventory digest
  `99d179b9452cf558d223ca74d218ca2abdf6ce40a4ba4f9d96c7130b03c9caab`.

## Verification and preservation

**329 recovery Python tests passed (12.106s);13 fake-gateway Node tests passed.**
There are18 new focused driver tests, in addition to the prior six policy-preparation
regressions. Tests execute the actual config writer and host inventory entrypoint,
validate real schema/correlation rules, reject drift with zero partial writes, block
stale/wrong live approval, block unknown baselines, exercise fixed env/wrapper behavior,
read SQLite session identity without writes, and rehearse a complete driver sequence
with external effects mocked. Existing owner-expiry, worker/receipt, independent
recovery proof and bounded failure tests also passed. These are isolated tests, not
proof of real recording repair, model availability or notification delivery.

All38 Python modules imported under each actual runtime account. Disabled controller
roles and observation entrypoints left candidate files/state unchanged. Actual disabled
report, diagnostic and worker entrypoints also returned disabled without ledger changes.
No new authenticated production reporting credential was issued: the future scoped
SSH handshakes must be repeated in the separately authorized live window.

The closed b1 attempt remains exactly preserved:62 Watchtower,61 Sentry and59 worker
source/configuration/authorization/lease/closure file records match their published
hashes, ownership and modes. Earlier pilot roots, observation windows, unknown sentinel,
consumed budgets, reporting counts, audit tables and original authorized_keys match
before this task. The Tailscale grant was not changed.

Sentry remains SETUP, cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, state timestamp
`2026-10-07T00:26:18Z`, confirmations0/2. Human readiness rows are unchanged; normal
Sentry report count remains32. **Camera4 remains Constant6; Camera1 remains Manual2.**
Recorder configuration hashes did not change. No new collection/playback, Camera1
stop/start, fault, repair, model invocation or pilot notification occurred. This task
therefore makes no new claim about recording continuity or recovery.

## Stop, rollback and next step

Everything is already disabled; no live incident needs restoration or cleanup.
To reinforce the current stop, run on Watchtower:

```sh
sudo touch /opt/ddk-watchtower/repair-candidates/03c7fa1a4a63c971fa7cba494545481d02bcdf08/DISABLED /opt/ddk-watchtower/repair-candidates/03c7fa1a4a63c971fa7cba494545481d02bcdf08/maintenance/OBSERVATION_DISABLED
```

On Sentry, use the same two suffixes under `/home/bmess-ii/repair-candidates/03c7fa1a4a63c971fa7cba494545481d02bcdf08`, and retain the worker release/state stops under
`/home/ddropkick/repair-candidates/03c7fa1a4a63c971fa7cba494545481d02bcdf08`.
Do not run maintenance cleanup on this unused identity: there are no credentials or
ACCESS manifest to clean up. Do not alter the closed b1 root or Camera4 setting.

If reverting the disabled software wiring is requested, the guarded host-local
rollback checks current hashes and requires all four recording rows PENDING. It
restores only saved policy/drop-ins and refreshes only receiver/bridge. On Watchtower:

```sh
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
python3 -B -m recovery.deploy.activation.driver rehearse --commit 03c7fa1a4a63c971fa7cba494545481d02bcdf08 --artifacts "$BMES_REVIEW_DIR"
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
