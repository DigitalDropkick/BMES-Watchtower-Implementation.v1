# Phase 2.1 CONNECTION TEST — PASS

September 28, 2026 · Addam / Digital Dropkick · engineering agent: Vega

**The installed Watchtower dispatcher reached the intended Sentry model through the
restricted relay, received correlated Gateway acceptance and a schema-valid completion
in 7.650 seconds. Exactly one diagnostic invocation was requested, with no retry.
Both components are disabled again.** This is a real synthetic connection test;
it does not establish recording health, repair effectiveness or recovery.

This full report supersedes Phase 2's session-provisioning blocker. Authorization was
the Desktop file `p2.1.txt` (referred to in chat as p2.1.md), together with the unused
single-test authorization in `phase2.md`. No further approval was needed for these
completed steps. No repair, recorder/Gateway restart, Telegram message, production
incident write, camera/storage change, new recurring timer, push or merge occurred.

## Result and supporting identifiers

| Item | Verified value |
| --- | --- |
| Actual Watchtower runtime | `ddk-watchtower`, UID 999 |
| Actual Sentry relay runtime | `bmess-ii`, UID 1000, reached through the existing restricted SSH key |
| Gateway / installed SDK | OpenClaw `2026.9.3`; authenticated actual roster agent `main` |
| Dedicated session | `agent:main:subagent:bmes-recovery-diagnostics` |
| Session UUID | `5a113577-b29f-424e-baf9-3c4444108a7d` |
| Job and Gateway run ID | `2735ffe7-e098-4bd6-a5a5-bc2e41807340` |
| Synthetic incident ID | `36bd12d3-f1d2-4732-8124-7aa983ade490` (only in separate connection-test state) |
| Final result | Schema 1, classification `connection_test`, proposed action `null` |
| Configured model route | `xai/grok-4.6`; existing provider configuration and credentials reused |
| Runtime scopes | Granted only `operator.read`, `operator.write`; no runtime admin grant |
| Policy digest | `b1b0414e4a6aa76e06f6e8f6aa6b7ad151a20a2509b4c5ed7bd5625598c15f8a` |
| Synthetic evidence digest | `3e36561e2afba4b655bc8ab452d177fbaf465deccff962071757bfe863c03cc8` |

The configured model route above comes from live session metadata; the diagnostic
wire result deliberately does not expose provider internals or raw model prose.

| Event on September 28 | EDT | UTC |
| --- | --- | --- |
| Session created; no initial run | 09:39:57.964 | 13:39:57.964Z |
| Test started / original deadline set | 10:05:54.286 | 14:05:54.286Z |
| Correlated acceptance received | 10:05:56.486 | 14:05:56.486Z |
| Valid completion received | 10:06:01.904 | 14:06:01.904Z |
| Watchtower disabled again | 10:06:01.972 | 14:06:01.972Z |
| Sentry disabled again | 10:06:38.601 | 14:06:38.601Z |
| Original, unchanged job deadline | 10:06:54.286 | 14:06:54.286Z |
| Post-test restricted metadata check | 10:09:07 | 14:09:07Z |

Both durable records contain the same acceptance and result identifiers. Sentry's
relay ledger records `success`; Watchtower's event log records `PASS`. Its permanent
`invocation.json` reservation intentionally retains its initial `outcome: unknown`:
that file consumes the budget and is not the final status record. The appended result
and PASS event record completion. **Do not delete or reset the reservation.**

## Session isolation and access changes

One dedicated session was created and configured using temporary local-operator
`operator.admin` connections on Sentry. The initial optional idempotency form was
rejected because the token-authenticated client had no paired device/user identity.
Installed source confirms ordinary named-session creation is also supported with the
same authentication and scope checks. After verifying the fixed key did not exist,
that supported operation succeeded. No identity was paired, credential changed or
permanent authorization added. The admin connections closed after provisioning.

The isolated session has read-only permission, inherited deny-all tools (`["*"]`,
policy version 1), `sendPolicy: deny`, no parent conversation and no delivery recipient.
Live `tools.effective` returned zero tools and no notices before and after the test.
The restricted runtime independently authenticated and performed its own metadata
preflight and the actual invocation; admin setup was not used as proof of runtime access.
There was no runtime scope denial.

The general session projection displays `auto`, but the actual request includes
`modelRun: true` and `promptMode: none`. Installed
`attempt-execution-crM9pZWL.mjs` lines 386, 428, 485 and 751 force this path to the
`openclaw` harness. The installed built-in harness suppresses workspace bootstrap,
clears ambient system/history context and disables tools for raw-model runs. The request
also carries `deliver: false`, `disableMessageTool: true`, `sessionEffects: internal`
and the expected existing session UUID. This verification used the installed execution
logic and live session/tool state; no global harness setting was changed.

No new model API key or SSH key was created in Phase 2.1. Gateway credentials stayed
in Sentry process memory and were not copied to Watchtower or this report. The prior
Phase 2 source-restricted forced-command SSH grant remains unchanged. Staff/main
session policy, global agent configuration, pairing and operator access were preserved.

The model advises through this separate session. Fixed policy must authorize a later
repair, a separate deterministic worker must execute its allowlisted operation, and
fresh independent recording evidence must determine recovery. The diagnostic model
cannot authorize a repair or resolve an incident by claiming success.

## Files, commits and current deployment

Installed runtime source remains **`d5b84d43bc1f699aeae10e7238123771d311f839`** from
Phase 2. All 33 coordinator and six relay source-file hashes still match their manifests.
No new runtime package was installed. The foreground operator guard was passed over
the existing operator SSH connection and did not install a service or recurring timer.

Local worktree: `/home/astro/Projects/bmes-recovery-20260927`.
Branch: `pilot/sentry-phase21-20260928`.
Guard/test/checkpoint commit: **`8c1c12aeb1075162ff5f0e4e563a3acaf524e41a`**.
The final documentation commit is recorded in the Desktop export footer.

Phase 2.1 repository changes:

- `recovery/deploy/connection_pilot.py`: fixed-host, fixed-session operator guard;
  source/config drift checks, one-shot budget checks, bounded foreground execution
  and disabled-state restoration even on exceptions or connection interruption.
- `recovery/tests/test_connection_window.py`: normal/error cleanup, disconnect
  cleanup, reservation preservation and source-drift rejection.
- `recovery/docs/PHASE2.1-CHECKPOINT.md`: resumable authorization, evidence and state.
- `recovery/docs/PHASE2-CONNECTION-RESULT.md`: this complete report.
- `recovery/docs/PHASE2-HANDOFF.md`: pointer marking its earlier blocker as historical.

Remote changes confined to the new diagnostic components and dedicated session:

| Host | Exact component files / state |
| --- | --- |
| Watchtower | `/opt/ddk-watchtower/bmes-recovery/connection-test.json` bound to UUID/policy; `connection-test-state/invocation.json` and `connection-test-state/events.jsonl` created; `current/DISABLED` and `connection-test-state/DISABLED` restored |
| Sentry | `/home/bmess-ii/bmes-recovery-diagnostic/config.json` bound to UUID/policy; `state/diagnostics.sqlite3` created; release `DISABLED` and `state/DISABLED` restored |
| Gateway | Only the dedicated session was created/patched through its supported API; reported store `/home/bmess-ii/.openclaw/agents/main/agent/openclaw-agent.sqlite`; no direct session-store file edits |

The full coordinator `config.json` and its production-incident state stayed disabled;
synthetic data was not written to production monitoring. Original checkout
`/home/astro/Projects/bmes-controls` remains clean at
`91035608d1997da5ddd9909f5ebe38b00966ebd7`. No push or merge.

Final controls on both diagnostic sides: `mode: disabled`, connection-test approval
false, tool-free-session approval false, release/state disable markers present,
repairs paused, action allowlists and notification routes empty. Session binding and
audit evidence are retained, but they do not enable execution. There is no active run.

## Validation and production parity

**121 Python recovery tests, nine Gateway adapter tests and 27 application tests pass.**
Python compilation and Git whitespace checks pass. The application runtime test failed
inside the restricted sandbox; it passed alone, and the complete `npm test` suite
passed outside the sandbox using synthetic inputs and local mock servers. No application
code or dependencies were changed to obtain that result.

Recovery tests cover duplicate incidents, unavailable/hung agents, unsuccessful and
false-success repairs, fixed deadlines, late results, cancellation, notification failure,
process restarts, independent escalation and disabled operation. New guard tests prove
disable cleanup and that a consumed reservation cannot be reset by rerunning the guard.
The real connection test separately proves authenticated dispatch/acceptance/completion.
No simulated repair result is being presented as real recording recovery.

Final production service metadata and inspected source/config hashes match the Phase
2.1 baseline on both hosts. Recorder PID 1541/start September 22 remains unchanged;
Sentry tamper/proxy, Gateway node PID 1722, inspected Watchtower services, existing timer
and historical disabled releases are preserved. No source or global Gateway config was
changed. The alert listener was inactive at this phase's start and remains inactive.

## Alert-listener stop investigation

Read-only journal evidence on September 27 shows OS account **`bmess-ii`** issuing
the explicit listener stop at **17:04:04.344 EDT**. Systemd records the completed stop
at **17:04:04.372 EDT**. The motion-pause marker `/tmp/sentry_motion_paused` exists,
owned by UID 1000, with modification time **17:04:04.406 EDT**.

The unchanged staff playbook documents Home as stopping the listener and writing this
pause marker while recording continues. Sale also keeps paging off; Away removes the
marker and starts the listener. Thus the observed state is **motion paging paused**
and is consistent with the documented staff-mode behavior. These facts do not establish
which exact staff command or person initiated it. No conversational intent or human
identity is inferred from the OS account. No listener restart or staff-command change
was made. The exact `sale off` alias remains unverified, as recorded in the original audit.

## Disable and rollback — exact operator procedure

Operational rollback is already in place: both components are disabled, runtime source
is unchanged, and the new session is restricted and inactive. Preserve the test ledgers.
There is no persistent admin grant to revoke and no production service to restart.

If disable must be reasserted, use these commands **on the named host through existing
trusted operator access**. They affect only the new recovery component's stop markers.

On Watchtower:

```sh
sudo -n /usr/bin/touch /opt/ddk-watchtower/bmes-recovery/current/DISABLED /opt/ddk-watchtower/bmes-recovery/state/DISABLED /opt/ddk-watchtower/bmes-recovery/state/PAUSE_REPAIRS /opt/ddk-watchtower/bmes-recovery/connection-test-state/DISABLED
```

On Sentry:

```sh
sudo -n /usr/bin/touch /home/bmess-ii/bmes-recovery-diagnostic/DISABLED /home/bmess-ii/bmes-recovery-diagnostic/state/DISABLED /home/bmess-ii/bmes-recovery-diagnostic/state/PAUSE_REPAIRS
```

To read the preserved one-shot state on Watchtower without invoking a model:

```sh
sudo -n -u ddk-watchtower /bin/sh -c 'cd /opt/ddk-watchtower/bmes-recovery/current && /usr/bin/python3 -B -m recovery.connection_test --config /opt/ddk-watchtower/bmes-recovery/connection-test.json --state /opt/ddk-watchtower/bmes-recovery/connection-test-state status'
```

Expected: `disabled: true`, `reserved: true`. The consumed reservation must stay.
Do not rerun the operator guard or remove state to obtain another model invocation.

If a future job is underway, disabling prevents further dispatch and fences subsequent
results, but does not prove that an already accepted remote request was aborted.
Keep the original deadline and treat uncertainty as unknown without automatic retry.
Global disable also stops this component's incident tracking/escalation/notifications;
a human must own an already-open operational incident. There is no such incident or
active job in this completed synthetic test. Pausing repairs is a separate control
for a future enabled coordinator; it can preserve tracking while preventing repairs.

For complete transport revocation, the unchanged Phase 2 dedicated SSH key fingerprint
is `SHA256:gfjg8l9XcNETfgOis/zR7CTpP39UptBTFlvUQwji4jQ`. After disabling, remove only
its exact authorized-key line on Sentry. This guarded command prints no key material,
refuses file drift and preserves all original operator entries:

```sh
sudo -n /usr/bin/python3 - <<'PY'
import hashlib, os, pathlib, socket, stat
assert os.geteuid() == 0 and socket.gethostname() == 'bmess2'
p = pathlib.Path('/home/ddropkick/.ssh/authorized_keys')
assert p.is_file() and not p.is_symlink()
raw = p.read_bytes()
assert hashlib.sha256(raw).hexdigest() == 'd22f86c2245e28b6f5dfce81ab8086f9d9d1465d822ff46006f041297bd454a8', 'Access-file drift; inspect first'
target = '1113fe571f8dc57e3aa4f6963859cbb6064252774419c457d2cc646ff4c6a180'
lines = raw.splitlines(keepends=True)
matches = [line for line in lines if hashlib.sha256(line).hexdigest() == target]
assert len(matches) == 1
kept = b''.join(line for line in lines if line != matches[0])
assert hashlib.sha256(kept).hexdigest() == '530a985de333777a3ad3d8c27989b12151b8d97a8e9d36b675cf6ec8dda55873'
info = p.stat()
tmp = p.with_name('authorized_keys.phase21-revoke.tmp')
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
with os.fdopen(fd, 'wb') as stream:
    stream.write(kept)
    stream.flush()
    os.fchown(stream.fileno(), info.st_uid, info.st_gid)
    os.fchmod(stream.fileno(), stat.S_IMODE(info.st_mode))
    os.fsync(stream.fileno())
assert p.read_bytes() == raw, 'Concurrent change; stop and inspect'
os.replace(tmp, p)
fd = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
print('Only the Phase 2 diagnostic grant was removed')
PY
```

Revocation was **not executed**. No sudoers rollback is needed. Keeping the isolated,
deny-all/no-delivery session and its audit state is the conservative rollback; deleting
that session or clearing its records is unnecessary to disable functionality.

## Remaining blockers and next controlled pilot

**The connection/session authorization blocker is resolved.** Automatic remediation
remains deliberately disabled and unapproved. The next gate is real recording evidence:

1. Identify and review the actual recording-evidence collector/scheduler. Confirm the
   deployment, camera-slot inventory (including camera 4) and storage baseline.
2. Authorize the separate evidence-integration maintenance work. The staged reporter
   adapter/receiver patch are still local; this phase did not deploy them or restart
   their services. They do not themselves collect real playback/growth measurements.
3. Obtain fresh measured file growth and successful playback of a recent completed
   recording for each approved camera, then verify authenticated report arrival and
   the independent baseline on Watchtower.
4. Authorize a real-evidence diagnostic pilot using its own reviewed configuration/state
   and the existing `pilot-diagnose` baseline gate. Preserve this completed connection
   test and its consumed budget. Repairs and notifications remain disabled during that pilot.

Repair choices, maintenance window, fixed resolution deadline, retry/action budget and
notification recipients require approval only before repair/notification activation.
The existing proposed first repair is `agentdvr.service` restart, which can interrupt
recording; it remains unapproved. Agent success alone can never prove recovery.

No credentials, private/public key contents, customer footage, conversation bodies,
production database copies or raw model/provider logs are included in this report.
Private sanitized evidence is retained in the worktree's `.local/phase21/`; the resume
checkpoint is `recovery/docs/PHASE2.1-CHECKPOINT.md`. This document contains the full
result, controls and next steps without requiring those supporting files.
