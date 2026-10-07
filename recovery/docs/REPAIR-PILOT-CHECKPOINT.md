# Sentry repair preparation checkpoint — October 7, 2026

IN PROGRESS. Preparation only; no live deployment, repair, model call, notification,
role change, recorder/Gateway restart, or operational-state change is authorized.

Worktree `/home/astro/Projects/bmes-recovery-20260927`, follow-on branch
`prepare/sentry-repair-pilot-20261007`, based on `32626fc5a68e653a24997fa9ae56eebae58ad20f`.
Original checkout `/home/astro/Projects/bmes-controls` remains at `91035608d1997da5ddd9909f5ebe38b00966ebd7`.
Preserve all Phase 3.1 history, budgets, unknown sentinel and open isolated incident.

Current read-only audit confirms installed Phase 3.1 `d612f73316bc3d2ed3c317afa85db170f09105b7`
on both hosts, manifest matches, both disabled, no actions/routes, access grant absent.
Sentry account is **bmess-ii**, UID 1000, home `/home/bmess-ii`.
Watchtower account is **ddk-watchtower**, UID 999, home `/opt/ddk-watchtower`.

Installed Agent DVR build 7390 (UI boot and config). Its read-only edit forms resolve
mode 2 = Manual (cameras 1–3), 0 = Detect (camera 4), 6 = Constant, 3 = Disabled.
Encoders: Raw Record (1–3), Raw Live (4); all buffer 0; maximum segments 900s;
global schedule entries empty. All four currently reported recording.
Bounded active-MKV decoding succeeded for all four during 16:47:36–16:48:06Z:
frames 30/35/56/16; growth 3,932,160 / 2,883,584 / 4,456,448 / 524,288 bytes;
timestamp warning counts 0/1/0/2, no observed corrupt-video categories. Not repair proof.

Readiness gap: no production Sentry reports; normal policy has no `sentry-ser5`
camera mapping; isolated pilot reports were intentionally not projected. Growth
checks 2/3/4 remain manually PENDING; seven other PASS, 0/2 confirmations, one
enabled admin and no confirmer. Do not synthesize approval or deploy state.
Existing Watchtower owner credential destination matches the single enabled Addam
administrator and is a private-chat ID; prior successful notifier deliveries exist.
No owner staff-recipient enrollment exists; use existing owner route, not staff fanout.

Uncommitted source work adds v3 normal negative/unknown evidence, active raw playback,
post-action timing/continuity gates, fixed camera-1 start action, consumed allowance,
staged Sentry-only hooks, proposed disabled policy and collector units. First tests
found an obsolete baseline-as-recovery expectation; fixed, full rerun pending.

Next: complete source-only receiver/guard compatibility patch and reporting adapter;
test full synthetic flow and existing suites; finish self-contained proposal, review
diff, commit locally, export credential-free Desktop package. No old run_pilot_once
helper may be invoked. Ignored read-only audit scripts/results: `.local/repairpilot/`.
