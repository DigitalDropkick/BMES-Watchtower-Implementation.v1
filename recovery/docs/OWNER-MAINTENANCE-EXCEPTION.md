# Sentry single-owner maintenance exception — October 9, 2026

**IMPLEMENTATION AUTHORIZED; LIVE PILOT NOT STARTED.** Addam Hughes explicitly
superseded the second-human and DEPLOYED prerequisites for one bounded Sentry repair
test because no second human approver is available. This does not approve ordinary
deployment, change roles, or authorize a live action now. The owner requires a separate
live-scope authorization and a fresh statement that recording-restoration access is ready.

Current engineering branch: `install/sentry-repair-disabled-20261009` in
`/home/astro/Projects/bmes-observation-demo-20261008`. The installation result and
export manifest identify the exact final source/tooling commits and installed hashes.

## Scope and identity

The existing Phase3.1 SETUP exception supports diagnostics only and has a consumed
allowance; it is not reused or broadened. The new path reuses the finite maintenance
lease, constrained workers, one-shot reservations and independent evidence evaluator.
It records a new `OWNER-AUTHORIZATION.json`, bound to:

- Addam's actual existing enabled administrator ID, privately matched against the
  established owner destination; no second identity or synthetic confirmation.
- One new UUID pilot and authorization ID, one exact candidate commit, `sentry-ser5`,
  SETUP cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, state timestamp
  `2026-10-07T00:26:18Z`. Recheck these against the machine before activation.
- All four cameras, one Camera1 manual-recording stop, at most one fixed
  `start_camera1_recording` attempt and one isolated diagnostic invocation.
- Only the two named waivers: two distinct human confirmations and DEPLOYED as a
  prerequisite for this maintenance test. Other systems and ordinary readiness retain
  their existing rules. The actual operational state and confirmations stay untouched.

The preparation authorization includes its reason, explicit scope and requirement for
later live approval. It has **no start or active expiry timestamp** during preparation.
Private administrator IDs and full authorization records stay host-local; exported
records contain the pilot ID, scope, record hashes and identity-match result only.

## Activation, expiry and revocation

Future activation requires a separate root-controlled approval record explicitly
stating live-scope approval and restoration readiness, from the same administrator,
with a recent approval timestamp and a window of at most 2700 seconds. A preparation
record alone cannot activate the exception. `owner_maintenance activate` runs only
from the installed Watchtower candidate and reads the actual production DB query-only.

The activation exclusively reserves `OWNER-ACTIVATION.json` BEFORE creating the
maintenance lease. A crash consumes that identity; it cannot renew or retry activation.
The reservation fixes an absolute start/expiry, authorization digest and live-approval
digest. MAINTENANCE.json separately binds each host's boot ID and monotonic deadline.
When copying the exact authorization/activation receipts to Sentry's fresh candidate
roots, retain that same absolute expiry. Local claim must not start another 45-minute clock.
No consumed observation or diagnostic manifest is reopened.

Every receiver/controller eligibility check rereads the fixed authorization and exact
SETUP/admin state. Source dispatch and independent verification require this exception
explicitly; ordinary DEPLOYED operation does not inherit it. The controller rechecks
eligibility before claiming/completing work, the worker/diagnostic recheck before I/O,
and the one-shot durable action/diagnostic limits remain intact. Drift, expiry, revoked
admin status, missing/changed authorization or `maintenance/REVOKED` fences new work.
Pending delivery is retained instead of sent after eligibility is withdrawn. The
watchdog still records an unresolved/escalated outcome independently of the model.

A request already issued can finish within its original bound. Revocation cannot undo
an HTTP action already delivered; retain uncertain execution and never retry it. Mark
manual takeover before operator restoration so later health cannot become a causal PASS.

The future revoke command, on each candidate's host, is:

```sh
sudo /usr/bin/env --chdir="$CANDIDATE" /usr/bin/python3 -B -m recovery.owner_maintenance revoke --policy maintenance/owner-policy.json
```

Follow with the existing scoped maintenance cleanup to stop new work and revoke only
new pilot access. Reports/receipts remain audit data. No database rollback or approval
record insertion is involved. Revocation/closure markers must never be cleared to reuse
this pilot. Prepared source and ordinary deployment readiness can remain installed.

## Technical rules remain mandatory

Fresh authenticated, complete measurements from all four cameras must match the current
inventory, storage and SETUP cycle. Two consecutive qualifying fault windows are still
required; missing/invalid evidence is unknown. The action remains only Camera1's fixed
loopback recording-start API, with no arbitrary shell command or recorder restart.
The model only diagnoses; it cannot change the action list or declare recording restored.

The fault receipt F fixes the 1800-second incident deadline. Without independent post-action
Camera1 growth before F+300s, the onsite operator takes over. Neither retries nor restarts
extend those limits. Recording proof requires all-four fresh growth and decoded new
segments recorded after the Watchtower action boundary B+2s, plus sampled continuity of
cameras2–4 from before F through verification. Old playable clips plus new growth cannot
pass. Self-recovery is NOT_DEMONSTRATED; uncertain execution remains UNKNOWN.

The all-four fresh baseline must be repeated under the proposed resource caps. Clock
uncertainty must be measured ≤2s. Recording policy/physical coverage checks remain separate;
slot4 Constant is a proposed future approved setting, not a setting changed by this task.
The already accepted sampler observation remains closed and is not new recovery proof.

## Validation

305 recovery Python tests pass, including 15 focused owner/import cases. Tests use
synthetic administrator identities, reports, activation approvals, databases and API/SDK
seams. They demonstrate:

- Preparation cannot activate; live approval/restoration flags are required; max 45min.
- Actual enabled-admin/SETUP/cycle binding; zero human/operational writes.
- Expiry, revocation, reboot, wall rollback and repeat/crashed activation cannot renew.
- Argus, Ranger, other systems, reduced inventory, other actions and candidate drift fail.
- Queued work/delivery is fenced on drift; expired diagnostic makes no model call/ledger.
- Source-derived authenticated receiver accepts scoped SETUP data and rejects revocation.
- Fresh all-four technical evidence remains necessary; old media still cannot prove repair.
- Ordinary two-person deployment path remains in the full regression suite unchanged.

The bridge import correction was additionally reproduced and fixed under the actual
`ddk-watchtower` service account/environment. Its signed loopback health returns 200;
the native gate returns four unknown recording rows while observation is disabled.
No live camera, model, repair, notification or observation test was performed here.

## Remaining exact steps

1. Review the installed disabled candidate and this narrow waiver. No second approver
   is required for this specific test; no normal deployment confirmation is implied.
2. Addam explicitly authorizes the live scope and confirms readiness now, with the onsite
   person able to open Camera1's local Record control and Addam available to guide/restore.
   Authorize the proposed slot4 setting if needed, one stop/start, one diagnostic, Addam-only
   messages,45min window,1800s resolution and300s takeover. No recurring operation is implied.
3. Finish activation-time preflight: fresh source/state/inventory checks, pinned scoped
   report/action/diagnostic access, root cleanup armed before credentials, exact receipt
   copies and clock bound. Start the fixed lease only through explicit activation.
4. Collect fresh capped SETUP evidence, verify the all-four baseline and coverage,
   then run the single controlled fault only if every gate passes. Stop on drift or
   incomplete prerequisites; never extend the window or replenish the allowance.
5. Finish observation/model/repair/delivery disabled, revoke only new credentials,
   retain evidence and leave Sentry in its actual unchanged SETUP state. Ordinary
   deployment and recurring observation/remediation remain separate decisions.
