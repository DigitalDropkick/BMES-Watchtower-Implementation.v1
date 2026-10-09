# BMES isolated execution result — October 9, 2026

**PASS: isolated software demonstration and disabled candidate rehearsal.**
**BLOCKED: live Sentry reporting integration. No production change authorized or performed.**

## Provenance

- Runtime/demo implementation: `ee3cbe4a1cafeca3810c525a482747c3656e4ca9`.
- Final disabled release: `0267812f747ff4bce7d68aea38aba28236343618` (later packaging guards; same tested recovery runtime).
- Demo run: `/home/astro/Projects/bmes-observation-demo-20261008/.local/observation-demo/20261009T025307Z-3bdb75a1`.
- Wall elapsed: 183.099 seconds; peak main-process RSS 31288 KiB.
- Archive SHA-256: `a0d311479d2b404f66f06072760ec83ff25f3c38ba6a76499f18c2ba7f52d8c6`.
- Receiver method normalized AST exactly matches installed Watchtower:
  `395d682c15f42b21d932fcfe110a8da9f095efbc71c0355a62d0de7c8d4ac56d`.
- Inputs, storage measurements and recording/video claims are entirely synthetic.
  Real HTTP/HMAC/SQLite/evaluator/guard/controller/worker/verifier logic ran locally.
  No real collection, model, recorder mutation, SSH action or Telegram send was used.

## Actual elapsed expiry and resumption

| Stage | Evaluation UTC | Report ID | Evidence age | Technical rows |
|---|---|---|---|---|
| fresh | 2026-10-09T02:53:07.468976+00:00 | 1 | 0.133146s | PASS, PASS, PASS, PASS |
| stale | 2026-10-09T02:56:08.487970+00:00 | 1 | 181.15254s | PENDING, PENDING, PENDING, PENDING |
| fresh-resumed | 2026-10-09T02:56:08.507152+00:00 | 2 | 0.143667s | PASS, PASS, PASS, PASS |

Fresh and stale reference the exact same retained report and digest; no database
timestamps were edited. The resumed report was accepted as a new row. Exact
received/observed timestamps, digests and complete source hashes are in RESULT.json.
Receiver arrival kept subsecond precision and observed_at <= received_at.
Six synthetic human rows stayed unchanged and confirmations remained 0/2.

Other observed assertions: missing, malformed, forged, future, replay and wrong-cycle
reports cannot create healthy evidence; a valid stopped report with old optional
playback is accepted and FAILs the camera check; positive growth plus old video stays
unknown; missing camera measurements remain PENDING.

## Recovery and escalation scenarios

| Synthetic scenario | Retained state | Attempts | Result |
|---|---|---|---|
| verified-recovery | resolved / none | 1 | PASS |
| false-success-old-clip | escalated / deadline_expired | 1 | PASS |
| agent-unavailable | escalated / deadline_expired | 0 | PASS |
| unknown-action | escalated / repair_outcome_unknown | 1 | PASS |
| cancelled | cancelled / none | 1 | PASS |
| delivery-failure | open / none | 0 | PASS |

All use the actual durable controller and independent recording verifier. The
fixed recorder API and model are local fakes; notification previews are a local
file sink. Original deadlines and restart persistence were asserted. These results
do not prove live recovery, remote SSH execution or Telegram delivery.

## Verification

- 198 recovery Python tests (including 13 added regressions) passed.
- 12 fake-Gateway Node, 15 bridge Python, 27 application Node tests passed.
- JS-to-Python bridge integration and application build dry-run passed.
- Chrome desktop/mobile viewer: five observation states and six recovery rows;
  zero page errors/external requests and no mobile document overflow.
- 37 disabled release files match; all 17 entrypoints pass external-I/O traps,
  with zero SQLite ledgers created. All shipped config modes are disabled.
- Portable 35-file source archive ran all scenarios without Git. Source tampering
  was rejected before a new run. Exact archive checksum is in EXPORT-MANIFEST.json.
- SIGTERM interruption and isolated cleanup executed successfully. Final runs left
  no listener, synthetic credential file or process; completed results remain.

## Live findings and retained gates

See SSH-FAILURE-FINDING.md and SSH-FAILURE-EVIDENCE.json. Watchtower delivered
filter excludes Sentry TCP/22; simultaneous bounded captures confirm SYN egress
and absent Watchtower ingress. The exact grant and remove-only rollback are
proposed, not applied. Existing admin SSH access still works.

OVERNIGHT-LIVE-STATE.json records disabled/closed roots, absent reporting credentials,
same actual SETUP cycle, 0/2 confirmations, zero reports, four PENDING recording rows,
unchanged recorder PID and preserved 30/34 Phase3.1 files. The read-only recorder
API returned the expected boolean/int field types; it is not independent video proof.

Production still needs network approval, a fresh supervised observation window,
then legitimate readiness and the separately approved one-action/one-model repair
pilot and owner delivery. No previous allowance, state, deadline or permission was
reset. Full software preparation is complete; production acceptance is not.

## Development issues found and resolved

- Normal v3 diagnostic summaries omitted cameras due to the legacy mapping path;
  corrected and tested conservatively for unknown/stale evidence.
- Disabled release checks covered only older config names; now every shipped
  config mode is checked by builder/installers/verifier.
- A simulated-clock fractional precision artifact failed a combined run; corrected
  only the logical demo clock, then full and wall-clock runs passed.
- Initial mobile select overflow corrected; final Chrome check passed. The cached
  Playwright browser version was unavailable; reused installed Chrome without
  installing or upgrading dependencies or browsers.

The precise changed-file list, source diff, test summary, source archive, disabled
candidate archive, viewer and stop/cleanup instructions accompany the export.
