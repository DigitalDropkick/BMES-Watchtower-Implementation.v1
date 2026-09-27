# Validation evidence

Environment: Acer, isolated worktree, September 27, 2026 UTC. Python 3.12.3, Node
24.15.0. Existing lockfile installed locally with `npm ci --offline --ignore-scripts`;
no runtime/system package upgrade, dependency edit, live incident or real action.

| Command | Observed result |
| --- | --- |
| `python3 -m unittest discover -s recovery/tests -v` | 66 passed in 2.026 seconds; includes package safety and cancellation recurrence checks |
| `npm test` | 27 passed |
| `npm run test:bridge` | 15 Python tests passed plus workerd JS/HMAC/Python integration PASS |
| `npm run test:browser` | Passed synthetic Chromium flows at desktop/iPad/phone/small-phone sizes; zero reported accessibility violations or page errors |
| `npm run build` | Required asset hashes verified; Wrangler dry-run succeeded; no deploy |
| `python3 -m compileall -q recovery` | Passed |
| `systemd-analyze --user verify recovery/deploy/recovery@.service recovery/deploy/recovery@.timer` | Passed template validation; no installation or service start |
| `git diff --check` | Passed |

Browser evidence remains local at `.local/browser-runs/run-vMwd7F/`. It is browser
emulation, not staff-device or real Telegram/recording acceptance. Recovery test output
was inspected at `/tmp/bmes-recovery-tests-20260927.txt`; tests themselves are committed.

## Required failure matrix

| Case | Evidence |
| --- | --- |
| Duplicate incidents | Same source and new source observations attach to one active incident; immutable deadline; concurrent ingestion creates one occurrence |
| Separate camera failures | Distinct faults remain separate; one active system repair |
| Unavailable agent | Queued unclaimed job expires and escalates |
| Hung job | Leased job becomes unknown, no automatic repeat |
| Independent escalation | Real blocked child process cannot delay another watchdog process; deadline escalates while child remains blocked |
| Unsuccessful repair | Independent verification follows failed outcome; retry/action limits remain enforced |
| False success | Agent success alone leaves incident open; wrong/stale/forged proof cannot resolve |
| Deadline expiry | Original detection deadline enforced at and after boundary; late callbacks rejected |
| Retry deadline | SQL trigger rejects deadline edits; retry/polling/source duplicates preserve deadline |
| Late results | Expired/cancelled/replaced lease cannot advance state |
| Cancellation | Pending work and notification leases fenced; no new dispatch/notification after cancellation check |
| Notification failures | Bounded durable retry, backup route after exhaustion, no human acknowledgment inferred from acceptance |
| Process restarts | New Python process reads ledger and escalates; worker process killed after durable reservation cannot repeat action |
| Disabled mode | All CLI runtime roles return without state directory creation; library entrypoints and adapters make no operational calls; worker creates no files/processes |
| Scope/security | Only Sentry, fixed action, exact SSH host, strict host-key checking, real OS actor, no shell arguments from model output |
| Useful-work proof | Current approved inventory, all expected cameras, disk baseline, post-repair growth/playback, current completed clips; old clip decoded now rejected |
| Clock/policy changes | Backward clock fences actions; changed policy digest cannot reset an existing ledger |

## Remaining live proof

No test above restarts the real recorder or sends a message. Sentry field reports are
currently absent from Watchtower. Inventory/deployment bindings and post-repair evidence
need a real reporter acceptance test. SSH worker installation/privileges, live runtime
read permissions, role scheduling after logout/reboot, real delivery/receipt, semantic
staff command handling (especially exact “sale off”), and genuine recording recovery
remain maintenance-window/operator tests. The root recorder and existing services were
not deliberately faulted to create synthetic-looking recovery evidence.
