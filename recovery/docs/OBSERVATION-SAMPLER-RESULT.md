# Sentry sampler installation and observation result — October 9, 2026

**PASS for the approved observation milestone. Observation is disabled; temporary
reporting credentials are revoked; all four technical recording rows are PENDING.**

Vega installed the reviewed Sentry sampler and completed exactly one new finite
observation window. Thirteen consecutive reports qualified across **910.413222
seconds**, with measured growth, playable active samples and a natural segment
rollover for every expected slot, including slot 4. Reporting pause, stale-confidence
withdrawal, one fresh resumption and final cleanup all passed. No repair, recovery,
model invocation, notification, camera-setting change or deployment approval occurred.

This is real recording/receiver evidence, not a synthetic demo. It proves the
specified sampled observation path, not every-frame continuity, scene usability,
continuous-recording policy compliance, automatic repair or production readiness
of the entire recovery system. Physical scene/placement confirmation remains separate.

## Acceptance and exact window

| Check | Observed result |
|---|---|
| Reviewed sampler and imports | PASS; only Sentry's sampler source changed; actual bmess-ii import verified |
| Authenticated route while disabled | PASS; full SSH/forced-command/sudo/relay path returned `disabled=true` before enabling |
| Real normal authenticated intake | PASS; 14 HTTP 202 reports, IDs **5511–5524**, complete payload/digest/binding correlation |
| Timestamp precision | PASS; exact fractional observed/received values retained, all observed <= received; no clamping |
| Consecutive sampled gate | PASS; reports **5511–5523**, all four positive, **910.413222s**, all four natural rollovers |
| Normal evaluator/checklist | PASS; fresh evidence produced healthy/recording and four technical PASS rows |
| Reporting pause | PASS; same report 5523 became stale, all four states unknown and technical rows PENDING |
| Fresh resumption | PASS; report 5524 separately evaluated, all four rows returned to PASS |
| Independent local playback | PASS; all four active segments independently inspected/decoded locally afterward |
| Disable/revoke/final expiry | PASS; closed/revoked by 15:11:06.630285Z; final all-PENDING at 15:13:25.988949Z |
| Preservation | PASS; prior state/ledgers, human checks, credentials, recorder configuration, services and user TCP/22 grant preserved |

Task acknowledged **14:39:18Z / 10:39:18 EDT**; four-hour task stop 18:39:18Z.
Fresh window **`sentry-observation-20261009-1439`** was claimed once at
**2026-10-09T14:49:08.410375+00:00**. Its unchanged absolute deadline was
**15:19:08.410375Z / 11:19:08 EDT**, including cleanup. Both hosts closed after
at most **1318.217s (21.970min)**. Final preservation verification finished by
**15:13:44.221038Z**, about **24.60min** after the claim, within the approved window.
No timeout extension, automatic repeat or second window was used. This allowance
is consumed. Never rerun its manifest or a historical pilot helper.

## Accounts, source and exact changes

Worktree `/home/astro/Projects/bmes-observation-demo-20261008`, branch
`observe/sentry-sampler-20261009-1439`. Reviewed clean parent:
`2c08a76fcb0796399b90ef9a8aa30d172c28d57a`, including source review
`0218f68800d0f99d188d087130e541b541155586`. The sampler is inherited unchanged
from `1a4035a7dd16ebf2cc4aacb6fb000b6f9d12be84`; coordinator cadence correction
`2f068e38cd72477d98dec65dff44ffdf5bbb7a32` is included. No runtime source was
edited during this trial.

Staging/installation metadata records checkpoint commit
`f15dfb51d5c52b4d1234b6948efca13fb168a3ce`; the active-window checkpoint is
`2e06a2a2034e6da3ad2e4a05a2410aedc956d395`. The export manifest records the final
documentation commit. Downloads scope SHA256:
`b49762586060cb0e4b1b516ba03f427bea17e793e56a050348a0dd329fc300e1`.
No push, merge, publication, dependency upgrade or runtime upgrade occurred.

| Host/component | Actual wiring and change |
|---|---|
| Sentry | Admin ddropkick via SSH alias `sentry`; collector bmess-ii, UID/GID 1000, home `/home/bmess-ii` |
| Sentry source | Only `/home/bmess-ii/bmes-repair-pilot/recovery/active_video.py` replaced; root-owned 0644 |
| Watchtower | Admin astro at 100.96.25.43; receiver/relay/bridge ddk-watchtower, UID 999/GID 988, home `/opt/ddk-watchtower` |
| Receiver | `ddk-watchtower-field-receiver.service`, loopback `127.0.0.1:8792/field/report`, unchanged PID 2095187 |
| Bridge | `bmes-controls-bridge.service`, cwd `/opt/bmes-controls-bridge/current`, unchanged PID 2095193 |
| Recorder / Telegram control | Recorder PID 1767 and Telegram control PID 1147226 unchanged; no restart |
| Normal policy | Only Sentry's `normal_recording` section in `/etc/ddk-watchtower/blue-field-policy.json` bound to the new window, enabled temporarily, then disabled |

Sampler SHA256 before:
`ef938dddbf1c89f26fca00c98c61a1720a4b97dbb83a373bfe905168aff33182`.
Installed/final SHA256:
`05fddc363c97ce34fb66758c5df1ce7baed7bdf72c0334c329945c26459c1e37`.
The change places bounded ffmpeg seeking after input opening. One-thread decoding,
two-second samples, first-keyframe bound, 8/12-second subprocess limits and zero-frame
rejection remain in effect. Watchtower's unused sampler copy was not changed.

Four shared modules on each host and the Watchtower receiver matched the reviewed
hashes and were skipped. Receiver SHA256 remains
`b5cd42931391f53c82e93ee0198932148d9043a302d09cd54f39df44dce336bb`.
Full installed file hashes/owners/modes are in `INSTALLED-SOURCE-HASHES.json`.
No receiver, bridge, Gateway, bot or recorder refresh was required.

Root-only backups on both hosts: `/var/backups/sentry-observation-20261009-1439/`.
The Watchtower audit database copy used SQLite's consistent backup API. Never
restore that database over later reports, checks or approvals.

New per-host audit/staging directories are
`<repair-root>/observation-windows/sentry-observation-20261009-1439/`, under
`/home/bmess-ii/bmes-repair-pilot` and `/opt/ddk-watchtower/bmes-repair-pilot`.
They retain the disabled policy, immutable claim/closure, reviewed staged files and
cleanup audit. The root-owned Watchtower public gate is
`/usr/local/libexec/bmes-observation/sentry-observation-20261009-1439/report-ssh`;
the fixed private relay is the new Watchtower window's `report-relay`.
Both are inert without the removed reporting grant.

Temporary access used bmess-ii → astro@100.96.25.43, pinned host identity, the literal
`bmes-sentry-recording-report-v1` command, restricted source/key permissions and the
fixed ddk-watchtower relay. No PTY, forwarding or arbitrary command was granted.
Temporary key material, HMAC secret, sudo rule and authorized-key line are absent
after cleanup. They were never printed or exported. The owner's existing TCP/22
grant was not edited, duplicated or removed; its effective permission remains verified.

The two new `bmes-observation-sentry-observation-20261009-1439-close.service`
instances were armed before credential issuance, then disabled/inactive after
closure. No recurring collector/model timer or owner notification route was installed.

## Four-slot evidence and rollover

Configured, expected and observed slots are **1,2,3,4**. Existing IP/MAC/object/file
associations matched the mapping review. The current SETUP cycle remained
`4527399c-cf39-4aed-ab6a-6956b4dc573f`, unchanged since `2026-10-07T00:26:18Z`.
Six existing human PASS rows and **0/2 confirmations** remained unchanged.
Slot 4's tentative C211 identification and intended scene are not established by
decoding files. No deployment confirmation or inventory reduction was inferred.

Existing Manual(2) modes for cameras 1–3 and Detect(0) for camera 4, zero prebuffer,
900-second maximum segment setting, storage layout and retention were preserved.
Observed segment starts were approximately 901–902 seconds apart.

The qualifying range begins **14:50:15.001426Z** and ends **15:05:25.414648Z**.
Every intervening report is positive and correlated; no unknown was removed or gap
bridged. Report 5524 follows the deliberate expiry pause and is evaluated separately;
it does not extend or manufacture the qualifying range.

| Slot | Bytes added per ~35s window (all 14 reports) | Active frames per 2s sample | Rollover start within qualifying range | Reports witnessing rollover |
|---|---:|---:|---|---|
| 1 | 4,980,736–5,767,168 | 50 | 15:04:22.522369Z | 5522 → 5523 |
| 2 | 2,621,440–4,194,304 | 35–36 | 15:00:26.515520Z | 5519 → 5520 |
| 3 | 4,718,592–5,505,024 | 55–57 | 14:51:28.079474Z | 5511 → 5512 |
| 4 | 524,288–1,310,720 | 15–16 | 15:00:35.707604Z | 5519 → 5520 |

All 56 active camera/report samples decoded; none was missing or unknown in this
window. Each growth interval was about 34.998–35.005 seconds. Rollovers between
collections were proved by forward segment identity/start and playable new material;
they need not occur inside a single 35-second growth interval. Camera 3 also rolled
again during the deliberate reporting pause; that later segment belongs to resumption.

Active-sample timestamp warning observations totaled **48 / 23 / 157 / 19** for
slots 1–4. Corrupt-video, missing-parameter-set, truncated-container and other
categories were zero for these samples. Completed-clip warning-sample ranges were
**0–1 / 2–2 / 1–3 / 3–3**. These are repeated sampled observations, not counts of
distinct recording faults. Playable samples do not prove a fault-free timeline.

Independent local inspection at **15:11:03.567049Z** took **2.176s**, confirmed
recorder PID 1767 held the four active files, and decoded **50 / 35 / 57 / 16** frames.
It matched the resumed report's active segment identities and recording starts.
Footage, camera credentials, source URLs and raw recorder indexes stayed on Sentry.

Storage mount/baseline checks passed against the pinned recording volume:
**499,694,788,608 bytes** total, free space **334,291,894,272 → 333,824,991,232 bytes**
(**66.8992% → 66.8058%**) across accepted reports. Disk binding digest:
`3a54d325177c8bb5f9cd2dcae1c5ab559418af0e78367139979810a50373e2c3`.
Static inventory digest:
`3faac86c0822d044516bbe04060552ae6b567866d16fc52b88b25af33d23efb9`.
Deployment ID is this new observation window, not a claim that Sentry is DEPLOYED.

## Freshness, receipts and resource measurements

| Observed UTC | Evidence/report | Normal result / four technical rows |
|---|---|---|
| 15:05:29.602825 | 5523, age 4.189s | healthy / PASS |
| 15:08:48.835914 | Same 5523, age **203.422s**, no new report | unknown/degraded / PENDING |
| 15:10:58.442266 | Resumed 5524, age 87.228s | healthy / PASS |
| 15:13:25.988949 | 5524 after disable, age **234.774s** | unknown/degraded / PENDING |

Freshness stays **180s** and media age **1200s**. The existing guard updates cached
rows on its normal sweep, not exactly at second 180. Its actual stale evaluations
were 15:08:47Z and 15:13:05Z; the table records when the checks were observed. Any
future action gate must independently validate evidence age rather than trust a
cached PASS. No action was enabled here.

All 14 submitted payloads exactly match their stored receiver payloads and receipt
digests. `REPORT-RECEIPTS.csv` lists every ID, complete digest, exact observed/received
timestamp and collection time; `ACCEPTED-MEASUREMENTS.json` retains the nonsecret
measurement contract. Arrival minus observation ranged **1.351–2.329s**, including
transport and clock difference. No same-integer-second arrival happened in this
window; that boundary remains covered by isolated timestamp regressions. No timestamp
was rounded or clamped. Preflight bounded relative host clock error within two seconds
([-0.991392,+1.898613]s); no clock setting changed.

Collection elapsed **39.832–41.266s**, mean **40.501s**. The shortest observed
completion-to-next-growth-start gap was **35.464s**, above the 30-second minimum;
runs did not overlap. The 90-second collector/2-second kill bound and packet/decode
limits remained active. No manual-run CPUQuota is claimed.

Across 277 recorder-load samples: recorder CPU **169.620–205.541% of one core**
on 16 CPUs; load1 **1.052–5.851**, below the unchanged **400% / 12.8** stop limits.
Maximum child RSS was **81,936 KiB**; per-collection child user CPU **6.498–7.466s**
and system CPU **1.154–1.235s**. No load stop or recorder interruption occurred.

## Tests, preserved state and limitations

This task reran **31 focused tests PASS (1.061s)** and **254 recovery tests PASS
(10.722s)** against the unchanged reviewed source. Commands and recorded results
are in `TEST-RESULTS.json`. They are isolated tests, distinct from the live evidence.
The focused cases cover sampler behavior, installation bounds, coordinator behavior
and sequence rejection, including healthy endpoints separated by disqualifying
evidence. No synthetic malformed, replayed or negative report was sent to production.
This window produced no genuine stopped/unknown sample; negative measurement behavior
remains covered by those regressions and the preserved earlier trial, not a new fault test.

A separate local check revalidated all 14 retained payloads/receipts/stored fields,
timestamp ordering, SETUP/cycle/human state, collection separation and exact replay
of the qualification calculation. The pause and resumption were kept separate.
Its result is `RETAINED-EVIDENCE-VERIFICATION.json`; no production data was changed
by this verification.

Before/after comparisons passed for both old observation-window trees (including
staged files), Phase 2/3 state and budgets, Phase 3.1 root/audit hashes, admin access,
recorder objects/config, existing service identities, human rows and confirmations.
Phase 3.1 remains at its prior runtime with consumed allowances and intentional
unknown/open audit state preserved. No old manifest was executed.

The normal Sentry report count increased **18 → 32** only by these 14 reports.
Notification outbox (70), topology outbox (26), alert delivery (23), controls action
(0) and confirmation table contents/hashes were unchanged. Legacy monitoring stayed
active; unrelated policy sections were unchanged. Owner TCP/22 permission is retained.
The original checkouts and earlier Desktop exports were not changed.

## Stop, rollback and next milestone

No further stop action is needed. Both new policies and normal observation policy
are disabled, stop/closure markers are present, tracked temporary access is absent,
closure units are inactive/disabled, and four technical rows are PENDING. Strict
expiry evaluation remains installed. Reports, claims, backups and audit state remain.
This task leaves no active observation allowance and grants no repair, model or
notification authority. Existing unrelated monitoring/delivery remains intact.

If an operator needs to reassert closure for this consumed window, these commands
only close it; they cannot grant another collection allowance:

```sh
ssh -T sentry 'sudo -n /usr/bin/env --chdir=/home/bmess-ii/bmes-repair-pilot /usr/bin/python3 -B -m recovery.observation_window close --directory /home/bmess-ii/bmes-repair-pilot/observation-windows/sentry-observation-20261009-1439'
ssh -T astro@100.96.25.43 'sudo -n /usr/bin/env --chdir=/opt/ddk-watchtower/bmes-repair-pilot /usr/bin/python3 -B -m recovery.observation_window close --directory /opt/ddk-watchtower/bmes-repair-pilot/observation-windows/sentry-observation-20261009-1439'
```

Sampler rollback was dry-run successfully, **not applied**. It checks installed
and backup hashes and revoked access; on Sentry it restores the old sampler and
identical overlay backups, with no service restart or database restoration:

```sh
cd /home/astro/Projects/bmes-observation-demo-20261008
ssh -T sentry 'sudo -n /usr/bin/python3 -B - --directory /home/bmess-ii/bmes-repair-pilot/observation-windows/sentry-observation-20261009-1439' < recovery/deploy/observation_rollback.py
# Only if rollback is chosen, run the same command with --apply after the directory argument.
```

Keep the corrected sampler unless rollback is deliberately chosen. Do not run a
Watchtower rollback: no Watchtower source changed in this task. Never restore the
old audit database or erase the consumed window.

No access or physical intervention was needed to finish this authorized milestone.
Next: review this evidence, confirm intended scene/continuous-recording policy
(particularly slot 4), and complete normal human readiness through the legitimate
process, including the second eligible human. A camera-stop/repair pilot still needs
its own concrete maintenance approval, fresh baseline, new bounded action/model
allowances and notification authority. Recurring observation also remains unapproved.
Do not turn this technical PASS into a deployment confirmation or repair allowance.

Resume safely with `git status --short --branch`, this result and
`OBSERVATION-SAMPLER-CHECKPOINT.md`. The next executable task is review/preparation
for that separately approved milestone, not rerunning the closed observation command.

Retainable redacted export: `/home/astro/Desktop/BMES-Sampler-Observation-20261009/`
and the sibling ZIP. It contains measurements, receipts, source hashes, final safety
checks, tests, this report and a concise handoff; no footage, credentials or raw
conversations. Private audit artifacts remain ignored under
`.local/observation-20261009-sampler/`; do not export that directory wholesale.
