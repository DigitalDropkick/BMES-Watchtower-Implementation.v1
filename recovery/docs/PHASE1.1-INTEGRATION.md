# Phase 1.1 integration and minimal live pilot

Historical design/baseline. Phase 2 scoped access, disabled deployment and session
authorization results are in [PHASE2-HANDOFF.md](PHASE2-HANDOFF.md).

Owner: Rook. Date: 2026-09-27. Status: **implemented locally; PROPOSED and inactive**.
This is a future operator runbook, not authorization to run a live pilot. No live agent,
notification, repair, service restart, permission/access change or deployment was run.
Existing disabled installations remain at the prior release. No push or publication.

## What was verified read-only

| Item | Observation in this phase |
| --- | --- |
| Sentry OpenClaw | Package `2026.9.3`, `/home/bmess-ii/.npm-global/lib/node_modules/openclaw`; fixed `/usr/bin/node` executable exists |
| Gateway | Existing loopback `18789`, token authentication; credential value never exported |
| Agent identity | Configuration has no explicit `agents.list`; actual default ID must be read from the authenticated roster during approved preflight, not guessed |
| Dispatcher identity | Existing Watchtower services run as `ddk-watchtower`, home `/opt/ddk-watchtower`; this is the proposed recovery runtime account |
| Runtime SSH | `sudo -n -u ddk-watchtower ssh -T -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=yes ddropkick@100.122.49.102 true` fails **host-key verification** (255), before authentication. Earlier audit reported public-key denial from a different attempted context; this test does not establish whether authentication would pass |
| Receiver | `/opt/ddk-watchtower/data/watchtower.db`: Sentry `DEPLOYED`, guard `no_report`, zero current report rows; read-only SQLite, no cursors/acks changed |
| Receiver/guard source | Hashes still match old originals from AUDIT.md; prepared evidence fix remains unapplied |
| Reporter discovery | No recording reporter found by filename in Sentry `clawd`/`.openclaw/workspace` Python sources or reporter/field/watchtower system-unit names. This is a bounded search, not proof that no reporter exists elsewhere |
| Staff behavior | Playbook and sale script hashes unchanged; exact `sale off` absent, `sale over` present |
| Services | Recorder PID 1541, start 2026-09-22 15:20:11 EDT unchanged. Motion listener inactive at the initial phase 1.1 check. Tamper/proxy and four Watchtower service PIDs/start times match earlier audit. No cause inferred for the listener state and no repair attempted |

Process state is not recording proof. No camera API, footage, playback, live agent,
Telegram or other client system was contacted. No raw production source was copied.

## Chosen adapter and safety boundary

The installed package's `docs/cli/agent.md`, protocol schema, GatewayClient types,
`agent-via-gateway`, builtin harness and effective-tool inventory implementations were
inspected. Reference documentation: [Gateway protocol](https://docs.openclaw.ai/gateway/protocol)
and [agent loop](https://docs.openclaw.ai/agent-loop). Local installed source governs
the version pin; current website documentation alone is not a compatibility guarantee.

`agent` CLI goes through Gateway; `--local`/`agent exec` are embedded paths and are
not used. `chatCompletions` being enabled does not establish tool semantics or this
contract. The implementation uses the installed public
`dist/plugin-sdk/gateway-runtime.js` export `GatewayClient.request('agent', ...)`:

- SSH authenticates Watchtower to the fixed Sentry login with strict host trust.
  A fixed proposed relay command switches to `bmess-ii`; no caller shell is accepted.
  Gateway authentication uses the existing protected Sentry config in memory only.
  Device identity/pairing creation is disabled (`sharedStateMode: read-only`, no device
  identity); an auth denial blocks the pilot, it never triggers pairing or fallback.
- Coordinator incident/job/run/session IDs, policy digest, immutable expiry and a
  sanitized receiver snapshot (typed camera flags, storage/agent checks, digest/time;
  no names, paths or raw payload) are bound together. Relay reserves in separate SQLite
  before invoking. Gateway acceptance is saved separately from model completion,
  notification delivery and human ownership. Duplicate jobs return saved receipts;
  uncertain prior runs fence further relay work until operator review.
- One diagnostic in flight at a time, 60 seconds proposed, at most 90 allowed, capped
  by the incident deadline. Child process time, input and output are bounded. There
  are no automatic diagnostic retries or local/HTTP fallback. The deterministic
  watchdog continues in another process. Killing SSH is not proof of remote abort;
  the agent deadline bounds the request, and unknown outcomes require review.
- A dedicated pre-existing `agent:AGENT_ID:bmes-recovery-diagnostics` session is pinned
  by its real session UUID. `tools.effective` must return the selected agent, no tools,
  and no unresolved notices. The session is never a staff/main session.
- The first pilot uses `modelRun: true`, `promptMode: none`, `deliver: false`,
  `disableMessageTool: true`, `sessionEffects: internal`. Inspected builtin source
  maps raw-model turns to disabled tools/context. This prevents existing credential-
  bearing workspace instructions entering the prompt. It invokes the existing agent's
  Gateway identity/model for **snapshot analysis**, not autonomous on-host probing.
  Tool-assisted investigation remains explicitly outside the initial adapter's scope.
- A valid result has schema version, exact correlation IDs, one of four diagnostic
  classifications, an optional fixed `restart_recorder` proposal, and the exact supplied
  evidence digest/time reference. It has no free-form prose, paths, secrets, commands,
  permissions, deadline updates or recovery-verification field. Only validated results
  cross SSH or enter either recovery ledger.
- The model proposal cannot authorize a repair. Fixed coordinator policy, current
  deployment/fault evidence, budget, cooldown, pause checks and worker allowlist still
  govern. Only the separate independent verifier can resolve an incident.

Unverified: actual SDK import/auth under the scoped relay, required device scopes,
Gateway receipt/final result behavior for this installed configuration, default agent
ID and builtin harness selection, isolated session setup and inventory response,
server enforcement of raw-model/no-bootstrap/no-tools flags, timeout/remote cleanup,
and actual recording evidence. Synthetic tests exercise an SDK seam, not the live
SDK/gateway. Any incompatible shape fails closed; do not loosen checks during a pilot.

## Concrete access integration — approval required, not applied

Use `ddk-watchtower` on Watchtower, not the Acer SSH login or an assumed `astro`
runtime. It already owns the source database; keep the original database read-only
in the recovery adapter. Stage a new release under the proposed layout:

```
Watchtower: /opt/ddk-watchtower/bmes-recovery/current
            /opt/ddk-watchtower/bmes-recovery/config.json
            /opt/ddk-watchtower/bmes-recovery/state
Sentry:    /home/bmess-ii/bmes-recovery-diagnostic/recovery/diagnostic_worker.py
           /home/bmess-ii/bmes-recovery-diagnostic/config.json
           /home/bmess-ii/bmes-recovery-diagnostic/state
```

These directories have **not** been installed. The existing disabled releases under
the `astro` and `ddropkick` homes must remain intact. Their configuration is not a
live pilot configuration.

Required changes, in order, by an authorized operator:

1. Verify Sentry's SSH host-key fingerprint through an independent trusted local
   channel, then approve a scoped known-hosts entry for `ddk-watchtower`. Do not use
   `StrictHostKeyChecking=no`, trust an unauthenticated scan alone, or copy private keys.
2. After host trust succeeds, test the same harmless runtime `ssh ... true`. If key
   authentication fails, approve a dedicated diagnostic-only key/authorized-key rule
   for that runtime. Restrict the remote key to the exact relay command, disable PTY,
   agent/X11/port forwarding, and constrain source address as appropriate. Existing
   general operator access remains unchanged. Actual key issuance is outside this phase.
3. Approve exactly this `ddropkick` to `bmess-ii` command; no shell, wildcard, recorder
   control or generic Python execution permission:

   ```text
   sudo -n -u bmess-ii /usr/bin/python3 -B /home/bmess-ii/bmes-recovery-diagnostic/recovery/diagnostic_worker.py --config /home/bmess-ii/bmes-recovery-diagnostic/config.json --state /home/bmess-ii/bmes-recovery-diagnostic/state
   ```

   Prevent the SSH caller from writing relay code/config or replacing their parent
   directories. Only the relay account needs its new state directory writable.
   Review the exact sudoers/forced-command rule on host before granting it. Do not
   grant the dispatcher access to OpenClaw credential files or general `bmess-ii` sudo.
4. Confirm `/usr/bin/node`, the version-pinned SDK, and the selected builtin harness.
   Review the existing session API's inherited deny policy and provision only the new
   diagnostic session with a deny-all tool policy and no delivery. Session-policy
   creation is a separate permission change; no `sessions.patch` is called by this
   adapter. Capture its agent ID and session UUID locally in the new protected config.
   Never change the staff agent's global tools or main-session behavior. If the
   installed session interface cannot isolate the policy, stop this part of the pilot.

## Reporter/receiver compatibility — approval required, not applied

The live receiver's inspected schema constants include `system_id`, `observed_at`
and `recording_fresh`; no deployment/inventory/post-measurement timestamp constants
were found. That alone does not prove whether unknown payload fields are preserved.
Before applying the prepared fix, rehearse round-trip ingestion against a disposable
copy of the schema with synthetic payloads; verify that `payload_json`, `observed_at`
and `received_at` preserve the full contract. No production database copy is needed.

Required report contract for this package:

| Report section | Required contract |
| --- | --- |
| Identity | `system_id=sentry-ser5`, owner-confirmed `deployment_id`, approved `inventory_version` |
| Receiver | Valid observed/received UTC times, freshness bound, monotonic measurement relationship; source remains DEPLOYED |
| Agent | Strict booleans for process and HTTP state; these alone never prove recording |
| Storage | Approved mount/disk baseline, `mount_verified`, `baseline_confirmed`, measured free space; no automatic storage changes |
| Cameras | Exact approved slot/Agent-ID inventory including decision on camera 4; active/recording-enabled/fresh/growing strict booleans |
| Useful work | Per-camera `growth_observed_at`, `playback_verified`, `playback_checked_at`, `completed_clip_at`; actual new byte growth and successful playback of a recent completed clip |

The reporter owner/path/scheduler is still unlocated in the bounded audit. Locate and
review it before choosing modification versus a new read-only reporter. Never derive
growth/playback booleans from service status. Keep footage and credentials on Sentry;
only measured nonsecret evidence crosses the existing authenticated report channel.
Receiver, field guard and readiness must agree with the strict evaluator in
`bridge/vendor/blue_field_evidence.py`; legacy green status must not count as proof.
Applying the previously prepared evidence fix would pause existing services and needs
its own maintenance authorization. No such step is hidden in this pilot.

## Minimal diagnostic pilot — one invocation, repairs disabled

Prerequisites above must be independently completed and approved. This pilot has no
notification step and no repair permission. Do not assert approval booleans from tests.

1. **Fresh real baseline:** with staff aware of the observation window, obtain new
   growth and playback observations for every approved camera and a current disk
   baseline. Independently inspect the real recording locally. Receive the bound
   report on Watchtower. `pilot-diagnose` refuses missing, stale, unhealthy, unbound,
   or inconsistent baseline evidence; it requires measurements within the last minute.
2. **New configs only:** coordinator `mode: pilot`, `pilot_kind: diagnostic`,
   `policy_status: APPROVED`, real deployment/agent ID, approved OS operators,
   `diagnostics_enabled: true`, `repairs_paused: true`, `allowed_actions: []`,
   `repairable_faults: []`, `default_action: null`, `critical_faults: []`, empty
   notification routes, existing source DB and approved evidence-policy path.
   Approvals: `policy`, `recording_inventory`, `adapter_contract`,
   `scoped_runtime_access`, `independent_evidence`, `diagnostic_contract` all true
   only after review. Relay uses the same deployment and policy digest, approved
   agent/session UUID, `approval` and `tool_free_session_approved`, version-pinned
   paths. Keep the repair worker disabled and both repair allowlists empty.
3. **Validate while disabled:** keep new release/state `DISABLED` markers during
   validation. Use the actual runtime account and proposed paths:

   ```bash
   sudo -n -u ddk-watchtower sh -c 'cd /opt/ddk-watchtower/bmes-recovery/current && python3 -B -m recovery.cli --config /opt/ddk-watchtower/bmes-recovery/config.json --state /opt/ddk-watchtower/bmes-recovery/state validate'
   sudo -n -u ddk-watchtower sh -c 'cd /opt/ddk-watchtower/bmes-recovery/current && python3 -B -m recovery.cli --state /opt/ddk-watchtower/bmes-recovery/state pause-repairs'
   ```

   These are local operator commands on Watchtower, not permissions for the remote
   forced-command key. Obtain the controller digest with `Policy.load(...).digest`
   locally; never display config/credential files. Review the separate relay config.
4. **Enable only the new diagnostic/coordinator directories:** after explicit pilot
   approval, rename their release/state `DISABLED` markers to `DISABLED.pilot-approved`
   with destination-exists guards. Leave the old disabled installations and the repair
   worker alone. Do not install/start any timers for this single-job pilot.
5. **One actual runtime invocation**, on Watchtower:

   ```bash
   sudo -n -u ddk-watchtower sh -c 'cd /opt/ddk-watchtower/bmes-recovery/current && python3 -B -m recovery.cli --config /opt/ddk-watchtower/bmes-recovery/config.json --state /opt/ddk-watchtower/bmes-recovery/state pilot-diagnose'
   sudo -n -u ddk-watchtower sh -c 'cd /opt/ddk-watchtower/bmes-recovery/current && python3 -B -m recovery.cli --config /opt/ddk-watchtower/bmes-recovery/config.json --state /opt/ddk-watchtower/bmes-recovery/state status'
   ```

   This creates only one dedicated local recovery pilot incident; reissuing it in
   that policy/state does not create a second invocation. The CLI's role exit alone
   is not independent recording proof. `status` includes the `diagnostics` table's run/session ID, `accepted`,
   sanitized `snapshot` and structured `result`, plus `diagnostic_completed` audit
   validity. Do not dump job/notification lease tokens or raw gateway transcripts.
6. **Independent comparison:** obtain another real recording report after the pilot
   incident creation time. Run `verify` with the same command prefix/config/state
   above, then `status`. Compare the diagnostic's cited pre-run digest to the original
   baseline and the independently verified new report. A `resolved` incident must
   have `independently_verified` audit evidence. Any model assertion alone is a fail.
   If pending, obtain fresh real evidence and repeat `verify` before the fixed
   deadline; never change deadlines or manufacture recordings. Run `sweep` if the
   gateway stalls; it is safe in a separate terminal under the same runtime.
7. **Disable again immediately:** follow rollback below. Record real observation
   times, IDs, result classification, independent evidence digest and whether all
   pilot gates passed. Do not enable repairs from this result.

## Pause, full disable and exact rollback

`pause-repairs` is a durable local control available even with an unreadable config.
It blocks new mutating actions while other roles operate. Also place `PAUSE_REPAIRS`
in the separate repair worker state if it is ever enabled in a future repair pilot.
Changing the config to resume would change its policy digest; instead only a reviewed
operator may remove a pause marker when the existing approved config already permits
repairs. This phase has no resume command or approval to do that.

Rollback for the **future new pilot layout**, on each named host using approved local
operator access (do not run against the prior disabled directories):

```bash
# Watchtower: fences all coordinator activity, preserves ledger and pause marker.
sudo -n -u ddk-watchtower sh -c 'cd /opt/ddk-watchtower/bmes-recovery/current && python3 -B -m recovery.cli --state /opt/ddk-watchtower/bmes-recovery/state disable'
# Sentry: fences the diagnostic relay before any later request.
sudo -n -u bmess-ii python3 -c 'from pathlib import Path; p=Path("/home/bmess-ii/bmes-recovery-diagnostic/state"); p.mkdir(mode=0o700,parents=True,exist_ok=True); (p/"DISABLED").touch(mode=0o600)'
```

Preserve new ledgers, source archives and configs; re-establish each new release's
`DISABLED` marker too. No timers are installed by this pilot. If separately installed
later, stop only new recovery timers after disabling. Do not stop the gateway or
recorder to cancel a diagnostic. Await its bounded timeout, inspect the correlated
run through authorized local read-only access, and record any uncertain outcome.
Any new runtime SSH/sudo grant needs a separately approved targeted revocation plan;
do not alter pre-existing operator access. Never restore an old Watchtower database,
reset budgets, or invoke a staff command as rollback.

Local phase 1.1 rollback: keep this branch and the prior commit `134abfa`. The release
on both hosts is still the historical `4919c27` implementation. No production rollback
is needed now; use the prior archive to inspect prior behavior, and retain current
local commits rather than resetting unrelated work.

## Business decisions kept inactive

`critical_faults` defaults to empty; timing, budgets, inventory and recipients remain
proposals. `config/proposed-business-decisions.json` records the inactive proposed
`sale off` → `sale over` meaning: recording continues, motion paging remains off while
packing, arm only on `away`. No runtime reads that file. Existing `home`, `away`,
`sale` and interpreted `sale over` behavior is preserved. The missing exact `sale off`
alias requires owner confirmation and a separate command-path change/test. It must
never be mapped to the legacy sale script's stop operation, which can restart DVR.
