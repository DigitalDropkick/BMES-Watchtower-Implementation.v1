# Operator runbook

## Current state and review commands

Everything ships **DISABLED**. No configured recipient, approved repair, source DB,
worker path, inventory, deployment ID or pilot approval is supplied. No automatic
enable command or installation into an existing service is included.

On Acer:

```bash
cd /home/astro/Projects/bmes-recovery-20260927
git status --short --branch
python3 -m recovery.cli --config recovery/config/disabled.json --state .local/recovery status
python3 -m recovery.cli --config recovery/config/disabled.json --state .local/recovery sweep
python3 -m unittest discover -s recovery/tests -v
```

The disabled status/sweep commands do not create `.local/recovery`. The tests create
only temporary synthetic state and mock all repairs and notification delivery.
`npm test`, `npm run test:bridge`, `npm run test:browser`, `npm run build` remain the
repository checks. The build uses Wrangler `--dry-run`; it does not publish.

## Proposed policy, inactive

| Setting | PROPOSED value | Meaning |
| --- | --- | --- |
| `resolution_seconds` | 900 | Absolute deadline from first detection, never from retry |
| `ack_seconds` | 300 | Escalate missing human acknowledgment |
| `job_seconds` | 90 | Queue/worker result expiry, also capped by incident deadline |
| `verification_seconds` | 180 | Wait for new independent evidence; never extend deadline |
| `max_actions` | 1 | One reserved repair attempt per incident |
| `system_cooldown_seconds` | 300 | Minimum interval between system repair reservations |
| `system_action_budget` / `system_budget_seconds` | 1 / 3600 | Maximum one system repair per rolling hour across incidents |
| `retry_seconds` | 60 | Retry delay; action budget still applies |
| `reminder_seconds` | 1800 | Overdue reminders continue after escalation |
| `notification_attempts` / `notification_seconds` | 3 / 15 | Delivery budget and individual delivery lease |
| Allowed actions/faults, operators, recipients | empty | No authority is implied by suggested timing |

The one implemented repair primitive is `restart_recorder`, fixed to
`sudo -n /usr/bin/systemctl restart agentdvr.service`. It is not permitted by either
shipped config and was executed only through mocks. It interrupts recording and needs
explicit maintenance authorization. Listener restart, camera reconfiguration,
network/firewall changes, storage edits, staff commands and arbitrary agent commands
are intentionally outside this allowlist. A listener repair would also need separate
proof of the motion pipeline; recording evidence alone cannot verify it.

The source adapter does not treat missing evidence as recorder failure. Only a fresh
report bound to an approved deployment/inventory can classify measured per-camera
`recording_failed`; `repairable_faults` must explicitly include that value. Other
evidence failures create human-owned exceptions. Before SSH dispatch the adapter
rechecks DEPLOYED lifecycle and that the exact fault is still present.

## Approval and access gates for a controlled live pilot

1. Confirm the active Sentry deployment ID, approved four-camera inventory/version,
   recording disk baseline, clip freshness tolerance, and current recording. The
   missing camera/inventory questions from the supplied handoff are not silently
   resolved. Obtain a fresh report with `deployment_id`, `inventory_version`,
   `growth_observed_at`, `completed_clip_at` and playback evidence for every camera.
   Today's absent Sentry report cannot satisfy the verifier. Installing/repairing the
   field reporter and any receiver change requires a separate maintenance step.
2. Approve the maintenance window and exact permitted action/fault and budgets.
   Confirm no active sale/coverage dependency will be harmed by the pilot restart.
   Do not use Home/Away/Sale/Sale off as hidden recovery commands.
3. Approve named local operator accounts, primary and escalation recipients, and an
   independently tested alternate delivery path. The included Telegram notifier
   supports separate bot/chat routes, but that does not provide resilience to a total
   Telegram outage. A phone/SMS/escalation route needs its own approved adapter/test.
4. Select the coordinator runtime account. The inspected `astro` account cannot
   directly read `/opt/ddk-watchtower`; using a service account or a scoped read
   adapter requires explicit access review. Do not chmod/chown the existing database
   or weaken the bridge approval model. Verify existing SSH host trust and the
   runtime account's access to Sentry; do not copy private keys into the release.
5. Review the worker fixed command and its required existing sudo authorization.
   No sudoers changes are provided. Install only the new user-local worker/config
   after approval; keep its `DISABLED` marker while checking paths and permissions.
6. Create a host-local config copied from `config/disabled.json`; keep secrets outside
   it. Set a real deployment, APPROVED policy status, approved operators/routes,
   approved allowlist and fault types, explicit paths, and the `pilot_approval` object
   with reviewed boolean entries: `policy`, `maintenance_window`, `worker`,
   `recording_inventory`, `notification_recipients`, `notification_delivery`,
   `adapter_contract`. No entry may be asserted based only on a mocked test.

The future notification route file maps an approved alias to `token_file` (an existing
protected credential file) and `chat_id`; do not put actual values in Git or chat.
The coordinator must be able to read it without exposing token values. Set
`ssh_destination` exactly `ddropkick@100.122.49.102`, and all worker paths explicitly
under `/home/ddropkick/`. The worker config independently requires mode `pilot`,
approval true, matching deployment, allowed action/fault, and `controller_policy`
equal to the approved coordinator policy SHA256. Print that digest locally with:

```bash
python3 -c 'from recovery.core import Policy; print(Policy.load("/home/astro/bmes-recovery/config.json").digest)'
```

Never edit policy fields in place while a recovery ledger has incidents: the engine
refuses a changed digest. Close/reconcile the pilot, archive the old ledger, and use a
new state directory/config revision with an explicit operator decision. Do not reset
the database just to get a fresh repair budget.

## Pilot sequence, after those approvals

These paths are a **future pilot layout**, distinct from overnight disabled releases.
Prepare `/home/astro/bmes-recovery/current` (reviewed release), `config.json`, and
`state/`; use the chosen runtime account's actual home if different. Retain config
mode disabled plus both the release-root `DISABLED` and `state/DISABLED` throughout
configuration and validation. Release markers also block enabled runtime configs.

```bash
cd /home/astro/bmes-recovery/current
python3 -m recovery.cli --config /home/astro/bmes-recovery/config.json --state /home/astro/bmes-recovery/state validate
python3 -m recovery.cli --config /home/astro/bmes-recovery/config.json --state /home/astro/bmes-recovery/state status
systemd-analyze --user verify recovery/deploy/recovery@.service recovery/deploy/recovery@.timer
```

First test only approved read/source, verification and labeled notification delivery.
Do this in an approved pilot config with **no allowed actions**, empty
`repairable_faults`, and `default_action: null`. After explicit pilot approval,
rename both coordinator disable markers to `DISABLED.pilot-approved` (retain them for
rollback); the separately disabled worker stays disabled during this observation phase.
Run a single `source`, `sweep`,
`verify` and `notify` role explicitly; verify actual recipient receipt independently.
This consumes only the new recovery ledger; original Watchtower incidents are never
acknowledged. Stop and reconcile that ledger before enabling the repair policy.

For the repair pilot use a new approved policy revision/state directory after
reconciliation. Keep source and verification wired to genuine measured evidence.
Choose one already-confirmed fault or an explicitly authorized controlled fault;
do not sabotage a camera or stop recording merely to manufacture a test. Allow one
repair reservation, check independent recording growth/playback after it, test the
human acknowledgment, then disable. If recovery is not independently proved, retain
the incident as escalated. A command exit code or agent reply is not acceptance.

Only after supervised single-role checks should an operator install the **new** user
unit/timer templates and start the role timers. The intended instances are `sweep`,
`source`, `dispatch`, `verify`, `notify`. `sweep` must run independently every five
seconds; each external role has its own process/lock and 20-second systemd timeout.
These templates were syntax-checked locally, not installed or accepted on either host.
User service availability after logout/reboot and scoped access are pilot checks;
do not enable linger or change service-account rights without approval.

## Acknowledge, cancel, disable

On the chosen coordinator as an approved OS operator, using its actual paths:

```bash
python3 -m recovery.cli --config /home/astro/bmes-recovery/config.json --state /home/astro/bmes-recovery/state ack --incident INCIDENT_UUID
python3 -m recovery.cli --config /home/astro/bmes-recovery/config.json --state /home/astro/bmes-recovery/state cancel --incident INCIDENT_UUID
python3 -m recovery.cli --state /home/astro/bmes-recovery/state disable
```

The OS effective user, not an environment username, identifies the operator.
Cancellation is local durable fencing; it cannot undo an already accepted remote
action. It also holds the same fault for the current deployment: a new source report
cannot silently restart a cancelled incident. A genuine later recurrence after a
cancel requires explicit operator reconciliation/new deployment; there is no automatic
rearm or budget-reset shortcut. For an emergency disable also put `DISABLED` in the Sentry worker's own state
directory using its approved local account. The worker checks it before execution.
Do not stop/restart the DVR as a way to disable this coordinator.

Disabling stops **all new package activity including notifications**, leaves historical
state intact, and leaves existing Watchtower monitoring alone. Re-enabling does not
reset deadlines; overdue incidents immediately escalate. A clock-regression marker
requires diagnosis and an explicitly reviewed state migration, not automatic clearing.

## Rollback

Overnight deployment installs only inactive user-local files; there are no new running
units, cron jobs, routes, subscriptions or database migrations to undo. Leave the
disabled release in place or rename its enclosing directory to `.retired` while keeping
it for inspection. Exact overnight paths are in the morning handoff.

For a future live pilot: disable controller and worker first, stop only new
`recovery@{sweep,source,dispatch,verify,notify}.timer` instances (if installed), and retain
the ledgers and configs. Bound any already dispatched action and verify its outcome.
Restore only the new package's prior release pointer if needed. Never restore an old
whole Watchtower database over newer incidents/approvals, discard recovery history to
reset budgets, run the legacy sale scripts, or stop existing production services.
