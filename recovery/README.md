# Sentry recovery coordinator — DISABLED

This additive package is separate from the staff app, Telegram handlers, Watchtower
monitoring database, and recorder. It has no import-time I/O or third-party Python
dependencies. All supplied settings are **PROPOSED and inactive**.

```bash
cd /home/astro/Projects/bmes-recovery-20260927
python3 -m unittest discover -s recovery/tests -v
node recovery/tests/openclaw_gateway.test.mjs
python3 -m recovery.cli validate
python3 -m recovery.cli status
```

See [audit](docs/AUDIT.md), [operator runbook](docs/OPERATIONS.md), and
[checkpoint](docs/CHECKPOINT.md). The final morning handoff records deployed paths
and hashes separately from this source description.

## Components and ownership

| Component | Responsibility |
| --- | --- |
| `core.py` | Own incident occurrences, source deduplication, acknowledgment, action budgets, leases, independent verification state, notification outbox and append-only audit in a separate SQLite database |
| `cli.py sweep` | Independent deterministic watchdog; no agent/network calls, durable immutable deadlines, hung work and overdue ownership escalation |
| `cli.py source` | Read-only Sentry field evidence; does not advance Watchtower cursors or consume/acknowledge its incidents |
| `cli.py diagnose` | Durable investigation job to Sentry's existing OpenClaw agent through authenticated SSH and its local Gateway SDK; strict acceptance and structured-result correlation |
| `diagnostic_worker.py`, `openclaw_gateway.mjs` | Reserve before invoking; pin installed version and dedicated session; bounded snapshot-only agent turn with no tools, delivery or workspace bootstrap |
| `cli.py dispatch` | Fixed repair after diagnosis, authorized only by deterministic policy and rechecked current source evidence |
| `worker.py` | Separate durable execution ledger, fixed `restart_recorder` action only, expiry/scope/policy checks and local cooldown; disabled separately |
| `cli.py verify` | Read independent receiver evidence; ignore agent success text; require post-repair measurements and approved inventory/deployment bindings |
| `cli.py notify` | Independent outbox delivery and bounded retries; Telegram acceptance is not human acknowledgment |
| `deploy/recovery@.*` | Uninstalled role service/timer templates; separate processes for watchdog, source, dispatch, verification and notifications |

Watchtower remains authoritative for monitoring, readiness, deployments and existing
approvals. This package owns only its new recovery lifecycle. It never marks existing
monitoring alerts read, resolves Watchtower events, or changes readiness approvals.

Phase 1.1 implements Gateway `agent` dispatch through the installed OpenClaw 2026.9.3
SDK. The first diagnostic is deliberately limited to a sanitized receiver summary.
An incident has a persistent job/run ID, separate remote acceptance, a durable relay
reservation and a closed result schema. Arbitrary prose, commands, deadline changes
and self-verification claims are rejected. A lost outcome is not automatically replayed.
`worker.py` remains the separate fixed repair boundary. See
[phase 1.1 integration and pilot](docs/PHASE1.1-INTEGRATION.md) for live gates and limits.

## Guarantees and limits

- Immutable first-detection deadline, including retries, duplicate reports and restarts.
  New source IDs for an active fault attach to the same incident; an old source replay
  cannot reopen a closed incident. A later recurrence has a new occurrence ID.
- Per-incident action budget, one active system repair, shared cooldown and sliding
  system action budget. Reservation occurs before dispatch and counts even if its
  result is lost. Unknown action outcomes escalate without automatic replay.
- Worker reservations survive crashes; identical replays return the saved outcome.
  No exactly-once network promise: a crash after the action may leave UNKNOWN.
- Routine detection and accepted diagnostics do not require human acknowledgment.
  The first escalation starts the human ownership timer; repeated reasons do not reset
  it. Configured `critical_faults` escalate at ingestion. `ack_due: 0` means no human
  timer has started. Acknowledgment never changes health or the resolution deadline.
- `pause-repairs` writes a durable local `PAUSE_REPAIRS` marker. Configured
  `repairs_paused` or that marker fences new repair claims/transport while tracking,
  diagnosis, independent verification, notifications and deadlines continue. The fixed
  worker checks its own pause independently. Already accepted actions cannot be undone.
- Verification is a distinct job. Stored receiver reports must have current time,
  matching system/deployment/inventory, all required cameras, disk identity and space,
  growth/playback after the repair, and recent completed clips. A live-view claim or
  a running service is insufficient. Legacy evidence cannot silently pass.
- Notifications have stable delivery IDs, durable bounded retry and a separate backup
  route. A process crash after Telegram accepts can duplicate a message; the stable
  delivery ID makes it recognizable. No recursive infinite fallback queue.
- Cancellation invalidates pending/leased jobs, pending notifications and late results,
  and holds that fault for the current deployment so a fresh report cannot undo it.
  It cannot undo a restart already accepted by systemd or a message already accepted by
  Telegram. There is an unavoidable race between the final local check and remote
  acceptance. The worker bounds execution; unknown outcomes require a human.
- Disabled config, state `DISABLED` marker or release-root `DISABLED` marker makes runtime commands return before source
  reads, ledger creation/mutation, dispatch or notification. Explicit `disable` writes
  only the new component's marker. `status` reads only its own existing ledger.
- Clock regression over two seconds escalates and fences repairs. A stale watchdog is
  visible through `health`. A separate host/path must monitor this health for total
  coordinator-host failure; no Sentinel or other client was modified here.

These are isolated-test guarantees. No real recording recovery or notification receipt
is established by this release.
