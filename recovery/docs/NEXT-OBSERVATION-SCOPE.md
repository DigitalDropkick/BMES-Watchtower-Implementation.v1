# Proposed sampler installation and finite observation — October 9, 2026

**Prepared for a new approval. NOT executed or authorized by the mapping review.**
The `sentry-observation-20261009-1218` allowance is consumed. Neither that manifest
nor any earlier trial/helper may be rerun. Current production observation is disabled.

## Concrete scope to approve

Install the reviewed sampler on Sentry only, then permit **one new observation-only
window of at most 1,800 seconds including cleanup** using the existing independent
closure safeguards. Proposed task budget: at most four hours from a fresh
acknowledgment for preparation, that single window and handoff; no automatic second
window. Confirm slot 4 remains in the unchanged four-slot test inventory, as Addam
requested after its local recording was verified. No physical scene claim is made.

Review candidate: branch `review/sentry-mapping-sequence-20261009` in
`/home/astro/Projects/bmes-observation-demo-20261008`, source commit
`0218f68800d0f99d188d087130e541b541155586`. Sampler source is inherited unchanged
from `1a4035a7dd16ebf2cc4aacb6fb000b6f9d12be84`; future guard-cadence fix
`2f068e38cd72477d98dec65dff44ffdf5bbb7a32` remains included. Use the final handoff
commit recorded in the export manifest, which includes this scope and source.

No network/firewall reduction, new Tailscale grant, paid resource, camera setting,
inventory reduction, recorder/Gateway restart, repair, camera-stop test, model job,
notification sender/owner-route patch, role change or deployment confirmation is
part of this proposal. Existing unrelated monitoring and delivery keep running.

## Disabled preparation and exact installation

1. Verify current clean Git state, source hashes and tests. Re-read both hosts,
   actual accounts, all prior stop markers/consumed states and current SETUP cycle.
   Expected latest cycle is `4527399c-cf39-4aed-ab6a-6956b4dc573f`, unchanged since
   `2026-10-07T00:26:18Z`; re-measure rather than assume it. If DEPLOYED, cycle/state
   drifts, or a source/configuration difference invalidates this scope, stop that
   portion. Never set SETUP/DEPLOYED by script or invent human approval.
2. Verify the four ONVIF IP/MAC/object/directory associations against the review,
   unchanged recorder configuration, zero prebuffer, existing modes, storage identity
   and static inventory digest. Keep intended physical coverage separate. Quantify
   relative clock error to <=2 seconds, check load/free space and current recorder PID.
   Re-read the existing TCP/22 permission; preserve the owner's grant unchanged.
3. After the new approval, create a fresh task manifest, audit directory and ID
   `sentry-observation-YYYYMMDD-HHMM`. Never copy a consumed allowance/claim.
   Pin the actual SETUP binding, installed-source baselines and four-slot/storage
   identities. Stage disabled new policies/wrappers into the two existing roots'
   **new** `observation-windows/<NEW-ID>/` directories. Leave old roots/windows alone.
4. `observation_operator.stage` now uses the installer's role-specific source list.
   The manifest must include all five Sentry hashes, and four Watchtower modules
   plus its receiver hash. A missing sampler hash fails before creating a stage.
   Create fresh root-only `/var/backups/<NEW-ID>/` backups, including SQLite's
   consistent backup API audit copy. Never restore the database over later activity.
5. Run staged imports as **bmess-ii** on Sentry and **ddk-watchtower** on Watchtower
   (receiver and bridge both use that account). Sentry asserts that the collector
   imports the staged sampler, not the installed old one. Verify public forced-command
   wrapper rejection as **astro** and private relay accessibility as ddk-watchtower.
6. Before any window claim, perform the hash-guarded installation. The only intended
   changed live source file is:

   ```text
   /home/bmess-ii/bmes-repair-pilot/recovery/active_video.py
   before: ef938dddbf1c89f26fca00c98c61a1720a4b97dbb83a373bfe905168aff33182
   after:  05fddc363c97ce34fb66758c5df1ce7baed7bdf72c0334c329945c26459c1e37
   owner root; mode 0644; runtime consumer bmess-ii
   ```

   The four existing overlay modules on both hosts and the Watchtower receiver must
   match their reviewed installed hashes and therefore be skipped, preserving inode
   and service state. **No recorder, receiver or bridge restart is needed for this
   sampler-only change.** A shared-source difference requiring replacement/refresh
   is a new conflict to report, not implicit permission to restart it. Each foreground
   collector starts a fresh Python process. Watchtower does not decode footage and
   its unused sampler copy is outside this change. Record actual installed hashes.

The acceptance module and revised coordinator/installer execute from the local
worktree; they are not recurring host services. New policies reference only their
new window's stop markers, credentials and immutable claim. Global repair/pilot
disable and pause markers stay present, all action/notification routes stay empty,
and no model allowance/session grant is created.

## One bounded trial

- Claim the new window exactly once. Its original wall-clock and monotonic deadline
  are immutable and at most 1,800 seconds; boot-ID mismatch closes it. Arm independent
  cleanup on both hosts **before** issuing temporary credentials. These are cleanup
  services only, not collection timers; existing monitoring keeps running.
- Provision only the new expiring report key, fixed forced-command/sudo relay grant,
  pinned host key and HMAC secret. Route is bmess-ii on Sentry through
  **astro@100.96.25.43**, literal `bmes-sentry-recording-report-v1`, then the fixed
  ddk-watchtower relay and loopback `127.0.0.1:8792/field/report`. No PTY, forwarding,
  SSH-agent access or arbitrary command. Keys/secrets stay host-local and are never
  printed/exported. Verify the full route returns `disabled=true` while both new
  policies are disabled, before enabling only this observation window.
- Check actual SETUP state/cycle and unchanged human checks before/after every
  collection. Run foreground only, non-overlapping, with 35-second growth intervals
  and at least 30 seconds between completed runs. Preserve 90-second collector
  timeout plus two-second kill bound, existing load/recorder-CPU stop thresholds,
  one-thread decoding and 8/12-second packet/decode subprocess limits. No manual-run
  CPUQuota claim. Stop on unavailable/uncertain delivery; do not retry a possibly
  accepted report or start another allowance.
- Maximum 17 pre-pause collections plus one resumption collection, all inside the
  same deadline. Stop the sequence phase once it qualifies; if it remains incomplete,
  retain PARTIAL and attempt remaining independent freshness checks only while the
  unchanged cleanup reserve permits. Slow collections or drift may prevent full
  acceptance. Do not extend deadlines, reduce inventory or relax gates to get PASS.

**Proposed acceptance rule:** a consecutive all-four positive sampled range spanning
at least **900 seconds**, with all four natural segment rollovers witnessed in that
range. This is tied to the existing 900-second maximum segments (observed ~901–903
second starts/durations), not a recording setting change. Each report must satisfy
the existing normal evaluator and the stricter sample association/growth criteria,
complete receipt/digest/binding validation, consecutive collection ordinals, forward
arrival/observation/receipt ordering and maximum 180-second report gap. New segments
must actually begin after the preceding sampled observation; changing a reference
to old media is not rollover proof. Preserve warning counts and unknown/stopped states.

Typical measured collection is ~40 seconds plus at least 30 seconds spacing: roughly
14–15 reports can provide a 900-second sampled range in ~16–18 minutes, leaving time
for freshness/resumption/cleanup. This is a feasibility estimate, not a guarantee;
the 30-minute limit takes precedence. A failed range can restart only within the
same remaining window; every prior unknown remains visible with the exact later
qualifying report range, never a claim that the whole trial was uninterrupted.

Keep report freshness **180 seconds** and media age **1,200 seconds**. After the
sequence phase, stop only the new foreground reporting until the latest evidence
exceeds 180 seconds, verify technical PENDING values, collect once more and compare
normal evaluation/rows. The installed guard's nominal cadence is 120 seconds; strict
evidence expiry is at 180 seconds but cached displayed rows can wait for its next
sweep. The morning withdrawal was observed at 232.880 seconds. Coordinator polling
is 150 seconds nominal plus bounded status-call overhead and always subject to the
original cleanup reserve; it does not accelerate the guard. Never use cached PASS
as a fresh action gate. No action is authorized by this scope in any event.

Authenticated HTTP202 acceptance must retain exact fields, payload digest and
subsecond timestamps. Compare recording locally, keeping footage on Sentry. If the
prepared sampler misses again, preserve the real unknown and bounded local packet/
decoder diagnostics. Do not re-sample old files later to rewrite the failed report.
Rehearse malformed/replay/negative cases only in isolated synthetic tests, never by
injecting synthetic production reports. A successful result proves only the sampled
observation path; it cannot establish scene usability, every frame, repair or recovery.

## Shutdown, rollback and evidence

At completion, timeout or conflict, close **only the new window** on both hosts.
The reviewed close operation fences observation, disables its policy and revokes
only tracked temporary credentials/grants. Preserve prior windows and the owner's
Tailscale grant. Verify both cleanup services inactive/disabled and all tracked
credentials absent. Wait for legitimate expiry projection so no technical PASS is
left cached; strict evaluation should remain installed. Never restore the old DB.

These are future-window commands, not commands to run against the consumed trial:

```sh
# Substitute the newly approved ID. Administrative accounts are intentional.
ssh -T sentry 'sudo -n /usr/bin/env --chdir=/home/bmess-ii/bmes-repair-pilot /usr/bin/python3 -B -m recovery.observation_window close --directory /home/bmess-ii/bmes-repair-pilot/observation-windows/NEW-APPROVED-WINDOW-ID'
ssh -T astro@100.96.25.43 'sudo -n /usr/bin/env --chdir=/opt/ddk-watchtower/bmes-repair-pilot /usr/bin/python3 -B -m recovery.observation_window close --directory /opt/ddk-watchtower/bmes-repair-pilot/observation-windows/NEW-APPROVED-WINDOW-ID'
```

A run already collecting may finish its bounded read-only work; sender and relay
recheck their disable/deadline fences. A request already accepted remains audit data.
Do not kill/restart the recorder. Preserve uncertain delivery and deadline outcomes.

If sampler rollback is necessary, after closure/revocation use the reviewed local
helper via Sentry's existing admin path; it verifies current/backup hashes and
restores saved source only. First run its dry-run; add `--apply` only for the approved
rollback. Run **on Sentry only**, because no Watchtower source changed:

```sh
cd /home/astro/Projects/bmes-observation-demo-20261008
ssh -T sentry 'sudo -n /usr/bin/python3 -B - --directory /home/bmess-ii/bmes-repair-pilot/observation-windows/NEW-APPROVED-WINDOW-ID' < recovery/deploy/observation_rollback.py
# Same command with --apply after reviewing the guarded dry-run.
```

This Sentry rollback restores identical overlay backups plus the old sampler and
does not restart a service or restore a database. Hash drift stops rollback for
review. Record final installed hashes, accepted IDs/digests/times, exact qualifying
range or failures, normal states/checklist transitions, load/runtime, unchanged prior
ledgers/roles/approvals, and disabled/revoked state in a new Desktop handoff.

The execution workflow after a fresh approval is the reviewed operator's `stage`,
`install`, then the single `observation_trial` entrypoint with a **new**
`BMES_OBSERVATION_TASK_FILE`. The executing agent must create the fresh manifest and
read-only baselines; do not reuse a saved historical launch command. Camera-stop,
repair, model and notification testing require a later separate authorization.

## Compact authorization for Addam

> I approve the sampler-only Sentry installation and one new observation-only window
> of up to 30 minutes including cleanup described in NEXT-OBSERVATION-SCOPE.md,
> using the reviewed candidate and proposed 900-second consecutive sampled gate.
> Keep all four slots, including the currently recording slot 4, in scope. Work
> autonomously for up to four hours from acknowledgment. Preserve my TCP/22 grant,
> old trials, budgets and approvals; finish disabled with temporary credentials
> revoked. No camera stops, repairs, model calls or new notifications. Stop the
> affected work on state/cycle/source drift; do not extend the observation deadline.

No firewall change, credential disclosure or additional server login is currently
needed from Addam. Scene/placement confirmation can use the existing Sentry Agent
DVR interface's Camera 4 view; keep any footage local. It is separate from this
technical observation allowance and from normal human deployment approval.
