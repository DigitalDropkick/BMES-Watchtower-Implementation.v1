> Historical preparation record. For the current October 9 candidate and accepted
> observation milestone, use [REPAIR-ACTIVATION-BRIEF.md](REPAIR-ACTIVATION-BRIEF.md) and
> [REPAIR-READINESS-CHECKPOINT.md](REPAIR-READINESS-CHECKPOINT.md). Old blockers and
> paths below are historical; do not run an old pilot or replenish its allowance.

# Sentry repair preparation checkpoint — October 7, 2026

**LATEST EXECUTION:** read `OBSERVATION-INTEGRATION-CHECKPOINT.md` and
`OBSERVATION-INTEGRATION-RESULT.md`. The approved observation subset of
`dccbc06fbb30a942a92835d9d273e9065dce8723` is installed, but integration is BLOCKED
by Sentry → Watchtower TCP/22 timing out before authentication. Zero normal reports
were accepted. Both observation roots are disabled; new reporting keys, HMACs,
forced grant and sudoers entry are revoked. No repair/model allowance was created.
Fourteen local windows proved sampled growth/playback across all four natural
rollovers; authenticated integration and expiry/resumption still need a new window.
The remaining text records the earlier preparation/review checkpoint, not the
current installed state. The new execution report supersedes its deployment claims.

**PREPARATION COMPLETE. LIVE ACTIVATION NOT AUTHORIZED.**

**Four review findings corrected.** The next milestone is only
`OBSERVATION-ONLY-INSTALLATION-SCOPE.md`; return its integration report before a
separately approved camera-stop pilot. No installation was performed in this review.

Read `REPAIR-PILOT-PROPOSAL.md` for the self-contained proposal and owner decisions.
Vega performed read-only host inspection and local source/tests/docs work. No live
repair, fault, deployment, model invocation, notification, timer installation,
staff-permission change, operational-state change or recorder/Gateway restart occurred.

## Resume locations and commits

- Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
- Branch: `prepare/sentry-repair-pilot-20261007`.
- Parent diagnostic checkpoint: `32626fc5a68e653a24997fa9ae56eebae58ad20f`.
- Source preparation: `fd685fb386e8f0e603afcabc31974aa31d65d0cb`.
- Original completed preparation head: `990c0105e204b6916616a64ae64da344cd995063`.
- Four-finding correction source: `5f989ae65be03fb9d057ec2ccfa830bdf190e9fa`.
- Following documentation/export commit updates this checkpoint and the proposal.
  `git log -2` and the new export's `EXPORT-MANIFEST.json` identify that final commit.
- Original checkout `/home/astro/Projects/bmes-controls` was preserved clean at
  `91035608d1997da5ddd9909f5ebe38b00966ebd7`. No push or merge.
- Current redacted export: `/home/astro/Desktop/BMES-Sentry-Repair-Review-20261007/`.
  Original `/home/astro/Desktop/BMES-Sentry-Repair-Pilot-20261007/` is retained unchanged.
- Review scope: `REPAIR-PILOT-REVIEW-CHANGED-FILES.txt` relative to `990c010`.
  `REPAIR-PILOT-CHANGED-FILES.txt` remains the whole preparation scope from Phase 3.1.

## Confirmed current live state

Read-only recheck at **2026-10-07 20:44 UTC**: both manifests and Phase 3.1 state
hashes match the earlier checkpoint; both roots/state markers remain disabled,
repairs paused, action/routes empty. Neither new repair-pilot root exists. Watchtower
still shows SETUP at the same state-change timestamp and zero normal Sentry reports.
No new camera probe was made in this review; measurement details below are historical.

Phase 3.1 runtime remains `d612f73316bc3d2ed3c317afa85db170f09105b7` on both hosts,
with all 16 manifest hashes matching. Both roots are disabled and repair-paused;
routes/actions are empty and the temporary SSH grant remains revoked. Preserve
consumed Phase 2/3/3.1 budgets, the original unknown reservation sentinel and the
retained isolated incident/deadline. Never run an old `run_pilot_once.py` helper.

Sentry account is **bmess-ii**, UID 1000, home `/home/bmess-ii`; supplied SSH account
is `ddropkick`. Watchtower runtime is **ddk-watchtower**, UID 999, home
`/opt/ddk-watchtower`; supplied SSH account is `astro`. Watchtower has no ddropkick
account. The proposed reporting key targets astro with a fixed forced command;
no account, key, sudo rule or permission was changed.

Sentry remains SETUP with seven PASS checks; recording-growth 2/3/4 are manually
PENDING, confirmations 0/2, one enabled admin and no confirmer (17:49Z read).
The normal Sentry report count is zero, its reporting secret is absent, and normal
policy has no Sentry camera mapping. Isolated pilot evidence was intentionally not
connected. `no_report` exits before checklist projection: this explains the gap,
without implying failed recording or a stale-cycle bug. Human approval stays separate.

Agent DVR build 7390 forms identify cameras 1–3 as Manual (2), camera 4 as Detect (0),
not Disabled (3) or Constant (6). Raw Record encoders 1–3, Raw Live 4; zero prebuffer;
maximum segment 900s, observed completed segments 902–903s; global schedules empty.
Owner must confirm intended continuous-recording policy, particularly camera 4.
Home/Away/Sale/Sale over/Set up/Taken down instructions are documented and unchanged.
Exact `Sale off` alias behavior remains unverified.

Final read-only prepared collector probe ended 17:34:33.785Z, elapsed 37.426s:
all four measured approximately 35s of growth and decoded active raw MKV video.
Growth bytes: 4,980,736 / 3,670,016 / 4,718,592 / 1,048,576.
Frames: 51 / 35 / 58 / 15. Timestamp warnings: 0 / 1 / 1 / 0; other categories zero.
Available space 387,325,771,776 / 499,694,788,608 bytes (77.5125%).
This was healthy-system observation, not recovery proof. No footage left Sentry.

Final 17:40–17:41Z comparisons preserved old installation state/ledger/source hashes,
recorder configuration, revoked-key hash and long-running process IDs. The existing
Watchtower timer naturally finished its scheduled work; no service was restarted.
Private read-only audit artifacts remain ignored under `.local/repairpilot/` and
`.local/phase31/repairprep-*`; do not export those directories wholesale.

## Prepared work and validation

New v3 collector/evaluator/transport and staged normal receiver/guard hooks provide
strict camera/storage/inventory/cycle binding, negative/unknown evidence, replay and
freshness checks, and withdrawal of stale technical PASS values. Separate proposed
units keep the watchdog independent of model execution. Their configs stay disabled.

Review corrections:

1. Normal receiver arrival timestamps retain microseconds. A same-second fractional
   observation passes the strict verifier; future evidence and replay still fail.
2. Worker receipts now carry full correlation, attempted-action flag/reason and
   action times through the SSH adapter into durable Watchtower `repair_receipts`.
   Only the new pilot ledger changes. Recording health and pilot result are separate:
   confirmed action plus independent evidence yields PASS; a skipped action with
   restored recording yields NOT_DEMONSTRATED. Unknown/late/cancelled outcomes cannot
   turn into a PASS, and restarts cannot replenish allowances.
3. Old optional playback no longer rejects a valid negative report. Its original
   timestamp/warnings remain available, while positive recording/recovery still
   requires media within age limits and after the recovery boundary where applicable.
4. The future staff filter pins group/member/deployment identity and pairs recovery
   with the whole pilot-only degradation chain. Mixed/network events, missing history
   and previously sent staff faults keep normal delivery. The owner outbox is untouched.
   That filter is NOT part of the first observation-only installation.

The only proposed repair is camera 1 manual-recording start via the fixed loopback
API. The only proposed fault is an operator-approved camera 1 normal recording stop.
The worker has a durable one-action allowance and rejects arbitrary commands/cameras.
No whole-recorder restart is proposed. Recording recovery requires fresh byte growth
and video recorded in new segments after the Watchtower action receipt boundary +2s,
for all four cameras, with positive sampled continuity for cameras 2–4. Natural
rollover plus active-file decoding fits the proposed fixed 1800s deadline. Old video
with a new inspection timestamp cannot pass. Relative clock error still needs a
quantified ≤2s check during preflight; NTP synchronized flags alone are insufficient.

Validated after review: **185 recovery Python tests**, **12 fake-SDK Node tests**, **15 bridge Python
tests plus JS→Python HTTP integration**, **27 application Node tests**, build dry-run,
patch compatibility, and whitespace check. All suites were rerun for this review.
No dependency/runtime upgrade. Automated fault/recovery
cases are synthetic; live API mutation and normal authenticated report arrival remain
unverified. Proposed receiver/guard/staff patches are not installed.

The proposed Addam route references current Watchtower credential files in place.
Destination/account match and historical owner sends were verified privately, without
copying recipient IDs or tokens. No new send. A separate, bounded owner-only Sentry
event-routing exception is prepared for approval, leaving other incidents unchanged.

## Next action and remaining owner decisions

Next approval: the concrete **observation-only** scope, with a supervised 30-minute
SETUP window, receiver/bridge maintenance, new reporting-only key/HMAC provisioning,
normal intake and four technical-check projection. No timer/model/action/delivery
activation, worker installation, diagnostic/action grants or deployment transition.
Collect across natural rollover, verify timestamp/field preservation and confidence
withdrawal after reporting stops, then disable observation and return its report.

Only after integration passes, return the later pilot decisions together: maintenance
window/onsite operator; one camera-1 fault/start and manual restore authority plus a
NEW diagnostic allowance; legitimate readiness/second eligible human and camera-4
policy; timing/attempt limits; and Addam DM/paired owner-only routing. Values remain
PROPOSED. Observation approval does not grant any of those repair-pilot authorities.

Safe resume command:

```sh
cd /home/astro/Projects/bmes-recovery-20260927
git status --short --branch
git log -2 --oneline
python3 -m unittest discover -s recovery/tests -q
```

Use the proposal's exact pause/cancel/disable and manual recording-restore commands
only for the future approved roots. There is no live rollback needed now. Local
review-only rollback from a clean worktree is `git switch --detach 990c010`; return
with `git switch prepare/sentry-repair-pilot-20261007`. Commits remain retained. Do not
reset, amend, overwrite or rerun completed Phase 3.1 or any older pilot history.
