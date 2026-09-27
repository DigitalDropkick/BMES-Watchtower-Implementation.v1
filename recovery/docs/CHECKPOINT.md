# Overnight recovery checkpoint

Owner: Vega. Started 2026-09-27 UTC (September 26 evening in Kentucky).

Scope: Watchtower and Sentry only. Read-only production audit; isolated implementation,
synthetic validation, local commits, disabled deployment or staged package. No live
jobs, notifications, incident acknowledgment/consumption, repair, recorder restart,
camera/storage/network/credential/permission change, or Git push.

Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
Branch: `overnight/sentry-recovery-20260927`.
Base: `91035608d1997da5ddd9909f5ebe38b00966ebd7`.
Original `/home/astro/Projects/bmes-controls` was clean; remote main matched base.

Verified audit so far:
- Execution host `ddrop-acer-linux`, user `astro`.
- Watchtower `vps-vii-watchtower`: supplied `astro@100.96.25.43` works;
  normal `ddropkick` denied public-key login. Noninteractive read-only access as
  `ddk-watchtower` works. `/opt/ddk-watchtower/app` is not a Git checkout.
- Existing Watchtower control, heartbeat, field receiver, controls bridge active.
- Sentry `bmess2`, SSH `ddropkick`; read-only access as `bmess-ii` works.
  `agentdvr.service` PID 1541 active since September 22. No recording proof inferred.
- Sentry gateway loopback port 18789, token authentication, chatCompletions endpoint.
  No gateway request sent. Deployed clawd/workspace paths are not Git checkouts.
- Watchtower has event/outbox tables, but no incident/job acknowledgment lifecycle.
- Existing source can contain credentials. Never export raw source/configuration or
  command output without sanitization; do not copy customer data into this tree.

Plan: additive Python stdlib recovery package with separate SQLite state, immutable
incident deadlines, bounded durable jobs, independent verification, notification
outbox, cancellation and fail-closed disable controls. Live adapters require review.

Completed: source/command audit in AUDIT.md; durable coordinator, separate worker,
read-only source, independent verifier, notifications, cancellation and disable;
66 recovery tests passing, all existing application/bridge/browser/build checks pass.
Original checkout remains clean at the base. No existing production code/config edited.

Completed release: `4919c27fc9e0a1d3ad2333f11d15caf8e780aac7`.
Local checksum package/install rehearsals passed. New inactive files installed:
- Watchtower `/home/astro/bmes-recovery-disabled-20260927` (21 manifest source files).
- Sentry `/home/ddropkick/bmes-recovery-disabled-20260927` (3 manifest source files).
Both disabled configurations and release-root DISABLED markers verified. Runtime
checks created no ledger/state and left release file hashes unchanged. No recovery
units installed. Existing service PIDs/activation times and audited source hashes
unchanged; original checkout and remote main still match base.

All authorized overnight engineering/deployment work is complete. Read
MORNING-HANDOFF.md, DEPLOYMENT.json and OPERATIONS.md before resuming. Remaining live
pilot needs approved inventory/evidence, maintenance/repair policy, runtime access and
recipient verification. Do not enable either component or send a message based on
the overnight authorization. Final branch-tip documentation commit records handoff.
