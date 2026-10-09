> October9 update: Addam authorized disabled installation and then a **single-owner
> maintenance exception** for the bounded test only. The human/DEPLOYED prerequisites
> below are superseded for that exception; ordinary deployment rules are unchanged.
> Use OWNER-MAINTENANCE-EXCEPTION.md and REPAIR-INSTALLATION-CHECKPOINT.md for current
> authority/state. No live pilot is started by either authorization.

# Sentry controlled repair — activation brief, October 9, 2026

**Preparation only. No live activation is authorized or performed.** Vega completed
read-only host inspection and local engineering. The accepted sampled-observation
milestone is CLOSED; window `sentry-observation-20261009-1439` is never reopened.
Source candidate: `90c9933fd83916a171543c6438b62a216ae05c5b`.
Archive SHA256: `68ae41af5b7591545b4a675d770d8c1730447d52c9a5e87a1a81599a182f4a2b`.
Full revisions and per-file hashes are in `CANDIDATE-MANIFEST.json`; the Desktop
`EXPORT-MANIFEST.json` identifies the final handoff commit.

Worktree: `/home/astro/Projects/bmes-observation-demo-20261008`.
Branch: `prepare/sentry-repair-readiness-20261009`.
Parent: `96e9d2a919c47868cce20c60dc64895f0645bb0c`.
The original two checkouts, prior budgets, reports, approvals, stopped controls and
owner TCP/22 grant remain preserved. No live file, role, setting, grant or service
was changed. No new recording collection, model call, notification or repair ran.

## Current capability versus activation requirement

| Capability | Confirmed current state | Prepared requirement for the future window |
|---|---|---|
| Recording evidence | Accepted reports 5511–5524; consecutive range 5511–5523 spans 910.413222s with four rollovers. Sampled video/growth, not every-frame continuity or recovery. | Fresh all-four baseline under proposed resource caps; never reuse October 9 evidence as post-action proof. |
| Live installation | Normal receiver/guard/evaluator and corrected sampler installed; observation disabled and credentials revoked. Normal report count 32 at audit. | Add fresh candidate roots. Keep the installed sampler byte-identical. Wire new lifecycle dependencies after account/import checks. |
| Lifecycle | Sentry SETUP, cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, six manual PASS, four technical PENDING, confirmations 0/2. | New 45-minute maintenance lease. Reporting during real SETUP; two legitimate humans confirm; normal deploy completes that cycle. Explicitly capture DEPLOYED binding without SQL mutation, then obtain new baseline. |
| Human readiness | Installed helper gates on cached checklist rows. Bridge has its separate strict gate. One enabled admin, no confirmer; station/viewer roles do not qualify. | Sentry-only fresh evidence check at both confirmation and deployment. No invented PASS, roles or confirmations. App-local bootstrap supports the existing bot's fresh subprocess without restarting the bot. |
| Persistent detection | Normal evidence pipeline installed; repair controller not active. | Two fresh non-overlapping ≥30s stopped-camera1 windows, gap ≤120s; cameras 2–4 recording in BOTH windows. Unknown evidence cannot authorize repair. |
| Dispatch/action | Isolated prior diagnostic consumed. No new allowance/grant exists. | One fresh tool-free diagnostic, then at most one fixed camera1 start. New controller, worker, diagnostic and invocation state. |
| Independent proof | Prior healthy observation accepted. No repair demonstrated. | Receiver evidence, post-action segment times, fresh growth, fault-to-proof sampled continuity; independent verifier and watchdog. |
| Owner delivery | Existing configured private destination matches the enabled Addam admin; owner outboxes retain 70/26 historical successful Telegram sends. No new send. | Existing route files referenced in place. Bounded, correlated owner-only pilot routing, delivery audit/retries; other incidents retain normal routing. |

The previous observation readiness gap is resolved for its accepted scope. Today's
PENDING rows are the correct result of reporting having stopped. They are not proof
that recording failed. The newly found cached-readiness weakness is separately
addressed in source; it was not used to bypass the actual deployment gate.

## Recording policy and staff behavior

All four configured/expected slots remain in scope. Installed build 7390 forms
identify 1–3 as **Manual (2)** and 4 as **Detect (0)**; Disabled is 3 and Constant is 6.
Current read-only runtime flags say all four are online/recording, which is only
process/API status, not a new measured recording observation. Global schedule entries
are empty; individual schedule-enabled flags and AutoSchedule are true. Existing
zero prebuffer, raw encoders, storage identity and 900s segment setting are unchanged.

The C211/slot4 association and sampled recording were accepted previously. Remaining
human evidence is its actual scene/placement and intended coverage, not another IP/MAC
mapping exercise. Addam delegated this policy choice during preparation. The selected proposed policy
is continuous recording on all four slots. Prepare an explicitly approved
**slot4 Recording → Mode: Constant (6)** change through the installed UI, followed by
new inventory binding and baseline. Do not change it during this preparation or reuse
the old inventory digest afterward. Retain camera1 Manual for this narrow pilot;
Constant camera1 would invalidate the normal-stop fault scenario. A subsequent decision
about Constant on cameras1–3 must not be smuggled into this pilot. Their present manual
recording is not proof of restart-persistent continuous policy.

Installed staff instructions preserve recording while changing paging: Home pauses
motion paging; Away arms after an exit delay; Sale and Sale over keep recording with
paging off; Set up brings the system up; Taken down makes missing equipment expected
without purging. The old `start_sale.sh`/`stop_sale.sh` → `sale_mode.py` helper is different:
it rewrites recording modes, restarts the recorder, and labels mode0/2 incorrectly
against the actual installed enum. Do not use that helper for the pilot or infer it
implements the newer staff phrases. No helper or command behavior was changed. An exact
“Sale off” alias is absent from the inspected instruction/helper literals and remains
unverified; do not silently reinterpret it as stop-recording. Resolving this legacy
helper conflict is a separate staff-workflow change.

General vendor context: [recording modes](https://www.ispyconnect.com/docs/agent/editing-cameras#recording)
and [API reference](https://www.ispyconnect.com/docs/agent/api). Installed forms verify
the enum; API mutation response/effect remains unproven until authorized. The minified
installed command asset did not yield a reliable readable command contract, so it is
not cited as mutation proof.

## Exact fault, repair and proof

**Fault:** one normal camera1 manual-recording stop via loopback
`GET /command/recordStop?ot=2&oid=1` on Sentry port8090. **Action:**
`start_camera1_recording` maps solely to `GET /command/record?ot=2&oid=1`.
No recorder restart, mode change, camera disable, retention/storage change or action
against cameras2–4 is permitted. Loopback API password is currently unconfigured;
retain its existing safeguards. The fixed action worker runs as `ddropkick`, without
sudo. Collector and isolated diagnostic runtime run as `bmess-ii`.

The prepared onsite `pilot_safety stop-once` requires all-four API status, a ≤60s
independently verified baseline, explicit fault authority and clock bound. It reserves
`FAULT.json` before issuing the fixed stop and writes `FAULT-RESULT.json`. A missing or
unknown result consumes the fault allowance and cannot authorize controller action.
Copy those two nonsecret receipts exclusively into the fresh WT/worker maintenance
directories; never overwrite them. API accepted is not proof that the fault occurred:
two actual stopped windows must follow. No second stop if it recovers itself.

The diagnostic receives only the receiver summary and must return a correlated,
schema-valid result citing its exact digest. For this fault it can recommend only
camera1 start or null. It has no tools, repairs or delivery capability. The deterministic
policy and fresh detector authorize the fixed worker, independently of the model's
recommendation. The worker reserves one durable action before I/O, rechecks camera1
Manual/online/stopped and action expiry, and returns a correlated structured receipt.
Unknown transport/API execution is retained and never automatically retried.

Let **F** be the durable pre-stop timestamp and **B** the Watchtower receipt boundary
for the action. A causal PASS requires exactly one accepted attempted start and:

- Current authenticated, complete all-four evidence matching system, current completed
  cycle, maintenance deployment, approved inventory and recording-volume digest.
- ≥30s positive recording-byte growth per camera beginning strictly after **B+2s**.
- Decoded video in a NEW raw MKV segment whose recording start is strictly after **B+2s**,
  for every expected camera. Zero prebuffer and measured relative clock uncertainty ≤2s
  are prerequisites. Inspection time cannot turn an old clip into new recording.
- Consecutive retained sampled evidence from before **F** through proof, cameras2–4
  positive throughout, no skipped bad report and no missing interval over180s.
- Receipt/proof before **F+1800s**, no cancellation, manual takeover or unknown execution.

Positive camera1 growth after B, independently observed **before F+300s**, permits
waiting for natural rollover. That intermediate fact is explicitly NOT recovery.
If absent at300s, the watchdog fences work and escalates `manual_takeover_due`; the
onsite operator restores recording independently. A manual-takeover marker prevents a
later healthy report from being called a controller-caused PASS. Self recovery or a
skipped action is NOT_DEMONSTRATED; unresolved/ambiguous execution is FAIL/UNKNOWN.

Normal segment rollover is about902–903s. Active raw decoding uses the retained sampler,
so a new completed 15-minute clip is unnecessary. Budget approximately903s plus up to
90s collection,30s collection gap and30s verification cadence after action. This fits
1800s only if the action occurs promptly; no absolute deadline is ever extended.
Timestamp warnings remain counted; corruption, truncation, missing parameter sets or
unclassified decode failures cannot pass. Sampled playability is not a clean timeline.

## Proposed limits and the 45-minute execution sequence

All values remain **PROPOSED/inactive** until approved. One fault, one diagnostic,
one action; no automatic repeat. Collection:35s growth, ≥30s between completed runs,
90s process bound plus2s kill grace, CPU40%, Memory512MiB. Reports expire at180s;
media-age limit1200s. Diagnostic60s, action15s (status3s/start7s), watchdog every5s,
verification every30s. Incident resolution/escalation deadline F+1800s. Human-ack
clock300s starts on escalation, not as a prerequisite to diagnosis. Telegram requests
≤5s; three attempts,30s retries, retained failure and bounded delivery-failure notice.
Provider acceptance, independent recording proof and human acknowledgment are different
ledger facts. If delivery is unavailable the onsite operator must watch local status.

Reserve45 minutes with an onsite rollback operator and local recorder UI/terminal.
Use the first≤10 minutes for capped fresh SETUP evidence, two human confirmations,
normal deployment, explicit binding and fresh DEPLOYED baseline. Stop if these do not
fit. Fault must start by T+600s, leaving1800s resolution and≥300s cleanup. Begin fault
just after a completed baseline run to bound detection latency. With measured~40–43s
collections, two stopped windows,60s diagnosis and15s action leave limited margin for
post-action growth before300s. The worst permitted90s collection duration does NOT
promise success within300s: slow/unknown evidence means takeover, not relaxed limits.

Bind F+300 and F+1800 to the operator's independent timer as well as the controller.
A dead model does not stop source evaluation or sweep. If Watchtower or networking
fails completely, onsite restore remains necessary; no software can promise a hard
maximum outage while its host/API is unavailable. Only camera1 should be interrupted,
roughly1–5min if the experiment works. Other-camera failure aborts causal acceptance.

## Concrete installation scope — pending approval

Use the new archive's full revision, never an old pilot helper/archive. Add these NEW
root-owned source/config roots; runtime may write only their state subdirectories:

| Host/role | Destination | Runtime |
|---|---|---|
| Watchtower/controller | `/opt/ddk-watchtower/repair-candidates/<SOURCE_COMMIT>` | ddk-watchtower UID999/GID988 |
| Sentry/collector+diagnostic | `/home/bmess-ii/repair-candidates/<SOURCE_COMMIT>` | bmess-ii UID1000 |
| Sentry/action | `/home/ddropkick/repair-candidates/<SOURCE_COMMIT>` | ddropkick |

`recovery.deploy.stage_repair_candidate` verifies archive/hash, all-disabled configs,
unchanged sampler SHA `05fddc363c97ce34fb66758c5df1ce7baed7bdf72c0334c329945c26459c1e37`,
new destination and role. It creates DISABLED/repair-pause markers and proposed units;
it installs no unit, grant, app patch or database. Repeating it refuses overwrite.
Future root operator command from the reviewed source directory (repeat appropriate roles):

```sh
sudo /usr/bin/python3 -B -m recovery.deploy.stage_repair_candidate stage --role watchtower --archive "$ARCHIVE" --sha256 "$ARCHIVE_SHA256"
# On Sentry use --role sentry and --role worker with the SAME reviewed archive/hash.
```

Before activation, back up current app/policy/bridge/import drop-ins to a new root-only
backup, capture exact hashes and SQLite backup API audit copy. Never restore that DB.
Verify account IDs and all prior hashes/cycle; stop on unapproved drift. Apply the new
`sentry-fresh-readiness.patch` to `app/blue_readiness.py` and add the reviewed
`app/sentry_readiness_gate.py`. Update Sentry normal policy with the candidate
`runtime_source`, `maintenance_window`, current cycle/inventory/disk and approved mode.
Change the receiver/bridge/normal-monitor import drop-ins to the new WT candidate.
Existing receiver schema patch and corrected live sampler need no replacement.
Install the already-tested Sentry owner-route hook only for the separately approved
pilot. Approve its `bind_completed_cycle` transition option and
`retain_after_observation_disable` option explicitly: the former reads the actual
completed cycle and two eligible confirmations for delivery only, covering the
DEPLOYED/import-binding interval without authorizing a model or repair. Recheck patch against the actual installed staff delivery function off-path.

Actual wiring: receiver `ddk-watchtower-field-receiver.service`, bridge
`bmes-controls-bridge.service` at `/opt/bmes-controls-bridge/current`, both
`ddk-watchtower`; existing scheduled monitor `ddk-watchtower.service`. Test new imports
under those actual accounts before switching. Receiver and bridge require brief refresh
for new imports. The monitor is a fresh scheduled process. The Telegram bot uses a new
readiness subprocess; the prepared bootstrap resolves its absent PYTHONPATH, so the
readiness fix needs **no bot restart**. Do not restart recorder/Gateway/bot.

Provision only NEW forced-command reporting, diagnostic and action keys, pinned host
keys and literal wrappers. Reporting: bmess-ii→astro@100.96.25.43, fixed
`bmes-sentry-recording-report-v1` wrapper to ddk-watchtower. Diagnostic/action:
WT→ddropkick@100.122.49.102, literal `bmes-repair-pilot-diagnostic-v1` /
`bmes-repair-pilot-action-v1`; diagnostic wrapper switches only to bmess-ii, action
stays ddropkick. No general sudo, shell, forwarding or PTY. HMAC remains on hosts;
receiver file is `/etc/ddk-watchtower/field-reporter-secrets/sentry-ser5`. Use existing
restricted session and current SDK version2026.9.3 check; no staff session. Require `controlled_pilot:true`, the same fault receipt and fixed maintenance expiry
on controller, action and diagnostic configurations; diagnostic `one_shot:true` is
mandatory. New controller
invocation reservation and Sentry one-shot diagnostic ledger are both required.
No Tailscale change is proposed; preserve the user's grant.

Each candidate's `maintenance/ACCESS.json` must be durably written **before** issuing
any access: role/commit, exact newly added authorized-key line SHA256s, and new credential
file paths/SHA256s with `absent_before:true`. Never put key values in exported evidence.
Arm a separate root cleanup service before any grant/enablement, using both the
absolute wall deadline and remaining monotonic duration (earliest wins);
its literal command is `python3 -B -m recovery.maintenance_cleanup --role ROLE --commit SOURCE_COMMIT`
from that candidate. It disables first, removes only recorded grants and matching new
credential files, stops only the new candidate timers, and preserves conflicting files
for intervention. Missing/changed cleanup metadata is an activation blocker.

Generated proposed unit names are `bmes-rp-<commit12>@ROLE` and
`bmes-rp-<commit12>-collector`. They contain the exact candidate cwd/import source,
resource limits and separate invocation-state write access. Start only finite-window
units after their specific gates; no boot enablement/Install target. The maintenance
lease independently refuses expired, rebooted, closed or drifted state. Use
`python3 -B -m recovery.maintenance claim --policy ... --manifest ...` with new immutable
approved45min inputs, then `bind-deployed --policy ...` only AFTER normal human deploy.
Neither command writes Watchtower state. A fresh baseline is obtained via
`python3 -B -m recovery.pilot_safety baseline --config pilot.json --output maintenance/BASELINE.json`.
Fault/model/action configs cannot be finalized against an unconfirmed deployment;
create their immutable policy hash/allowance only after binding. Never rewrite an
open controller policy to enable another attempt.

Disabled-route handshake, pinned account access, tool inventory/session isolation,
post-install hashes, measured clock bound, capped real baseline, cleanup rehearsal and
root-only policy review must all pass BEFORE `pilot_safety stop-once`. No future source
fix should be improvised after the camera has been stopped: abort and return disabled.

## Pause, takeover, closure and software rollback

The future operator uses exact candidate paths from the manifest. On WT, while the
controller is still enabled, pause dispatch then cancel the specific incident:

```sh
sudo -u ddk-watchtower /usr/bin/env --chdir="$WT_CANDIDATE" /usr/bin/python3 -B -m recovery.cli --config pilot.json --state pilot-state pause-repairs
sudo -u ddk-watchtower /usr/bin/env --chdir="$WT_CANDIDATE" /usr/bin/python3 -B -m recovery.cli --config pilot.json --state pilot-state cancel --incident "$INCIDENT"
sudo touch "$WT_CANDIDATE/maintenance/MANUAL_TAKEOVER"
```

On Sentry, mark the worker's `maintenance/MANUAL_TAKEOVER` and
`worker-state/PAUSE_REPAIRS`, plus the collector's corresponding takeover marker before
manual restore. A leased HTTP action might already be underway; retain UNKNOWN, allow
its15s bound, never repeat it automatically. The direct operator rollback, as ddropkick
on Sentry, is camera1 **start** through the local UI or this fixed command:

```sh
curl --noproxy '*' --fail --silent --show-error --max-time 7 'http://127.0.0.1:8090/command/record?ot=2&oid=1'
```

Inspect real recording afterward; an API reply alone is not restoration proof. Mark
manual involvement even if an automatic action may have raced it. No causal PASS.

At completion/timeout run candidate `maintenance_cleanup` on all three roles, retaining
its closure audit. This stops further reporting and fences controller/worker/diagnostic;
accepted reports stay in normal history. Finish every new config disabled, keys/grants
revoked, all prior state untouched. Verify fresh strict guard evaluates unknown/PENDING
as applicable; never leave cached evidence green. The staged rollback command is:

```sh
sudo /usr/bin/python3 -B -m recovery.deploy.stage_repair_candidate rollback --role ROLE --commit SOURCE_COMMIT
```

That command alone only fences the candidate and retains its files; use cleanup for
credentials. To roll back live software wiring, guard current hashes against this
rollout, restore only saved app/policy/import files, refresh receiver/bridge, and retain
the DB. First withdraw any current evidence-derived technical PASS with the strict
guard. Preserve the owner-route metadata until its correlated history is settled; the
explicit retain-after-disable option keeps the original pilot degradation/recovery
paired, without granting suppression to later or mixed/network incidents.

## Delivery and post-pilot state

Prepared messages distinguish: “recording problem; one attempt/deadline,” “independently
verified recording; pilot PASS or NOT_DEMONSTRATED,” and “unresolved/unknown; needs onsite
help.” Existing `pilot_messages.py` renders identity/deadline/outcome without footage or
credentials. Do not add staff-wide recipients. Owner route is
`existing_watchtower_addam_dm`, referencing current credential files in place; actual
IDs/tokens remain private. Addam's absence from the separate staff-subscriber table
does not invalidate the independently configured owner DM route.

Default post-pilot: all NEW observation, model/action and notifier execution disabled;
no standing remediation grant, no recurring collector. Existing monitoring continues.
If Sentry remains legitimately DEPLOYED, evidence expiry produces a REAL observability
fault after the bounded owner-only window. Choose explicitly whether to authorize a
separate ongoing read-only observation service, or accept ordinary existing alerting
for this loss of confidence. Do not fake healthy evidence, extend suppression, mark
TEARDOWN automatically, or assume a successful pilot authorizes ongoing repairs.

## Validation and remaining integration limits

Validation passed: 290 recovery Python tests, 13 fake-SDK Node tests, 27 application
Node tests, 15 bridge Python tests plus HTTP integration, and build dry-run. The
full 47-file runtime archive staged locally for all three roles; 27 Python imports
per role and disabled/no-state-change entrypoints passed. See `VALIDATION-RESULTS.json`
for commands, timings and limits. Tests use synthetic reports/keys/DBs/API results/model SDK seams; no mocked
recovery is represented as actual recording recovery. The accepted 910.413222s window
is retained real sampled evidence. Local synthetic resource tests used actual cgroup
CPU/memory enforcement: sampler42.601s including35s wait, four50-frame1080p decodes,
36,311,040-byte cgroup peak; controller tests under10%/128MiB passed. Host hardware,
real capped Sentry workload and new runtime imports still require preflight.

Live mutation behavior, API reply/causal effect, new candidate reporting and diagnostic
credentials, action transport, clock-error measurement and Addam message delivery are
not proven by these local tests. They are explicit staged gates in the next approved
window; no access/login intervention is currently required for preparation.

## Owner decisions — return these together

1. **Coverage/setting authority:** policy choice delegated and resolved: all four
   slots should record continuously; prepare slot4 Constant. Include that specific UI
   setting change in activation approval before rebinding the inventory. The onsite
   operator must confirm the actual scene/placement in normal readiness; no scene or
   deployment confirmation is inferred from the policy delegation.
2. **Humans:** arrange one additional eligible admin/confirmer through the existing
   access process; two distinct eligible humans must complete normal readiness. No role
   change or bypass is included in this work.
3. **Maintenance:**45min date/time and named onsite rollback operator with UI/terminal;
   approve the listed disabled staging/app/import maintenance and receiver/bridge refresh.
4. **Pilot/delivery:** one camera1 stop, at most one fixed start, one NEW isolated diagnostic,
   manual restore authority, proposed1800/300s limits and Addam-only DM delivery. Explicitly
   choose post-pilot observability behavior; recurring repair/model/notification operation
   remains a separate decision. Approvals are required before credentials or live actions.
