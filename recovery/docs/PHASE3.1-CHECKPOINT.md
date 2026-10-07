# Phase 3.1 checkpoint — completed October 7, 2026 — Vega

**Diagnostic PASS. New allowance CONSUMED. Both hosts DISABLED. Temporary key REVOKED.**
Never rerun the consumed pilot or reset its reservation, session, ledger or audit.
No repairs, staff notifications or recurring model/collector schedules were enabled.

## Authorization and outcome

Addam authorized continued real recording evidence and one new diagnostic with “Please
proceed”, then explicitly authorized bypassing the deployment prerequisite for this pilot.
We implemented a narrow, owner-authorized, one-hour diagnostic-only SETUP exception.
Operational deployment, checklist, staff permissions and two-person approvals are unchanged.
Fresh recording evidence and session isolation remained mandatory. This exception cannot
serve as recovery proof, permit repairs, notify staff or create a second invocation.

All four authoritative configured/expected/enabled cameras are observed. Three real
60-second observations passed, including camera 4 gaining 693,668 bytes across one
natural rollover. Fresh 30-second pre/post diagnostic measurements again passed all four.
Storage identity remains unchanged; post-test available space 78.4459%.
Measured clips decode at their first bounded keyframe/middle/end. Opening delays and
warning counts remain explicit; this is not uninterrupted-recording or every-frame proof.

One run through Watchtower UID 999 and the existing isolated Sentry session completed:

- Job/run: `44ec0d45-cecc-48f8-a981-3af3274eeb2d`.
- Started 2026-10-07T14:17:19.034475Z; accepted 14:17:21.162528Z;
  completed 14:17:47.768182Z, before fixed 14:18:19.013819Z deadline.
- Schema-valid `no_fault_observed`, no proposed action, exact baseline citation.
- Baseline digest `646e69ab692aab53c8ddd71ee298f053485f09510fdd06c4001827286c0f8d9f`.
- Post digest `1f18c3021aefa3426a1a9a97f535ea8236c7e94312c85514559f4ca481184fdd`.
- Both durable ledgers agree; exactly one run/job, zero repairs and notifications.
- Reservation retains its original conservative unknown sentinel; final success is in
  correlated job/result/run records. The isolated incident remains retained open with
  an elapsed deadline; no job is active, no scheduler is processing it, no recovery claimed.

Session unchanged: `agent:main:subagent:bmes-recovery-diagnostics`, UUID
`5a113577-b29f-424e-baf9-3c4444108a7d`. Post-check: read-only, send deny, zero tools/notices,
no parent, recipient or active run, operator.read/write only. Never repeat the prior
Phase 2 synthetic success or Phase 3 consumed unknown. Both prior budgets are preserved.

## Changes, current installation and verification

Worktree `/home/astro/Projects/bmes-recovery-20260927`, branch `pilot/sentry-phase31-20261006`.
Initial revision `379c02365648471250c642d97fdfcbf53a7c41cd`.
Runtime revisions:

- `ffd544592efa5fbad77a829c325e552bd228243d`: collector v2/keyframe evidence and isolated
  Phase 3.1 paths plus installed stop-resolver checks.
- `d612f73316bc3d2ed3c317afa85db170f09105b7`: bounded owner diagnostic SETUP exception.
  This revision is installed on both hosts, all 16 manifest hashes verified.

Roots `/home/bmess-ii/bmes-phase31` and `/opt/ddk-watchtower/bmes-phase31` are disabled;
configs mode disabled; root/state DISABLED and PAUSE_REPAIRS present. Sentry approvals false.
Source backups of three exception-modified files plus manifest are in each root's
`rollback-before-setup-exception/`. Older Phase 2/3 installations stay untouched/disabled.
New observation and pilot policies/ledgers are separate. HMAC keys are reused in place.
The new WT-local private key was never exported; its forced-command grant was removed
from Sentry and the original authorized_keys hash restored. Do not provision another key
or re-arm this state. The recorded dispatch exception expires 2026-10-07T14:44:37.570004Z,
but is already inoperative because stops, consumed budgets and revoked access fence it.
No existing recorder/Gateway/receiver service was restarted or reconfigured.

Tests: 144 Python recovery tests and 11 Node Gateway tests passed. New cases reject
expired/future exception, changed/completed/ambiguous cycle, changed lifecycle, malformed/
stale/missing/non-growing/unplayable recording evidence, schema downgrade, repairs/routes.
Default recovery still rejects SETUP. Disabled entrypoints changed no state bytes.
Real measurements and synthetic tests are separate; no repair/recovery demonstrated.

Preservation audit at approximately 14:21 UTC: old Phase 2/3 manifests/config/ledgers
unchanged, recorder config and Gateway processes unchanged, original SSH key hash restored.
Existing alert listener stopped at 11:00:01 UTC under its existing 7 a.m. cron rule,
before the pilot. No intervention was made. Original checkout bmes-controls remains
at `91035608d1997da5ddd9909f5ebe38b00966ebd7`; no push or merge.

## Handoff, retained artifacts and next milestone

Full self-contained report: `recovery/docs/PHASE3.1-EVIDENCE-RESULT.md`.
Required redacted Desktop export: `/home/astro/Desktop/PHASE3-EVIDENCE-RESULT.md`.
Ignored `.local/phase31/` contains:

- `pilot-baseline-{signed,receipt}.json`, `post-pilot-{signed,receipt}.json`.
- `camera4-rollover-{signed,receipt}.json` and two earlier accepted observation pairs.
- `sentry-pilot-result.jsonl`, `watchtower-pilot-result.jsonl`, `runtime-after-pilot.jsonl`.
- `diagnostic-grant.json`, `diagnostic-revoked.json`, `pilot-operation-reservation.json`.
- `post-pilot-preservation-comparison.json`, `post-pilot-*-preservation.jsonl`.
- `alert-listener-schedule.jsonl`, `post-pilot-deployment.jsonl`, `report-final-readiness.jsonl`.
- Nonsecret configuration copies, package manifests and bounded operator helper scripts.
  Never rerun `run_pilot_once.py` or any old Phase 3 pilot helper.

No further owner action is needed to complete this diagnostic phase. The next milestone
requires separately approved repair scope and a maintenance window, exact prerequisites/
recording impact/rollback, fixed escalation deadline/attempt limits and recipients.
Normal operational deployment remains SETUP: seven manual PASS, growth checks 2/3/4 PENDING;
14:33 UTC readiness read still showed 0/2 confirmations, one enabled admin/no confirmers.
The exception did not approve deployment. Future operational rollout must complete that
workflow and the second-human access process without fabricating checks or approvals.
Any additional model invocation needs a new explicit allowance and new durable state.

## Follow-on preparation, October 7, 2026

The completed diagnostic history above is preserved. Later read-only inspection and
source preparation are recorded in `REPAIR-PILOT-CHECKPOINT.md` and the self-contained
`REPAIR-PILOT-PROPOSAL.md`, on branch `prepare/sentry-repair-pilot-20261007`.
The repair proposal has not been activated; no new model invocation or repair was run.
Both installed Phase 3.1 roots and their consumed allowances remain unchanged/disabled.
