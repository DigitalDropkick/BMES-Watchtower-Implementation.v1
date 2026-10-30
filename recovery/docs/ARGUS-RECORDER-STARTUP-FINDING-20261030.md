# Argus recorder startup history — October 30, 2026

**The recorder's current 43-minute offset from host boot is not a delayed first
startup.** Retained PID1 journal metadata shows an initial successful recorder
start about **7.835 seconds after boot**, followed by three clean stop/start
sequences. The currently running PID 12409 belongs to the last of those starts.
This investigation made no service, configuration, clock or network changes.

At `2026-10-30T20:05:21.378496+00:00`, a bounded read of `AgentDVR.service`
properties and current-boot PID1 journal events found:

| Event | UTC journal time | Monotonic seconds after boot |
| --- | --- | ---: |
| Initial successful start | 16:52:03.869388 | 7.835244 |
| Clean stop, explicit restart job; successful start | 17:19:28.782755 → 17:19:28.799303 | 1656.360805 → 1656.377352 |
| Clean stop job; subsequent successful start | 17:22:45.308730 → 17:22:49.344517 | 1852.886779 → 1856.922566 |
| Clean stop job; current successful start | 17:34:44.310096 → 17:34:46.406317 | 2571.888145 → 2573.984367 |

All 16 matching retained events fit below the 201-event query cap. They contain
four successful starts, three stopping events, three clean deactivations, three
successful stops and three resource-accounting events. No crash, failed start,
start-limit or scheduled automatic-restart event appears in that retained set.
The metadata identifies job types, **not the requesting human/process**. The
later starts cannot be attributed to a person, model or specific command from
these records. Historical journal retention gaps were not independently excluded.

The current unit is enabled and wanted by `multi-user.target`; it runs as root
and is active/running with `Restart=always`, `Result=success`, and PID 12409.
Its dependencies include the root mount and normal basic/sysinit/system-slice
ordering. No `network-online.target` ordering or separate trigger is present in
the inspected properties. This is consistent with normal boot autostart, but
does not prove when cameras or the network become ready.

`NRestarts=0` is current systemd automatic-restart accounting; it must not be
reported as "the recorder has never restarted this boot." The current process
start ticks correspond to 2573.96 monotonic seconds after boot, agreeing with
the current unit's start at 2573.984081 seconds. Current `/proc/stat` btime and
historic wall timestamps are not used to calculate precise elapsed startup
timing; the journal's monotonic timestamps provide that comparison.

## Consequence for the proposed boot baseline

A first-120-seconds capture is **not disproved by delayed recorder launch** on
this boot: the first recorder start occurred within eight seconds. However, no
authenticated camera/source capture was installed then. Camera readiness,
mapping stability and capture completion within that interval remain unproved.
Do not backdate a current capture or substitute the current recorder restart
time for the host boot timestamp.

Keep the proposed 120-second host-boot anchor unchanged. Verify it during a
future normal or separately approved boot. A late, incomplete or ambiguous
capture must remain unknown. If genuine initial startup repeatedly takes longer,
return a measured policy proposal; do not extend the window silently.

The future implementation must also define how it handles a recorder restart
within an already observed host boot. The prepared normal-intake instance fence
currently rejects a changed recorder instance rather than silently resetting a
boot gate or accepting an old instance's evidence. This finding does not grant
authority to bypass that fence or reset a cohort/allowance.

Sanitized evidence: policy investigation worktree
`/home/astro/Projects/bmes-argus-schedule-20261030/.local/argus-startup-20261030/ARGUS-STARTUP-UNIT-HISTORY.json`.
Only event categories, timestamps and selected unit properties were retained.
No raw journal messages, recorder application logs, camera addresses or credentials
were exported. The existing recorder discovery at 17:39:04 UTC occurred after
the last recorded start; current recording evidence is preserved separately.
