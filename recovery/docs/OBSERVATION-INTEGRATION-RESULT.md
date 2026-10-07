# Sentry observation-only integration — execution result, October 7, 2026

Prepared for Addam / Digital Dropkick by Vega. **BLOCKED: installation completed,
but authenticated integration did not pass. All observation and repair controls
are now disabled; new reporting credentials and grants are revoked.**

Sentry could not establish TCP/22 to Watchtower at `100.96.25.43`. No normal Sentry
report was accepted. Independent local recording work was completed within the
approved window; it is not a substitute for receiver/evaluator integration, repair,
recovery, or proof of a fault-free continuous timeline.

## Authority, revisions and execution window

The approved scope was `OBSERVATION-ONLY-INSTALLATION-SCOPE.md`, with explicit
reporting credential provisioning, receiver restart and necessary bridge refresh.
No camera stop, repair, model call, action grant, recurring collector/controller
unit, owner-route patch, new pilot notification, staff permission or operational
state change was performed. Existing recorder, Gateway, Telegram bot, storage,
retention, camera configuration and monitoring timer were preserved.

- Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
- Branch: `prepare/sentry-repair-pilot-20261007`.
- Approved/installed candidate: `dccbc06fbb30a942a92835d9d273e9065dce8723`.
- Included four-review correction: `5f989ae65be03fb9d057ec2ccfa830bdf190e9fa`.
- Worktree was clean before preparation; no existing work was overwritten.
- Original checkout remains clean at `91035608d1997da5ddd9909f5ebe38b00966ebd7`.
- Window started **2026-10-07T23:26:52.246683+00:00**, absolute deadline **2026-10-07T23:56:52.246683+00:00** (1800s; not extended).
- Watchtower observation stopped **2026-10-07T23:29:38.080616+00:00** after transport failure.
- Sentry's remaining local-only collector scope closed **2026-10-07T23:46:28.088504+00:00**, before the deadline.
- A one-time shutdown process on each host enforced the same absolute deadline; no systemd cleanup/collection timer was installed.
- The following local documentation commit records this execution. Resolve its full ID with `git log -1`; the Desktop export manifest records it exactly. No push or merge.

## What was installed

| Component | Actual account / wiring | Final state |
|---|---|---|
| Sentry collector | `/home/bmess-ii/bmes-repair-pilot`; root-owned source; runtime `bmess-ii` UID 1000; SSH administration `ddropkick`; existing recorder `/home/bmess-ii/agentdvr` | Disabled; no recurring unit; reporting key/HMAC absent |
| Watchtower shared evidence / relay | `/opt/ddk-watchtower/bmes-repair-pilot`; runtime `ddk-watchtower` UID 999; SSH administration `astro` | Disabled; root/state DISABLED and repair pause retained |
| Normal receiver | `/opt/ddk-watchtower/app/field_report_receiver.py`; `ddk-watchtower-field-receiver.service`, `ddk-watchtower`; loopback `127.0.0.1:8792/field/report` | Corrected patch installed; existing service active |
| Normal guard | `/opt/ddk-watchtower/app/blue_field_guard.py`; existing `ddk-watchtower.service` scheduled pipeline | Strict evidence path installed; four technical rows PENDING |
| Bridge | `bmes-controls-bridge.service`, `ddk-watchtower`; cwd `/opt/bmes-controls-bridge/current` → `/opt/bmes-controls-bridge/releases/16b6e92ed2bc9ab5` | Reviewed `vendor/blue_field_evidence.py` installed; service active |
| Import wiring | `30-sentry-observation.conf` drop-in for receiver, bridge and existing monitoring service; `PYTHONPATH=/opt/ddk-watchtower/bmes-repair-pilot`, `PYTHONDONTWRITEBYTECODE=1` | Installed; verified in active receiver/bridge process environments |
| Policy | `/etc/ddk-watchtower/blue-field-policy.json`: Sentry slots 1–4 and bound v3 normal policy only | Observation mode disabled; other system policy unchanged |

Off-path patch application used zero fuzz. New dependencies imported under both
actual runtime accounts, including the actual bridge account. The initial staging
test caught copied-file permissions, which were corrected before replacement.
The legacy receiver binds its listener at module import, so its final off-path
check compiled the file and loaded imports/definitions without starting a listener;
the reviewed handler's isolated tests covered execution. The bridge imported fully.
No candidate business/runtime source was changed during installation. Root-owned
report-command wrappers and one-window shutdown/rollback helpers were added as
installation glue; these helpers are outside the reviewed candidate commit. Their
exact hashes are in `INSTALLED-FILES.json`, and their source snapshots are included
in the export under `operator-helpers/`. They do not install a repair worker.

Only the receiver and bridge were restarted. Their systemctl restart commands took
0.039s and
0.040s, respectively;
these are command durations, not a measured client interruption guarantee. The
existing monitoring timer remained enabled/running and its subsequent sweeps succeeded.

## Reporting failure and acceptance status

The fixed sender ran under `bmess-ii`. Its first run lasted
**42.092s**, returned `delivered=false`, and created
no production report. A bounded SSH check reproduced:
`ssh: connect to host 100.96.25.43 port 22: Connection timed out`.

Watchtower was online in Sentry's Tailscale peer state and TSMP ping succeeded.
The route used `tailscale0`; Watchtower's UFW SSH allow rule covered the source.
A subsequent bounded TCP connect also timed out, while a 10-second header-only
capture saw no matching SYN on Watchtower's Tailscale interface. No packet payload
was exported. This supports a failure in the path/access policy before SSH
authentication; it does **not** identify the exact cause or policy rule. No networking,
firewall, Tailnet policy, SSH daemon configuration or alternate transport was changed.

The temporary key was restricted to the literal report command, with no PTY or
forwarding, an absolute key expiry, and a root-owned wrapper enforcing the current
SETUP cycle and deadline. The new HMAC was generated on Sentry and streamed through
the existing authenticated SSH connections without a local file, argv, environment
or tool-output secret. Private key material stayed on Sentry. Host-key material was
pinned from the already authenticated Watchtower host. Authentication from Sentry
remains unverified because its TCP connection never completed.

| Required result | Result |
|---|---|
| Authenticated HTTP 202, report ID, matching sender/receiver digest and complete fields | **BLOCKED — accepted Sentry report count 0; IDs/digests/arrival timestamps: none** |
| Real receiver subsecond `observed_at <= received_at` | **Not demonstrated live**; corrected code installed and isolated regression passed |
| Natural rollover / playable local recordings | **Observed locally** over 956.607s in 14 windows; all four changed segments |
| Normal evaluator and checklist on arriving real reports | **BLOCKED**; local deterministic assessment was recording for all four in every retained window |
| Positive confidence expires after >180s pause, then resumes on fresh arrival | **Not demonstrated**; there was no accepted positive baseline to expire or resume |
| Missing/disabled evidence cannot leave cached technical PASS | **Observed**: all four technical rows PENDING after strict guard installation and throughout shutdown |
| Malformed, future, replay, old optional playback, negative reports | Passed isolated source-derived handler regressions; no synthetic production reports were injected |
| Disabled controls, credential revocation, prior state and notification preservation | Verified by final host audit |

## Real recording observations

Expected, configured, enabled and observed camera IDs were all **1, 2, 3, 4**.
Agent DVR remains build 7390. Cameras 1–3 use named mode Manual (2); camera 4 uses
Detect (0). Zero prebuffer and configured 900s segments were preserved. This window
observed camera 4 recording; it does not settle whether its configuration guarantees
the owner's intended continuous policy during quiet periods.

Binding: SETUP cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, state unchanged since
`2026-10-07T00:26:18Z`; observation identifier `sentry-observation-20261007-2325`;
inventory `sentry-four-camera-3faac86c0822d044`. Static inventory digest:
`3faac86c0822d044516bbe04060552ae6b567866d16fc52b88b25af33d23efb9`.

Recording volume: mounted ext4 root `/dev/mapper/ubuntu--vg-ubuntu--lv`, UUID
`e520a194-0f1e-4bdb-a220-8ef24188e322`; identity digest
`3a54d325177c8bb5f9cd2dcae1c5ab559418af0e78367139979810a50373e2c3`. Total **499,694,788,608 bytes**.
Available storage moved from **378,989,260,800** to
**378,735,927,296 bytes** (75.7935% free).
Mount/baseline checks remained true. Footage, local recording paths and recorder
index contents remained on Sentry; exports contain measurements and binding digests.

Each growth window was approximately 35s. Active raw MKV samples decoded two seconds
of video locally using one thread and fixed subprocess limits. The table's byte range
is per measured window, not total bytes or a claim covering the gaps between windows.

| Camera | Existing mode | Growth bytes/window | Active decoded frames/sample | First → last segment start UTC | Rollovers inside a growth interval | Completed-clip warning-sample counts |
|---|---|---:|---:|---|---:|---|
| 1 | Manual (2) | 4,194,304–5,045,792 | 30–30 | 2026-10-07T23:29:44.973423+00:00 → 2026-10-07T23:44:47.567668+00:00 | 1 | [0, 2] |
| 2 | Manual (2) | 1,310,720–1,835,008 | 20–21 | 2026-10-07T23:25:02.160324+00:00 → 2026-10-07T23:40:04.030201+00:00 | 1 | [0, 1] |
| 3 | Manual (2) | 2,359,296–3,010,977 | 30–30 | 2026-10-07T23:16:43.479062+00:00 → 2026-10-07T23:31:44.877592+00:00 | 1 | [1] |
| 4 | Detect (0) | 524,288–1,048,576 | 20–21 | 2026-10-07T23:25:51.675274+00:00 → 2026-10-07T23:40:52.947316+00:00 | 0 | [1, 2] |

Camera 4's rollover occurred between collection windows; new clip identity/start
time and positive measurements on both sides establish a natural segment transition,
not measured growth through that entire gap. All active-sample warning categories
(timestamp, truncated container, corrupt video, missing parameter set, other) were
retained in the exported measurements; each category totaled **0** across the 56
active samples. Completed-clip warning counts above are
separate and may repeat checks of the same older clip; they are not unique defects.

A separate bounded local playback check at **2026-10-07T23:47:53.607187+00:00** decoded the then
current files and checked their association with the recorder's open file handles.
Its four clip references, recording times, frame counts and diagnostic categories
are in `EXECUTION-SUMMARY.json`. This independent read took
1.906s. All four samples were from raw MKV files still held open by the recorder;
decoded frame counts were **30 / 20 / 30 / 20**, with all five warning categories
zero. Camera 3 had naturally advanced again by that independent check. Neither
these samples nor old completed clips
constitute repair evidence or proof of a clean continuous timeline.

Collection elapsed range: **36.626–36.874s**; child CPU time
**6.629–8.322s** per run; maximum child-process RSS
**81,020 KiB** (not aggregate cgroup memory). Recorder CPU observations were
166.5–169.1% of one core
on a 16-logical-CPU host. Recorder PID stayed **1767**.
The external 90s limit plus 2s kill bound remained in place; no run overlapped and
each next run waited at least 30s after completion. The proposed systemd CPU/memory
caps were not active in these foreground runs. Resource observations did not trigger
early collector cancellation. Recorder PID and configuration stayed unchanged.

Persistent SSH timing probes bounded Sentry minus Watchtower clock offset to
**-0.064657 to 0.068410s**
at that observation. This is a quantified point-in-time bound, not a guarantee for
a future repair; repeat clock preflight then. No clock was changed.

### Retained local measurement timestamps and digests

These are **local-only** measurements, with no receiver report ID or received_at.
`LOCAL-MEASUREMENTS.json` retains their complete measurement contract and resource
observations so the digests can be recomputed; no signature/key is included.

| Window | Observed UTC | Elapsed | SHA-256 of canonical measurement payload |
|---|---|---:|---|
| Local 01 | 2026-10-07T23:31:05.653541+00:00 | 36.874s | `0bc859d17b0e30a287a46b44e06568ac825646d822049f42665a9ca27425efb9` |
| Local 02 | 2026-10-07T23:32:16.301522+00:00 | 36.649s | `2bb5cc6f780b098471657696464592bdf5e6a20f0204794b657bf9e46550c8ef` |
| Local 03 | 2026-10-07T23:33:27.039318+00:00 | 36.626s | `a66edecbf5a4ce4d0f5b31450bfed95b9277bbeb7b03eebe2edb274f5b606902` |
| Local 04 | 2026-10-07T23:34:38.333492+00:00 | 36.655s | `48f436eaf5114ccf536ac3b9787881282aacd62890afa64bd1dcb9f5f4af95a8` |
| Local 05 | 2026-10-07T23:35:49.136076+00:00 | 36.630s | `97ba93b0ca0cf65d2a1a8143bf3f6ae5cc5f06d2c496776d07992db918a7f6a4` |
| Local 06 | 2026-10-07T23:37:00.046212+00:00 | 36.630s | `7962e813a0b8418e1bd184e80345b7fd2ac146c7eef5c87da2563d0a2290f03c` |
| Local 07 | 2026-10-07T23:38:10.384853+00:00 | 36.636s | `88a979db1317aad647f56c84b74a7fc97d4e5a125df9af413a8673d4628d90c8` |
| Local 08 | 2026-10-07T23:39:21.299590+00:00 | 36.643s | `82c0806a7f5bab20702e15917650a1c54ce27eb9ae9f37a232ccc3d0a652b375` |
| Local 09 | 2026-10-07T23:40:31.831020+00:00 | 36.747s | `65680b1dc451e37a9d5f1948d751011418c01e5a8fd8a9632a43ba76255728aa` |
| Local 10 | 2026-10-07T23:41:41.638639+00:00 | 36.724s | `fda0f5d650d0a1944eb471c3913bb754d4a884da0ed7fd9ee8e8e6a42966b851` |
| Local 11 | 2026-10-07T23:42:52.201625+00:00 | 36.737s | `0f4bcd47fc8c8125ec0ae85d7e70e0d599c1e16ee1087603fff8350fac27b9df` |
| Local 12 | 2026-10-07T23:44:03.700466+00:00 | 36.746s | `592cf412264fd4c54b1e6d6ed9c79f472c7972b7c0a7e89bfff47829db55fc1a` |
| Local 13 | 2026-10-07T23:45:14.818095+00:00 | 36.807s | `1730e1aefd42d6e049b1caf6a01fcfc8731e8863d3bf7d7df9ffab14ad4fd03f` |
| Local 14 | 2026-10-07T23:46:25.505110+00:00 | 36.845s | `a9d534c228837321cc9a75f693eeaaa4be13f435a8487b49c6b974d4b6fd467f` |

## Checklist, audit and final disable state

Before installation there were seven PASS rows, including manually marked recording
1; recording 2/3/4 were PENDING. After strict projection, the four recording rows
became **PENDING**, source `recording_evidence`. The other six human/live-view/Telegram
rows stayed byte-for-byte unchanged and PASS. Confirmations remain **0/2**; no role,
operational state or SETUP cycle changed. The old pilot never granted a technical PASS.

At final audit, notification outbox rows were **49 → 49**, topology notification rows
**25 → 25**, and staff delivery rows **22 → 22**. Their sent/attempt state was unchanged,
not merely their counts. Controls actions remained **0 → 0**. The owner-route patch,
Telegram bot, staff alert code and readiness approval code were not modified.

Both new roots retain repair DISABLED and pause markers; their pilot-state directories
contain only stop markers, with no new allowance or incident ledger. Observation
markers are present and configs are mode disabled. New report private/public key,
both HMAC copies, forced grant and its exact sudoers rule are absent. Existing
authorized-keys files and Sentry known_hosts match their pre-change hashes.

All Phase 3.1 files match the current preflight byte hashes (30 Sentry / 34 Watchtower
files). Older Phase 2/3 manifest, policy, ledger and reservation checks also match
the retained earlier audit. Their consumed allowances, original unknown sentinel,
retained isolated incident and original deadline were not reset or reused.

## Verification and exact installed hashes

Before replacement: receiver regressions **6/6**, structured receipt/outcome **8/8**,
pilot routing **7/7**, supporting preparation/evidence **20/20**; full recovery suite
**185/185** passed. These are isolated/synthetic tests. Actual-account imports,
zero-fuzz patch compatibility, live source hashes, service state, real read-only
recording observations and final audit are distinct evidence. No mocked result is
reported as real repair or recovery.

| Installed source/config target | Final SHA-256 |
|---|---|
| Both new roots: `recovery/__init__.py` | `cee6d2c6c2cd6c994ab69a47905eb0ec80dadce5e26e4d2e97739c9379b433f1` |
| Both new roots: `recovery/normal_transport.py` | `05287f50e586f6d3f988c27c2cd92ce1975698e0361dfe4dae23b386b95a7389` |
| Both new roots: `recovery/normal_collector.py` | `e08245cd5e67fb0bdf763c875c1266b3b638a1e92192f1cf2ad55cac9f265ab2` |
| Both new roots: `recovery/normal_evidence.py` | `1d60a0ec2e98e82b41978b12aa1d592508b7ed3b3950edfed3cac6e24b53375b` |
| Both new roots: `recovery/active_video.py` | `ef938dddbf1c89f26fca00c98c61a1720a4b97dbb83a373bfe905168aff33182` |
| Both new roots: `recovery/recording_evidence.py` | `b20d857bf9d0f48c3a2593a61e362125b211abf3ba37b87218333279076bf2c7` |
| Both new roots: `recovery/evidence_ingest.py` | `1513f91ab1790e7b7eed245fbd2c9c6933ab214c565379483ffe74ca2c7a2461` |
| Both new roots: `bridge/vendor/blue_field_evidence.py` | `5aabb49d13a35cb5298d17b9c28256f110e1928ab5749633238af86c0fe25a14` |
| Both new roots: `recovery/staged/sentry_normal_guard.py` | `bb2205bcd1fe89757009958f71ad220a962fa733cbe03fc12adf77211383a0e4` |
| Both new roots: `recovery/staged/sentry-normal-receiver.patch` | `3b8ae94b8f962f5cf030cffeef08dcf87ef13555106e29cd9d8ab2699da013ac` |
| Both new roots: `recovery/staged/sentry-normal-field-guard.patch` | `1c3f43eaedf3c06627db56bbbb81634184a4760dd872155c04d1526ed8bece13` |
| Watchtower: `/opt/ddk-watchtower/app/field_report_receiver.py` | `d1efabd635ba0700661843ec11aab098b2c1b85a6cb2e2c4f8e0a524bd8865e8` |
| Watchtower: `/opt/ddk-watchtower/app/blue_field_guard.py` | `83aa4f9f3a21c5efdb34f445ed7e34ecb8b8f1245691824feb0b66fa22336159` |
| Watchtower: `/opt/bmes-controls-bridge/releases/16b6e92ed2bc9ab5/vendor/blue_field_evidence.py` | `5aabb49d13a35cb5298d17b9c28256f110e1928ab5749633238af86c0fe25a14` |
| Watchtower: `/etc/ddk-watchtower/blue-field-policy.json` | `355a357d3d97b22e5f02a644022189168b4fbc8e523afdd62034e5f18175cd17` |
| Watchtower: `/etc/systemd/system/ddk-watchtower.service.d/30-sentry-observation.conf` | `64a764fb0c133a5b066f9431d52635193b50cf9c45148939dca4d23b456b0c20` |
| Watchtower: `/etc/systemd/system/ddk-watchtower-field-receiver.service.d/30-sentry-observation.conf` | `64a764fb0c133a5b066f9431d52635193b50cf9c45148939dca4d23b456b0c20` |
| Watchtower: `/etc/systemd/system/bmes-controls-bridge.service.d/30-sentry-observation.conf` | `64a764fb0c133a5b066f9431d52635193b50cf9c45148939dca4d23b456b0c20` |
| Sentry new root: `repair-disabled.json` | `9b45c6d65881937fac66c46c59255604f02e17147cceb85ed118a50c60c6e738` |
| Sentry new root: `collector.json` | `579b1cda87abbafc23b815f83218e84ecfdb45787db85a7141a6761728b29d95` |
| Watchtower new root: `repair-disabled.json` | `9b45c6d65881937fac66c46c59255604f02e17147cceb85ed118a50c60c6e738` |
| Watchtower new root: `normal-evidence.json` | `c73687dedfe1d2296d67d46142430b1a7864965fb456b2e696ae930c8b013bca` |

`INSTALLED-SOURCE-HASHES.json` supplies the same machine-readable manifest.
`INSTALLED-FILES.json` lists every retained additive file with its hash, owner and
mode (25 Sentry / 39 Watchtower entries, plus a private credential-revocation record
on each host whose contents are not exported). The one-time shutdown processes
have exited. No collection process or newly scheduled unit remains.
Root-owned backup directory on **each** host:
`/var/backups/bmes-observation-20261007T2325Z` (0700). Watchtower retained SQLite API
backups `watchtower.db` and `watchtower-window-start.db`, original app/policy/bridge
and unit/drop-in files, plus pre-change hashes. Backups and accepted audit history
stay host-local. Never restore either database over newer reports or human work.

## Stop, rollback and next exact task

Observation is already stopped. These idempotent commands disable it and revoke
only credentials tracked for this window:

```sh
ssh sentry 'sudo -n /usr/bin/python3 -B /home/bmess-ii/bmes-repair-pilot/cleanup_observation.py'
ssh astro@100.96.25.43 'sudo -n /usr/bin/python3 -B /opt/ddk-watchtower/bmes-repair-pilot/cleanup_observation.py'
```

An already collecting read-only run may finish within its 90s bound. The sender checks
its observation marker before SSH; the relay checks its marker, absolute window and
SETUP cycle before intake. Already accepted reports would remain audit data (there
were none). No repair incident is underway. Strict disabled/expiry evaluation stays
installed, so it cannot leave evidence-derived recording PASS cached indefinitely.

Software rollback was prepared, **not executed**. After operator approval for its
receiver/bridge restarts, use:

```sh
ssh astro@100.96.25.43 'sudo -n /usr/bin/python3 -B /opt/ddk-watchtower/bmes-repair-pilot/rollback_observation.py'
```

The helper requires this same SETUP cycle, disabled/closed observation and four
PENDING technical rows; it verifies final installed and backup hashes before restoring
only receiver, guard, bridge evaluator and policy, removing only the three new import
drop-ins, and restarting only receiver/bridge. It never restores a database, changes
a role, restarts the recorder/Gateway/bot, or deletes retained evidence. It refuses
drift instead of overwriting later work. Retain the disabled additive roots.

**Next concrete task:** resolve the Sentry → Watchtower TCP/22 path/access-policy
conflict through the existing authorized network process. No networking change is
covered by this execution. Confirm a bounded connection can reach the intended SSH
server under `bmess-ii` before provisioning another expiring report-only key. Then
approve a fresh supervised observation window and fresh scoped reporting credentials;
do not reuse or extend this closed window. Recheck source hashes, SETUP cycle and
backups; authenticate real reports, compare digests/fields/subsecond arrival times,
observe rollover, prove >180s expiry and fresh resumption, and revoke access again.

The only immediate owner authorization potentially needed is the narrowly identified
network/access-policy correction and a new integration window once that path works.
The **camera-stop pilot remains unapproved** and must wait for successful integration
review. Its later camera-4 continuous policy, legitimate DEPLOYED readiness/second
eligible human, single action/model allowance, fixed deadline, manual restore and
owner-delivery decisions remain separate and inactive.

Retainable redacted export:
`/home/astro/Desktop/BMES-Sentry-Observation-Integration-20261007/`.
Latest resume file: `recovery/docs/OBSERVATION-INTEGRATION-CHECKPOINT.md`.
Private execution artifacts are under `.local/observation-integration/`; never export
that directory wholesale. The exported manifest lists only reviewed nonsecret files.
