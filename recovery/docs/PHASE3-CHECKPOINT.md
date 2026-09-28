# Phase 3 checkpoint — 2026-09-28 — Vega

Authorization: current chat, real recording evidence and one evidence-backed diagnostic
pilot on Watchtower/Sentry only. Starting commit `9569e76`; branch
`pilot/sentry-phase3-20260928`. Original checkout and prior worktree were clean.

Preserve Phase 2's consumed synthetic invocation, dedicated session, access controls and
audit records. No repeat connection test. No repairs, notifications, recurring model
jobs, recorder/Gateway restart, staff-command/camera/retention/storage changes.

Plan: reconcile live deployment, collector/scheduler, expected/configured/enabled/observed
inventory and storage; build minimal read-only measured growth/decoding collector;
rehearse the current authenticated receiver and strict independent evaluation; deploy
only additive components. Invoke pilot-diagnose once in separate durable state only
after every real-evidence and isolation prerequisite passes. Disable afterward.
If existing monitoring needs a restart, stage the exact maintenance procedure instead.

Live reconciliation: original source hashes, service PIDs and Phase 2 ledgers unchanged
(the existing Watchtower timer alternates running/waiting normally). Four Agent DVR
cameras IDs 1–4 configured/enabled, four distinct source references, indexed recordings
for all four. Current configured media path is on root ext4 LVM UUID ending e322,
about 52.6% available. Watchtower records DEPLOYED since 2026-09-22T19:54:17.271969Z;
no Sentry field policy/report/key or setup cycle exists. Existing configuration is the
authorized inventory/storage source; no inferred removal of camera 4.

No collector found in bounded script/unit/cron/home searches. New collector implements
indexed association, measured byte growth across rollover and three bounded decode
samples from a closed stable recording. Six collector tests and ten intake/receiver
tests initially pass (synthetic footage only so far).

Reporting decision: current receiver preserves fields, but lacks strict replay checks
and writes into the topology notifier path, which could send forbidden Telegram notices.
Use an additive HMAC-authenticated Phase 3 ledger with the same report contract and
trusted operator SSH transport. No production receiver/policy/DB mutation or restart.
No automatic evidence/model schedule. At that checkpoint the real report and pilot were pending; results follow below.

Phase 3 runtime changes are additive; new dedicated transport must have the same
source-restricted forced-command controls, separate key/config/ledger, one invocation,
and be revoked after the window. Preserve all Phase 2 keys/configs/ledgers byte-for-byte.

Completed since that checkpoint:

- Commit `979820e1b8d5d5f7355aa6ff47418ad201394d23`, installed additive roots
  `/home/bmess-ii/bmes-phase3` and `/opt/ddk-watchtower/bmes-phase3`, 16 manifest files.
- Real local growth and three bounded decode samples passed on all four cameras.
  Authenticated reports arrived at 15:03:30.649009Z and 15:07:24.420168Z.
- Pilot baseline digest `13e791dd01fea5cd17b8127679bb36f4850ff6959e3ff9a984820ebf94fb85ab`.
  Separate one-shot job `9bc74f19-50be-4329-91a3-cae00550e8a9`, incident
  `6df5f2cc-8dd4-4111-99d3-acd51c0d5885`; consumed once, outcome unknown, no receipt/result.
  Original deadline 1790608109.5001643. Never delete/reset/retry this allowance.
- Root cause: copied SDK main still checked the preserved Phase 2 state/DISABLED and
  returned before creating a Gateway client. No model invocation from this attempt.
  Corrected/tested in `3d86f40f22101e614f1e68cbc58211f70c210bb6`; installed DISABLED on
  both new roots with old source/manifest retained under `rollback-979820e`.
- Both model modes/markers disabled; restricted session last verified 15:10:28.958Z,
  no active run, read-only/send deny, zero tools. Phase 3 SSH key revoked; original
  authorized_keys hash restored exactly. Phase 2 credential/config/ledger untouched.
- Post-attempt observation 15:08:46–15:09:06Z: cameras 1–3 grew; camera 4 added zero
  bytes during that 20-second interval, though its completed clip decoded. Intake
  correctly rejected the incomplete healthy baseline. Cause not established; no repair.
- Sentry SSH became unavailable during longer measurement attempts; tailnet reports
  offline at 15:15:03Z. Live rollover, longer camera-4 growth check and final Sentry
  host audit are blocked by connectivity. No network/power change attempted.
- Watchtower final audit: original source hashes/Phase 2 records unchanged, services
  preserved (normal timer substate change only), one diagnostic job, zero repair jobs,
  zero notifications, zero production Sentry field reports.
- Tests: 136 Python, 10 Gateway adapter, 27 application = 173 isolated tests passed;
  compilation/whitespace checks pass. No live repair/recovery or completed diagnosis.
- Handoff measurements, identifiers, consumed outcomes, disabled-state records and
  access revocation matched the captured artifacts. Credential/signature pattern
  scan and syntax checks for all four documented shell blocks passed.

Latest operator context: Addam said Sentry may be down while moving locations. This
is a possible explanation, not a verified cause. Reconnect probes stopped after that
update; do not keep probing during the move. Recording health after the captured
observations is unknown. Reconcile the destination deployment binding if it moved.

Next, once normal access is restored: reconnect read-only, verify disabled state/source/
parity and measure camera 4 over a longer bounded interval/rollover.
A NEW diagnostic allowance needs owner approval
and separately reviewed fresh state; do not recycle either previous consumed test.
Required full report is `recovery/docs/PHASE3-EVIDENCE-RESULT.md`, exported directly
to `/home/astro/Desktop/PHASE3-EVIDENCE-RESULT.md` after the documentation commit.
Sanitized working evidence: `.local/phase3/`. Raw recording data and credentials stay
on Sentry. Required full Desktop report: `/home/astro/Desktop/PHASE3-EVIDENCE-RESULT.md`.
