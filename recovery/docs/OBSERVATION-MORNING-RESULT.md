# Sentry observation integration — October 9, 2026 morning

**PARTIAL overall. The real authenticated reporting path, normal evaluation,
unknown handling, expiry/resumption and shutdown passed. The uninterrupted
all-four positive rollover acceptance gate did not pass. Camera 4's physical
identity/use still needs operator confirmation. No repair or recovery was attempted.**

Vega completed the single newly authorized window. Observation is **disabled on
both hosts**, temporary reporting keys/HMAC/grants are revoked, all four technical
recording rows are **PENDING**, and the owner-added TCP/22 grant is preserved.
This is a historical evidence snapshot, not a live monitoring display.

## What worked and what remains uncertain

| Acceptance | Actual result |
|---|---|
| Sentry → Watchtower TCP/22 as bmess-ii | PASS, fresh 0.160472s connection and OpenSSH banner; existing owner grant retained |
| Full reporting SSH/gate/sudo/relay while disabled | PASS, returned disabled=true before observation was enabled |
| Real HMAC-authenticated normal HTTP intake | PASS, 18 HTTP 202 reports 5493–5510; 5 healthy and 13 degraded |
| Payload, digest, identity and timestamp correlation | PASS for every report; complete fields preserved, exact fractional timestamps retained |
| Normal negative/unknown handling | PASS live: positive byte growth plus missing playback remained unknown/degraded and projected PENDING |
| Real measured growth and decoding | All four slots had measured growth; completed and active local video samples decoded; some active samples were insufficient |
| Consecutive all-four positive rollover gate | INCOMPLETE: cameras 1–3 obtained new accepted playable segments; camera 4's intervening segment lacked an accepted sample |
| Pause → stale confidence withdrawal | PASS, all four PENDING at report age 232.879826s; existing guard performed the update |
| Fresh reporting resumes | PASS, report 5510 accepted; next guard sweep returned four technical PASS values |
| Final disable/revoke/expiry | PASS, closed by 12:51:31.885837Z; keys/grants absent; final all-PENDING observed 12:53:32.912978Z |
| Human approvals, earlier pilots, unrelated delivery | Preserved by before/after state and digest checks |

The runner's `ACCEPTANCE COMPLETE` line means its finite checks finished; its saved
`all_four_rollover=false` and `full_positive_sequence=false` remain unchanged. No
failed gate was relabeled PASS. Initial reports did establish four technical PASS
values, but the report immediately before the deliberate pause had cameras 2/4
unknown. This is not an uninterrupted all-four healthy baseline.

Addam reported during the trial that physical camera 4 appears down/not used in this
setup, with confirmation pending. It remains **operator-reported down/not in use**
in this handoff. The configured recorder slot 4 nevertheless grew files and supplied
some decodable video, including the final resumed segment. These are distinct facts:
recording evidence does not prove that a physical camera is connected, correctly
mapped, or showing the intended usable scene. No slot was silently removed from
expected inventory, no camera was restarted, and no manual check was overwritten.

## Window, accounts and source

- Task acknowledged 2026-10-09T12:18:05Z; renewed four-hour stop 16:18:05Z.
- Window `sentry-observation-20261009-1218`: start **2026-10-09T12:24:32.776827+00:00**;
  immutable deadline **2026-10-09T12:54:32.776827+00:00**.
- Both hosts closed after **1619.106s** (26.985min).
  Cleanup units were disabled/inactive by 12:52:15Z; final expiry/preservation
  verification completed 12:53:45Z, before the 30-minute window ended.
- Worktree `/home/astro/Projects/bmes-observation-demo-20261008`.
- Branch `observe/sentry-observation-20261009-morning`; parent
  `2cdabe825637c45376f5714178f253fdddc64aa3`. No push, merge or publication.
- Sentry admin `ddropkick` via `sentry`; runtime `bmess-ii`, UID 1000, home
  `/home/bmess-ii`; observation root `/home/bmess-ii/bmes-repair-pilot`.
- Watchtower admin `astro@100.96.25.43`; runtime `ddk-watchtower`, UID 999/GID 988,
  home/root `/opt/ddk-watchtower` and `/opt/ddk-watchtower/bmes-repair-pilot`.
- Receiver `ddk-watchtower-field-receiver.service`, ddk-watchtower,
  `127.0.0.1:8792/field/report`; PID 2095187 remained unchanged.
- Bridge `bmes-controls-bridge.service`, ddk-watchtower, PID 2095193, cwd
  `/opt/bmes-controls-bridge/current` → existing release 16b6e92ed2bc9ab5.
- Existing `30-sentry-observation.conf` import drop-ins and actual-account imports
  verified. No receiver/bridge/recorder/Gateway/bot/host restart was needed this run.
- Actual shared runtime reused overlay 6602bb1d948aebf8afbd2aac2adad95c9f80570e on
  the earlier dccbc06 candidate; all nine shared overlay/receiver hashes matched.
  Other collector, decoder, guard and bridge dependencies also matched their records.
  Old RELEASE metadata was retained; this window's INSTALLED.json records reuse.

Source preparation commits:

| Commit | Meaning |
|---|---|
| `f4086e4b3ac4e30302c5e00d1e486102ee95cdfc` | New manifest-bound window, existing-source reuse without restart; actual staging candidate |
| `e02cbdaca7f4ecb5300ef41432e36a4df33f8fa4` | Disabled installation checkpoint before the one claim |
| `1a4035a7dd16ebf2cc4aacb6fb000b6f9d12be84` | SOURCE ONLY: bounded forward video sampling plus regressions; not installed |
| `2f068e38cd72477d98dec65dff44ffdf5bbb7a32` | Future local coordinator waits for installed guard cadence; not loaded into the already-running coordinator |

The export's EXPORT-MANIFEST.json records the final documentation commit. Original
worktrees and the prior morning/overnight Desktop packages are preserved.

## Exact changes and safeguards

No shared production source file was replaced. New per-host directories are
`<observation-root>/observation-windows/sentry-observation-20261009-1218/` containing
root-owned policy, claim, staged source/import tree, cleanup manifests and audit
records. Runtime-writable files only request closure or record collection completion.
The new root-owned public gate is
`/usr/local/libexec/bmes-observation/sentry-observation-20261009-1218/report-ssh`;
its fixed private relay is under the Watchtower window directory. The public gate
is reachable by astro without widening `/opt/ddk-watchtower` permissions.

Only the Sentry `normal_recording` section of
`/etc/ddk-watchtower/blue-field-policy.json` was switched to this window, enabled
for the trial, then disabled. Other policy sections are unchanged. Old root
collector/relay configs, old closure/claim records and repair stop markers are unchanged.

Temporary reporting used an expiring `from=100.122.49.102,restrict` key, pinned
Watchtower host key, fixed command `bmes-sentry-recording-report-v1`, no PTY or
forwarding, and one exact sudo transition to ddk-watchtower. Fresh HMAC material
stayed in scoped host files and was never printed/exported. Both independent root
cleanup services were armed before issuance:
`bmes-observation-sentry-observation-20261009-1218-close.service`.
They are now inactive/disabled. No recurring collector/model timer was installed.

Root-only backups on both hosts: `/var/backups/sentry-observation-20261009-1218`.
Watchtower's consistent audit database copy used SQLite's backup API. Never restore
that database over later reports, checks or approvals.

Every collection checked authoritative SETUP/cycle state; the receiver checked it
again inside its transaction. The binding stayed cycle
`4527399c-cf39-4aed-ab6a-6956b4dc573f`, state_changed_at2026-10-07T00:26:18Z.
No new window, reset, model allowance, action grant, owner route, notification or
production network change was made. The granted path remained the user-added
100.122.49.102 → 100.96.25.43 TCP22 permission. Its effective delivery and actual
SSH authentication were verified; the authoritative policy-editor revision was not
independently retrieved, and this task made no policy edit.

## Measurements and rollover

Configured and expected slots remain **1,2,3,4**. Observed rows cover all four.
Cameras 1–3 remain Manual(2), camera 4 Detect(0); zero prebuffer and existing segment
length remain unchanged. Intended continuous recording/physical slot 4 use is not
settled by these measurements.

Storage binding/mount checks passed. Capacity 499,694,788,608 bytes; free space
337,615,896,576 →337,121,968,128 bytes (67.5644% →67.4656%). Disk digest:
`3a54d325177c8bb5f9cd2dcae1c5ab559418af0e78367139979810a50373e2c3`.
Static inventory digest:
`3faac86c0822d044516bbe04060552ae6b567866d16fc52b88b25af33d23efb9`.
Camera-to-file mappings and footage remained on Sentry; only nonsecret measurements
and hashed clip references were exported.

| Slot | Bytes added per ~35s window, min–max | Accepted active frames per2s | Missing active samples | Growth-window rollovers | Timestamp warnings per active sample |
|---|---:|---:|---:|---:|---:|
| 1 | 4,194,304–4,743,075 | 30–30 | 1 | 1 | 0–0 |
| 2 | 1,527,135–1,835,008 | 20–20 | 1 | 2 | 0–1 |
| 3 | 4,718,592–5,028,927 | 55–58 | 0 | 1 | 0–0 |
| 4 | 488,997–1,048,576 | 16–16 | 13 | 1 | 1–1 |

Natural segment starts were approximately901–902s apart; completed sampled files
were approximately903–904s long. Camera 4's accepted samples skip its intervening
segment, so their1803.3s start-time difference spans two rollovers. The skipped
segment was independently decoded with the alternative method described below;
that did not replace or alter any accepted report.

The final independent local inspection at 12:51:28Z found Agent PID 1767 holding
all four active raw-MKV files open and decoded 30/20/57/16 frames. Camera 3 had rolled
again since the resumed report; the later local sample is correctly identified as
that newer segment. Opening a file/process state alone was not counted as playback.
Completed-clip warning-sample ranges were0–1/0–1/0–2/2–3 for slots 1–4. Successful
active samples retained timestamp warnings; corrupt/truncated/missing-parameter-set/
other categories were zero for those successful samples. Repeated warnings are
sample observations, not a count of unique faults. Sampled playable video is not
proof of a fault-free or continuous timeline, nor proof of physical-camera usability.

## Sampling limitation and prepared correction

Camera 4's segment starting12:30:17.949320Z had packet origin 0 and first keyframe
7.977s. At12:34:17Z the installed input-side-seek decoder returned exit0 but ZERO
frames. Returning unknown was correct. At12:35:42Z a separately bounded, read-only
output-side trim of the SAME hashed segment decoded 16 frames in0.1805s, with one
timestamp warning and no other diagnostic category. No camera or file was modified.

Local `recovery/active_video.py` now places `-ss` after `-i`, decoding forward to
that bounded keyframe. The <10s first-keyframe range,2s video sample, one thread,
8s packet/12s decode limits and external90s collector timeout remain unchanged.
This correction is **NOT INSTALLED**; neither its alternate result nor the later
local patch was used to manufacture a positive report during the fixed trial.

Installed decoder SHA256:
`ef938dddbf1c89f26fca00c98c61a1720a4b97dbb83a373bfe905168aff33182`.
Prepared decoder SHA256:
`05fddc363c97ce34fb66758c5df1ce7baed7bdf72c0334c329945c26459c1e37`.
Next deployment would require an explicitly approved change of that exact source
file, a host-local backup/hash guard, off-path runtime-account import/decoding check,
and a fresh observation allowance. Do not apply it through the consumed runner.
This correction alone cannot settle Addam's physical camera 4 report.

## Checklist timing and resource limits

The normal guard's installed cadence is120s; strict evidence age is180s. Stored
checklist rows update on the next sweep, not instantaneously at second180. The
observed withdrawal ages below expose that delay. Controllers must independently
validate freshness rather than treating cached checklist PASS as current evidence.

| Observation | Guard evaluated at UTC | Technical slots 1/2/3/4 | Report age when snapshot read |
|---|---|---|---:|
| Initial positive | 2026-10-09T12:25:52Z | PASS/PASS/PASS/PASS | 2.884s |
| Immediately before pause | 2026-10-09T12:47:00Z | PASS/PENDING/PASS/PENDING | 108.504s |
| Reporting paused | 2026-10-09T12:49:10Z | PENDING/PENDING/PENDING/PENDING | 232.880s |
| Fresh report resumed | 2026-10-09T12:51:20Z | PASS/PASS/PASS/PASS | 87.707s |
| Closed and expired | 2026-10-09T12:53:24Z | PENDING/PENDING/PENDING/PENDING | 216.545s |

The first polling helper had an80s nominal wait, shorter than the existing cadence.
Only local coordinator PID 105084 was paused12:46:38.466863Z–12:47:08.467079Z,
then resumed to let the guard process a valid negative report. Reporting was already
idle; no host service, evidence, timer, deadline or cleanup mechanism was changed.
The prepared future runner permits150s nominal polling while checking the same
absolute cleanup reserve. It was not hot-loaded into the running coordinator.

Collections took **39.525–40.748s**, with 35s measured growth,
>=30s between completed runs, no overlapping collectors and 90s external timeout
plus 2s child cleanup. Peak child RSS was**148,616KiB**; peak sampled
recorder CPU**191.084% of one core** and load 1
**5.739** on16 logical CPUs. Stops were set at recorder CPU>400%
or load 1>12.8, recorder disappearance, drift, delivery uncertainty or window fencing.
No systemd CPUQuota/memory cap is claimed. Independent camera 4 probes retained their
own short timing records. Relative Sentry-minus-Watchtower clock bound before the
trial was[-0.029391,+0.107798]s.

## Tests and preservation

- **235 recovery Python tests PASS**, final run 16.081s.
- All four earlier review areas:17 focused cases PASS (timestamp precision,
  structured receipts/outcomes, old optional playback, degradation/recovery routing).
- Two added video cases PASS: zero-frame successful exit remains unknown; generated
  synthetic live MKV with its first keyframe at 8s decodes20 frames read-only. This
  synthetic fixture validates the method, not an exact reproduction of the live bug.
- Two coordinator cases PASS: a125s guard response is accepted; cleanup reserve is
  never extended. Installer cases cover new manifest isolation, known receiver
  patch shape, actual wrapper boundary, and no replacement/restart for identical code.
- Initial direct module test launch lacked the test-directory PYTHONPATH; corrected
  focused invocation/discovery passed. No production fault was injected.
- Actual-account staging/import/gate checks passed; software rollback dry-runs passed
  on both hosts, unapplied. No package/runtime/dependency upgrade.
- Notification/outbox/staff-delivery/action/confirmation table counts and hashes are
  unchanged. Six human checks and 0 confirmations are unchanged; Sentry remains SETUP.
- Recorder PID 1767 and both recorder-config hashes match preflight. Phase3.1 files,
  prior observation window records, Phase2/3 policies, ledgers, consumed allowances
  and unknown reservations match their preflight hashes. No new model/action job.
- User network grant remains effective; admin authorized_keys baselines are restored.
  No local trial process or new recurring unit remains. No hardware shutdown occurred.

## Stop, rollback and next milestone

No live rollback is needed: observation is closed/disabled, its scoped credentials
are absent, strict expiry remains installed, and the four technical rows are PENDING.
The public wrapper/audit directories and root-only backups remain inert for review.

Idempotent close for THIS already-consumed window (never use it to reopen):

```sh
cd /home/astro/Projects/bmes-observation-demo-20261008
BMES_OBSERVATION_TASK_FILE=.local/observation-20261009-morning/task.json python3 -B -m recovery.deploy.observation_operator close
```

Guarded software rollback inspection, verified as dry-run:

```sh
ssh sentry 'sudo -n python3 -B - --directory /home/bmess-ii/bmes-repair-pilot/observation-windows/sentry-observation-20261009-1218' < recovery/deploy/observation_rollback.py
ssh astro@100.96.25.43 'sudo -n python3 -B - --directory /opt/ddk-watchtower/bmes-repair-pilot/observation-windows/sentry-observation-20261009-1218' < recovery/deploy/observation_rollback.py
```

`--apply` would restore only guarded saved source and the disabled normal-policy
section, then refresh only receiver/bridge. It refuses source drift, remaining
credentials or cached technical PASS. No database, human approvals or pilot ledger
is restored. Shared source is already identical to its backup, so applying this is
unnecessary. The prepared decoder change is local only; switching a CLEAN worktree
back to `observe/sentry-unattended-20261009` rolls back local preparation, not hosts.
Never reset/amend old commits, remove the user-added network grant, or rerun a used
trial/helper. Temporary observation shutdown does not stop cameras or hardware.

**Remaining owner decision:** confirm whether physical camera 4 corresponds to Agent
DVR slot 4 and whether it belongs in this deployment's expected inventory. Do not
quietly convert a configured four-slot policy into three slots. Resolve that mapping
and review the prepared sampler correction before the next production activation.
Any later observation needs a new explicit finite allowance; any camera-stop/repair
pilot remains separately gated by recording policy, legitimate deployment readiness/
second eligible human, fixed action/model budgets, manual restore and owner delivery.
No repair, model, camera-stop or notification authority is inferred from this result.

## Exact accepted receipts

Every payload and canonical digest is retained in OBSERVATION-MORNING-EVIDENCE.json.
Fractional times are original, not rounded or clamped. Real transport took more than
one second, so same-second ordering is covered by isolated regression, not claimed
as a same-second live arrival. Reports were not replayed into production.

| ID | observed_at UTC | received_at UTC | SHA256 |
|---:|---|---|---|
| 5493 | 2026-10-09T12:25:32.321204+00:00 | 2026-10-09T12:25:34.047597+00:00 | `a9cd38709ebe2f422aa94ca7db356fd1e9f6c9de22d812adea6539adf7e74d32` |
| 5494 | 2026-10-09T12:26:46.156532+00:00 | 2026-10-09T12:26:47.987872+00:00 | `4cb66e5ef0dc7544e2706617ccc2e263dfb2625f8b90420cd0eeaeb03ef83fc1` |
| 5495 | 2026-10-09T12:28:00.261875+00:00 | 2026-10-09T12:28:01.920838+00:00 | `418081c574b49ba01c9f13c968123866a8589e7cad0f1a4c9dc4e8ba533ac717` |
| 5496 | 2026-10-09T12:29:14.564148+00:00 | 2026-10-09T12:29:16.009875+00:00 | `1ddb4e9b46f22d72d54020176d03067e83fbd16e5b4531d2fbd5bea6050e644f` |
| 5497 | 2026-10-09T12:30:28.876046+00:00 | 2026-10-09T12:30:30.591028+00:00 | `6ac3d912903b6b3f42a41721ea9bc7e614fb899e64eb7b43c4e2f005c8a24404` |
| 5498 | 2026-10-09T12:31:42.809296+00:00 | 2026-10-09T12:31:44.279367+00:00 | `0ddb219d16a32397cd8f30e1da8c129d332bd4243d0993fa3f9bc58139c9f04b` |
| 5499 | 2026-10-09T12:32:56.344111+00:00 | 2026-10-09T12:32:57.908288+00:00 | `f87d5e222420eaa46d55b5975cc528a45ba76a605267f5814d3b4e9f5383ddda` |
| 5500 | 2026-10-09T12:34:10.499257+00:00 | 2026-10-09T12:34:12.109034+00:00 | `f9bf5892838074c54fc9a271a034284e546d775cee034e7c34c5299063ed810d` |
| 5501 | 2026-10-09T12:35:24.673522+00:00 | 2026-10-09T12:35:26.271490+00:00 | `58185b3143fcb41443d7d24d75664e3bc16e1ae0ffe0a4dc9de2faae5c7b4a5d` |
| 5502 | 2026-10-09T12:36:39.732740+00:00 | 2026-10-09T12:36:41.355489+00:00 | `dd4f97e5b181dc351b46f3b8aa1495bace48c1355f861d110b7e20d649d34338` |
| 5503 | 2026-10-09T12:37:53.895372+00:00 | 2026-10-09T12:37:55.489551+00:00 | `aae1b90d2934a480e90abe98fa461b05c47ac1b11aa175878f6fea7a063d1a14` |
| 5504 | 2026-10-09T12:39:07.986284+00:00 | 2026-10-09T12:39:09.550783+00:00 | `bfc26d035a521a3e44bd3e62fa5b8716151c1cd32349c528d3a7aee3b2e61eaa` |
| 5505 | 2026-10-09T12:40:23.426228+00:00 | 2026-10-09T12:40:24.925667+00:00 | `7cb516668e841320988b071ea4d78f5808c7236ef1bc6e4ebdd31f25f5742a28` |
| 5506 | 2026-10-09T12:41:37.814921+00:00 | 2026-10-09T12:41:39.450456+00:00 | `0b9b4e2fab40b628805920966e71c7a411daaa56766c0097bd9151febbacd9b0` |
| 5507 | 2026-10-09T12:42:52.644072+00:00 | 2026-10-09T12:42:54.403037+00:00 | `6d3c485f9c03542808bffd0337047261d6ee41ed1a0b044f42ced064b46606a2` |
| 5508 | 2026-10-09T12:44:07.018888+00:00 | 2026-10-09T12:44:08.801165+00:00 | `9b557906198ccfe09bac6f42a21021a579723395b682e41715f4a65655e64864` |
| 5509 | 2026-10-09T12:45:20.981581+00:00 | 2026-10-09T12:45:22.744962+00:00 | `0014a7a2b8060e84f3a41cb097e556facb2864358fa50d848996c784e0e0b536` |
| 5510 | 2026-10-09T12:49:56.368503+00:00 | 2026-10-09T12:49:58.297148+00:00 | `4dd18c10d195f2338dd13fadbc5af71f69801489ad8a01a48cef78a80306591a` |

Actual installed source/control hashes, owners and modes are in
OBSERVATION-MORNING-INSTALLED-FILES.json. The export includes the local source diff,
test logs and exact final commit; no credentials, footage, raw conversations,
private audit directories or database backups are exported.
