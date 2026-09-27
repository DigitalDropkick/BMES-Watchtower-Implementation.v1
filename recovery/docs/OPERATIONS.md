# Recovery operations — phase 1.1

Everything remains DISABLED. Phase 1.1 is staged locally; the prior disabled releases
on Watchtower and Sentry were not replaced. Current access, minimal pilot, evidence
contract, exact commands and rollback are in [PHASE1.1-INTEGRATION.md](PHASE1.1-INTEGRATION.md).
That runbook supersedes the earlier repair-first pilot sequence.

## Local review

```bash
cd /home/astro/Projects/bmes-recovery-20260927
git status --short --branch
python3 -m recovery.cli validate
python3 -m recovery.cli status
python3 -m unittest discover -s recovery/tests -v
node recovery/tests/openclaw_gateway.test.mjs
```

Disabled runtime commands return before ledger creation, adapter calls or secret
reads. `pause-repairs` and `disable` are explicit local controls that intentionally
create their own marker even with an invalid/missing configuration. No resume command
is included. Status hides lease tokens; it reads only the component's existing ledger.

## Controls and proposed policy

| Control | Behavior |
| --- | --- |
| `diagnostics_enabled` | Queue a bounded agent diagnostic before considering deterministic repair policy; required for any live pilot |
| `diagnostic_seconds` | 60 proposed; maximum 90, capped by the original incident deadline |
| `repairs_paused` / `PAUSE_REPAIRS` | Block new repairs while tracking, diagnostics, verification, notifications and escalation continue |
| `DISABLED` or disabled config | Full emergency stop for this package, including notifications |
| `critical_faults` | Empty by default; explicitly approved exact fault codes escalate immediately on ingestion |
| `ack_seconds` | 300 proposed, starts at first escalation; detection and worker acceptance require no human acknowledgment |
| `resolution_seconds` | 900 proposed, immutable from first detection |
| `job_seconds` | 90 proposed for fixed repair reservation/outcome |
| `verification_seconds` | 180 proposed per evidence window; paused monitoring can obtain fresh verification leases after escalation without resetting the incident deadline |
| Repair budget/cooldown | One proposed action per incident and one per rolling hour, 300-second controller cooldown; no approved actions supplied |
| Notification attempts/deadline | Three proposed attempts, 15-second delivery lease, backup route after exhaustion |
| `proposed-business-decisions.json` | Inactive owner decision record; no runtime loads it or changes staff commands |

Acknowledgment records the real OS actor and never affects health or deadlines.
Routine `opened`/`resolved` notices are informational. Escalation starts the human
ownership timer; a later escalation reason does not restart it. Technical recovery
can happen without human acknowledgment. Notification acceptance is not receipt or
human ownership.

Only the fixed `restart_recorder` worker can perform the proposed repair. Both repair
allowlists remain empty and the worker remains separately disabled. Any future repair
requires explicit maintenance approval; it can interrupt recording. Model proposals,
missing evidence, Home/Away/Sale/Sale off and arbitrary shell commands cannot authorize
repairs. The controller rechecks fresh independent fault and deployment evidence at
dispatch, and the worker rechecks scope, policy, allowlist, expiry and pause controls.

## Lifecycle and limits

Source reads never advance Watchtower cursors, acknowledge events, or change staff
approvals. Detection deduplicates source IDs and active faults. Cancellation invalidates
pending/leased work and notices, rejects late results, and holds the fault for that
deployment. It cannot undo a remotely accepted action or notification.

Agent diagnostics reserve before sending. An ambiguous relay run is never automatically
reinvoked and fences further jobs for the dedicated diagnostic session until reviewed.
A process/SSH timeout is not remote-cancellation proof. The installed Gateway's timeout
and cleanup behavior need the approved pilot. Its first turn analyzes a typed receiver
summary with tools and workspace bootstrap disabled; unrestricted tool-based diagnosis
is outside this phase.

Independent verification requires correct deployment/inventory, expected cameras,
measured growth and playback, disk baseline and recent completed clips. While repairs
are paused, a fresh independent evidence lease can resolve a previously escalated
incident; the original expired deadline and escalation remain in its audit history.
Clock regression fences work. A separate host/path must monitor watchdog health for a
total coordinator outage; no other fleet system was modified.

Never edit policy fields under an active ledger: policy digest mismatch fails closed.
Reconcile and preserve existing history before an explicitly approved new policy/state
revision. Do not discard a database to reset budgets. The pause marker can be applied
without changing the policy digest.

## Future scheduling and rollback

Use `ddk-watchtower` as the proposed coordinator runtime and the fixed Sentry relay
command in the integration runbook. Access and evidence changes require separate
approval. New templates support `sweep`, `source`, `diagnose`, `dispatch`, `verify`,
`notify`; each role has its own lock/process, and the watchdog makes no external calls.
The 100-second service ceiling accommodates a maximum 90-second diagnostic; repair
and notification adapters retain their shorter bounds. No units/timers were installed.
The minimal pilot runs one explicit diagnostic, with no timers, repairs or notices.

For a future pilot, disable coordinator and diagnostic relay first, preserve all
ledgers/configs, and confirm any accepted run has ended. If new role timers were later
installed, stop only those recovery timers. Never stop production services, restore
an old Watchtower database, or run legacy staff scripts as rollback. Exact proposed
paths and commands are in PHASE1.1-INTEGRATION.md. No production rollback is needed now.
