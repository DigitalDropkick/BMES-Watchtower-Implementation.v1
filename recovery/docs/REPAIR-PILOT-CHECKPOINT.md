# Sentry repair preparation checkpoint — October 7, 2026

**PREPARATION COMPLETE. LIVE ACTIVATION NOT AUTHORIZED.**

Read `REPAIR-PILOT-PROPOSAL.md` for the self-contained proposal and owner decisions.
Vega performed read-only host inspection and local source/tests/docs work. No live
repair, fault, deployment, model invocation, notification, timer installation,
staff-permission change, operational-state change or recorder/Gateway restart occurred.

## Resume locations and commits

- Worktree: `/home/astro/Projects/bmes-recovery-20260927`.
- Branch: `prepare/sentry-repair-pilot-20261007`.
- Parent diagnostic checkpoint: `32626fc5a68e653a24997fa9ae56eebae58ad20f`.
- Source preparation: `fd685fb386e8f0e603afcabc31974aa31d65d0cb`.
- Following handoff commit adds the final SSH-account/oneshot-timeout corrections,
  regression tests, proposal and this checkpoint. Resolve it with `git log -2`; the
  Desktop export's `EXPORT-MANIFEST.json` records the exact final commit.
- Original checkout `/home/astro/Projects/bmes-controls` was preserved clean at
  `91035608d1997da5ddd9909f5ebe38b00966ebd7`. No push or merge.
- Retainable redacted export: `/home/astro/Desktop/BMES-Sentry-Repair-Pilot-20261007/`.
- Exact scope list: `REPAIR-PILOT-CHANGED-FILES.txt` relative to the parent checkpoint.

## Confirmed current live state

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

The only proposed repair is camera 1 manual-recording start via the fixed loopback
API. The only proposed fault is an operator-approved camera 1 normal recording stop.
The worker has a durable one-action allowance and rejects arbitrary commands/cameras.
No whole-recorder restart is proposed. Recording recovery requires fresh byte growth
and video recorded in new segments after the Watchtower action receipt boundary +2s,
for all four cameras, with positive sampled continuity for cameras 2–4. Natural
rollover plus active-file decoding fits the proposed fixed 1800s deadline. Old video
with a new inspection timestamp cannot pass. Relative clock error still needs a
quantified ≤2s check during preflight; NTP synchronized flags alone are insufficient.

Validated: **168 recovery Python tests**, **12 fake-SDK Node tests**, **15 bridge Python
tests plus JS→Python HTTP integration**, **27 application Node tests**, build dry-run,
patch compatibility, and whitespace check. Network-socket tests passed with the local
loopback sandbox permission. No dependency/runtime upgrade. Automated fault/recovery
cases are synthetic; live API mutation and normal authenticated report arrival remain
unverified. Proposed receiver/guard/staff patches are not installed.

The proposed Addam route references current Watchtower credential files in place.
Destination/account match and historical owner sends were verified privately, without
copying recipient IDs or tokens. No new send. A separate, bounded owner-only Sentry
event-routing exception is prepared for approval, leaving other incidents unchanged.

## Next action and remaining owner decisions

Return these together: maintenance window/onsite operator; one camera-1 fault/start
and manual restore authority plus a NEW diagnostic allowance; legitimate readiness
and second eligible human plus camera-4 policy; proposed timing/attempt limits; and
Addam DM delivery/owner-only window. Values remain PROPOSED, inactive.

Next authorized milestone after approval: guarded **disabled** installation into new
repair-pilot roots, receiver/bridge compatibility and import-path wiring, scoped
credential provisioning and authenticated observation; then legitimate DEPLOYED
readiness and the single maintenance pilot. Do not skip to fault injection. Complete
new-route/worker/startup/live-proof checks in that window; none is claimed proven now.

Safe resume command:

```sh
cd /home/astro/Projects/bmes-recovery-20260927
git status --short --branch
git log -2 --oneline
python3 -m unittest discover -s recovery/tests -q
```

Use the proposal's exact pause/cancel/disable and manual recording-restore commands
only for the future approved roots. There is no live rollback needed now. Local
source rollback is switching the clean worktree back to `pilot/sentry-phase31-20261006`;
do not reset, amend, overwrite or rerun its completed pilot history.
