# Phase 1.1 validation — 2026-09-27

Local Acer worktree; project-local existing dependencies, no dependency or lockfile
change. All agent/repair/notification tests use synthetic data and mocked transports.
Read-only remote metadata/source inspection is listed separately in
[PHASE1.1-INTEGRATION.md](PHASE1.1-INTEGRATION.md).

| Check | Current result |
| --- | --- |
| `python3 -m unittest discover -s recovery/tests -q` | 96 passed, including original 66 tests with revised acknowledgment expectation |
| `node recovery/tests/openclaw_gateway.test.mjs` | 9 passed against fake SDK client; no live SDK import or model invocation |
| `npm test` | 27 passed |
| `npm run test:bridge` | 15 passed plus JS/workerd/Python HTTP integration PASS |
| `npm run test:browser` | Passed all synthetic Chromium flows; zero reported accessibility violations/page errors; `.local/browser-runs/run-VzkYkj` |
| `npm run build` | Asset checks and Wrangler dry-run passed; no publication |
| Python compilation / Node syntax | Passed |
| `systemd-analyze --user verify recovery/deploy/recovery@.service recovery/deploy/recovery@.timer` | Passed; no unit installation/start |
| `git diff --check` | Passed |
| Disabled package/install rehearsal | All three targets checksum-verified before/after; 33/6/3 source files; no runtime state created; no remote installation |

The SQLite cold-start concurrency regression additionally passed eight consecutive
repetitions. Local archive hashes and rehearsal paths are in
[PHASE1.1-LOCAL-RELEASE.json](PHASE1.1-LOCAL-RELEASE.json).

Initial application/bridge tests and systemd checks hit sandbox socket restrictions.
Authorized local reruns outside that restriction passed. This was an execution
environment restriction, not a reason to weaken the tests or a production access change.
A concurrent cold SQLite initialization test exposed intermittent journal-mode BUSY;
a bounded initialization retry fixed it. Late/unknown work remains fenced.

New coverage: automatic bounded diagnostic before repair, durable run/session/snapshot
correlation, receipt separate from human acknowledgment, strict typed results, rejection
of arbitrary commands/permissions/deadline edits/verification claims, missing acceptance,
changed/late/replayed jobs, process crash and no duplicate invocation, bounded child
hang/output flood, scoped SSH transport, disabled no-I/O, empty-tool Gateway preflight,
raw-model/no-bootstrap/no-delivery request, critical escalation, persistent pause,
independent verification after deadline escalation without resetting deadlines,
minimal-pilot approval gates and rejection of an unproved recording baseline.

No synthetic result proves real recording, live Gateway support, actual tool-policy
or privacy enforcement, remote abort, recipient receipt or physical staff-device behavior.
The minimal diagnostic pilot remains gated by runtime host trust/auth, scoped relay
access, approved isolated session and fresh genuine receiver evidence. The reporter
and receiver compatibility work has not been deployed.

---

# Historical disabled-release validation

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
