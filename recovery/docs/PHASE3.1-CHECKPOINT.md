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

Current stage: read-only reconciliation. Prior Phase 3 evidence is historical, and the
old deployment binding must not be silently reused after a move.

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
Tests: 140 Python recovery tests and 11 Node Gateway tests pass. Live validation of the
new collector and live rollover, authenticated intake and the new diagnostic are pending.
