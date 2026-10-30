# Argus normal evidence integration — prepared, disabled

This is a **source-only installation/activation package**, not an installed production route. The closed isolated observation trial grants no authority to enable this route, provision reporting credentials, change Tailscale policy or send notifications. No source in this package controls a camera, launches a diagnostic/model, dispatches a repair, creates a human confirmation or changes operational state.

## Confirmed current path and missing boundaries

The retained October 30 Watchtower audit found Argus actually `DEPLOYED`, changed at `2026-09-22T19:54:17.271969+00:00`, with no setup cycle, zero normal reports and no Argus entry in normal evidence policy. The installed normal receiver/guard extension selects Sentry only. The original transport also hardcodes Sentry's account, paths, forced command, system header and four-slot contract; reusing it unchanged is unsafe.

The actual installed topology classifier treats a deployed Argus `unknown`, `no_report` or `report_stale` field state as **deployment observability degradation**; `field_degraded` becomes **deployment application degradation**; restored healthy field evidence permits the ordinary healthy/recovery transition. Unrelated deployed-system network faults remain independently visible. **Enabling this package can trigger existing production notification delivery.** It is not covered by Sentry's old SETUP-only notification argument and is not notification-free. No owner-only filter or suppression patch is included.

| Boundary | Prepared implementation | Remaining actual check |
| --- | --- | --- |
| Source-device identity | `boot_source_witness.py` and `boot_inventory_capture.py`; exact passive device/view identities, explicit physical-source-address byte scope | Authentic startup capture, fixed host/storage/source binding and durable sender sequence remain uninstalled. A shared source's bytes are not independent packet proof for each view. |
| Boot cohort | One unified state for passive roster and recording reports; exact five-minute gate, retained configured-but-unwitnessed slots, frozen roster until verified next boot | Current late boot cannot obtain a retroactive baseline. A future normally occurring or separately approved boot is needed. |
| Normal authenticated intake | Existing raw-body HMAC verification, then tiny Argus-only handler dispatch before legacy JSON/timestamp parsing | New scoped secret/grant and real arrival remain unperformed. |
| Durable atomicity | Five additive Argus tables; accepted raw wrapper, classification, state, prior boots and normal report/current rows commit together | Migration, host backup and actual-account imports require separate installation approval. |
| Guard | Strict read-time expiry, disabled/rejected/new-boot confidence withdrawal, exact actual DEPLOYED binding; no checklist/human writes | Current normal monitoring import/service wiring needs a fresh off-path rehearsal and approved refresh. |
| Reporting | New fixed Argus-only SSH/HMAC sender and loopback relay; disabled before stdin/key/network; finite stdin, child output and total execution | The owner added the exact Argus TCP/22 grant; the parent verified a successful bounded connection at 20:12:08 UTC (about 0.199 seconds). Preserve that grant. Authenticated reporting remains unperformed. |
| Delivery | Existing topology classifier/notifier retained unchanged | Owner must approve actual delivery impact and confirm the existing recipient policy before enabling. |
| Repairs/diagnosis | None in this package | Separate future scope; no Sentry Camera1 action is carried over. |

## Exact contract and acceptance behavior

The normal wrapper has exactly `system_id`, `contract`, `kind`, `observed_at`, `recorder_instance_sha256`, and `evidence`. System is `argus-ser5`, contract `argus-normal-evidence-v1`, and kind is `boot_roster` or `recording`. It contains only the existing opaque measurement/roster contracts, never camera URLs, footage or credentials. The outer ISO timestamp is the canonical legacy representation of the unchanged numeric `evidence.observed_at`. The original numeric observation and actual receiver time are retained as `observed_epoch` and `received_epoch`; strict freshness/future checks use these original numeric values. Distinct sub-microsecond values are not clamped into validity merely because their ISO representations coincide.

`boot_roster` uses the reviewed passive witness contract. An incomplete or late roster cannot grant a following recording report permission to seed the cohort. Recording reports alone cannot create the passive boot baseline. Both kinds share a durable sequence and gate, and replay/restart cannot renew the original qualification deadline. An exact different view/device set never silently shrinks the frozen baseline. A new authenticated boot archives the old state and withdraws confidence until the new boot qualifies.

The field guard reports healthy only for a fresh, exact frozen cohort with independently measured growth, playable sampled video, current recording flags, acceptable storage and verified continuous policy. Missing media, uncertain policy, bad diagnostics, invalid/rejected evidence, an absent baseline or a missing view remains unknown. A confirmed application-level recording stop requires an established roster, a measured interval of at least 30 seconds, measured zero bytes, `recording_now=false`, continuous policy and verified mount. Unknown measurement is not a confirmed camera outage. Samples remain sampled evidence, not proof of a fault-free timeline or repair.

The receiver's Argus transaction begins only after existing HMAC verification. Active malformed JSON, duplicate JSON keys, replay, wrong host/storage/inventory/source, changed operational state/time, changed recorder instance within the same boot and changed durable policy all reject and withdraw prior confidence without replacing the baseline. Unauthenticated requests cannot poison valid evidence. Disabled installation before any normal history leaves the legacy Argus path intact; once normal history exists, disabling or removing its policy cannot recover a cached healthy verdict through legacy fallback.

## Prepared files and integration points

- `recovery/staged/argus_normal_guard.py`: migration, authenticated atomic intake, frozen roster state, deterministic guard.
- `recovery/staged/argus-normal-receiver.patch`: Argus dispatch immediately after installed HMAC verification. Existing Sentry handling remains unchanged.
- `recovery/staged/argus-normal-field-guard.patch`: use Argus's strict result when active or when retained normal state must lose confidence; preserve other systems.
- `recovery/argus_normal_transport.py`: fixed report-only sender/relay, no collector loop or retries.
- `recovery/config/argus-normal-evidence-disabled.json` and `argus-normal-transport-disabled.json`: inactive templates, incomplete bindings deliberate.
- Focused receiver/guard/transport tests and source-derived fixtures. Earlier boot/witness commits are required dependencies.

The receiver patch was prepared against SHA256 `b5cd42931391f53c82e93ee0198932148d9043a302d09cd54f39df44dce336bb`; guard against `83aa4f9f3a21c5efdb34f445ed7e34ecb8b8f1245691824feb0b66fa22336159`. The retained installed topology source is `3adc313b036135f61a11453ec765efba486398e5c1fa75874d96886059585a26`; its existing source-derived classifier fixture matches the installed function's AST. These are historical audit anchors: **re-read actual hashes before installation and stop for unexpected drift**.

## Minimal next installation scope — not yet authorized

Read-only preparation at approximately 20:16 UTC confirmed the actual receiver,
scheduled monitor and bridge all use `ddk-watchtower`. The receiver and monitor's
current declared PYTHONPATH is
`/opt/ddk-watchtower/repair-candidates/4559a13fb59a05196a85a51da77db4a2acb99cc1`;
the bridge adds `/opt/ddk-watchtower/app` and works from
`/opt/bmes-controls-bridge/current`. Running receiver/bridge environments matched
their declared paths. The scheduled monitor was idle and was not started.

Under the actual `ddk-watchtower` account, all eight present shared-path files
compared byte-for-byte with the candidate: `recovery/__init__.py`,
`staged/sentry_normal_guard.py`, `normal_evidence.py`, `maintenance.py`,
`observation_window.py`, `evidence_ingest.py`, `recording_evidence.py`, and
`bridge/vendor/blue_field_evidence.py`. The three namespace-package `__init__.py`
files absent in the repository were also absent remotely; they were not invented.
This is a read-only source/wiring comparison, not a new-package import check or
permission to change the service environments. The exact installed hashes remain
in the private comparison evidence and must be rechecked before replacement.

1. Re-read actual Argus identity, recording configuration, host boot/recorder instance, storage, passive mapping, Watchtower operational state/time and app/policy/service hashes. Preserve every old pilot, Sentry root and allowance. Do not invent a setup cycle or current-boot startup evidence.
2. Build one immutable candidate archive from the reviewed commit's tracked `recovery/` and `bridge/` source. Retain its SHA256 and source manifest. Stage immutable Argus code under root-owned `/opt/bmes-argus-observation/candidates/<commit>/` and Watchtower code under `/opt/ddk-watchtower/argus-normal-observation/`. Keep Argus root-executed state/config/control under `/var/lib/bmes-argus-observation/`, outside its writable home; only the reporting-account credentials/data remain under `/home/bmesecurity/argus-normal-observation/`. Start all controls disabled. Do not copy private `.local` evidence or credentials.
3. Discover the actual current `PYTHONPATH` and installed recovery package. An isolated candidate can supply the combined package only after the modules used by existing Sentry receiver/guard paths compare byte-for-byte with their live counterparts and actual-account import/fixture checks pass. Do not modify the old candidate directories or silently replace a different Sentry implementation. If those checks fail, stop that wiring portion and prepare an explicit loader/package correction. The production bridge is not changed by this proposal; no dynamic roster is projected into its old four-slot human checklist.
4. Back up only the receiver, guard, full current policy and applicable drop-ins to a new root-only Watchtower rollback directory. Use SQLite backup API for a consistent retained audit copy; never restore it over later reports/human work. Record original and installed hashes.
5. With the normal route still disabled, run the additive migration with the actual `ddk-watchtower` account: import `argus_normal_guard.initialize`, invoke it in an explicit transaction on the approved database and commit. It creates only `argus_normal_state`, `argus_normal_reports`, `argus_normal_audit`, `argus_normal_closures`, and `argus_normal_history`. No existing row or table is rewritten. Apply only the two exact patches after `patch --dry-run --fuzz=0` succeeds. Add only `argus_normal_recording` to policy; preserve `normal_recording`, system mappings and all other keys.
6. Test imports as `ddk-watchtower` before replacing live files. Discover current drop-in values; preserve unrelated environment. An approved brief `ddk-watchtower-field-receiver.service` refresh is needed for its new handler. If the scheduled `ddk-watchtower.service` environment needs the additive candidate path, update only that documented path and daemon-reload; let its next normal timer invocation load it. Do not restart the scheduled monitor, recorder, Gateway, Telegram bot or hosts. No bridge refresh is included without a demonstrated dependency.
7. Verify receiver health, disabled rejection, unchanged Argus/other-system legacy behavior, unchanged human rows and preserved old source/state hashes. No normal authenticated reports, keys, grant or timer are created in this disabled installation stage.

The staged hooks and mocked transport are executable preparation. The exact account import/PYTHONPATH compatibility check is still a real installation prerequisite; it has not been run against production for this new package.

## Separate activation scope and remaining decisions

The source now includes the disabled finite startup supervisor and dynamic baseline collector; see [ARGUS-FINITE-STARTUP-SCOPE.md](ARGUS-FINITE-STARTUP-SCOPE.md). It requires genuine passive capture during the first120 seconds of system boot, the original five-minute gate, one shared durable sequence and matching receiver acknowledgments. It does not backfill this already-running boot. Missing/ambiguous passive evidence stays unknown. The historical fixed-six collector is preserved unchanged; the new baseline collector follows only the authenticated frozen four/five-device cohort, preserving expected unknown views. Actual next-boot execution, normal authenticated arrival and independent credential-watchdog arm proof remain unperformed.

Proposed regular evidence cadence is one nonoverlapping resource-capped 35-second window every 60 seconds, retaining 90-second external collection bounds, 180-second report freshness and 1200-second media age. These are **PROPOSED**, inactive values; startup collection/order and overrun behavior must be implemented and rehearsed before approving a recurring timer. This source package installs no timer.

The owner has added the exact `100.69.40.117` → `100.96.25.43` TCP/22 grant; the parent verified the bounded path as `bmesecurity` at 20:12:08 UTC, about 0.199 seconds. The earlier denial investigation is retained in [ARGUS-WATCHTOWER-TCP22-FINDING-20261030.md](ARGUS-WATCHTOWER-TCP22-FINDING-20261030.md). Preserve both this owner-added grant and the existing Sentry grant; do not duplicate or revoke them during observation cleanup. A TCP success still does not establish the scoped reporting key, receiver authentication or real normal report arrival.

The reporting-only key targets `astro@100.96.25.43` with literal forced command `bmes-argus-recording-report-v1`, no PTY/forwarding/agent forwarding/arbitrary commands, and a root-owned wrapper switching only to `ddk-watchtower` and running:

```bash
/usr/bin/timeout --kill-after=2s 22s /usr/bin/python3 -B -m recovery.argus_normal_transport relay --policy /opt/ddk-watchtower/argus-normal-observation/transport-relay.json
```

A new HMAC secret is retained only in the scoped Argus file and the existing Watchtower receiver's Argus secret file. Preserve any discovered existing Argus credential; do not replace it without a specific rotation scope. Sender key/secret paths are fixed under `/home/bmesecurity/argus-normal-observation/`. Pin actual hostnames in each role policy and the Watchtower SSH host key in the protected scoped `ssh/known_hosts` file. The sender uses `/usr/bin/ssh -F /dev/null -p 22`, disables inherited proxy/forward/control/local-command settings, and cannot select an alternate route from a user SSH config. Active stdin is bounded to five seconds; SSH request/stdout to ten seconds/4096 bytes, stderr is discarded, and an independent 20-second entrypoint alarm includes stdin and output. Unknown execution is not retried. Credentials remain uncreated.

Owner decisions to return together: approve disabled installation/shared import wiring and receiver refresh; approve the initial normal evidence activation with its **existing deployed-system notification impact and actual recipient policy**; and identify the next legitimate boot/maintenance opportunity for authentic startup inventory. No new human deployment approval is synthesized by these technical steps. No repair/model/camera-stop permission is inferred.

## Stop and rollback

On the corresponding host, the exact observation stop marker is:

```bash
# Argus
sudo touch /var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED
sudo touch /home/bmesecurity/argus-normal-observation/OBSERVATION_DISABLED
# Watchtower
sudo touch /opt/ddk-watchtower/argus-normal-observation/OBSERVATION_DISABLED
```

Stop only the newly approved collector/sender supervisor if one is later installed. The sender/relay rechecks its marker before the outbound operation; an accepted report remains audit data. Existing accepted normal history is reevaluated as unknown after disabling. Receiver/guard evaluation and existing unrelated monitoring continue. Revoking a key cannot by itself withdraw cached technical confidence, so retain the strict guard during shutdown.

Revoke only the newly provisioned forced-command grant/private key and reporting HMAC secret if this activation authorized temporary credentials; preserve pre-existing credentials and the owner-owned network grant. Retain all evidence and audit tables. Never restore the old whole database or change human records. Current source preparation has created no production credential to revoke.

For code rollback, first disable both roles and verify the strict Argus guard has written/returned unknown through a normal scheduled sweep. Restore saved receiver/guard/policy/drop-ins only if their current hashes equal the installed package hashes, then refresh only the approved receiver unit and daemon-reload as needed. **After accepted normal history, do not remove the strict guard while a legacy current row could be treated as healthy.** Prefer retaining the small disabled guard hook and historical state. Full guard removal needs a separately reviewed fail-closed tombstone adapter; no deletion of accepted data or rewriting of human work is proposed here. If no normal report was ever accepted, hash-guarded restoration of the original files and original policy section is sufficient. Never restore a whole older policy over intervening work.

Validation uses synthetic camera evidence and clocks. Local HTTP, SQLite, subprocess bounds and scoped temporary-file cleanup also execute for real; remote SSH/provider boundaries remain mocked in these new source tests. No real Argus normal HTTP receipt, startup boot qualification, production alert/recovery delivery, service refresh or recurring collector has been demonstrated by this package.

Initial validation passed 33 normal guard/transport cases and 80 new/existing receiver/boot cases. The final merged recovery suite passed 745 cases; independent runtime, supervisor and credential-cleanup review found no remaining source blocker. Exact final revisions and test boundaries are recorded in the handoff. These tests do not establish actual production arrival or notification delivery.

## Startup protocol preparation

The normal route now includes a narrow HMAC-authenticated, read-only preflight contract (`argus-normal-preflight-v1`) at the same existing receiver endpoint. It carries only the Argus system ID, contract and a fresh request UUID. It verifies the actual receiver handler, active policy, operational binding, migration and current state without inserting a report or audit row. The old handler rejects this request, which has no legacy observed timestamp. Disabled or drifted configurations explicitly report not-ready. No new socket or administrative endpoint is opened.

Accepted reports return a compact acknowledgment of the **committed** state: exact boot/check-in/deadline/sequence values, state and frozen-cohort digests, and the original numeric receipt time. A future finite sender supervisor can reproduce the deterministic transition only after correlated authenticated acceptance and require equality with that acknowledgment before using a baseline. Read-only preflight can then detect another producer, changed state or changed source before the next collection. These acknowledgments are not invocation allowances or deployment approvals. The sender validates nested measurement/roster fields before reading a key or launching SSH, so extra credential/URL/raw-source fields cannot leave Argus merely to be rejected later.
