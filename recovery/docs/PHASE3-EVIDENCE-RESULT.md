# Phase 3 recording evidence and diagnostic result

September 28, 2026 · Addam / Digital Dropkick · Vega

**Recording evidence: a real four-camera baseline was measured, authenticated and
independently accepted. Diagnostic pilot: BLOCKED before the Gateway/model request.**
One dispatch attempt consumed the Phase 3 allowance. No correlated acceptance or
model result was obtained. Both diagnostic components were left disabled and the
temporary Phase 3 SSH grant was revoked. No retry or allowance reset occurred.

The dispatch exposed a packaging defect in the bridge I reused: its stop check still
referenced Phase 2's preserved disable marker. I corrected it, added a regression test,
and installed the correction disabled. This does **not** establish a successful
real-evidence model diagnosis. No repair or recording recovery was demonstrated.

Sentry subsequently became unreachable. Addam said it may be down while moving
locations; that remains a possible explanation, not a verified cause. Reconnect probes
stopped after that update. Recording health after the last observation is unknown.
All measurements below describe the captured observation windows, not current health
at a new location.

## Expected, configured, enabled and observed cameras

The authoritative configuration inspected was Agent DVR's existing
`/home/bmess-ii/agentdvr/Media/XML/objects.json` and `config.json`. It contains exactly
four camera objects, IDs 1–4. All are active and have recording enabled, with distinct
configured source references. Their recording index entries associate each Object ID
with its configured media directory. No camera was excluded or invented.

Watchtower's pre-existing Sentry state was `DEPLOYED`, changed at
`2026-09-22T19:54:17.271969+00:00`. It had no Sentry setup cycle, field report, camera
mapping or reporter authentication key. The new **Phase 3 only** binding was derived
from that state and the actual recorder configuration under this task's authorization:

- Deployment: `sentry-deployed-20260922T195417-c90403be9351`.
- Inventory: `agentdvr-config-c90403be935180c7`.
- Mapping: slots 1–4 to Agent DVR IDs 1–4.
- Existing configuration is the authority for this observation baseline; no new storage,
  retention or physical deployment plan was approved or changed.

| Camera / Agent ID | Expected from configuration | Configured | Enabled for recording | Growth in pilot baseline | Decoded frames, start / middle / end |
| --- | --- | --- | --- | ---: | --- |
| 1 | Yes | Yes | Yes | 3,145,728 bytes | 34 / 50 / 48 |
| 2 | Yes | Yes | Yes | 1,310,720 bytes | 35 / 37 / 35 |
| 3 | Yes | Yes | Yes | 2,621,440 bytes | 37 / 55 / 56 |
| 4 | Yes | Yes | Yes | 262,144 bytes | 9 / 15 / 15 |

**Camera 4 exists and produced recording evidence.** Its configured record-mode value
is 0, compared with 2 on cameras 1–3. Those settings were preserved; this report does
not infer a recording-mode policy from the numeric value alone. Camera 4 later showed
zero growth in a separate 20-second interval, documented below.

## Storage and actual recording measurements

All four cameras select existing media-directory ID 0:
`/home/bmess-ii/agentdvr/Media/WebServerRoot/Media`. Recording paths were resolved locally
as `configured-media/video/configured-camera-directory/indexed-filename`. Actual file
names, camera endpoints and footage were not exported.

The configured path is on the **root mount `/`**, ext4, device
`/dev/mapper/ubuntu--vg-ubuntu--lv`, UUID
`e520a194-0f1e-4bdb-a220-8ef24188e322`. It is not a separately mounted recording disk.
The measured filesystem identity matched the protected Phase 3 baseline before and
after sampling. At the pilot baseline:

- Filesystem total: **499,694,788,608 bytes**.
- Available: **262,411,841,536 bytes**, **52.5144%**.
- Nonsecret disk-binding digest:
  `3a54d325177c8bb5f9cd2dcae1c5ab559418af0e78367139979810a50373e2c3`.

The pilot observation ran **15:07:02.718–15:07:22.784 UTC** (11:07 EDT), approximately
20 seconds. Per-camera measurement timestamps are preserved in the signed evidence.
The report was observed at **15:07:22.824811Z** and authenticated on Watchtower at
**15:07:24.420168Z**. A separate earlier real report was accepted at 15:03:30.649009Z.

| Camera | Recording start from Agent DVR index, UTC | Recording end derived from container duration, UTC | Actual playback check, UTC |
| --- | --- | --- | --- |
| 1 | 14:40:58.902495 | 14:56:02.423495 | 15:07:07.589356 |
| 2 | 14:40:59.584577 | 14:56:03.450577 | 15:07:11.091913 |
| 3 | 14:41:00.954637 | 14:56:04.166637 | 15:07:15.708136 |
| 4 | 14:41:03.586658 | 14:56:06.823658 | 15:07:17.090165 |

The completed recordings were approximately 903 seconds long, consistent with the
configured 900-second segment limit. Each selected clip was indexed as finalized,
matched its indexed size, was not open for writing by the recorder, and remained
unchanged during decoding. Existing FFmpeg decoded **two seconds at each of three
positions**, with positive video-frame counts and successful exit status. No footage
was copied, displayed remotely or retained in the handoff.

Growth uses actual byte-size differences across indexed files, including any new file
created during rollover. It does not use process state, file existence, modification
time or ffprobe metadata as a substitute for growth or decoding. Index capture times
and container duration supply recording timestamps; filesystem timestamps only help
reject a file that changes during decoding.

No rollover occurred during the completed 20-second samples. Rollover behavior passed
isolated tests. A longer live rollover observation could not be retrieved after Sentry
lost connectivity, so **live rollover remains unverified**. Decoded samples establish
bounded playback evidence, not a full-frame inspection of every recording or live view.

## Collector and authenticated reporting

No existing collector was found in the bounded recorder/script/workspace/systemd/cron
and supplemental home-directory searches. Those searches are not a claim that no
unrelated collector can exist anywhere else.

An additive read-only collector and authenticated intake were installed at:

- Sentry: `/home/bmess-ii/bmes-phase3`.
- Watchtower: `/opt/ddk-watchtower/bmes-phase3`.

The collector ran as `bmess-ii` in transient, explicitly requested systemd units with
`ProtectSystem=strict`, `ProtectHome=read-only`, `NoNewPrivileges=yes`, `PrivateTmp=yes`,
40% CPU quota, 512 MB memory limit, a 90-second maximum runtime and lowered priority.
No persistent service or recurring timer was installed. Existing FFmpeg/Python/Node
runtimes were reused without package upgrades. Any measurement unit that started
before the disconnect was bounded to 90 seconds; its final remote state could not be
inspected after the disconnect.

Only the closed measurement schema crosses hosts. A new dedicated 32-byte HMAC key
is stored in protected `report-hmac.key` files inside the two new roots, root-owned,
mode 0640, readable by the respective runtime group. No camera/Gateway credentials
were copied. Signed measurements pass through existing trusted operator SSH sessions
to intake running as actual Watchtower account `ddk-watchtower` (UID 999). This is an
**on-demand operator reporting path**, not a continuously running Sentry sender.

The current production receiver was rehearsed with its existing isolated fixtures.
It preserves the required JSON fields, but its legacy acceptance permits replay and
its production database feeds the topology notifier and staff Telegram delivery.
Using that route could violate this phase's no-notifications boundary. Consequently:

- No prepared receiver patch was deployed; no existing receiver or monitoring service
  was restarted. No receiver maintenance action is required for this isolated pilot.
- Phase 3 reports use a separate authenticated ledger:
  `/opt/ddk-watchtower/bmes-phase3/evidence/evidence.sqlite3`.
- Intake checks identity, deployment, exact inventory, disk binding, timestamp order,
  freshness, measured growth, real decoded frame counts and strict field types.
  Stale, future-dated, replayed, malformed, mismatched and incomplete healthy-baseline
  reports are rejected. Rejection does not replace the last valid evidence.
- The existing independent verifier revalidates measurements and checks the actual
  production deployment state read-only. `pilot-diagnose` kept its real-evidence gate;
  it was not bypassed or given manufactured production data.

Two complete real reports were authenticated and stored. The subsequent incomplete
report was rejected. The production Sentry field-report count remains **zero**.

## Diagnostic attempt and exact outcome

| Item | Captured value |
| --- | --- |
| Agent / session | `main` / `agent:main:subagent:bmes-recovery-diagnostics` |
| Preserved session UUID | `5a113577-b29f-424e-baf9-3c4444108a7d` |
| Phase 3 job and run ID | `9bc74f19-50be-4329-91a3-cae00550e8a9` |
| Separate pilot incident | `6df5f2cc-8dd4-4111-99d3-acd51c0d5885` |
| Active pilot policy digest | `bfd5d872373a9ed8f63d04035e0202a631081ba69f33bc55900e05e7539d68ad` |
| Supplied evidence digest | `13e791dd01fea5cd17b8127679bb36f4850ff6959e3ff9a984820ebf94fb85ab` |
| Job started | 15:07:29.521420Z / 11:07:29.521420 EDT |
| Unknown completion recorded | 15:07:30.962944Z |
| Original fixed deadline | 15:08:29.500164Z; never extended or reset |
| Watchtower disabled again | 15:07:31.025607Z |
| Sentry disabled again | 15:07:32.354978Z |
| Acceptance / result | Absent / absent |

The installed Watchtower runtime passed the genuine baseline gate and dispatched
once using a separate source-restricted, forced-command, time-limited SSH key. Sentry
persisted the request before starting its SDK bridge. The bridge's copied hard-coded
Phase 2 stop-path returned before constructing the Gateway client. Thus this attempt
sent **no model request**. Both durable ledgers deliberately retain `unknown` because
no valid receipt/result crossed their protocol boundary. Their one-shot budgets remain
consumed; retrospective diagnosis does not erase or recycle those records.

The controller recorded `diagnostic_unavailable` escalation immediately, independently
of a model response. There is one diagnostic job, **zero repair jobs** and **zero
notification entries**. This is a separate diagnostic case, not a consumed production
incident. It remains an escalated audit record under disabled controls.

The corrected bridge selects the stop markers for its exact approved installation
root. Its regression test proves Phase 2 can remain disabled while Phase 3 respects
its own release/state stops. The fix was installed **disabled**, with no further
invocation. That correction still needs a separately authorized live pilot.

## Post-attempt recording evidence and connectivity

A fresh independent observation ran **15:08:46–15:09:06 UTC**. All four completed clips
again decoded successfully; measured growth was:

| Camera | New bytes in the post-attempt interval | Interpretation |
| --- | ---: | --- |
| 1 | 3,407,872 | Growth observed |
| 2 | 1,835,008 | Growth observed |
| 3 | 2,621,440 | Growth observed |
| 4 | 0 | No growth observed in this 20-second interval; healthy baseline insufficient |

Storage still matched and had 262,370,316,288 available bytes (52.5061%). The intake
correctly rejected the report as a complete healthy baseline. Camera 4's zero delta
must not be relabeled healthy from an older clip or running process. Buffering,
recording mode, connectivity or another cause was not established. No repair was
attempted. There is no model diagnosis to compare with these measurements.

Longer observation/reconnect attempts then failed with SSH connection timeouts.
At **15:15:03.616661Z**, local tailnet status reported Sentry offline. That does not
prove a power failure or loss of local recording. Addam's subsequent possible-relocation
update is retained as operator context. A fresh baseline must be collected at the
destination if relocation occurred; these observations cannot establish that new
location's recording health or deployment binding.

## Exact changes, validation and preservation

Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
Branch: `pilot/sentry-phase3-20260928`. No push, merge or release publication.

- `979820e1b8d5d5f7355aa6ff47418ad201394d23`: collector, strict authenticated intake,
  isolated package/window installer, dedicated session binding, actual-runtime
  transport and durable one-shot controls; tests and checkpoint.
- `3d86f40f22101e614f1e68cbc58211f70c210bb6`: corrected installation-specific SDK stop
  check and regression test. This is the final deployed runtime source revision.
- The final documentation commit is included in the Desktop export footer.

Repository files changed:

```text
recovery/recording_evidence.py
recovery/evidence_ingest.py
recovery/adapters.py
recovery/core.py
recovery/diagnostic_worker.py
recovery/openclaw_gateway.mjs
recovery/deploy/phase3_install.py
recovery/deploy/phase3_window.py
recovery/tests/test_recording_evidence.py
recovery/tests/test_evidence_ingest.py
recovery/tests/test_phase3_controls.py
recovery/tests/openclaw_gateway.test.mjs
recovery/docs/PHASE3-CHECKPOINT.md
recovery/docs/PHASE3-EVIDENCE-RESULT.md
```

Each new host root contains 16 manifest-listed runtime/config-template files and
`RELEASE.json`. Generated host files are:

| Host | Files beneath its new `bmes-phase3` root |
| --- | --- |
| Sentry | `collector-policy.json`, `evidence-policy.json`, `report-hmac.key`, `diagnostic.json`, `diagnostic-state/diagnostics.sqlite3`, diagnostic disable/pause markers |
| Watchtower | `evidence-policy.json`, `report-hmac.key`, `pilot.json`, `evidence/evidence.sqlite3`, `pilot-state/invocation.json`, `pilot-state/recovery.sqlite3` and SQLite sidecars, `pilot-state/pilot-diagnose.lock`, diagnostic disable/pause markers, `ssh/id_ed25519_diagnostic` and its `.pub` file |
| Both | `rollback-979820e/openclaw_gateway.mjs` and `rollback-979820e/RELEASE.json` retain the pre-fix source/manifest |

A temporary Phase 3 line was appended to Sentry's
`/home/ddropkick/.ssh/authorized_keys`, then removed exactly. Original entries and
permissions were preserved, and the complete original file hash was restored:
`d22f86c2245e28b6f5dfce81ab8086f9d9d1465d822ff46006f041297bd454a8`.
The revoked key fingerprint is `SHA256:Moct4m8PnQ2MgS2Ph+Bqr0NTjnLXePY2BTGT8ffvulc`.
Its private key never left Watchtower. No sudoers, staff permissions, existing keys,
Gateway credentials, main-session policy or persistent admin grant changed.

**173 isolated tests passed: 136 Python recovery tests, 10 Gateway adapter tests and
27 application tests.** Compilation and Git whitespace checks passed. Coverage includes
rollover byte accounting, missing/replaced/truncated files, real synthetic-video decode
and corruption, authentication, restart-persistent replay protection, freshness,
inventory, malformed reports, pre-dispatch evidence changes, one-shot ambiguity,
disable cleanup, interruption and the relocation-of-code stop-check regression.
These tests are separate from the live recording measurements described above.

Watchtower's final audit confirms unchanged original production source/config hashes,
unchanged Phase 2 records and disabled releases, and preserved service PIDs/start times.
The existing monitoring timer's running/waiting substate changed normally without a
restart. No production Sentry field report was inserted. Sentry's last successful
session check at 15:10:28.958Z showed the same UUID, read-only permission, denied
external delivery, zero tools, no parent/recipient and no active run; runtime scopes
remained `operator.read` and `operator.write`. The disabled correction and access
revocation were verified before connectivity was lost. A complete final Sentry host
parity audit could not be obtained afterward.

No recorder/Gateway restart, recording/camera/retention/storage-layout change, repair,
Telegram test/message, staff-command change, Argus/Ranger modification or paid
infrastructure action was performed. Existing staff command behavior was preserved.
No raw conversations, credentials, footage or production database copies are in this
report. Sanitized working evidence is under `.local/phase3/` in the worktree.

## Current state, disable and rollback

**Watchtower: verified disabled. Sentry: last verified disabled before disconnection.**
Repairs paused; action and notification lists empty; no recurring model jobs or evidence
scheduler. Both Phase 2's synthetic allowance and Phase 3's diagnostic allowance remain
consumed. The temporary Phase 3 transport is already revoked. Recording collection and
intake are only explicitly requested operator commands; neither is a daemon.

To reassert the Phase 3 diagnostic stops after trusted access is available:

On Watchtower:

```sh
sudo -n /usr/bin/touch /opt/ddk-watchtower/bmes-phase3/DISABLED /opt/ddk-watchtower/bmes-phase3/pilot-state/DISABLED /opt/ddk-watchtower/bmes-phase3/pilot-state/PAUSE_REPAIRS
```

On Sentry:

```sh
sudo -n /usr/bin/touch /home/bmess-ii/bmes-phase3/DISABLED /home/bmess-ii/bmes-phase3/diagnostic-state/DISABLED /home/bmess-ii/bmes-phase3/diagnostic-state/PAUSE_REPAIRS
```

Disabling fences further dispatch/results but does not abort or prove termination of
an already accepted remote model call. Preserve its original deadline and treat an
uncertain result as unknown, without retry. In this attempt, the bridge stopped before
a Gateway call; the later session metadata also showed no active run. Global disable
stops further incident processing; the retained pilot case is an audit record requiring
no recording repair or staff notification. Never delete the ledgers/reservations to
make a test runnable again.

Default rollback is already applied: disabled execution and revoked temporary access.
The corrected code and evidence can remain for review. To withdraw the additive
collector/intake as well, first confirm no bounded Phase 3 observation unit is running,
then archive only the two new directories. These optional commands were **not run**:

On Watchtower:

```sh
sudo -n /bin/sh -c 'test ! -e /opt/ddk-watchtower/bmes-phase3.archived-20260928 && mv -- /opt/ddk-watchtower/bmes-phase3 /opt/ddk-watchtower/bmes-phase3.archived-20260928'
```

On Sentry:

```sh
sudo -n /bin/sh -c 'test ! -e /home/bmess-ii/bmes-phase3.archived-20260928 && mv -- /home/bmess-ii/bmes-phase3 /home/bmess-ii/bmes-phase3.archived-20260928'
```

Archiving preserves audit records and protected reporting keys, removes the installed
Phase 3 command paths, and does not alter original production services or Phase 2.
No service restart, production receiver rollback or credential rotation is necessary.

## Remaining owner decision and next milestone

No camera-selection decision is needed for the configuration that was observed: all
four were present and enabled. First restore normal Sentry availability after the
possible move, without using recovery automation. Then:

1. Reconcile recorder/Gateway service identity, installed manifests, disabled controls,
   Phase 2 records and existing access read-only. Re-establish the destination deployment
   binding if Sentry moved; do not silently reuse the prior location's baseline.
2. Collect fresh bounded growth and decoded-video evidence for every expected camera,
   including a longer camera-4 interval and a live rollover observation. Keep unknown
   measurements unknown. Validate authenticated arrival in the isolated ledger.
3. Review the installed stop-check correction and refresh the same session's isolation.
4. **Owner authorization is required for one new diagnostic allowance.** The current
   allowance is consumed despite the pre-Gateway failure. Prepare separately reviewed
   fresh state/transport and verify its stop-path binding; preserve both prior ledgers.
   Do not re-enable the existing window or reset its reservation.
5. With that authorization and a fresh complete baseline, run exactly one evidence-backed
   `pilot-diagnose`, require correlated acceptance and schema-valid evidence citations,
   collect independent post-evidence, then disable and revoke the temporary transport.

The next milestone is a completed evidence-backed diagnostic result. Repairs, staff
notifications and demonstrated recovery remain outside this phase.
