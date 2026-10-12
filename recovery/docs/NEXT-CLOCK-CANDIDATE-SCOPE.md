> October 12 compatibility update: Section A remains complete and disabled.
> Read [CLOCK-PROVIDER-REVIEW-20261012.md](CLOCK-PROVIDER-REVIEW-20261012.md) first.
> Sentry now runs OpenClaw 2026.10.1; candidate 4559a13 requires 2026.9.3.
> The historical Section B proposal below is not ready for that changed runtime.
> A reviewed compatible adapter and explicit provider/profile preflight are needed.
> No new key or readiness reply is requested now; no live change is authorized.

> Current installed review — October 10, 2026: Section A is complete. Read
> [CLOCK-ACCOUNTING-INSTALLATION-RESULT-20261010.md](CLOCK-ACCOUNTING-INSTALLATION-RESULT-20261010.md)
> and [CLOCK-ACCOUNTING-INSTALLATION-CHECKPOINT.md](CLOCK-ACCOUNTING-INSTALLATION-CHECKPOINT.md).
> Candidate 4559a13fb59a05196a85a51da77db4a2acb99cc1 is installed DISABLED on three roles.
> Five finite actual-account synthetic cases and full read-only driver rehearsal
> matched expectations. Prepared 57b6d732-bc42-4f0e-ad78-58656a98a13c is UNUSED.
> No live approval, lease, credentials or allowance exists. Section B is not authorized.
> Closed 61034f49 stays consumed. No restoration-ready confirmation is requested now.
> Historical preparation and closure instructions below are retained, not executable authority.

# Next disabled clock/accounting candidate scope

**PROPOSED — not executed or authorized by the read-only preparation task.**
Candidate `4559a13fb59a05196a85a51da77db4a2acb99cc1`; package SHA256
`e2b2e1de0a85aa34d7f62799477ca6b81f7cbeec090a03abc9104cf47d12233d`.
Read `CLOCK-ACCOUNTING-PREPARATION-RESULT-20261010.md` for measured results and limits.

## A. Disabled installation and actual-account rehearsal, then review

1. Recheck Git/package hashes, installed 737379c manifests, actual accounts, SETUP
   cycle/timestamp, inventory/storage and Camera1 Manual/Camera4 Constant. Preserve
   closed pilot 61034f49 and every preceding trial byte-for-byte. Stop on unexplained
   drift. No camera setting, clock, network or staff change is included.
2. Create new root-only host-local backup/audit directories. Record source, disabled
   central policy and three existing drop-in hashes. Take a SQLite backup-API audit
   copy without restoring a database or replacing subsequent human work.
3. Add the reviewed package in **new** roots, all suffixed with the full 4559a13 commit:
   - Watchtower `/opt/ddk-watchtower/repair-candidates/4559a13fb59a05196a85a51da77db4a2acb99cc1`, runtime `ddk-watchtower`.
   - Sentry collector `/home/bmess-ii/repair-candidates/4559a13fb59a05196a85a51da77db4a2acb99cc1`, runtime `bmess-ii`.
   - Sentry worker `/home/ddropkick/repair-candidates/4559a13fb59a05196a85a51da77db4a2acb99cc1`, runtime `ddropkick`.
   Keep package code root-owned, all root/state DISABLED and PAUSE_REPAIRS markers
   present, observation disabled, routes/actions inert, no credentials or consumed
   state copied. Any prepared owner authorization uses a NEW unused identity bound
   to this candidate/current SETUP cycle, without activation timestamps, claim,
   allowances or readiness. Do not create a second human or normal deployment approval.
4. Prepare and test actual service-account imports off-path. The strict readiness
   gate binds `normal_recording.runtime_source` to the imported candidate path, so
   integration requires updating the disabled policy path and the existing
   `40-sentry-repair-candidate.conf` PYTHONPATH drop-ins for:
   `ddk-watchtower.service`, `ddk-watchtower-field-receiver.service`, and
   `bmes-controls-bridge.service`. Preserve all other policy. Only a brief receiver
   and bridge refresh is proposed, after imports pass; daemon-reload reads the new
   wiring. Do not restart the scheduled monitor, recorder, Gateway or Telegram bot.
   Existing application source needs no patch. Verify bridge/receiver health and
   four technical PENDING values after refresh. If inspection finds different wiring,
   stop that portion and report the concrete conflict.
5. Run finite, harmless Sentry accounting fixtures as actual `bmess-ii`, using the
   exact candidate wrapper/capture code, a dedicated new fixture directory and
   system transient units with the real CPU 40%, Memory 512MiB, nice 10, 90s/2s and
   read-only sandbox settings. The child is fixed synthetic Python allocation/sleep
   or explicit exit, **not** `normal_transport observe`, a recorder/API operation,
   model, report or notification. Use unique scoped fixture unit names and an
   immutable receipt per case. Verify PID1's dedicated stderr receipt, no writable
   sandbox exception, completion-to-metrics-to-durable-ACK ordering, terminal CPU,
   loaded MemoryPeak, and exact unit stop. Finite cases: normal completion, failed
   child, missing acknowledgment, hung child killed by 90s + 2s, and a retained unit
   cleaned through the candidate-scoped cleanup function. Preserve failures; no
   automatic retries or weakened limits. Verify foreign units remain untouched.
6. Rehearse the actual clock CLI once from the installed/reviewed candidate through
   existing read-only SSH access on both hosts. Retain all raw timing and failures;
   2s remains the gate. Then run the tracked driver's full read-only `rehearse`
   against the new disabled roots/identity and actual policy/session. It must not
   claim a window or issue keys. Do not use the closed 737 identity/helper.
7. Review hash parity, imports, disabled controls, absent credentials/claims, resource
   receipts, cleanup behavior and old-state preservation. Export the result and
   exact new identity/source for owner review **before scheduling a live trial**.

This installation scope includes no report provisioning, observation run, model,
stop/start, repair, owner message, recurring collection or activation. It requires
separate approval because the current instruction explicitly prohibits live installation.
There is no need for an owner “ready now” reply to complete this disabled milestone.

## Installation stop and rollback

Keep all new controls disabled at every step. Stop only the exact harmless fixture
unit if its test fails; no recorder stop/restart. Retain the new roots as disabled
auditable state. Before any policy/drop-in mutation, prepare a hash-guarded rollback
script in that installation's new backup directory. It must require observation
still disabled and all four technical rows PENDING, restore only the saved disabled
policy and three drop-ins, daemon-reload, then refresh only receiver/bridge. Never
restore the database or alter old pilot directories. Export the exact generated
rollback path/hashes with the installation review; an old backup path is not a
rollback script for this new installation.

## B. Separate future live authorization, only after A passes review

The later owner approval must name the **new** unused pilot identity and exact
installed candidate. It retains the scoped single-owner exception/current SETUP
cycle, maximum 45min maintenance, one Camera1 normal stop, at most one fixed Camera1
start and one diagnostic, authorized private pilot messages, all-four evidence,
300s takeover and 1800s resolution. Camera1 stays Manual; Camera4 stays Constant.
No ordinary deployment, second approver or recurring activation is implied.

Complete read-only source/state/policy/session checks first. Obtain the owner's
actual restoration-ready reply immediately before activation; remote owner requires
an onsite helper with working Record control. Never reuse or retimestamp an old reply.
The 240s gate remains. Run the finite clock check before any claim; if it fails, do
not open a maintenance clock. After claim, successful new-key disabled handshakes,
resource-accounted fresh all-four baseline and independent cleanup on every role,
run another fresh clock check immediately before Camera1 fault dispatch. Its receipt
must be no older than 10s at dispatch and bound no greater than 2s.

Do not extend deadlines, retry unknown effects or improvise source after interruption.
If any prerequisite fails, no stop. If interruption may have occurred, establish real
recording state and coordinate manual restoration; cleanup alone is not restoration.
Finish disabled and revoke only that trial's temporary access. Preserve the existing
owner TCP/22 grant, recordings, approvals and all old evidence.

The only timing change in this candidate is administrative collection supervision
110s → 140s and remaining-lease reserve 105s → 140s for metric capture/stop. The collector plus handoff
still has 90s, with 2s kill; its five-second handoff is inside 90s. Maintenance, takeover,
resolution, freshness and two-second rejection limits are unchanged.
