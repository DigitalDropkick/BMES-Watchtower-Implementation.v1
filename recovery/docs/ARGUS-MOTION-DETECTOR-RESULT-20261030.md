# Argus motion detectors restored

LIVE DETECTOR SETTING CORRECTION COMPLETE at 2026-10-31T00:21:08.323608+00:00.
All six views (IDs11–16) have detector.enabled=true, detector.type=Simple,
alerts active and Constant(6) recording mode. The live recorder reports all six
online, connected and recording. No reboot, recorder restart, source restart,
recording-mode change, vision-provider edit or synthetic alert was performed.

The owner authorized restoring missing front/back alerts. IDs11–15 (Camera5,
Camera1A, Camera1B, Camera2, Camera3) previously had detector typeNone despite the
enabled checkbox. Only ID16/Camera4 used Simple. All six already had active alert
webhooks to the existing loopback listener; the earlier listener log contained
only camera16 incoming events. Physical front/back scene-to-ID mapping has not
been independently established.

Only detector.type on IDs11–15 changed, None → Simple, via the installed7190
recorder UI's authenticated WebRTC saveJSON/liveupdate path. Each request returned
actionResult=ok, followed by a live form read confirming Simple, enabledtrue,
Constant6 and recordingtrue. Independent host read confirmed all five persisted.
Installed-source tracing showed this refreshes the motion analyzer without a
recorder/source restart. The newer /savejson and setdetector REST endpoints were
not assumed available and were not invoked.

Preservation: recorder PID12976 and boot identity unchanged; general recorder
configuration hash unchanged; all other saved configuration matched after masking
only the five authorized type fields and the existing recording/storage counters.
The user’s vision configuration was left untouched. The old listener audit saw
Grok403/fallback activity, but its source and PID subsequently changed outside
this task; that old audit must not be presented as the current provider result.
Current listener source SHA256: 52f8b207b9eb9acc02c44b0491f306caee6b463e280d39c56d542fe5caadbab8.
No provider/model test or direct message was initiated by this correction.

Verification boundary: these checks prove the settings, active state and existing
webhook mappings. They do not prove a gap-free recording timeline or front/back
Telegram delivery. No new incoming events were present in the immediate five-minute
log check. An onsite walk through each doorway view is the remaining end-to-end
check; no desktop is needed. Do not generate synthetic motion to manufacture PASS.

All browsing and recorder traffic stayed local to Argus. Only control messages and
redacted metadata crossed SSH; no footage was downloaded or streamed to Acer.
The first isolated browser session stalled; using the existing user session bus
and a separate temporary browser profile allowed the local UI to load. English
was selected only for that temporary UI. Temporary control browser and SSH
forwarder are stopped. No existing browser profile, network policy or key changed.

Host-local rollback metadata, without credentials/full camera configuration:
/var/backups/bmes-motion-detector-1793405925/BEFORE.json and AFTER.json.
Rollback, only if requested: use the same live UI field to restore None on the
five changed IDs; leave ID16, recording and all other fields alone. Restoring None
would again remove motion analysis, so the restored Simple settings remain live.

The unfinished BMES observation/automatic-repair rollout remains disabled. Its old
inventory fingerprints must not be silently rebound or reused after this approved
camera-setting correction. Preserve all prior trials, budgets and owner grants.

Resume worktree: /home/astro/Projects/bmes-argus-anthropic-20261030
Branch: prepare/argus-anthropic-20261030
Redacted execution metadata: .local/argus-motion-alert-audit-20261030/DETECTOR-CHANGE-RESULT.json
Official detector guide: https://www.ispyconnect.com/docs/agent/motion-detection
