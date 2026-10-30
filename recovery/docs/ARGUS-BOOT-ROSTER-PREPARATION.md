# Argus boot roster: disabled source preparation

This is local implementation and synthetic regression coverage only. No boot
hook, timer, collector, reporting key, host installation, normal Watchtower intake
or notification route is enabled by this change. The current finite observation
continues to use its explicit six-view scope. Today's first retained inspection
was later than the boot-capture window; it cannot establish a boot baseline.

## Selected semantics

The owner's direction is to compare the devices and views present near the most
recent boot with the same identities five minutes after first check-in, then
freeze that exact set until another boot. `boot_inventory_capture.py` implements
the explicit `observed_boot_cohort` strategy, adapting a future authenticated
passive roster into the existing `boot_inventory.advance` gate.

The baseline is an exact mapping of opaque physical-device identities to opaque
view identities. Equal counts are insufficient. Five physical devices can have
six views when one device has two distinct streams. A duplicate recorder entry
for the same device/stream is rejected; a shared address cannot count as two
devices. Conflicting address/device identity is unknown, not a guessed grouping.

The adapter retains separate configured, enabled, observed, candidate and expected
sets. Enabled but unwitnessed legacy slots remain explicitly unadmitted; they do
not block the owner-selected observed cohort. A witnessed disabled recorder slot
is also unadmitted. Once formed, missing devices, missing views, replacements and
new arrivals produce an exact-set mismatch without reducing or enlarging the
frozen baseline. Only a genuinely newer boot can start a new qualification; the
previous state is returned for retained audit.

**Coverage limit:** an observed-at-boot cohort cannot discover a camera already
absent or failed before boot. Unadmitted configured slots are not declared healthy,
covered, approved or intentionally unused. Physical coverage and deployment
approval remain separate. A fixed expected site manifest would be needed to detect
pre-boot absence; it is not silently invented here.

## Presence contract and recording confidence

`project(policy, envelope, now)` validates the exact
`argus-passive-boot-roster-v1` schema. The trusted caller must authenticate the raw
report, bind its digest and actual receipt time, and validate its approved collector
identity before supplying the receipt. A boolean supplied by an untrusted sender
is not authentication. This pure module performs no authentication handshake.

The roster binds the actual host, boot UUID/start time, recorder instance, static
configuration/inventory, recording volume, separate observation deployment UUID,
and real Watchtower operational-state timestamp. It does not fabricate a human
deployment cycle. The future collector must bracket its reads to establish that
boot, recorder and configuration did not change during collection.

An admitted source witness requires all of the following within a bounded 1–90
second interval: positive bytes received on a verified recorder-owned source
socket; an unambiguous on-link device identity; and the associated view connected
and not connecting at both endpoints. Counters must not reset. Socket existence,
cached neighbor entries, API flags and a running process alone are insufficient.
Actual source addresses, MACs, stream URLs and credentials stay host-local. A
future collector must derive domain-separated opaque identities bound to this
host and retain stable physical/view identity semantics across boots. This adapter
validates the witness contract; no live source-witness implementation is claimed.

Presence only forms inventory. Every view's recording, byte-growth and playback
measurements remain unknown in these roster reports. Completed MP4 segments may
not be available within five minutes, so inventory formation does not wait for
playback. Separate fresh real recording measurements must satisfy growth,
decoding, storage and continuous-policy checks before recording confidence is
positive. Source presence never substitutes for those checks.

Socket-byte attribution is explicitly `physical_source_address`. Two views on one
camera may share the same positive device-level socket witness, with independent
connected/not-connecting flags for each view. This is not per-stream packet proof;
the separate recording collector must still measure and decode each view. A
connected-but-stalled view cannot gain recording confidence from this contract.

## Timing, defaults and durable state

All defaults remain `disabled`, `PROPOSED`, without approval. The five-minute
delay is fixed at 300 seconds after the first authenticated check-in. The proposed
initial capture window is 120 seconds after actual boot; capture outside that
window cannot be backdated. Report age is at most 180 seconds. The proposed minimum
is four physical devices, maximum five, maximum six views and one dual-view device.
The minimum remains an explicit approval choice, not an inference from “usually
four.” An explicitly approved minimum between one and five is supported by the
underlying gate; no automatic count relaxation occurs.

`advance_capture` returns the serializable gate state, a nonsecret classification,
and original roster digest. The initial check-in time and qualification deadline
survive JSON serialization, rejected reports and restarts. The existing core
rejects replay, future/stale reports, old boots and changed policy. Rejection never
replaces a frozen cohort. This module performs no filesystem writes: its caller
must atomically persist state, classification and audit before using any result.
The existing isolated intake already supplies protected SQLite transactions for
its recording schema; raw-roster admission and classification persistence are
explicit remaining integration, not an installed feature of that intake.

## Minimal next integration, still inactive

1. Approve the minimum physical-device count and initial capture interval for the
   next boot. Keep `observed_boot_cohort` and the documented pre-boot blind spot
   visible to the operator. No human scene approval is synthesized.
2. Rehearse the prepared `boot_source_witness.py` under the actual Argus runtime
   and verify socket ownership, source-device/per-view flag mapping, counter
   semantics, duplicate-IP handling and bounded resource use off-path. It
   enumerates configured/enabled definitions without copying the fixed 11–16
   roster; no startup trigger is installed. See the passive rehearsal section.
3. Wire authenticated raw-roster receipt into protected durable intake. Validate
   the raw digest before projection; atomically retain raw-report digest,
   normalized report, classification, gate state and rejections. Keep boot-roster
   and recording sequences in one ordered stream, or explicitly arbitrate them;
   independent streams must not race or reset the gate. Preserve the original
   trusted receipt time when projecting. Do not accept reports based only on a
   sender's claimed `authenticated` field.
4. Install an approved startup trigger for future boots that captures within the
   selected window, then takes the five-minute comparison. An unavailable
   collector, missing permissions or missed window stays unknown. Persist state
   across process restarts; a service restart is not a new boot. No historical
   baseline may be manufactured for today's boot.
5. Verify the next genuine boot and the independent recording measurements in an
   isolated view before any normal Watchtower alert/readiness integration. That
   normal integration needs a separate scoped delivery review because Argus is
   actually DEPLOYED. Source preparation does not grant recurring operation or
   staff notifications.

Local verification:

```sh
cd /home/astro/Projects/bmes-argus-baseline-20261030
python3 -m unittest recovery.tests.test_boot_inventory_capture recovery.tests.test_boot_inventory recovery.tests.test_isolated_observation recovery.tests.test_argus_observation_adapter -q
```

The focused suite covers authenticated contract checks, omitted witnesses,
configured/observed distinction, five devices/six views, exact-set changes, shared
addresses and duplicate streams, malformed/stale/future/replayed reports, stable
five-minute timing, newer-boot audit retention, late-capture rejection, and absence
of recording-confidence claims from presence alone. All fixtures are synthetic.

Rollback is removal/reversion of this additive local module, its tests and this
document before installation. No live rollback or process cleanup is needed.

## Finite passive rehearsal implementation

`boot_source_witness.collect_presence(policy)` now provides executable finite
source preparation. It defaults disabled/PROPOSED and requires an explicit
approved read-only policy with the reviewed helper hash, actual Argus machine
hash, static configuration hash and immutable issue/expiry times (maximum 90
seconds). It takes two snapshots separated by 10 seconds by default, at most 30,
with a 75-second monotonic budget. Run any actual-host rehearsal within an external
90-second timeout; no automatic retry is implemented.

The fixed actual boundary requires root on `bmesecurity-SER` with the existing
`bmesecurity` UID1000 account, root-owned active `AgentDVR.service` and its
`/opt/AgentDVR/Agent` executable. Read-only inputs are procfs boot/PID/start-time
and FD ownership, `ss -tinHe4 state established`, kernel `ip -j route get` and
`ip -j neigh show`, saved build7190 camera definitions, and the exact loopback
`/command/getObjects` endpoint. There are no ping/ARP probes, camera stream opens,
camera commands or network-rule changes. `ip route get` is a local kernel lookup.
The helper neither writes files nor sends a report.

Stable inode, kernel socket cookie, local/remote ports and endpoints, and two
recorder-owned FD observations bind each counter. Changed/replaced sockets,
decreasing/missing counters, non-direct routes, absent/conflicting neighbor
identity or missing view flags yield fixed unknown reasons. Usable cached neighbor
metadata is accepted only together with actual positive recorder-owned source
traffic and matching identities at both bounds; a cache entry alone never passes.
This establishes a passive network-device identity, not a cryptographic hardware
attestation. Source addresses, MACs, paths and credentials are omitted from output.

Device and view hashes intentionally match the existing Argus collector's
canonical rules. The new static enumeration hash covers all configured view
definitions and differs from the finite collector's selected live-group inventory
hash. It therefore requires a fresh approved collector/inventory binding and new
state. Never attach it to a consumed finite trial or silently mix old state.

The sanitized retained metadata fixture confirms 14 configured slots/11 enabled
at the earlier inspection, including enabled legacy slots; source URLs and all
credentials were omitted. It is structural test evidence, not current presence.
All retained `settings.schedule` flags were true with zero global schedule entries;
the new witness uses the installed-build evidence in
`ARGUS-SCHEDULE-SEMANTICS-7190.md`: integer Constant6 with a verified empty entry
list permits either actual boolean flag. Missing/malformed flags or entry lists
stay unknown, and nonempty schedules remain outside this classification. The
actual boundary verifies the exact inspected Agent binary SHA256 before relying
on these semantics. Existing reports are unchanged.

The helper exports actual recorder-start time separately from boot time. A later
recorder start must not be called evidence of presence at boot. Before installing
a future startup hook, measure the real startup sequence and approve a feasible
capture rule; 120 seconds remains a proposal. Today's late capture stays unknown.

## Exact one-shot off-path rehearsal

The separately tracked `recovery.deploy.rehearse_boot_witness` driver performs
one SSH call to the pinned Argus host/user, using existing access and strict host
keys. It verifies the two reviewed Python source hashes locally, loads the exact
bytes into sealed Linux memory files on Argus, and executes them with `__file__`
pointing at the sealed memory descriptor. It installs nothing and writes no remote
file. Source-file hash verification therefore remains effective in memory.

The driver first takes a read-only current snapshot, pins its process/boot and
static configuration for this rehearsal, and runs exactly one ten-second source
comparison. This is a current observation binding, not an approved production
inventory or a claim about presence at boot. The immutable issue/expiry interval
is 90 seconds including preflight, with an external 90-second timeout plus two
seconds kill grace. Process limits are 256MiB address space, 20 CPU seconds,
nice 10 and the helper's 75-second monotonic budget. A local create-only claim and
result retain an unknown result on timeout; the directory cannot be rerun.

After the recording trial has closed and this exact rehearsal is approved:

```sh
cd /home/astro/Projects/bmes-argus-anthropic-20261030
# Use an existing private 0700 parent and a NEW child; never a consumed directory.
python3 -B -m recovery.deploy.rehearse_boot_witness --execute-approved-passive-rehearsal --directory "$PWD/.local/argus-20261030/passive-witness-once"
```

Only allowlisted measurements, hashes, timing/resource values and fixed failure
reasons enter `result.json`. Transport output is retained as hashes/lengths, not
arbitrary stderr text. The result has `installed=false`, `boot_qualification=false`
and `report_sent=false` even when current source witnesses are observed. No normal
Watchtower data, prior trial, allowance or approval is modified. No cleanup beyond
normal process exit is needed; no daemon or hook remains running.
