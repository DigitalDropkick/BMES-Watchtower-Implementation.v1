# Sentry mapping and acceptance review — October 9, 2026

**Preparation complete. No new live observation trial or installation occurred.**
Slot 4 is locally recording and remains included in the four-slot inventory.
The prepared sampler passed bounded off-path checks on Sentry. Acceptance now
requires an actual consecutive qualifying sampled sequence; green endpoints alone
cannot pass. Production observation remains disabled and credentials revoked.

Vega worked from the supplied Downloads review ZIP and the unchanged morning
checkpoint. Worktree `/home/astro/Projects/bmes-observation-demo-20261008`, branch
`review/sentry-mapping-sequence-20261009`, parent
`3893d3690c96095580e68ebce5acde69d8f6a6d4`. Source correction:
`0218f68800d0f99d188d087130e541b541155586`. The export manifest records the final
documentation commit. Nothing was pushed, merged or deployed.

## Actual source mapping

Read-only configuration, the recorder's existing TCP connections, kernel neighbor
entries and its local recording index agree on this mapping at 13:30Z (09:30 EDT).
This is a network-device association, not a physical placement/scene inspection.

| Recorder object | Configured ONVIF source | Observed device MAC | Existing recorder connection | Recording source / mode |
|---|---|---|---|---|
| 1 — Camera 1 | 192.168.8.241:2020 | B8:FB:B3:1B:63:51 | RTSP:554, two established | Raw Record / Manual (2) |
| 2 — Camera 2 | 192.168.8.147:2020 | 6C:4C:BC:9C:4A:A5 | RTSP:554, two established | Raw Record / Manual (2) |
| 3 — Camera 3 | 192.168.8.115:2020 | 6C:4C:BC:9C:49:20 | RTSP:554, two established | Raw Record / Manual (2) |
| 4 — Camera 4 | 192.168.8.203:2020 | B8:FB:B3:1B:6F:37 | RTSP:554, one established | Raw Live / Detect (0) |

All four have source selector 9, live profile selector 1, recording profile
selector 0 and zero prebuffer. The named recording modes were established from the
installed forms in the preparation audit; the recorder configuration hashes still
match. Slot 4 records the live source under its existing Raw Live setting. No stream
URLs, embedded credentials, media paths or raw index records are exported.

The four source addresses, MACs and recorder directory associations are distinct;
no duplicate source is indicated by those records. The index associates each clip
with ObjectTypeId 2 and its recorder ObjectId. That proves recorder association,
not independent visual uniqueness. Current discovery cache `device` list is empty
(last modified October 5); it supplies no serial/model or physical-location evidence.
No camera requests, discovery scan or cross-system investigation was performed.

Addam provisionally identifies slot 4 as a **C211** and directed that it remain in
testing if recording can be confirmed. That condition was met with a bounded local
check at **13:44:12–13:44:47Z / 09:44 EDT**:

- **524,288 new bytes over 35.004792s**, no file rollover/replacement ambiguity.
- Active indexed segment began 13:30:25.024221Z; a 2-second sample at offset 8.042s
  decoded **16 frames**. One timestamp warning; corrupt/truncated/missing-parameter
  and other warning counts all zero.
- Recorder PID 1767 held the file open and its read-only status said recording.
  Those corroborate the growth/playback measurements; they do not replace them.
- Configuration remained unchanged. This was a local filesystem/decoder check,
  **not a normal report, intake event, trial, repair, or fresh readiness PASS**.

All four expected slots therefore remain included. C211 model, serial, placement,
current scene quality and continuous-recording policy remain separately unverified.
They are not blockers for the proposed technical observation of the unchanged
four-slot inventory. Human deployment/coverage approval remains a later requirement.
No firewall reduction or additional login is needed for the present technical work.

## Actual-runtime sampler validation

Prepared source from `1a4035a7dd16ebf2cc4aacb6fb000b6f9d12be84` was compiled into
an in-memory module through existing administrative SSH and executed as
**bmess-ii, UID 1000**, using installed **FFmpeg 6.1.1-3ubuntu5**. No remote source
file, policy, marker, credential or service was changed. No collector/transport
entrypoint was invoked. Footage remained on Sentry.

| Local-file check | Installed sampler frames | Prepared sampler frames | Meaning |
|---|---:|---:|---|
| Slot 1 segment from 12:34:05Z, now finalized | 30 | 30 | Earlier live miss not reproduced after finalization |
| Slot 2 segment from 12:45:10Z, now finalized | 20 | 20 | Earlier live miss not reproduced after finalization |
| Slot 4 segment from 12:30:17Z, now finalized | 16 | 16 | Both now work; does not erase earlier zero-frame observation |
| Current active slots 1/2/3/4 at 13:33Z | Not rerun | 50 / 37 / 55 / 16 | Full prepared sampler succeeds on current host files |

All three finalized-file A/B comparisons had identical full-file SHA256 before
and after both samplers. These were immutable-file comparisons; the original
morning slot 4 probes occurred at different times while its segment was growing.
Do not call that earlier pair an immutable-file controlled reproduction. Slot 1/2
misses lack recorded packet/decoder diagnostics at the moment of failure, so their
precise causes remain unknown. The prepared method is validated on actual files;
its behavior at the next live rollover remains to be observed separately.

Every call retained the 8-second packet probe, first-keyframe <10 seconds, two-second sample,
12-second single-thread decode limit, zero-frame rejection, warning categories and inode/
size checks. Per-probe external timeout 45 seconds; local slot 4 growth check timeout 60 seconds.
Seven sampler checks took 0.305–2.085s each including their local setup/hash work,
6.441s total host elapsed; peak child RSS 148,612KiB. Slot 4's later growth check
took 35.314s and 63,296KiB peak child RSS. Recorded load 1 maxima 1.796 for sampler
checks and 2.854 for the growth check, below the 12.8 existing bound. No CPU quota
is claimed for these manual checks. No dependencies/runtimes were upgraded.

Exact sampler hashes:

```text
Installed, unchanged: ef938dddbf1c89f26fca00c98c61a1720a4b97dbb83a373bfe905168aff33182
Prepared, validated: 05fddc363c97ce34fb66758c5df1ce7baed7bdf72c0334c329945c26459c1e37
```

## Corrected source and evidence claims

| File | Result |
|---|---|
| `recovery/observation_acceptance.py` | Pure retrospective receipt/sequence evaluator; no network, keys, clock reads or writes |
| `recovery/deploy/observation_trial.py` | Pins installed policy; records collection ordinals; evaluates every pre-pause report; separates resumption; saves progress and schema-v2 result |
| `recovery/deploy/observation_install.py` | Includes Sentry sampler in backup, exact scope/hash checks, actual-account import check, replacement and installed ledger; WT scope unchanged |
| `recovery/deploy/observation_operator.py` | Uses the same role-specific file manifest as the installer |
| `recovery/tests/test_observation_acceptance.py` | 17 synthetic regression cases, including fully mocked coordinator execution |
| `recovery/tests/test_observation_install.py` | Two additional source-scope/replacement regressions |

The proposed stronger sequence requires **at least 900 seconds between first and last
qualifying observations**, positive measured growth over at least 30 seconds for every
slot in every included report, fresh playable samples consistent with the newest
recording timestamps, and an evidenced new segment for each of all four slots.
The 900-second minimum is a conservative proposed acceptance value tied to the configured
900-second segment maximum; it is inactive and must be included in the next approval.

Collection ordinals must be consecutive; receipt IDs and observed/received times
strictly increase. Each receipt must correlate to its complete validated payload
and digest within the fixed original window. Inter-report gaps may not exceed 180 seconds.
A new clip reference alone is insufficient: its recording start must advance and
be later than the previous sample check. Two different older clips do not count.
Unknown/stopped, malformed, stale, misbound, replayed, out-of-order or late entries
remain in the audit and break qualification. No timestamps are repaired or sorted.

A later uninterrupted qualifying sampled range can pass within the same deadline;
its exact report IDs, timestamps and rollover witnesses are identified. Earlier
negative evidence remains visible. Normal evaluator states are retained separately
from the stricter sequence conditions. Timestamp-warning counts are preserved.
This never proves every frame, physical usability, recovery or the whole trial's
uninterrupted health. The deliberate reporting pause cannot join two ranges.

Old ambiguous booleans `all_four_rollover` and `full_positive_sequence` are removed
from new schema-v2 results. Transport correlation, normal state, per-camera
rollover observations, exact qualifying ranges, freshness checks, physical scene
confirmation and pending cleanup verification are separate. Output says
`EXECUTION FINISHED; recording result PARTIAL` when qualification is incomplete;
it no longer says `ACCEPTANCE COMPLETE` in that case. Historical records are untouched.

## Verification and preserved live state

**254 recovery Python tests PASS (10.765s), including 31 focused tests PASS (1.106s).**
The original review's isolated counterexample was reproduced against its supplied
old harness. The corrected coordinator regression has healthy snapshots before
and after a pause plus intervening unknowns, and correctly returns PARTIAL.
Additional tests exercise later qualifying ranges, missing collections, report
gaps/order/replays, stale/future/late/malformed/binding/digest failures, genuine
stoppage, old video, retimed references, warnings, and guarded sampler installation.
All automated histories are synthetic; local generated video is not Sentry footage.

Offline re-evaluation of all 18 retained morning receipts confirms their digest/
field consistency, **not a new HMAC verification**. Pre-pause reports 5493–5496 form
only 222.242944s of consecutive positive evidence and no all-four rollover range.
Resumed report 5510 remains independently positive. New qualification correctly
remains false. Original PARTIAL, original flags/deadlines, evidence files and
Desktop export were not rewritten.

Final read-only host audit at 13:58Z confirmed:

- All 54 recorded installed-file hashes/owners/modes unchanged (25 Sentry, 29 WT).
  Recorder PID 1767 and both configuration hashes unchanged. Phase 2/3 state/ledgers,
  the Phase 3.1 tree and old closed window state remain unchanged.
- Sentry still SETUP in cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`; zero human
  confirmations; existing human checks unchanged. All four technical rows PENDING.
- Normal Sentry report count remains 18, latest 5510. Notification/action and
  confirmation table hashes unchanged. Existing monitoring continues.
- Both observation roots/windows remain disabled, repair pause/disable markers
  remain, cleanup services inactive/disabled, temporary reporting key/HMAC/sudo
  grant absent. Administrative key-file hashes unchanged. Owner TCP/22 permission
  still effective; no grant was added, duplicated or removed.

No model invocation, camera stop, repair, new notification, deployment, service
restart, role/state/approval change or recurring job occurred. No current demo or
trial process needs stopping. Structured evidence is in
`OBSERVATION-REVIEW-EVIDENCE.json`; receipt re-evaluation in
`OBSERVATION-REVIEW-REPLAY.json`.

## Remaining action

Read `NEXT-OBSERVATION-SCOPE.md`. The only requested next owner authority is the
reviewed **sampler-only Sentry installation plus one NEW bounded 30-minute
observation-only window**, including temporary reporting credentials and cleanup.
No additional access/firewall change is required. Do not execute the consumed
morning manifest or trial. Camera-stop/repair/model/notification testing remains
outside that proposed scope. Physical scene/coverage and continuous-recording
policy remain separate from the technical observation result.

Local rollback: with a clean worktree, switch to
`observe/sentry-observation-20261009-morning`; do not reset/amend completed history.
No live rollback is needed because nothing was installed. Future guarded sampler
rollback and stop commands are specified in the next scope.
