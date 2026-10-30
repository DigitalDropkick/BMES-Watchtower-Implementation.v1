# Argus finite normal observation — executable preparation, disabled

This source-only package closes the startup/recording orchestration gap. It has
not installed a unit, provisioned reporting access, changed a host or sent a
normal report. The old isolated trial and Sentry history remain unchanged.

The proposed next trial is **900 seconds from one explicitly approved absolute
issue time**, including cleanup; the hard source cap is1800 seconds. No command
fills or refreshes those dates. A restart or ambiguous delivery cannot renew the
claim, sequence budget or five-minute gate. A genuinely occurring or separately
approved boot is required: the initial passive source capture must finish within
120 seconds of system boot. Restarting only the recorder does not create a new
boot allowance. Missing that gate ends the trial without inventing a baseline.

## Exact prepared execution

The installed root-owned configuration would be
`/var/lib/bmes-argus-observation/startup-config.json` (0600, single link).
The template `recovery/config/argus-startup-disabled.json` is disabled,
PROPOSED, has no identity/dates/bindings and cannot launch a trial.

```sh
/usr/bin/python3 -E -s -B -m recovery.argus_startup_supervisor \
  --config /var/lib/bmes-argus-observation/startup-config.json
```

This command requires the reviewed bounded root service described by
`argus_startup_runtime.py`, working from immutable root-owned
`/opt/bmes-argus-observation/candidates/<40-character-commit>`.
It is not a standalone permission to run as root. The proposed unit is
`bmes-argus-startup-<first12-plan-UUID-hex>.service`, Type=exec, with
CPUAccounting/MemoryAccounting, CPUQuota40%, MemoryMax512MiB, PrivateTmp,
NoNewPrivileges, ProtectSystem=strict and ProtectHome=read-only.
PID1 creates only `RuntimeDirectory=bmes-argus-baseline-<full-plan-UUID-hex>`
with mode0700. ReadWritePaths contains exactly the state, control and run roots:

- `/var/lib/bmes-argus-observation/startup-state` (root0700)
- `/var/lib/bmes-argus-observation/control` (root0755)
- `/run/bmes-argus-baseline-<full-plan-UUID-hex>` (root0700)

The service independently bounds runtime to the approved lease, never more than
1800 seconds. The Python alarm reserves the final30 seconds for cleanup. No
recurring timer or boot installer is supplied or enabled by this source work.

Every supplied module hash is verified; actual machine, saved recorder config,
boot/recorder instance, volume, static inventory and Watchtower DEPLOYED state/time
must agree. No cycle UUID or human confirmation is synthesized. Root state and
executable code stay outside the reporting account's writable home. The sender
runs as bmesecurity, with the existing fixed SSH22/HMAC transport, and cannot
select commands, endpoints or arbitrary payload fields.

## Finite order and evidence

1. Create an exclusive plan directory and durable SQLite claim, then arm the exact
   runtime directory. Require actual authenticated receiver readiness and matching
   source/policy/state acknowledgment. The first normal trial requires an empty
   durable receiver state for its new identity; conflicting prior normal state is
   a migration/approval conflict, never silently deleted or adopted.
2. Reserve sequence1 and collect a10-second passive source witness. Require actual
   receiver acceptance and exact reconstructed-state digest agreement before using
   that cohort. Original numeric times and conservative clock bounds are retained.
3. Wait300 monotonic seconds after the first acceptance, without renewing its
   receiver deadline. Reserve sequence2 for another passive roster. Require the
   same frozen physical device/view set.
4. Reserve sequence3 for the dynamic35-second recording collection, with90-second
   external bound. Missing files, decode errors and stopped cameras remain their
   actual unknown/degraded outcomes. No camera action is attempted.
5. Pause only reporting185 seconds. A new authenticated read-only preflight must
   show the receiver's actual `report_stale` evaluation and unknown view confidence.
6. Reserve sequence4 for a fresh exact passive roster, then sequence5 for new
   recording measurements. Compare actual receiver evaluations. No sixth report
   or uncertain-execution retry is permitted.

Host/source/operational state and receiver-shadow agreement are rechecked before
and after every collection. Any changed boot, source, configuration, volume,
deployment timestamp, contradictory clock or unknown delivery ends this run and
retains its consumed reservation. The report is marked `sending_unknown` before
transport; a crash cannot turn it back into an unused sequence.

`PASS` means at least one identical view demonstrated sampled fresh→stale→fresh
through this actual receiver path. `all_views_qualified` is a separate Boolean;
genuine unknown views remain visible. In particular, the first completed encoded
MP4 may take approximately15 minutes, so a900-second initial-boot trial can finish
with playable encoded evidence still unknown. It does not silently extend the
deadline or decode an unsafe unfinished MP4. This is not continuous-timeline,
physical coverage, fault recovery or repair proof.

## Closure, credential cleanup and production impact

The receiver now has five additive tables, including `argus_normal_closures`.
Normal report/state/current updates remain atomic. An authenticated read-only
preflight uses one query-only SQLite snapshot; it returns actual strict evaluation
and a compact committed-state digest. A close-only request irrevocably ends the
matching finite observation ID. It cannot reset a gate or enable another plan.
Independent receiver policy expiry withdraws confidence even when the sender is
unreachable. Ordinary Sentry behavior and its fractional timestamps stay intact.

On ordinary completion/failure, the engine sends one close request **before**
creating local stop markers, then records counters while the unit remains loaded
and marks exact run/control paths disabled. If the operator has already set the
sender marker, disabled-before-stdin remains enforced: close delivery stays
unknown until receiver expiry. No marker is cleared to force cleanup traffic.
The outcome distinguishes confirmed closure, runtime stop and sender stop; a
missing confirmation yields UNKNOWN, not a false disabled assertion.

Receiver closure does **not** delete SSH/HMAC credentials. The separate scoped
ACCESS cleanup and independently armed per-role watchdog must be installed and
proven during the later approved installation. They must remove only the new
manifest-bound key/grant/secret, preserve existing network grants and old pilot
state, and retain any conflict. No normal-route credential exists from this source
preparation. The supervisor reports credential revocation as not performed itself.

Argus is DEPLOYED. Enabling normal evidence can generate ordinary observability
degradation, confirmed application degradation and recovery transitions through
existing notifications. This is **not notification-free**. Actual delivery impact,
the exact recipient policy, maintenance/startup schedule and scoped credentials
need approval before the later finite trial. No special owner-route suppression,
repair/model allowance or human-readiness bypass is included.

## Validation and pending installation checks

The focused supervisor tests run the real source-derived receiver/HMAC/guard,
actual durable sequence ledger and actual baseline-collector implementation with
synthetic clocks/host measurements. They cover fresh/stale/resumed evidence,
unknown recording, clock rejection, state/source drift, duplicate/restarted claims,
ambiguous delivery, deadline binding, disabled markers and cleanup uncertainty. Required loaded CPU/memory accounting and verified sandbox flags are part of completion; missing metrics cannot retain a PASS.
They do not demonstrate a live next boot, live normal arrival, production
notifications or actual service-account sandbox execution.

Next installation must verify immutable source hashes, actual-account imports,
receiver/monitor shared wiring, the five-table additive migration, exact unit
sandbox/cleanup watchdogs and disabled route rejection. Backup only approved files
and a SQLite audit copy. Roll back hash-matched software/config wiring without
restoring an old database or stranding evidence-derived healthy state. Keep all
candidate controls disabled until the separate finite observation scope is approved.
