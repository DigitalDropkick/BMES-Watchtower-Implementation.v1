# Sentry observation-only integration — proposed scope, October 7, 2026

**Execution record:** Addam subsequently approved this scope. It was executed in
the 23:26:52–23:56:52 UTC bounded window and closed early. Installation completed;
integration is BLOCKED by Sentry → Watchtower TCP/22. Both observation policies
are disabled and new reporting credentials/grants revoked. See
`OBSERVATION-INTEGRATION-RESULT.md`. The text below is the preserved approved scope;
it does not authorize another window or the camera-stop pilot.

**Original scope, prepared before execution.** This milestone authorizes
neither a camera-stop test nor diagnosis/repair/delivery. The four source-review
corrections are described in `REPAIR-PILOT-PROPOSAL.md` and covered by isolated tests.

## Result to establish

Fresh real measurements must reach the normal authenticated Watchtower receiver,
retain their exact timestamps and fields, produce the correct deterministic health
and four technical recording-check values, and lose confidence when evidence expires.
No model, action worker, new incident dispatcher or notification sender is needed.
Positive and negative reports are both valid observations; integration success is
distinct from proving every camera continuously records or demonstrating recovery.

## Preconditions and approved maintenance actions

1. Re-read accounts, installed source hashes, current Sentry cycle/state and recorder
   inventory/storage without changing them. Sentry must remain in its actual **SETUP**
   cycle throughout this integration. Do not create SETUP or DEPLOYED state by script.
   If it is now DEPLOYED, stop this installation scope and return a revised delivery
   impact plan; the SETUP-only notification argument would no longer apply.
2. Reserve a supervised 30-minute integration window. Nobody completes deployment
   confirmations or changes operational state in that window. Check state/cycle before
   every collection and abort on drift. Keep the legacy monitoring pipeline running.
3. Back up receiver/guard/evidence policy, bridge files and applicable service drop-ins
   to a new root-only host-local rollback directory; use SQLite's backup API for a
   consistent retained audit copy. Record both pre-change and installed hashes. Never
   restore the old database over later reports, manual checks or approvals.
4. Approve the brief **field-receiver restart** and, if needed, the installed bridge's
   module/service refresh after off-path compatibility checks. These are the only
   existing-service maintenance actions proposed. No recorder, Gateway, Telegram bot,
   host, network, camera, retention or storage changes.

The new Python import path must be tested under the actual `ddk-watchtower` account
and the actual bridge service account before replacement. Confirm the bridge's unit
name/import path from the machine; do not guess it from the repository installer.
Stop only that portion if safe integration cannot be completed in the agreed window.

## Exact additions and exclusions

| Host | New / existing target | Permitted observation integration |
|---|---|---|
| Sentry | `/home/bmess-ii/bmes-repair-pilot` | Root-owned reviewed collector/decoder/reporting modules and disabled configuration. Runtime is `bmess-ii`; recorder remains `/home/bmess-ii/agentdvr`. |
| Watchtower | `/opt/ddk-watchtower/bmes-repair-pilot` | Root-owned shared evaluator/relay and staged guard modules. Runtime is `ddk-watchtower`. Controller root `DISABLED`, `pilot-state/DISABLED`, and repair pause remain present. |
| Watchtower receiver | `/opt/ddk-watchtower/app/field_report_receiver.py` | Apply only the corrected `sentry-normal-receiver.patch`, with full timestamp precision and transactional replay rejection. Existing loopback endpoint stays `127.0.0.1:8792/field/report`. |
| Watchtower guard | `/opt/ddk-watchtower/app/blue_field_guard.py` | Apply `sentry-normal-field-guard.patch`; evaluate real evidence and project only four technical recording rows. No human/live-view/Telegram check or confirmation is synthesized. |
| Watchtower policy / bridge | `/etc/ddk-watchtower/blue-field-policy.json` and installed bridge evaluator | Add only the approved Sentry four-slot mapping/normal policy and reviewed strict evaluator/import dependency. Preserve other systems and existing approvals. |
| Reporting credentials | New report key on Sentry; new forced-command grant under Watchtower `astro`; Sentry HMAC secret at both endpoints | Reporting only. Root-owned wrapper switches to `ddk-watchtower` and runs the literal relay command. No PTY, forwarding, arbitrary command or general sudo access. |

Do **not** install the `sentry-owner-route.patch` in this observation milestone.
Its corrected degradation/recovery pairing is prepared and tested for a separately
approved repair-pilot window. No owner-only pilot exception is needed while Sentry
stays SETUP: the inspected installed classifier ignores SETUP application/recording
health for deployed-system alerting. An isolated source-derived regression verifies
this and verifies that another deployed system's network fault remains visible.
Existing unrelated monitoring/notifications continue under their existing policy.

No `/home/ddropkick/bmes-repair-pilot` action installation, action key, diagnostic key,
model/session grant, fresh invocation allowance, repair-controller timer, collector
timer, notifier route or staff role is included. All Phase 2/3/3.1 roots, stopped
controls, consumed budgets and audit records stay byte-for-byte preserved.

## Configuration and bounded execution

Start every new config disabled/PROPOSED. After approval, only the collector and
normal evidence policies may become `mode=observe`, `policy_status=APPROVED` for the
integration window. Keep repair/model configs disabled, routes/action lists empty,
allowances absent and root/state repair stop markers present.

Pin a new observation deployment identifier, the actual current SETUP cycle UUID,
all four camera slots, static inventory digest and recording-volume identity. Use
current host measurements, not copied historical approval. Preserve zero prebuffer,
existing camera modes and existing recording segment length. The collector needs
its host-local storage mapping; footage paths/index contents stay on Sentry. Watchtower
receives only the measurement contract and required nonsecret binding digests.

Use separate approved `disable_file` paths:

- Sentry: `/home/bmess-ii/bmes-repair-pilot/OBSERVATION_DISABLED`.
- Watchtower: `/opt/ddk-watchtower/bmes-repair-pilot/OBSERVATION_DISABLED`.

The whole repair release's `DISABLED` markers remain present. The read-only reporting
entrypoints use their explicit observation policies/markers. Run the bounded collector
in the foreground, without installing or starting any recurring unit. The proposed
collector unit remains stopped; its repair-root condition is not cleared for this phase.

After enabling only the approved observation policy/marker, the operator's Sentry
command is:

```sh
sudo -u bmess-ii /usr/bin/env --chdir=/home/bmess-ii/bmes-repair-pilot /usr/bin/timeout --kill-after=2s 90s /usr/bin/python3 -B -m recovery.normal_transport observe --policy collector.json
```

Use 35s growth windows, one-thread bounded local decoding and at least 30s between
completed runs. Foreground runs must not overlap. Retain the 180s report-age and
1200s media-age limits. The packet/decode subprocess limits and the external 90s
timeout remain effective without installing a timer. The proposed systemd CPU cap
is not active in these manual runs; record actual elapsed/resource use and stop on
unexpected recorder load. Do not increase limits silently to obtain a passing report.

The forced report command remains `bmes-sentry-recording-report-v1`, executing as
`ddk-watchtower` with cwd `/opt/ddk-watchtower/bmes-repair-pilot`:

```sh
/usr/bin/python3 -B -m recovery.normal_transport relay --policy normal-evidence.json
```

Its scoped key uses `astro@100.96.25.43`; no ddropkick account is created on Watchtower.
The HMAC secret is generated and kept on the two hosts, never printed or exported.
Pin host keys and verify access as the actual collector/receiver accounts.

## Integration acceptance, without induced faults

- Verify authenticated real HTTP 202 arrival, matching measurement digest and complete
  camera/storage/inventory/cycle fields. Confirm fractional `observed_at <= received_at`
  on same-second arrivals; no rounding or timestamp clamping is permitted.
- Collect consecutive real windows over at least one normal 902–903s segment rollover.
  Independently decode locally and compare each camera's measurements with what Sentry
  actually records. Count warnings. Preserve stopped/unknown results as such, including
  a valid stopped report whose optional playable sample is old.
- Compare normal evaluator results, stored guard state and the four technical checklist
  rows. Human checks and 0/2 confirmations are untouched. An old pilot does not grant PASS.
- Pause **only the new foreground reporting** for more than 180s and allow the existing
  guard to withdraw stale recording confidence. Record the resulting technical PENDING
  values; resume with fresh measurements and compare. This affects evidence freshness,
  not recording. Never alter production timestamps or inject synthetic negative reports.
- Rehearse malformed/future/replay/negative cases against the source-derived isolated
  handler, synthetic key and temporary database. Do not manufacture production failures.
- Confirm no new pilot/model/action job or notification was sent. Sentry must still be
  SETUP in the same cycle. Other legitimate production events remain independently routed.

Finish with an integration report: actual installed commits/hashes, exact account and
service/import wiring, accepted report IDs/digests/times, readiness changes, real
measurement results, expiry behavior, resource timing, unchanged old ledgers and
notification audit. Do not call this a repair or continuous-timeline proof.

## Stop, rollback and handoff

Exact observation stop commands, on the respective hosts:

```sh
# Sentry:
sudo touch /home/bmess-ii/bmes-repair-pilot/OBSERVATION_DISABLED
# Watchtower:
sudo touch /opt/ddk-watchtower/bmes-repair-pilot/OBSERVATION_DISABLED
```

Stop further foreground runs. A run already collecting may finish its read-only work;
the sender rechecks the marker before SSH, and the relay checks its own marker before
intake. A request already accepted remains valid audit data. Wait for the 90s bound;
never kill or restart the existing recorder. No repair incident is underway in this phase.

Set the two observation configurations back to disabled, revoke only the new report
grant/key, and retain reports/backups. Normally leave strict expiry evaluation in place
so confidence becomes PENDING; disabling or uninstalling must not leave a cached PASS.
For a software rollback, use guarded saved app/policy/drop-in copies and restart only
the approved receiver/bridge units. Do not restore the whole database or overwrite later
human work. If restoring legacy code would strand evidence-derived PASS rows, first
have the current strict guard withdraw those four rows and verify that result.

The **camera-stop test requires a separate subsequent approval** after this integration
report passes review and a fresh all-four-camera baseline is available. At that point
resolve continuous-recording policy (especially camera 4), legitimate DEPLOYED readiness
and the second eligible human, then the exact one-action/one-model allowance, maintenance
window, fixed deadline, manual restore and owner notification routing. Do not grant those
authorities as a side effect of approving this observation-only installation.
