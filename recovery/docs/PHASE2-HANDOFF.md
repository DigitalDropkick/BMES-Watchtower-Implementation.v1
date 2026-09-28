# Phase 2 handoff — 2026-09-27 — Vega

Historical result. The successful authorized Phase 2.1 continuation is documented in
[PHASE2-CONNECTION-RESULT.md](PHASE2-CONNECTION-RESULT.md).

**Model CONNECTION TEST: FAIL / BLOCKED before invocation.** The installed Watchtower
runtime authenticated to the installed Sentry relay in **1.942 seconds (PASS)**.
The installed SDK authenticated to the live Gateway. Required isolated session
creation failed with **`FORBIDDEN: missing scope: operator.admin`**. Zero model
invocations; all new components remain **DISABLED**.

Implemented and installed does not mean fully configured or proven end to end: the
restricted session still needs provisioning and verification before the one model test.
The design reuses Sentry's existing model/provider configuration in a separate session;
no new model API key was created or copied. The new key is restricted SSH access only.
The model analyzes supplied evidence and advises. Fixed policy authorizes any later
repair; a separate deterministic worker executes its allowlisted operation. Independent
recording evidence, not the model's success claim, determines recovery. Diagnostics
have no repair tools, and ordinary onboard conversations remain separate.

## Verified result

| Check | Observation |
| --- | --- |
| Dispatcher | Watchtower `ddk-watchtower`, UID 999; actual runtime SSH authenticated |
| Relay | Sentry SSH login `ddropkick`; fixed relay runs as `bmess-ii`, UID 1000 |
| Gateway | Installed SDK and authenticated server `2026.9.3`; roster agent `main` |
| Session/model | No session created or patched; no `agent` request; UUID/harness/tools/no-delivery gates unverified |
| Access | Dedicated key generated on Watchtower, scoped known-hosts, one source-restricted forced-command public-key grant on Sentry |
| Permissions | Exact Phase 1.1 relay command uses pre-existing sudo; no sudoers, pairing, credentials or Gateway scopes changed |
| Deployment | Source revision `d5b84d43bc1f699aeae10e7238123771d311f839`; 33 coordinator / 6 relay source hashes verified |
| Disabled | Configs/markers disabled; repairs paused; actions/routes empty; no timers or invocation/incident ledger |

Production source/config hashes and historical release hashes match baseline.
Recorder PID 1541 and September 22 start time, tamper/proxy and inspected Watchtower
service PIDs/start times are unchanged. **Exception:** Sentry alert listener
`bmess-alert-listener.service` changed from active PID 1452186 to inactive; journal
records a completed stop at **17:04:04 EDT**. This task issued no stop/restart;
initiating actor remains unverified. No automatic correction was made. Process state
is not recording proof.

The rejected session request used the fixed diagnostic subagent key and reviewed
`operator.read`/`operator.write` scopes. It was repeated only to capture the exact
error with the same idempotency key; both creation requests were rejected. A targeted
session list returned none. There was no model retry or permission fallback. Addam's
briefing of the onboard model does not establish Gateway authorization or isolation.

## Changes and provenance

Worktree `/home/astro/Projects/bmes-recovery-20260927`, branch
`pilot/sentry-phase2-20260927`. Original `/home/astro/Projects/bmes-controls` remains
at `9103560`, preserving existing work. Local commits, not pushed:

- `981e42f112e63d1360588fd47d316e784f35fcd2`: separate synthetic connection CLI,
  durable single-invocation reservation, disabled relay handshake, protected installer,
  staged evidence compatibility and tests.
- `d5b84d43bc1f699aeae10e7238123771d311f839`: exclude staged evidence and test fixtures
  from packages. **This is the installed source revision.** Later documentation
  commits do not change the installed release.

[PHASE2-CHANGED-FILES.txt](PHASE2-CHANGED-FILES.txt) inventories every Phase 2 source
and documentation change. [PHASE2-RESULTS.json](PHASE2-RESULTS.json) contains checksums
and results; [PHASE2-CHECKPOINT.md](PHASE2-CHECKPOINT.md) is the resume document.

| Host | New paths / changed files |
| --- | --- |
| Watchtower | `/opt/ddk-watchtower/bmes-recovery/current/`; sibling `config.json`, `connection-test.json`, `state/`, `connection-test-state/`, `ssh/known_hosts`, `ssh/id_ed25519_connection` and `.pub` |
| Sentry | `/home/bmess-ii/bmes-recovery-diagnostic/`, including `config.json`, `RELEASE.json`, `DISABLED`, source and `state/` |
| Sentry access | One appended line in `/home/ddropkick/.ssh/authorized_keys`, comment `bmes-phase2-connection-20260927`; existing lines preserved |
| Source archives | Watchtower `/home/astro/bmes-phase2-coordinator-d5b84d43bc1f.tar.gz`; Sentry `/home/ddropkick/bmes-phase2-diagnostic-d5b84d43bc1f.tar.gz` |

New code/config is root-owned, runtime group, directories 0750/files 0640; state
directories are runtime-owned 0700. Watchtower's dedicated private key is runtime-owned
0600 and never left that host. The Sentry public-key rule fixes the Watchtower source,
uses `restrict` and the exact relay command; it allows no caller-selected command.
The caller cannot directly write relay code/config or replace their protected parents.
Existing operator sudo authority was not created by this task.

Local archives in `.local/releases/phase2/`:

- `bmes-recovery-coordinator-d5b84d43bc1f.tar.gz`, SHA256
  `a1cd2fd45c4b9060781795b0b4d08a01e6b24c08294c23661afad68e3f0d9f75`.
- `bmes-recovery-diagnostic-d5b84d43bc1f.tar.gz`, SHA256
  `60a06cff3b0343f97964faef221029e2e223db786ba90c80e69fb26dc6197b3a`.

Earlier `981e42f` local package attempts were not deployed; use the `d5b84d4` archives.
No repair-worker release was installed this phase. No Git push, notification,
production incident write, camera/storage/staff-command change or repair occurred.

## Tests and limits

Executed and inspected: **118 Python tests, 9 Gateway adapter tests, 27 application
tests**, Python compilation, Git whitespace checks, two disabled installation
rehearsals, and staged receiver patch application/byte comparison. Existing failure
coverage includes duplicate incidents, unavailable/hung agents, unsuccessful/false
success repairs, fixed deadlines, late results, cancellation, notification failure,
crashes/restarts and independent watchdog escalation. New tests verify one durable
invocation budget, no retry after uncertainty, cancellation/late-result fencing,
disabled zero-dispatch behavior and separation from real recording evidence.

Live checks prove SSH relay identity/protocol, SDK authentication/roster and explicit
scope rejection. Disabled `run` created no reservation or incident ledger. The explicit
`handshake` only contacts the static relay and reports zero model requests. Tests
with mocked Gateway/repairs cannot prove real model completion or recording recovery.
Routine diagnostics do not require Addam's acknowledgment; acknowledgment belongs to
an escalated incident requiring intervention, as exercised in isolated tests.

## Evidence integration — staged only

Recorder cwd `/home/bmess-ii/agentdvr`; media video/audio directories exist below
`Media/WebServerRoot/Media/`. Legacy scripts refer to absent `/opt/AgentDVR`. No
reporter was located in the bounded source/unit search; this does not prove none
exists elsewhere. No footage was opened or decoded.

`recovery/staged/reporter_contract.py` exports only validated nonsecret measured
fields; it does not collect or invent growth/playback proof. The staged receiver
patch reuses the reviewed fix. Source-derived isolated handlers and synthetic HMAC
round trips show current JSON storage preserves the expanded fields: **no database
schema change needed**. Tests verify authentication and strict handling of false
legacy health, older/replayed reports, future times and malformed inputs. Staged
files/fixtures are excluded from deployed archives; production evidence code is unchanged.

Still unverified: collector/scheduler, approved camera slots (including camera 4),
deployment/storage baseline, real byte growth/completed-clip playback and authenticated
report arrival. Evidence deployment requires separate maintenance authorization.

## Only remaining gates and next steps

1. **Isolated session:** authorized operator provisions it, or separately authorizes
   narrowly bounded one-time provisioning access for required `operator.admin` scope.
   Do not permanently broaden dispatcher privileges. Verify actual UUID/agent, selected
   harness, empty effective tools/deny-all policy, no workspace bootstrap and no external
   delivery. Failure to establish any property keeps the model step blocked.
2. **Finish synthetic connection test:** refresh metadata, bind protected configs to
   the verified session and matching policy digest, then use only the separate
   `connection_test` path. Phase 2's one permitted invocation remains unused. Require
   correlated acceptance and schema-valid result before the original 60-second deadline;
   preserve unknown outcomes without retry. Re-disable both sides and verify parity.
   Repairs/routes remain empty and `pilot-diagnose` real-evidence checks stay intact.
3. **Real-evidence diagnostic pilot:** identify/review collector; confirm deployment,
   inventory and storage; implement actual growth/playback measurements; authorize
   evidence maintenance separately; obtain fresh independent proof and authenticated
   arrival. Then use `pilot-diagnose`, with tools, repairs and notifications disabled.
4. **Before repair activation:** approve exact repair/window, deadlines, attempts and
   recipients. Existing sole proposal is restarting `agentdvr.service`; it can interrupt
   recording and is not authorized here. Inactive PROPOSED policy: one action/incident,
   one action/system/hour, fixed 15-minute incident deadline, acknowledgment due five
   minutes after escalation, three notification attempts. Routes are empty; retries
   cannot reset the incident deadline. These decisions do not block a synthetic test.

Confirm whether the observed alert-listener stop was intentional before a later
operational change. Exact disable/rollback and underway-incident behavior:
[PHASE2-ROLLBACK.md](PHASE2-ROLLBACK.md). Redacted copy:
`/home/astro/Desktop/Sentry-Recovery-Redacted-2026-09-27/Phase-2/`.
