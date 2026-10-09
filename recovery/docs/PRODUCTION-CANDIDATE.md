> Historical preparation record. For the current October 9 candidate and accepted
> observation milestone, use [REPAIR-ACTIVATION-BRIEF.md](REPAIR-ACTIVATION-BRIEF.md) and
> [REPAIR-READINESS-CHECKPOINT.md](REPAIR-READINESS-CHECKPOINT.md). Old blockers and
> paths below are historical; do not run an old pilot or replenish its allowance.

# Complete BMES recovery candidate — prepared, inactive

This is a complete source implementation and staged release for the narrowly
specified Sentry workflow. It is **not a claim that the live environment has passed
production acceptance**. The live connection remains blocked and the camera-stop
pilot remains unapproved. Local scenarios use the same controller, worker and
verification logic, with explicit external-action substitutes.

## Implemented path and integration status

| Capability | Concrete implementation | Remaining live gate |
|---|---|---|
| Recording measurements and rollover | `normal_collector.py`, `active_video.py`, `recording_evidence.py`; 35s measured growth, bounded local decoding | Fresh approved observation window; keep footage local |
| Signed report transport | `normal_transport.py`; fixed SSH command, HMAC, pinned host identity, bounded request | Narrow TCP/22 grant; new expiring reporting credentials |
| Normal receiver / technical checklist | Reviewed receiver patch, `normal_evidence.py`, `sentry_normal_guard.py`, strict bridge evaluator | Already installed disabled; prove real authenticated intake, expiry and resumption |
| Deterministic detection | `WatchtowerSource`; two complete nonoverlapping stopped windows, bound deployment and inventory | Legitimate DEPLOYED state; no scripted confirmation |
| Durable incident controller | `core.py`; SQLite, deduplication, immutable deadlines, separate jobs and audit | New pilot state; fixed approved timing/allowance |
| Diagnosis | `OpenClawDiagnostic`, diagnostic relay and Gateway adapter; correlated receipt and result, one-shot reservation | New allowance and restricted session access; no model invocation performed overnight |
| Fixed repair | `SSHWorker`, `worker.py`; one camera-1 start action, one durable worker allowance, structured receipt | Separate action/fault authority and fixed-command grant; no arbitrary commands |
| Independent recording proof | `IndependentVerifier`; all-four new growth and new post-boundary media, continuity for unaffected cameras | Real maintenance observation; old footage and model claims cannot pass |
| Deadline and escalation | Independent `sweep` unit, bounded action/diagnostic workers; unknown outcomes never retried | Approved separate timers during live pilot; no timers installed overnight |
| Owner delivery | Durable notification outbox, bounded attempts, `TelegramNotifier`, `pilot_messages`; paired owner-only route patch | Owner recipient/window approval and real delivery acceptance; patch remains uninstalled |
| Pause/cancel/disable | Existing CLI and host-local markers; lease fencing and retained late audit state | Operator rehearsal during integration |

A read-only live `getObjects` check on October 9 at 02:54Z confirmed four camera
objects and the worker precondition field types: `online`/`recording` booleans,
`recordMode` integer. All reported recording=true at that instant; camera 1 mode=2.
This validates the read-side shape, not video recovery or the mutation endpoint.
No command was sent to stop/start a camera. See `RECORDER-READ-ONLY-CONTRACT.json`.

The v3 diagnostic summary now carries all four fixed camera slots, including
conservative unknown flags. The old legacy `systems/cameras` mapping no longer
causes an empty summary for a valid normal collector report. This source correction
is **not deployed**. Receiver/evaluator/guard source remains the approved candidate.

## Repeatable staged release

After committing reviewed source:

```sh
python3 recovery/deploy/package.py --target repair-pilot --output .local/releases
```

The resulting hashed archive includes the full recovery runtime, collector/relay,
worker/diagnostic modules, strict bridge evaluator, proposed service units and
reviewed patches. It deliberately excludes demo data, tests, private audit records,
credentials and old one-shot/window installation helpers. The fixed SSH argv builder
module `connection_test.py` is a dependency; do not run its test entrypoint.

All shipped runnable configuration modes are **disabled** and policy values remain
**PROPOSED**. The normal-policy and collector templates make unapproved inventory,
cycle, storage and credential fields explicit; none is silently populated with
historical values. Missing approval is a refusal, not an implementation stub.
The owner-route patch is included for review only and must not be installed in an
observation-only window.

A user-local extraction rehearsal uses the existing safe installer, which requires
a new `bmes-recovery-disabled-*` directory directly in the current account's home.
It creates a release-level `DISABLED` marker and never installs services or keys.
Run `recovery/deploy/verify_release.py` inside that extracted directory, then exercise
all CLI roles with disabled configuration. This must create no controller ledger,
read production inputs, invoke SSH, contact a model or send a notification.

**Do not run legacy host installers or copy the whole rehearsal directory into an
existing live root.** The archive is reviewable installation material. The exact
host plan remains the accepted observation scope followed by the repair proposal,
with source/import compatibility checked again before any authorized replacement.

## Accounts and activation order

1. Approve/apply only the exact network correction in `SSH-FAILURE-FINDING.md`.
   Verify the actual collector account can make a bounded TCP connection without
   granting credentials. Preserve OpenSSH, UFW and other tailnet policy unchanged.
2. Approve a new supervised 30-minute observation window. Keep actual SETUP cycle
   fixed. Recheck hashes, current inventory/disk binding, service accounts and private
   backups. Provision new expiring reporting-only credentials. Run the established
   acceptance sequence and close/revoke again. Do not reuse the prior window.
3. Review actual observation results and camera-4 recording policy. Complete normal
   human checks and two eligible human approvals through existing processes.
4. Approve a Sentry-only repair window, operator/manual restore authority, one exact
   camera-1 stop fault and fixed recording-start repair, **new** diagnostic allowance,
   one action allowance, fixed deadline, owner recipient and delivery window.
5. Stage separate new allowance/state under the approved roots and verify ownership:
   collector/diagnostic runtime `bmess-ii` on Sentry; constrained action root under
   `/home/ddropkick/bmes-repair-pilot`; controller `ddk-watchtower` on Watchtower.
   Keep original Phase 2/3/3.1 roots and budgets byte-for-byte intact. Provision each
   forced command separately, with no PTY/forwarding/general shell or broad sudo.
6. Rehearse disabled behavior, cancellation, imports, units, clock error and fresh
   evidence before enabling only the newly approved components. Collect genuine
   post-action media within the fixed deadline. Stop/disable/revoke on completion.

Proposed policy values remain the prior approved-for-review proposal: two measured
30s+ stopped windows; 180s report age; 1200s media age; one action; 15s action bound;
60s diagnostic bound; 1800s absolute resolution/escalation; independent 5s watchdog;
three notification attempts, 30s retry spacing, 5s HTTP request. A remote unknown
outcome is retained and escalated, never automatically repeated. A failed delivery
is retained in the outbox and surfaced as a delivery-failure event; provider acceptance
is separate from human acknowledgment. No staff-wide delivery is newly authorized.

## Rollback and stop

Production has not changed during this overnight task, so no new live rollback is
needed. Existing observation cleanup and rollback procedures remain in
`OBSERVATION-INTEGRATION-RESULT.md`. Never restore an old production database.

The local demo has no persistent daemon. Ctrl-C stops a foreground run; its context
manager closes the loopback listener and removes the synthetic auth file. It leaves
an INCOMPLETE marker if interrupted. Finished runs have no listener or child process.
Run data is disposable only under this worktree's `.local/observation-demo/`; keep
RESULT.json/index.html for review. Do not run production disable/cleanup commands to
stop a local demo.

For a future live incident, `pause-repairs` stops new repair dispatch while the
independent watchdog and notification roles can continue. `cancel --incident ID`
fences queued work and late results; it cannot undo an action already issued. Full
`disable` stops all controller roles, including automatic escalation/delivery, so an
operator must take ownership of any open incident first. Worker-side pause/disable
must also be set if a remote command may already be underway. Never kill the recorder
as a rollback. The approved proposal contains the separate manual recording restore.
