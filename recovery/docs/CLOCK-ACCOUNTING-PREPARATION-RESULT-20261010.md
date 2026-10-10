# Clock and collection accounting preparation — October 10, 2026

**PREPARATION COMPLETE. No installation or live pilot was performed.** Vega completed
read-only host investigation, local source correction, regressions, a local systemd
accounting rehearsal, and two finite clock rehearsals against Sentry and Watchtower.
The final packaged clock check passed with a conservative relative bound of
**0.180654181 seconds**, under the unchanged **2.0-second** limit. This is current
clock-measurement evidence, not recording, repair or deployment evidence.

## Revisions and preserved state

- Worktree: `/home/astro/Projects/bmes-observation-demo-20261008`.
- Branch: `prepare/sentry-clock-accounting-20261010`.
- Starting handoff: `4e0c5601e4f212f8c27d239d17f9c725d14f9b3d`.
- Corrected source candidate: **`4559a13fb59a05196a85a51da77db4a2acb99cc1`**.
- Installed source remains **`737379ca322a9d3fcffa55561e12140c81984b31`** on all three roles.
- Pilot `61034f49-7ccf-4f14-8303-23ce82a8611a` remains consumed, CLOSED, disabled,
  with its temporary credentials/grants revoked. No identity, claim, allowance or
  readiness confirmation was created or reused.
- All 60 installed source hashes per role match their existing manifests. Before/after
  comparison found all retained candidate files, ownership and modes unchanged.
- The old observation/pilot evidence and ledgers, administrator authorized-key hashes,
  human audit records and owner TCP/22 grant remain preserved. Recorder PID1767 and
  recording-configuration hashes remain unchanged: Camera1 Manual2, Camera4 Constant6.
- Sentry remains SETUP, cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, state timestamp
  `2026-10-07T00:26:18Z`; confirmations 0/2; six manual PASS, four technical PENDING.
  Report count remains 34. No new recording observation was collected.
- The existing guard naturally refreshed technical-row timestamps. Comparison with
  the **final** closed-attempt audit confirms unchanged statuses/sources and byte-equal
  manual rows. An earlier intermediate audit still contained PASS before expiry;
  that comparison and its mismatch are retained, not suppressed.
- Normal evidence policy remains disabled, SHA256
  `d0658f8d095f7d5376a0f346d7b2ffd75346fb81c9873eeba17f63cbf492d4b5`.
  Existing monitoring remains active. No clock, time-service, network, recorder,
  Gateway, camera, production-source or production-service change occurred.

## What the rejected 2.570818424-second result actually meant

The retained `execution/clock-before-fault.json` saved the final per-host intervals,
not the six original timestamp triples. The old source performed three **new SSH
connections per host**, each timed from local `a=time.time()` before the SSH command
through local `b=time.time()` after it returned. A remote Python timestamp `t` produced
`[t-b, t-a]`, an interval for that host's offset relative to the local workstation.
SSH connection/authentication, sudo and Python startup, response travel and process
exit were all inside those brackets. It intersected the three intervals per host.

| Quantity | Lower bound (s) | Upper bound (s) | Descriptive midpoint (s) | Half-width uncertainty (s) |
|---|---:|---:|---:|---:|
| Sentry minus workstation | 0.10293865203857422 | 2.592712640762329 | 1.3478256464004517 | 1.2448869943618774 |
| Watchtower minus workstation | 0.021894216537475586 | 0.9421510696411133 | 0.48202264308929443 | 0.46012842655181885 |
| Sentry minus Watchtower | -0.8392124176025391 | 2.5708184242248535 | 0.8658030033111572 | 1.7050154209136963 |

Exact interval subtraction:

```text
relative lower = 0.10293865203857422 - 0.9421510696411133
               = -0.8392124176025391 seconds
relative upper = 2.592712640762329 - 0.021894216537475586
               = +2.5708184242248535 seconds
conservative bound = max(abs(lower), abs(upper))
                   = abs(0.8658030033111572) + 1.7050154209136963
                   = 2.5708184242248535 seconds
```

The uncertainty is the sum of the two host half-widths. The midpoint is only a
symmetric-delay estimate: it is **not a measured clock offset** when delays are
asymmetric. The gate correctly rejected an insufficiently tight conservative bound.
Calling this a 2.571-second clock skew would be unsupported.

**Confirmed measurement cause:** the measured interval included whole SSH-command
setup/teardown instead of just a timestamp exchange over an established channel.
**Historical uncertainty:** the missing raw triples prevent recovering each RTT,
identifying which sample set an endpoint, or allocating original delay between
network, authentication, sudo and scheduling. We cannot prove the exact clocks'
true relative offset at the old rejection instant. No original data was reconstructed
and presented as observed.

A single fixed comparison using the historical method was also performed read-only.
All six new `(a,t,b)` triples are retained. Its relative interval was
`[-1.0088725090026855, 1.4262940883636475]`, bound `1.4262940883636475s`, with no
failed samples. This shows that whole-command overhead varies; it does not disprove
the earlier rejection or authorize another trial.

Read-only time-service status showed both machines synchronized under systemd255.
Their last reported NTP offsets were Watchtower -767µs and Sentry -23.402ms; Sentry's
reported jitter was 102.443ms. These are estimates against each host's NTP peer at
different observations, not independent proof of the cross-host bound. The earlier
Sentry `Ignored=yes` packet detail alone is not proof of an unsynchronized clock.
No time-service change is justified by the available evidence.

## Corrected measurement and actual rehearsals

`recovery/deploy/activation/clock_check.py` opens one authenticated, host-key-checked
SSH channel per host using existing administrative read-only access. The small
Python worker runs in memory as the existing login, without sudo or installed files.
Only after both workers report ready does it take exactly three nonce/sequence-bound
exchanges per host. SSH setup duration is recorded separately. No reconnect or
retry-until-pass path exists.

Local and remote integer nanosecond wall timestamps bracket monotonic reads. The
sample offset interval is `[remote.wall_before - local.received.wall_after,
remote.wall_after - local.sent.wall_before]`. Boot identity and wall/monotonic
stability are checked. A timestamp bracket or wall/monotonic-origin movement over
20ms, invalid/reversed timestamps, contradictory intervals, missing/late replies,
identity changes or failed transport produces explicit FAIL.

The acceptance interval is the **hull of every sample**, including the slowest,
with a further 20ms margin on each side per host. The intersection is used only to
reject contradictions, never to select a favorable sample. Relative endpoint
subtraction and the original worst-absolute-endpoint **2.0s** threshold remain.
The margin covers the permitted wall/monotonic variation; it is not subtracted from
a result. This remains a finite clock measurement, not a guarantee against a future
clock step or long-term drift.

Each reply is bounded to 4s; measurement to 40s; each remote worker has a 40s alarm.
Channel cleanup is separately bounded. All raw replies, request/receive timestamps,
setup timings, sample intervals, identities, estimates, uncertainty, bound and failure
outcomes are saved locally. The result must be reanalyzed, untampered, on the same
local boot and no older than 10s when passed to fault dispatch.

| Read-only check, UTC | Sentry setup / exchange RTTs (s) | Watchtower setup / exchange RTTs (s) | Relative interval (s) | Bound / outcome |
|---|---|---|---|---|
| Initial, 17:01:17.603575 | 6.950387 / 0.344342, 0.094734, 0.100508 | 1.396836 / 0.049869, 0.047741, 0.051466 | [-0.225934076, 0.249878275] | 0.249878275, PASS |
| Final exact package, 17:13:13.683074 | 2.580720 / 0.096879, 0.098133, 0.108359 | 1.993289 / 0.051330, 0.052349, 0.047404 | [-0.180654181, 0.065257748] | 0.180654181, PASS |

The final midpoint estimate is -0.0576982165s with half-width 0.1229559645s;
measurement duration was 5.029175240s. Both proposed-method checks passed their first
finite attempt. The initial slow Sentry exchange remains in the bound. The final
check ran from the extracted, hash-verified release, not an uncommitted script.

The tracked activation driver now checks clocks **before any maintenance claim**.
After fresh baseline collection, runtime arming and watchdog/status verification,
it performs a **new** check immediately before fault intent. `fault_once` enforces
freshness before writing intent or issuing any remote command. Neither this rehearsal
nor the earlier pre-claim check can substitute for that fresh pre-stop check.
The owner's actual readiness must still be within 240s at activation.

## Resource-accounting correction

The old transient `systemd-run --wait` path allowed the completed unit to
unload before querying metrics. A local test also showed that `RemainAfterExit=yes`
alone was insufficient: once the cgroup emptied, `MemoryPeak` became `[not set]`.
That failed local result is retained. It was never counted as passing accounting.

The corrected fixed collector wrapper emits its child's completion status to a
separate stderr receipt opened by PID1 before entering the read-only sandbox. It
then keeps the cgroup populated for at most 5s while the parent captures and fsyncs
CPU, peak/current memory, unit state and limits. Only after the metrics are durable
does the parent write a separate acknowledgment. The wrapper needs no writable
sandbox exception. Normal collector stdout remains the report result; its stderr
continues to be discarded. Arbitrary commands/cameras are not introduced into the
production wrapper.

The transient oneshot uses `RemainAfterExit=yes`, without `--wait` or `--collect`.
The parent records terminal status and final CPU after the wrapper exits, then stops
only the exact reserved sample unit in a `finally` path. Independent maintenance
cleanup can also stop only this candidate's sample 1–34 units. Missing/infinite
counters, missing acknowledgment, persistence errors, cap drift and failed commands
fail the collection; they do not become zero usage or healthy evidence.

The collector plus wrapper retains CPU 40%, Memory 512MiB, **90s start/runtime timeout**,
2s stop timeout, nice 10, control-group killing and the existing read-only sandbox.
The 5s handoff is inside that 90s unit budget. The administrative supervision timeout increases from 110s to **140s**, and the
remaining-lease reserve from 105s to **140s**, solely to cover accounting, terminal
queries and scoped stop; they do not extend the 45-minute lease, 300s takeover,
1800s resolution or 90s collector deadline. Near expiry a collection is refused.

The systemd design follows its documented distinction between retained oneshot state
and waiting for deactivation: [systemd-run source documentation](https://raw.githubusercontent.com/systemd/systemd/v255/man/systemd-run.xml)
and [systemd.service documentation](https://raw.githubusercontent.com/systemd/systemd/v255/man/systemd.service.xml).
Actual local behavior, including the first missing-memory result, determined the
additional live-cgroup handoff.

**Tracked local systemd rehearsal PASS:** harmless 4MiB allocation and 0.1s sleep,
0.252217294s total supervision; CPU at capture 60,217,000ns, final CPU 66,003,000ns;
MemoryPeak 15,265,792 bytes, MemoryCurrent 6,885,376 bytes. The unit was loaded and
activating during capture, reached successful active/exited, then was explicitly
stopped. Actual local CPU 40% and Memory 512MiB settings were observed.

**Not yet verified on Sentry:** the exact `bmess-ii` system-unit permissions,
ProtectSystem/ProtectHome sandbox, PID1-opened stderr file, acknowledgment visibility,
90s timeout/kill behavior and independent retained-unit cleanup. The local user-unit
rehearsal deliberately reports `production_account_and_sandbox_verified=false` and
`caps_verified=false` for the full production policy. These require the separately
approved disabled installation/harmless fixture described in the next scope. No
production transient service was installed or started during this task.

## Source, tests and package

Nine source/test files changed from the starting handoff:

| File | Purpose |
|---|---|
| `recovery/deploy/activation/clock_check.py` | Finite authenticated exchanges, retained raw timing, conservative analysis and freshness |
| `recovery/deploy/activation/driver.py` | Pre-claim and fresh pre-stop clock gates |
| `recovery/deploy/activation/resource_capture.py` | Completed-workload accounting, durable handoff, exact unit cleanup |
| `recovery/deploy/activation/steps.py` | Use and validate the accounting receipt before accepting a collection |
| `recovery/maintenance_cleanup.py` | Candidate-scoped retained sample-unit cleanup |
| `recovery/tests/test_clock_check.py` | 14 synthetic timing, protocol, contradiction, discontinuity and gate regressions |
| `recovery/tests/test_resource_capture.py` | 11 synthetic lifecycle, failure, persistence, limit and cleanup regressions |
| `recovery/tests/test_replacement_activation.py` | 20 driver regressions, including fresh-clock ordering |
| `recovery/tests/rehearse_resource_capture.py` | Reproducible harmless local user-unit rehearsal |

**45 focused tests PASS (0.117s); 356 full recovery Python tests PASS (11.890s).**
The focused set is included in the full suite; do not add the counts. Git whitespace
checks and source diff review passed. No runtime/dependency upgrade or push/merge.
Untouched Node behavior was not retested in this task. Automated fault/repair cases
remain synthetic and prove no live repair.

```bash
cd /home/astro/Projects/bmes-observation-demo-20261008
git status --short --branch
python3 -B -m unittest recovery.tests.test_clock_check recovery.tests.test_resource_capture recovery.tests.test_replacement_activation -q
python3 -B -m unittest discover -s recovery/tests -q
# Local only; choose a new, nonexistent output directory:
python3 -B -m recovery.tests.rehearse_resource_capture --output-dir /tmp/bmes-accounting-local-review-1
```

Read-only clock check, using existing host access and a new, nonexistent receipt path:

```bash
python3 -B -m recovery.deploy.activation.clock_check --output /tmp/bmes-clock-readonly-review-1.json
```

These commands do not create a pilot. Do not invoke old activation helpers or use
old owner-readiness artifacts. Repeated clock checks require a diagnostic reason;
do not loop until a result passes.

Release `bmes-recovery-repair-pilot-4559a13fb59a.tar.gz` contains 62 source/config files
plus `RELEASE.json`; every member hash and disabled default was verified.
Archive SHA256: `e2b2e1de0a85aa34d7f62799477ca6b81f7cbeec090a03abc9104cf47d12233d`.
The source candidate precedes the documentation-only handoff commit; the Desktop
`EXPORT-MANIFEST.json` records both exact revisions and file hashes.

Raw task evidence remains under `.local/clock-prep-20261010-hs_zezsz/`; original timing
remains under `.local/replacement-live-20261010-2xyl70i5/execution/clock-before-fault.json`.
The retainable Desktop export includes only selected nonsecret timing, test,
accounting and preservation evidence, the source diff and disabled package. No
credentials, footage, recipient identities or raw conversations are exported.

## Next step and rollback

Read `NEXT-CLOCK-CANDIDATE-SCOPE.md`. The next owner decision is approval of the
**disabled installation and harmless actual-account resource rehearsal**, followed
by review. It does not include a new maintenance clock, reporting keys or recording
collection. A later live trial needs its own unused identity, explicit scope approval
and actual fresh restoration-readiness reply. No second approver is needed for the
already intended scoped owner exception.

No live rollback is needed because nothing was installed or changed remotely. Keep
this branch and its commits; a separate worktree at the starting handoff provides
an easy source comparison without resetting or overwriting completed history.
Local test units were stopped by their harness. If interrupted, inspect the exact
unit recorded in `RESULT.json` and stop only that unit with `systemctl --user stop
<exact-unit>`. Retain evidence; no broad deletion or production rollback command is
part of this preparation.
