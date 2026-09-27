# Phase 1.1 handoff — Rook — September 27, 2026

Historical Phase 1.1 report. Current work and deployed state:
[PHASE2-HANDOFF.md](PHASE2-HANDOFF.md).

**Local implementation complete; all live components remain disabled. No phase 1.1
files have been installed remotely. No live agent, repair, message, production incident
acknowledgment/consumption, service restart, access change or Git push occurred.**

Local implementation commit: `3a709302eee6c20bd2634df9e90ee2769fac7742`. Disabled
coordinator, diagnostic-relay and worker packages are staged in
`.local/releases/phase1.1/`; installation rehearsals verified 33/6/3 source files
and created no runtime state. [Release record](PHASE1.1-LOCAL-RELEASE.json).
The later documentation commit records handoff only; runtime code matches this release.

Implemented: bounded authenticated OpenClaw diagnostic dispatch and durable correlation;
separate agent acceptance, informational notices and human ownership after escalation;
configurable immediate critical escalation; durable repair pause with continued tracking,
independent verification, notifications and deadline escalation. Agent proposals remain
advisory and cannot authorize repairs, change deadlines or verify recovery. The first
pilot is snapshot analysis through the existing agent identity, with tools and workspace
bootstrap disabled. Tool-assisted on-host investigation is not activated.

Validation: **96 Python recovery tests and 9 Gateway contract tests passed**, plus all
27 application tests, 15 bridge tests, JS/Python integration, browser checks, dry-run
build and service-template validation. These are synthetic/local checks, not live
recording or Gateway acceptance proof. See [VALIDATION.md](VALIDATION.md).

Read-only blockers: `ddk-watchtower` cannot pass strict host-key verification to Sentry;
Sentry is still DEPLOYED/no_report with zero receiver rows. Default agent identity,
scoped relay access, isolated session, installed Gateway runtime behavior and fresh
recording proof need the supervised pilot. The exact `sale off` alias is absent;
its proposed mapping stays inactive. Recorder PID/start are unchanged; the motion
listener was already inactive when this phase began. No repair was attempted.

**Next operator document:** [PHASE1.1-INTEGRATION.md](PHASE1.1-INTEGRATION.md) contains
exact accounts/paths, required scoped grants, reporter/receiver contract, one minimal
live diagnostic pilot with repairs disabled, remaining decisions and rollback commands.
[OPERATIONS.md](OPERATIONS.md) explains current controls. The prior disabled releases
and archives remain rollback material; no production rollback is needed now.

The following is the historical handoff for the prior release and is retained as
evidence. Its earlier pilot sequence is superseded by the phase 1.1 integration runbook.

---

# Morning handoff — Vega — September 27, 2026

**Authorized overnight work is complete. New components are DISABLED.** Files are
installed on Watchtower and Sentry; no new service/timer was registered or started.
No live repair, agent job, Telegram message, incident consumption/acknowledgment,
recorder restart, camera/network/storage/credential/permission change or Git push occurred.

## Observed and preserved

- Acer execution verified; both remote hosts/accounts and relevant services verified.
- Original BMES checkout and GitHub main remain clean/matched at `9103560`.
- Watchtower bridge matches repository; staff patch matches supplied release. Central
  field receiver/guard still match the old originals, not the prepared evidence fix.
- Sentry has no current Watchtower field report. Running recorder is not recording proof.
- Home/Away/Sale/Sale over playbook traced; exact “sale off” alias remains unverified.
  Staff playbook, sale script and listener hashes remain unchanged.
- Existing service PIDs **and activation times** matched before/after on both hosts.
  Watchtower's existing timer remains active. Argus/Ranger were not contacted or changed.

## Implemented and committed

Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
Branch: `overnight/sentry-recovery-20260927`.
Released implementation commit: **`4919c27fc9e0a1d3ad2333f11d15caf8e780aac7`**.
The later branch-tip commit records this handoff; no runtime code differs from release.

All Git changes are under `recovery/`; exact paths are in [CHANGED-FILES.txt](CHANGED-FILES.txt).
The coordinator owns a separate durable SQLite incident/audit/outbox ledger, immutable
deadlines, acknowledgment, bounded structured dispatch, per-system limits, independent
verification, notification retry/escalation, cancellation and disable controls. The
watchdog is independent of agent responsiveness. Cancelled faults stay held for the
deployment; another observation cannot silently restart them.

Source files: `core.py`, `adapters.py`, `cli.py`, `worker.py`, two disabled configs,
three test modules, packaging/install/verification tools, uninstalled unit/timer
templates and documentation. Existing app/bridge files were not edited; the package
reuses the repository's strict evidence evaluator unchanged.

Only proposed repair primitive: fixed recorder restart. Both supplied allowlists are
empty. Timings, budgets, operators and recipients require approval; none are activated.

## Installed, disabled, checksum-verified

| Host | New inactive directory | Verified source files |
| --- | --- | --- |
| Watchtower (`astro@100.96.25.43`) | `/home/astro/bmes-recovery-disabled-20260927` | 21 |
| Sentry (`ddropkick`, SSH alias `sentry`) | `/home/ddropkick/bmes-recovery-disabled-20260927` | 3 |

Each has disabled JSON configuration and a release-root `DISABLED` marker. Disabled
checks created **no runtime state** and left all release files unchanged. Detailed
paths, archive SHA256 values, PIDs and results: [DEPLOYMENT.json](DEPLOYMENT.json).
Source archives also remain in the worktree's `.local/releases/`. Local installer
rehearsals remain in the two directories listed in DEPLOYMENT.json.

Verify again without enabling anything:

```bash
ssh astro@100.96.25.43 'python3 -B /home/astro/bmes-recovery-disabled-20260927/recovery/deploy/verify_release.py'
ssh sentry 'python3 -B /home/ddropkick/bmes-recovery-disabled-20260927/recovery/deploy/verify_release.py'
```

## Test results and limits

**66 recovery tests pass**, including all requested failure cases, real child-process
hang/crash tests, repeated incidents, retries/deadlines, cancellation, false success,
independent proof, failed delivery and disabled side-effect checks. These use synthetic
data and mocked external actions. Existing checks also pass: **27 app tests, 15 bridge
tests, JS/Python integration, browser checks, dry-run build**, Python compilation,
systemd template validation and Git diff checks. [Validation details](VALIDATION.md).

No real recording recovery, recipient receipt, staff-device acceptance or live worker
privilege/scheduling behavior has been proven. Cancellation cannot undo an action or
message already accepted remotely. Total coordinator/Telegram outage still needs an
independent external route; no other fleet monitor was modified.

## Decisions and next controlled pilot

1. Confirm Sentry deployment, expected cameras (including camera 4), disk baseline and
   evidence freshness limits. Authorize the maintenance step that establishes fresh
   deployment/inventory-bound field reports. The current absent/legacy evidence fails closed.
2. Approve the exact repair, maintenance window, timing and retry/action budgets.
3. Approve operator/runtime access and primary/backup recipients, including the actual
   alternate notification path. Do not weaken existing source/SSH/approval permissions.
4. Follow [OPERATIONS.md](OPERATIONS.md): validate while disabled, supervise a read and
   delivery pilot with no allowed repairs, then a separately approved single repair
   with actual growth/playback verification. Disable again after the trial. Only then
   consider installing the new role timers. There is no overnight enable approval.

**Privacy follow-up:** an existing deployed AGENTS.md exposed embedded camera
credentials in the initial tool output. Values are excluded from Git/releases and
were not changed. Plan any rotation with camera/recording coordination; see
[AUDIT.md](AUDIT.md). This is separate from enabling recovery.

## Rollback and resume

No production rollback is needed to leave these components inactive. Preserve them
disabled, or rename only the new directories (archives and existing services stay):

```bash
ssh astro@100.96.25.43 'test -f /home/astro/bmes-recovery-disabled-20260927/DISABLED && test ! -e /home/astro/bmes-recovery-disabled-20260927.retired && mv /home/astro/bmes-recovery-disabled-20260927 /home/astro/bmes-recovery-disabled-20260927.retired'
ssh sentry 'test -f /home/ddropkick/bmes-recovery-disabled-20260927/DISABLED && test ! -e /home/ddropkick/bmes-recovery-disabled-20260927.retired && mv /home/ddropkick/bmes-recovery-disabled-20260927 /home/ddropkick/bmes-recovery-disabled-20260927.retired'
```

No old Watchtower database should be restored. The original checkout remains ready
at `/home/astro/Projects/bmes-controls`. Resume engineering in the recovery worktree
by reading [CHECKPOINT.md](CHECKPOINT.md); all remaining live work requires the gates above.
