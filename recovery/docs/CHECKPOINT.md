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

Current phase: reviewed source ready for local commit and disabled deployment rehearsal. New installer
only creates a fresh user-home directory, never units/keys/routes or existing paths.
Package safeguards and final diff checks passed. Next: commit locally, build checksum
archives, install and verify inactive files on Watchtower/Sentry, recheck existing
service/source baselines, record exact hashes/paths in MORNING-HANDOFF.md, final commit.
