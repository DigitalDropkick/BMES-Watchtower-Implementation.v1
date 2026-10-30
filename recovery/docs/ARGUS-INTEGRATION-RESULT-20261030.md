# Argus integration result — October 30, 2026

IN PROGRESS — the finite recording observation and final preservation audit are
still underway. Do not treat this draft as a completed integration handoff.

Worktree: `/home/astro/Projects/bmes-argus-anthropic-20261030`.
Branch: `prepare/argus-anthropic-20261030`.
Verified Argus: `argus` SSH alias, `100.69.40.117`, account/runtime `bmesecurity`,
host `bmesecurity-SER`. Watchtower: `astro@100.96.25.43`, runtime `ddk-watchtower`.
The supplied `100.111.222.8` rejected the initial login and was not changed.

## Completed live changes and proof

| Component | Actual result | Limit |
| --- | --- | --- |
| Isolated Anthropic diagnostic | One authorized synthetic invocation completed in 7.630s with correlated acceptance and a schema-valid result. | Synthetic input; no recording diagnosis or repair proof. |
| Provider/session binding | Anthropic `claude-sonnet-5-5`, dedicated `anthropic:bmes-argus-diagnostic` profile, exact restricted session, zero tools, delivery denied, no fallback. | Production agent key/defaults preserved. |
| Repeatable diagnostic package | Candidate `75663ab13b0e057cf9459f556546c22e53cf13ad` installed disabled; 29 source hashes and actual-account catalog check passed. | Successful model call belongs to older `3692b99` root; no new allowance created. |
| Continuous-recording policy | Views 11–16 persisted Detect (0) → Constant (6), exactly six fields. All other saved object fields and recorder config matched. | A mode setting is not proof of uninterrupted recording. |
| Clock rehearsal | Fixed three samples per host; conservative relative bound 0.342141638s, below the unchanged 2s limit. | No clock/time-service change; future maintenance needs a fresh check. |
| Direct reporting network | Delivered Tailscale policy excludes Argus → Watchtower TCP/22; correlated SYN capture confirmed the drop boundary. | Operator SSH to each host works. No grant was changed. |

The actual successful model job was `62135f74-05b2-4897-ac7c-5c0a76c18b43`, in
synthetic test `659679fe-36bd-42aa-b58e-f83be3ad2354`. Its allowance is consumed.
All diagnostic roots are disabled and repair-paused. The conditional additional
model call was not needed and remains unused. The dedicated key was entered in a
hidden host-local terminal and remains only in its requested isolated profile.
No secret appears in this report or the redacted Desktop evidence.

Initial credential provisioning exposed a stale prepared provider catalog.
The first rejected administrative pin remains in its original unknown ledger.
One supported, separately bounded auth-cache refresh published the saved local
profile; a new pin succeeded on the same restricted session. No credential or
production-agent replacement was used to solve that problem. The new actual pin
entrypoint now checks the catalog before taking its durable claim.

## Recording and observation

The finite run has one immutable lease, at most two 35-second collections,
resource-capped local decoding, an actual 185-second reporting pause and exact-unit
cleanup. It writes a private operator-host intake authenticated by a local HMAC.
It sends no normal production report and is not proof of the blocked direct route.

The six views map to five physical cameras: views 12 and 13 share a device.
Current view measurements remain separate from physical coverage approval and a
boot baseline. No authenticated early-boot capture exists for today's boot, so
current good samples cannot retroactively establish that baseline.

The finite trial completed **PASS for isolated intake, rollover, real expiry,
sampled-confidence resumption and cleanup**. It did not qualify the boot baseline
or all-camera recording. Both local and remote observation controls are disabled.
The one lease is closed and both collection attempts are consumed.

| View | First growth bytes / decoded frames | Resumed growth bytes / decoded frames | Retained uncertainty |
| --- | --- | --- | --- |
| 11 | 1520179 / 19 | 1310720 / 20 | Both sampled checks passed; no timeline claim. |
| 12 | unknown / 18 | 1572864 / 18 | first: file_disappeared_during_measurement |
| 13 | 262144 / 18 | 524288 / 18 | Both sampled checks passed; no timeline claim. |
| 14 | 262144 / unknown | 524288 / unknown | first: sei_truncation_diagnostics; resumed: sei_truncation_diagnostics |
| 15 | 6953574 / 30 | 6553600 / unknown | resumed: sample_unverified |
| 16 | 691229 / unknown | 524288 / 18 | first: encoded_keyframe_unavailable |

Measured first-window rollovers: views 11, 12, 15 and 16. View 12’s interrupted
file association remains unknown for that window, despite passing the later window.
View 14 retained SEI-truncation diagnostics (111 first, 88 resumed) and other-warning
counts 115/91. View 15’s resumed decode retained three corrupt-video warnings.
View 16’s resumed completed MP4 decoded 18 frames with five timestamp warnings.
No warning was discarded to obtain a passing result.

The actual reporting pause produced a report age of **187.847977 seconds**; all
six current view statuses became unknown. Views **11 and 13** demonstrated the
same-view fresh → stale → fresh transition. Views 12 and 16 became sampled-positive
on resumption; views 14 and 15 remained unknown.

| Local receipt | Observed at (UTC) | Received at (UTC) | Measurement digest |
| --- | --- | --- | --- |
| 1 | 2026-10-30T19:51:03.731924+00:00 | 2026-10-30T19:51:06.556964+00:00 | `b42841a7b2421b41640aa7da6be4ae606f5ad289c48fac17346cd08bbeb632b4` |
| 2 | 2026-10-30T19:54:49.808734+00:00 | 2026-10-30T19:54:51.315459+00:00 | `057050bf51919a33ddbe994a000d3c3432bae5e485b2c28237982620b59b1991` |

Fractional timestamps were retained. These are adapter-to-local-store HMAC
receipts after verified SSH capture; there was no direct Argus-to-Watchtower
normal HTTP intake or reporting credential provisioned.

The collections took **35.490s / 35.412s**, consumed **2.100s / 2.486s CPU**, and
peaked at **65,314,816 / 66,883,584 bytes** memory. Actual 40% CPU, 512MiB memory,
90-second external limit and sandbox checks passed, with durable accounting
captured while the exact units remained loaded. All collection units stopped.
Storage was verified at 982,240,026,624 total bytes and approximately 76.7% free.

The original trial kept the earlier conservative schedule classification, so all
`continuous_policy_verified` values remain false in its receipts. Installed-code
review subsequently established that an enabled empty schedule is inert. The
new source correction is tested separately and does not rewrite these reports.
The original viewer also reported `playable_media_expired` for missing samples;
the subsequent source-only reason correction preserves the missing-boot/incomplete
reason while still withdrawing stale confidence.

The actual Chrome viewer was opened and inspected. A second browser check verified
the expired banner and all six cells becoming unknown. The export contains the
original fresh snapshot image, stage HTML/JSON, exact receipts and execution result.

## Installed revisions and preservation

Diagnostic roots under `/home/bmesecurity/diagnostic-candidates/`:

| Commit | Archive SHA256 | Purpose |
| --- | --- | --- |
| `82b0013a27c9952ef1fb4a2eab16731af5ec8bb5` | `9a183fbef003364740ec3172c4ae2f6044fd8699228ae457787eddd474b290ec` | Initial isolated registration/session; retained. |
| `3692b9950489439ee52eec7e20eb8ed1b920cda0` | `1bd0085f5291682277a6848bfd37b1b0ae657f1f7a16d97a98a28cf2c5c8005a` | Dedicated profile, successful synthetic invocation, consumed ledger. |
| `75663ab13b0e057cf9459f556546c22e53cf13ad` | `b78d2e10de55c2d901e55fd0525901023cf62628acf51bd9a48330eb42a3727d` | Repeatable catalog-aware setup, actual read-only check, no invocation. |

The fixed mode helper is
`/opt/bmes-argus-policy/1b993abaaaf6af04b93c1b6144ffdd98f1b3751f/argus_continuous_policy.py`,
SHA256 `ec8518656a8f026e61d53c93a8de3826ce13ec54d9964a2778896eb8e1b99d37`.
Its audit directory is `/var/lib/bmes-argus-policy/803041f547924db7882460dbb6ff9222`.
An earlier failed preparation stopped before a camera request on a procfs read
error; its evidence is retained. The corrected bounded read was tested locally
and on the actual host before the setting transaction.

No recorder/Gateway/service restart, camera stop, repair, new notification, timer
installation, normal Watchtower database/policy change, human approval change or
Sentry mutation occurred. Existing Sentry trials, allowances and the user-owned
network grant were not reused. A complete same-day old Sentry ledger snapshot was
not retained, so historical byte-for-byte equality is not independently proven.

Post-run read-only audits passed on both hosts at approximately 19:55 UTC.
All six saved modes remained Constant; recorder PID 12409, Gateway PID 1644,
recorder configuration, all other saved object fields and the approved post-registration
Gateway configuration matched. Both finite collections also checked recorder boot/PID/
start-time binding. No scoped Argus units remained loaded or installed. All three
diagnostic root/state DISABLED and PAUSE_REPAIRS markers were present.
Watchtower retained zero normal Argus reports, its original DEPLOYED timestamp,
the unchanged disabled normal policy and the existing receiver/bridge/monitor units.
Human/cycle row hashes were read without exporting identities; no historical equality
claim is made where a before-snapshot was not retained.

## Stop and rollback

All new diagnostic execution should remain disabled. Do not rerun the consumed
synthetic smoke helper or use its ledger as an allowance. The local observation
command handles signals and exact-unit cleanup; its documented independent close
command can finish only its known lease if a session is interrupted.

The approved continuous-mode change is retained. If Addam elects to undo only
that change, the helper's guarded inverse reads the retained plan, checks the
unchanged recorder instance/configuration and restores only those six prior modes.
Use the exact command in `ARGUS-CONTINUOUS-POLICY-TRANSACTION.md`; do not restore
old entire recorder configuration files or run legacy sale-mode helpers.

The additive source-only boot/normal-reporting preparation can be reverted by
switching the clean worktree to the recorded prior commit. No production rollback
applies to components that were never installed. Do not reset or rewrite old
trials, candidate roots or existing audit history.

## Remaining activation boundaries

1. Owner saves the exact Argus → Watchtower TCP/22 grant and acceptance test in
   the existing authoritative Tailscale workflow. Preserve the Sentry grant. The
   finding document contains the complete change, one bounded verification and
   narrow rollback. No broader firewall or network change is indicated.
2. Finish and review the disabled normal-reporting/boot-capture candidate and its
   explicit deployment/delivery scope. Argus is already DEPLOYED; enabling normal
   evidence may trigger existing production alerts. Sentry's SETUP no-alert
   argument cannot be reused here.
3. Approve concrete startup timing/minimum-camera parameters. The requested exact
   identity comparison at first check-in plus five minutes is implemented. A
   minimum of four devices and a 120-second boot capture interval remain proposed.
   A device already absent before boot cannot be discovered from observed cohort
   alone; physical coverage still needs the operator's judgment.
4. A future narrowly scoped repair pilot needs its own fault/action/maintenance,
   restoration, deadline and notification authority. No Sentry Camera1 action or
   single-owner maintenance exception was silently extended to Argus.

This is a diagnostic and recording-evidence foundation. Recurring observation,
automatic repairs and new notification delivery are not active.

## Clip quality note

The inspected recording streams included a 1280×720 view and a 640×360 view.
Camera sensor capability alone does not establish recorded or exported quality.
A later targeted comparison should check main/substream selection, recorded
resolution/bitrate and export recompression. No quality setting changed today.
