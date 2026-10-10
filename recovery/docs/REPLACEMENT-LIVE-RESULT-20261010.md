# Sentry replacement live execution — October 10, 2026

**CLOSED: repair pilot BLOCKED at the clock prerequisite, before Camera1 was
stopped. No repair, model invocation, pilot notification or manual restoration
occurred. All three roles are disabled and their new credentials are revoked.**

Two real authenticated baseline reports passed for all four cameras. This proves
the scoped reporting path and sampled baseline during those windows. It does not
prove repair, uninterrupted recording, or another 900-second qualification.

## Identity, authority and timeline

- Installed source, unchanged: `737379ca322a9d3fcffa55561e12140c81984b31`.
- Closed/consumed pilot: `61034f49-7ccf-4f14-8303-23ce82a8611a`.
- Scoped owner authorization: `6f1237c3-e761-4537-8734-757fd6f72d17`.
- Worktree: `/home/astro/Projects/bmes-observation-demo-20261008`.
- Handoff branch: `pilot/sentry-replacement-live-20261010`; parent handoff
  `87896fcb32f0a0135c7a18d7abed96aef4eba4dd`. The Desktop export manifest records
  this execution-report commit. No push, merge or runtime source change.
- Used only the tracked `recovery.deploy.activation.driver activate` entrypoint.
  No old private driver, closed attempt or revoked preparation was rerun.

All times below are UTC; local Georgetown time was four hours earlier.

| Event | Time |
|---|---|
| Fresh actual owner reply: remote, onsite helper has Camera1 restoration access | 16:19:37.923098 |
| Maintenance claimed after repeated real preflight | 16:19:48.787753 |
| Original fixed maintenance end | 17:04:48.787753 |
| Independent cleanup scheduled on every role | 17:03:48.787753 |
| Clock gate rejected the trial | 16:22:56.091081 |
| All three successful cleanup results saved locally | 16:23:03.342322 |
| Existing guard withdrew all four technical PASS values | 16:24:33.903510 |

The 240-second readiness gate was met; the lease started about 11 seconds after
the new reply. The actual window closed after about 195 seconds. No Camera1 fault
receipt or fault-intent file exists, so neither the 300-second takeover clock nor
the 1800-second fault-resolution clock started. The maintenance identity is
consumed even though its diagnostic/action allowances were never exercised.

## Read-only preflight and new access

The tracked rehearsal passed against the actual central policy and all three
installed roots. All 60 released source hashes per root, local driver parity,
staged wrapper/unit hashes, disabled controls and unused state checks passed.
The actual bridge-account imports and signed bridge health passed. Installed
receiver/guard/collector application hashes matched the reviewed installation
before and after execution.

Sentry stayed SETUP in cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, state timestamp
`2026-10-07T00:26:18Z`, with 0/2 human confirmations. The single-owner exception
did not create deployment confirmations or mark Sentry DEPLOYED. Camera1 remained
Manual (2); Camera4 remained Constant (6), without any setting change.

The configuration hash difference from yesterday was investigated before
activation: only `ArchiveCheckTimeStamp` and `MediaDirectories/0/UsedBytes` differed.
All other recorder configuration fields and the camera configuration were exact.
The complete camera configuration SHA remained
`387a763212eb3ecb2c8e5b4dd4c0ea1f3d9809db7c7393b572e0fd395852af38`.

The exact existing diagnostic session identity was read from the installed
SQLite store and matched the preserved session. A read-only authenticated
`tools.effective` check under bmess-ii confirmed zero exposed tools with OpenClaw
2026.9.3. No agent/model request was made.

All new-key end-to-end handshakes passed while disabled, and every wrong command
was rejected with exit 126:

| Route | Actual source/target accounts | Fixed command |
|---|---|---|
| Report | Sentry bmess-ii → Watchtower astro → ddk-watchtower | `bmes-sentry-recording-report-v1` |
| Diagnostic | Watchtower ddk-watchtower → Sentry ddropkick → bmess-ii | `bmes-repair-pilot-diagnostic-v1` |
| Action | Watchtower ddk-watchtower → Sentry ddropkick | `bmes-repair-pilot-action-v1` |

The scoped HMAC remained on the hosts. No credentials, footage, recipient IDs or
raw conversations are included in the export.

## Actual recording measurements

Both reports returned HTTP202; sender/receipt/stored digests and full payloads
matched, including fractional timestamps and all camera/storage/cycle bindings.
Normal Sentry report count increased from 32 to 34. The global report IDs are below.

| Report | Observed at | Received at | SHA256 |
|---|---|---|---|
| 5525 | 16:21:22.291641 | 16:21:23.549766 | `bbaf3594d1e0cd1c5ebf7cc59ff47b80f77bbed1fe986f079fea01c18ada1fbf` |
| 5526 | 16:22:42.074735 | 16:22:43.382508 | `556303ad3202dfc02a3964a99372aa1d5cd1a7e34c540f51c92f36c0ad7d95c6` |

Each camera had about 35 seconds of measured growth per collection; total
measurement durations were 40.481 and 40.497 seconds. Both assessments were
`recording` for all four slots. Active raw-MKV samples decoded locally on Sentry.

| Camera | Growth bytes, report 5525 | Growth bytes, report 5526 | Active decoded frames, first/second | Rollover in second window |
|---|---:|---:|---:|---:|
| 1 | 5,767,168 | 5,419,690 | 50 / 46 | 1 |
| 2 | 3,932,160 | 4,194,304 | 36 / 36 | 0 |
| 3 | 4,980,736 | 5,767,168 | 55 / 55 | 0 |
| 4 | 1,048,576 | 1,048,576 | 16 / 16 | 0 |

Camera1's new active segment began 16:22:24.782085 and was decoded at 16:22:38.408086
in the second window. This was a natural rollover before any fault. The optional
completed-clip samples were older; they are not post-action proof.
Active samples recorded timestamp-warning counts 0/1/0/1 in each window; corrupt
video, missing parameter set, truncated container and other warning counts were
zero. Completed-sample warning counts were 1/3/0/3. Playable samples do not establish
a fault-free continuous timeline.

Storage identity matched
`3a54d325177c8bb5f9cd2dcae1c5ab559418af0e78367139979810a50373e2c3`;
static inventory digest matched
`99d179b9452cf558d223ca74d218ca2abdf6ce40a4ba4f9d96c7130b03c9caab`.
The verified volume had 499,694,788,608 total bytes and 299,816,636,416 available
at the second measurement, approximately 60% free.

Foreground collection elapsed times were 43.329 and 43.424 seconds. While sample 2
was running, systemd reported User=bmess-ii, CPUQuotaPerSecUSec=400ms,
MemoryMax=536870912, TimeoutStartUSec=90s, NoNewPrivileges=yes,
ProtectSystem=strict, ProtectHome=read-only and KillMode=control-group.
At that snapshot CPU use was 4.530023 seconds, memory current 36,036,608 bytes and
peak 54,149,120 bytes. These are in-flight resource measurements, not final totals.
The driver's post-exit query returned unloaded-unit defaults (`[not set]` and
`infinity`); those are retained and are not reported as actual runtime limits.
The new collector did not install a recurring timer.

## Why the fault was prohibited

The driver's three request/response measurements per host produced these
clock-offset intervals relative to the workstation:

- Sentry: `[+0.102938652, +2.592712641]` seconds.
- Watchtower: `[+0.021894217, +0.942151070]` seconds.
- Sentry minus Watchtower: `[-0.839212418, +2.570818424]` seconds.

The maximum absolute bound was **2.570818424 seconds**, exceeding the fixed 2s
gate. The driver raised `Clock uncertainty exceeds 2 seconds; no fault` before
`baseline_and_arm` or `fault_once`. No control timer was started and no stop was
issued. The source was not changed to loosen this check or retry.

This is a failed uncertainty bound, not a measured 2.57s clock skew. Separate
read-only diagnostics showed NTP=yes and NTPSynchronized=yes on both hosts.
Watchtower's latest NTP sample was accepted; Sentry's reported latest sample had
Ignored=yes and was older. Those flags do not independently prove the required
relative timing bound. Each driver sample includes a fresh administrative SSH
connection and its startup/transport time, so the intervals also include that
uncertainty. No time service, network, firewall or access policy was changed.

## Final state, preservation and exact changes

Final roots are the following parents plus the full 737379c commit:

- Watchtower `/opt/ddk-watchtower/repair-candidates/` — runtime ddk-watchtower.
- Sentry `/home/bmess-ii/repair-candidates/` — runtime bmess-ii.
- Action `/home/ddropkick/repair-candidates/` — runtime ddropkick.

All retain DISABLED, observation-disable and applicable repair-pause markers.
All runtime controller/collector/diagnostic/worker configurations are disabled.
Owner authorization/activation policy records remain as closed audit material;
the closed lease and stop markers prevent them from authorizing another action.
All new SSH grants, key files, scoped sudoers files and report HMAC are absent.
All six controller timers and three cleanup processes are inactive. Four state
directories on every role contain only their original stop/pause markers.

The driver created the new maintenance approval/lease/access/closure audit files,
role configurations, owner-route file references, two Sentry runtime sample
receipts and two normal receiver reports. Scoped access was created and removed.
The normal evidence policy was temporarily bound to this pilot and is retained
disabled at `/etc/ddk-watchtower/blue-field-policy.json`, SHA256
`d0658f8d095f7d5376a0f346d7b2ffd75346fb81c9873eeba17f63cbf492d4b5`.
Its prior hash was
`448aecf230cfed2815aa67e246d941d27fe73a22be4b24feaa947a84eb9d4667`.
Unrelated policy is unchanged. Per-file installed hashes and closure metadata
are in the export; no application source was replaced and no existing service
was restarted.

All four technical recording rows temporarily became PASS from real evidence;
the existing scheduled guard returned all four to PENDING at 16:24:33.903510,
after disable and before the last report's 180s freshness limit. No cached PASS
remains. Six manual PASS rows and 0/2 confirmations stayed unchanged.
The post-cleanup read-only recorder status at 16:25:01 showed all four online with
recording=true, modes 2/2/2/6 and unchanged recorder PID 1767. Those API flags are
supplementary status, not recovery proof.

The earlier closed b1 attempt's 182 file metadata/hash records still match.
Earlier observation/Phase 3.1 evidence, consumed budgets, original authorized_keys,
known_hosts and the user-added TCP/22 grant are preserved. Existing notification,
control-action and human-confirmation audit tables matched their pre-window
counts/hashes. Existing monitoring continued under its own timer.

**Actual outcomes:** zero Camera1 stops; zero automatic starts; zero diagnostic
invocations; zero pilot messages; zero manual restores; no repair incident;
no post-repair verification. This is a safely closed prerequisite failure, not
a repair PASS. Twenty focused synthetic driver regressions passed this turn.
The previously reported 331 Python / 13 Node suite is prior evidence, not a new run.

## Stop, rollback and next concrete milestone

Everything is already stopped and credentials revoked. No recording restoration
or source rollback is needed. Do not restore databases or authorized_keys backups.
The closed identity must never be reopened, including through `rehearse` or an old
activation helper. To reinforce its cleanup, these commands are idempotent and
target only this candidate:

```sh
ssh -T astro@100.96.25.43 'sudo -n /usr/bin/env --chdir=/opt/ddk-watchtower/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31 /usr/bin/python3 -B -m recovery.maintenance_cleanup --role watchtower --commit 737379ca322a9d3fcffa55561e12140c81984b31'
ssh -T sentry 'sudo -n /usr/bin/env --chdir=/home/bmess-ii/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31 /usr/bin/python3 -B -m recovery.maintenance_cleanup --role sentry --commit 737379ca322a9d3fcffa55561e12140c81984b31'
ssh -T sentry 'sudo -n /usr/bin/env --chdir=/home/ddropkick/repair-candidates/737379ca322a9d3fcffa55561e12140c81984b31 /usr/bin/python3 -B -m recovery.maintenance_cleanup --role worker --commit 737379ca322a9d3fcffa55561e12140c81984b31'
```

Next preparation should make the same 2s clock prerequisite reviewable before any
new maintenance claim. Investigate/rehearse a bounded read-only exchange over an
already authenticated SSH channel, bracketing each timestamp request/response
after connection setup. Keep interval arithmetic, freshness, monotonic/clock-step
checks and fail-closed rejection; do not substitute synchronized flags or relax 2s.
Test delayed/lost replies, inconsistent intervals and excessive bounds. Investigate
Sentry's ignored NTP sample without changing its clock service unless separately
approved. Also retain active-unit resource accounting before transient units unload.
These are proposed follow-up changes; this execution did not implement or install them.

A corrected candidate and **new** pilot identity must then be reviewed disabled,
followed by a separate live-window authorization and a new actual restoration
readiness reply. No second human approver is required for the intended scoped
owner exception. Camera4 stays Constant. No physical action or additional access
is needed from Addam to leave the current system safe.

Private resumable audit: `.local/replacement-live-20261010-2xyl70i5/PROGRESS.md`
and sibling files; never export that directory wholesale. Retainable redacted
Desktop export: `/home/astro/Desktop/BMES-Replacement-Live-Result-20261010/`
and the matching ZIP. Start with its `MORNING-HANDOFF.md`.
