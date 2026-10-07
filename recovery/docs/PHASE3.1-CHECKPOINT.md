# Phase 3.1 checkpoint — October 6, 2026 — Vega

Authorization: Addam's current “Please proceed” following the project summary.
Resume read-only verification and fresh recording evidence, then one newly authorized
diagnostic pilot only after its prerequisites pass. Repairs, staff notifications,
recurring jobs and existing-service restarts remain prohibited. Preserve both earlier
consumed allowances, isolated session and audit records. Never reset or reuse them.

Starting revision: `379c02365648471250c642d97fdfcbf53a7c41cd`.
Branch: `pilot/sentry-phase31-20261006`. Worktree was clean before this phase.

Plan: reconcile host/deployment/inventory/storage and prior disabled state; collect
fresh bounded evidence, including a longer camera-4 sample and live rollover; validate
authenticated intake; prepare separate durable pilot state and narrowly scoped access;
verify the corrected stop checks and session isolation before exactly one dispatch;
collect post-evidence, disable execution and revoke temporary access; report results.

Initial access: both expected hostnames reachable. Sentry accepts `ddropkick` through
its existing alias. Watchtower rejects `ddropkick`; its previously supplied non-root
`astro` account still works. No account, credential or permission change made.
Network sandbox approvals were required for SSH. No model invocation has occurred.

Current stage: recording evidence and disabled installation complete. Owner subsequently
authorized bypassing the deployment prerequisite for this one diagnostic. A narrow
SETUP-cycle exception is implemented/tested locally; rollout/configuration/pilot pending.
It leaves production checklist, deployment state and two-person approvals unchanged.
New allowance UNUSED.
Prior Phase 3 evidence is historical; never reuse the old deployment binding after a move.

Read-only findings (October 7 UTC / October 6 EDT): both earlier releases match their
manifests and remain disabled, with prior consumed outcomes unchanged. Recorder boot
is October 5; no restart performed here. Four cameras and disk identity match the prior
configuration; free space is about 81%. Existing staff/Gateway/source hashes match.
Watchtower was TRANSIT; Addam reported “up and running. updating via telegram now”.
Read-back is SETUP at 00:26:18Z with checklist items pending. No lifecycle changes by us.
The isolated session still has the same UUID, read-only/send-deny, zero tools, no active
run and only operator.read/write. No model call made.

An observation-only policy directory was created on Sentry beneath the old Phase 3 root:
`phase31-observation-20261006/` with two nonsecret JSON policies. Watchtower preparation
correctly refused when the owner changed TRANSIT to SETUP concurrently; its matching
directory was not created. This incomplete observation package is inert and not used.

Fresh 60-second measurement at 00:30:27Z: all four cameras grew (7,864,320 / 2,883,584 /
4,718,592 / 1,048,576 bytes). Strict two-second opening decode found zero frames.
Further bounded reads found first keyframes at 2.824 / 5.349 / 2.203 / 1.139 seconds
in then-current completed clips; later samples decoded. No camera/file changes made.
The new collector explicitly measures first-keyframe delay, actual sample offsets and
decode warning counts; version 2 intake requires those fields. Unknown timing or missing
opening keyframes within ten seconds stays insufficient. This does not claim every
frame or the pre-keyframe opening is playable. Synthetic delayed-keyframe video tests
exercise actual FFmpeg decoding. Backward compatibility with version 1 is retained.

Phase 3.1 code uses separately pinned installation roots, SSH key and invocation state.
The operator window now verifies the installed bridge's stop resolver as the runtime
before and after arming, without contacting Gateway. Prior roots remain disabled.
Tests: 140 Python recovery tests and 11 Node Gateway tests pass. Live collector, rollover
and authenticated intake results are recorded below; the new diagnostic is still blocked.

Current verified state:

- Runtime commit `ffd544592efa5fbad77a829c325e552bd228243d` installed at new roots
  `/home/bmess-ii/bmes-phase31` and `/opt/ddk-watchtower/bmes-phase31`; 16 source files
  match on both hosts. Prior releases were not upgraded or re-enabled.
- Observation-only policies are `observation-collector-policy.json` (Sentry) and
  `observation-evidence-policy.json` (both), using a distinct observation identity,
  not the old deployment identity. HMAC keys remain in the prior protected roots and
  are reused in place. No key material was exported or copied.
- Three v2 live 60-second reports were authenticated into the new isolated
  `evidence/observation.sqlite3`, at 00:49:54Z, 01:31:39Z and 01:54:03Z. All four cameras
  showed growth and three decoded samples. Camera 4 grew 786,432 bytes in the first
  two intervals and 693,668 bytes across one natural rollover in the final interval.
  All observation processes have finished; no recurring timer exists. Final measurement
  and receipt: `.local/phase31/camera4-rollover-{signed,receipt}.json`.
- Installed disabled entrypoints passed on both actual runtime accounts. State dirs
  still contain only DISABLED and PAUSE_REPAIRS. Sentry's installed JS stop resolver
  recognizes the new root and blocks. No pilot configs, SSH key grant or diagnostic
  ledger have been created. New allowance is authorized but unused.
- Latest read-back at 02:05:24Z remains SETUP: seven PASS, recording_2/3/4_growing
  PENDING. Addam completed some checklist entries and said it should be good to go;
  read-back still blocks. Installed source and DB confirm 0/2 approvals,
  only one enabled admin and zero confirmers. Second eligible human is required; staff
  permission changes remain unauthorized. Owner must select/authorize that access step.
  Existing buttons: Sentry → CHECKLIST → verified items → CONFIRM READY twice from
  distinct eligible humans → admin DEPLOY. Admin-only check buttons cycle states;
  do not blanket-mark them. Network probe passes; production recording-report count0.
  Never fabricate manual checks, bypass approvals, send Telegram or change this state.
  The pilot must await DEPLOYED and a fresh deployment-bound baseline; authorization
  for the one new allowance remains valid and does not need to be requested again.
- Final disabled verification passed on both hosts; state contains only the two stops,
  no new config/key/ledger. Final audits preserve historical budgets, source/config/key
  hashes, recorder/Gateway processes and all inspected service activation timestamps.
  Files: `.local/phase31/final-preservation-comparison.json`, `final-*-disabled.jsonl`,
  `final-readiness.jsonl`. The existing Watchtower timer's running→waiting change is normal.
- Full report: `recovery/docs/PHASE3.1-EVIDENCE-RESULT.md`; export target:
  `/home/astro/Desktop/PHASE3-EVIDENCE-RESULT.md`. Existing September report remains in Git.
  Next: resolve normal owner-side readiness/approver gate, read DEPLOYED, prepare separate
  disabled pilot configs/scoped relay key bound to that deployment, refresh isolation
  and fresh evidence, run the already-authorized one diagnostic, collect post-evidence,
  disable/revoke, preserve any uncertain outcome without retry. Never run old pilot helpers.

Owner-authorized exception supersedes the preceding deployment prerequisite for this one
diagnostic only. Policy is limited to phase31 forced-command transport, diagnostics-only,
no repairs/routes, one setup cycle + unchanged state timestamp, and a maximum one-hour
dispatch approval with time remaining for the whole diagnostic. The independent verifier
accepts it only when explicitly called for a diagnostic, never as recovery proof. Version-2
recording evidence remains mandatory. Existing one-shot controller/relay budgets remain.
Tests now 144 Python (plus unchanged 11 Gateway tests); added cases cover expired/future
approval, changed/completed/ambiguous cycle, changed lifecycle, stale/missing/non-growing/
unplayable evidence, schema downgrade, no production writes and no repair authority.
Code rollout must preserve disabled roots and original ffd5445 source/manifest backups.
