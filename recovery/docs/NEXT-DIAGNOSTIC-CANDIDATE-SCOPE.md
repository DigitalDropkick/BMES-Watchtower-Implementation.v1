# Next diagnostic candidate: consolidated installation and verification scope

Candidate: `5016dceadde0dac2c828261b2f57ef0c13c6cb3b` (local only).
Diagnostic archive SHA256: `6f8592dc64dd55dfabb597cf360a00b3e1999053999fc06cd235c0ef5a712ca7`.

**PROPOSED; not executed or authorized by source preparation.** Exact source
commit and archive SHA256 are in `DIAGNOSTIC-CANDIDATE-RELEASE.json`. Approve that
revision/hash explicitly, together with the binding below, before executing this
scope. It does not include a recording/repair maintenance window or restoration
readiness request. Installed 4559a13 and prepared 57b6d732 remain untouched.

## 1. Disabled files and read-only installation checks

Install the diagnostic-target archive only, into the new root
`/home/bmess-ii/diagnostic-candidates/<full-candidate-commit>`, root-owned and
readable by `bmess-ii`. Create root `DISABLED` and `diagnostic-state/DISABLED`,
private empty diagnostic state, and root-owned `maintenance/`. Verify archive
SHA256, every RELEASE.json hash, accounts and source drift before replacement.
Do not replace an existing root or rewrite a consumed state directory.

No Watchtower receiver/bridge policy, shared PYTHONPATH, service, SSH grant, action
worker, reporting key, observation policy, timer or existing candidate changes.
No need to repeat completed accounting or clock fixtures. Retain a root-only,
host-local audit copy of relevant config and SQLite backups before any later
isolated-agent registration; use SQLite backup API, never replace a live database
with that backup during cleanup. Preserve schema/config hashes and exact additions.

Actual-account commands, from the new root, with a 30-second external bound:

```bash
sudo -u bmess-ii /usr/bin/env --chdir=<new-root> /usr/bin/timeout 30s /usr/bin/python3 -B -m recovery.diagnostic_binding --runtime-only
sudo -u bmess-ii /usr/bin/env --chdir=<new-root> /usr/bin/timeout 30s /usr/bin/node recovery/diagnostic_runtime_probe.mjs
sudo -u bmess-ii /usr/bin/env --chdir=<new-root> /usr/bin/python3 -B -m recovery.diagnostic_worker --config recovery/config/diagnostic-disabled.json --state diagnostic-state
```

The first verifies runtime source only, **not provider readiness**. The second
uses synthetic objects and makes no RPC. The last must report disabled without
reading stdin, opening credentials or reserving a job. Stop on hash/account/runtime
drift. No root on Watchtower or the action role needs switching for this smoke.

## 2. Explicit isolated-agent and provider setup, still disabled

Requested binding, all PROPOSED pending owner selection:
`anthropic/claude-sonnet-5-5`, profile `anthropic:bmes-sentry-diagnostic` (`api_key`),
agent `bmes-diagnostic`, built-in runtime `openclaw`, session
`agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics`.

Prepare the following two exact additions through the supported 2026.10.1
registration/config workflow. This extends the later installation scope beyond
files-only installation; **neither addition is authorized or applied now**:

1. `agents.entries.main.heartbeat = {}`. This companion setting is necessary:
   in the inspected runtime, adding the first explicit agent heartbeat changes
   the entire heartbeat enrollment list. Without it, disabling the diagnostic's
   heartbeat would silently remove main's current six-hour heartbeat. The empty
   object explicitly keeps main enrolled with all existing inherited settings;
   main's model/key/tools/permissions and the heartbeat defaults stay unchanged.
2. The new `agents.entries.bmes-diagnostic` entry:

```json
{
  "agentDir": "/home/bmess-ii/.openclaw/agents/bmes-diagnostic/agent",
  "workspace": "/home/bmess-ii/.openclaw/workspace-bmes-diagnostic",
  "model": {"primary": "anthropic/claude-sonnet-5-5", "fallbacks": []},
  "tools": {"deny": ["*"]},
  "heartbeat": {"every": "0m"}
}
```

`recovery.diagnostic_registration.proposed_config` builds this delta without writing
it; it rejects a changed roster/default interval. Actual-runtime pure-function
tests prove main remains on 21,600,000ms and the diagnostic has no heartbeat.
If the owner does not approve the companion main-entry setting, install only the
disabled files and leave registration/smoke blocked. Do not silently drop the
preservation stanza or change an existing heartbeat schedule.

No channel binding, delivery route, scheduler or delegation grant. The installed
reload planner classifies `agents.entries` as hot reload, including internal
heartbeat refresh, system-job reconciliation and hook-policy/internal-hook reload.
These runtime effects must be included in approval; do not represent registration
as a files-only change. Stop if the actual plan needs Gateway/other service restart
or broader changes. No recorder/host/Telegram service restart is proposed.

Use supported per-agent auth provisioning and `models auth order set --provider
anthropic --agent bmes-diagnostic anthropic:bmes-sentry-diagnostic`. Confirm the
installed credential-entry command/flags before obtaining a key. Enter any new key
securely **on Sentry only**, into this agent-local profile; never chat, argv, export,
Git or a replacement of `anthropic:manual`. No key requested in preparation.
Do not put the diagnostic profile in the shared store or edit main's auth order.

Create a fresh restricted diagnostic session through supported Gateway session
setup; record its actual UUID/revision. Use `sessions.patch` with its existing-ID
guard, canonical model `anthropic/claude-sonnet-5-5@anthropic:bmes-sentry-diagnostic`,
`agentRuntime:openclaw`, wildcard inherited tool denial, web search false and
`sendPolicy:deny`. Setup requires its separately approved administrative session
operation; the invocation client keeps only operator.read/write. Never grant admin
to the diagnostic worker. No use/reset of the old main diagnostic or pilot identity.

Capture the binding template's missing values host-locally after setup; preserve
the owner's selection record. Hash/pin the actual credential record and resulting
Gateway config, and require exact 30-file runtime contract. Use the new binding
checker as `bmess-ii`; require valid and unchanged output plus actual
`tools.effective` with no tools/notices before any model allowance. No model is
needed for these checks. A failed check leaves the root disabled.

## 3. Separately approved finite synthetic provider smoke

The owner must authorize **one new smoke identity**, up to **one logical OpenClaw
invocation**, **60 seconds absolute execution deadline**, no automatic resubmission,
and existing spending limits. A distinct approval expires within 15 minutes. This
is neither a maintenance claim nor a pilot diagnostic allowance. No camera, evidence
receiver, controller, action, notification or old test helper is involved.

Configure the disabled smoke template in the new diagnostic-only root, with the
new smoke UUID as deployment, bounded absolute approval expiry, approved binding
digest, fixed synthetic `connection_test` input, empty actions/routes and repair
pause. The runner generates a tiny schema-echo prompt with synthetic evidence,
camera count zero, health unknown and no history/tools. It cannot claim recording
health or recovery. One logical invocation can contain runtime/provider internal
request handling; 60 seconds and output validation are not a separate dollar/token
cap. Do not increase provider budgets or silently replace an uncertain attempt.

After explicit smoke approval, independently arrange marker restoration at the
90-second outer limit, then clear only this new diagnostic root/state's stop
markers for its foreground command:

```bash
sudo -u bmess-ii /usr/bin/env --chdir=<new-root> /usr/bin/timeout --kill-after=2s 90s /usr/bin/python3 -B -m recovery.diagnostic_smoke --config smoke.json --state diagnostic-state
```

Require correlated acceptance, schema-valid result and runtime proof of exactly
the approved provider/model/harness with profile credential source, no fallback,
no successful tools/delivery and unchanged binding. Retain the actual approved
profile fingerprint and singleton-order proof host-locally; the runtime response
does not itself disclose the exact profile ID. Timeout/auth failure/missing receipt,
multiple attempts or malformed/ambiguous output is blocked/unknown, not permission
to retry. Keep the reservation and receipt even if zero provider calls can be proved.

Always restore both stop markers, set smoke mode disabled, close the temporary
profile's use through supported per-agent removal/revocation, and retain evidence.
External provider-side key revocation may require the owner's provider console;
do not claim that removing a local profile revokes the upstream key. No service
restart or original credential removal. Keep the isolated session audit; do not
delete/replace live SQLite databases. An already-dispatched provider request may
finish after client timeout: retain unknown and never replenish its allowance.

## Stop, rollback and review

Exact stops after substituting the reviewed full commit once:

```bash
sudo touch /home/bmess-ii/diagnostic-candidates/<full-candidate-commit>/DISABLED
sudo touch /home/bmess-ii/diagnostic-candidates/<full-candidate-commit>/diagnostic-state/DISABLED
```

Stop further foreground invocations; preserve the durable unknown/completed ledger.
No recording is interrupted and no restoration operation is necessary in this scope.
For files-only rollback, leave the new root inert; no production wiring points at
it. For isolated-agent rollback, compare the current added entry/profile with saved
post-install hashes, remove only those additions via supported APIs, preserve the
session ledger and unrelated concurrent changes. Stop if a guarded reversal needs
a restart or a wider edit. Never restore the whole config/database over later work.

Return actual source hashes, account/import/pure-probe checks, precise registration
and auth-order delta, new session/identity correlation, model/result/timeout outcome,
usage metadata if returned, final disable/profile-access disposition and preserved
old roots/human/camera/network state. No raw model conversation or credential values.

**Owner decisions, together:** approve the proposed Anthropic/Sonnet binding; approve
the exact new archive, isolated registration, main heartbeat-preservation stanza
and hot-reload effects; approve the
single synthetic smoke and secure dedicated profile provisioning. No key or
restoration-readiness reply is needed until the corresponding setup stage is ready.

After this review, a future repair candidate needs fresh three-role installation,
new maintenance identity/authorization, full driver rehearsal and an independently
budgeted repair-pilot diagnostic. Do not rebind 57b6d732, reopen a closed window, or
take this smoke as approval to stop Camera1. All recording/clock/deadline/manual
restore and single-owner maintenance safeguards still apply then.
