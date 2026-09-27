# Phase 2 controlled connection pilot

Owner: Vega. Authorization: `/home/astro/Desktop/phase2.md`, 2026-09-27.
Starting release: `6ff8d53`; worktree clean before this phase.

## Scope and safety ledger

- Watchtower and Sentry only. Scoped runtime host trust, diagnostic-only SSH access,
  exact relay permission, protected new deployment paths, and one isolated session
  are authorized after the documented ownership and interface checks.
- At most one live model invocation, only after all safety properties are established.
  A timeout or uncertain invocation is never automatically retried.
- No repairs, production service restarts, camera/storage/network changes, staff
  command changes, Telegram or other notifications, production incident writes,
  other client systems, pushes, or publishing.
- Repair worker stays disabled, action allowlists and notification routes empty,
  repairs paused, and automatic timers uninstalled.
- Synthetic connection state is separate from production monitoring and real-evidence
  pilot state. The existing `pilot-diagnose` baseline gate must remain intact.
- Recording evidence discovery and local compatibility work continue independently;
  reporter/receiver changes are staged only.

## Progress

- Read Phase 2 authorization, current integration runbook, checkpoint, and relay code.
- Confirmed operator SSH identities on both hosts and existing noninteractive sudo.
- Live model invocation count: **0**.
- Captured service/source/ownership baselines; previous disabled release hashes match.
- Actual installed SDK authenticated to Gateway 2026.9.3; roster identifies `main`.
  The original ordinary session key cannot accept inherited deny-all policy: installed
  `sessions-patch-DHzI2Fqw.mjs:123` restricts it to subagent/acp keys. A dedicated
  subagent-key creation request with read-only permissions and no initial message
  returned `FORBIDDEN: missing scope: operator.admin`. A subsequent metadata read confirms no diagnostic session
  exists. Do not invoke the model or expand Gateway permissions to bypass this gate.
- Verified Sentry ED25519 fingerprint through trusted operator SSH, then installed
  only `/opt/ddk-watchtower/bmes-recovery/ssh/known_hosts` with that key. New parent
  directories are root-owned, mode 0750, runtime group; known-hosts mode 0640.
- Runtime `ddk-watchtower` now verifies Sentry's host identity, but existing key
  authentication returns `Permission denied (publickey)`. A dedicated forced-command
  key is therefore required within the Phase 2 authorization.
- Dedicated ED25519 diagnostic key generated only on Watchtower. Private material
  never left that host. No Sentry authorized-key rule has been added yet.
- Local distinct connection-test contract, one-shot durable reservation, disabled
  relay handshake, protected staging installer, and tests implemented. Receiver
  round-trip tests confirm no schema change is needed; the prior receiver patch and
  a transport-free reporter contract adapter are staged without deployment.
- Bounded reporter search found no candidate in the inspected Sentry script/unit
  roots. Legacy scripts refer to absent `/opt/AgentDVR`; the real process working
  directory is `/home/bmess-ii/agentdvr`. No video was opened or decoded.
- Next: finish disabled staging and authenticated relay handshake; independently
  complete evidence discovery/compatibility work. No session/UUID/harness safety
  claim and no model invocation are authorized while the Gateway gate remains unmet.

Update this file after every material remote change and before the live invocation.
