# Replacement maintenance driver checkpoint

October 9, 2026. Preparation and DISABLED installation only. No replacement live
window is authorized by this task. The closed b1 attempt and its Camera4 Constant6
change remain intact. Single-owner maintenance eligibility remains the approved
approach; no second confirmer is required for that bounded exception.

Worktree: `/home/astro/Projects/bmes-observation-demo-20261008`.
Branch: `prepare/sentry-replacement-driver-20261009`.
Parent: `ed7a267f9dd9c839dfd9a2a3801bf37b528aff5e`.

Implemented tracked `recovery/deploy/activation/` driver, with a read-only `rehearse`
command and a separately gated `activate` command. The same full plan validator is
called before a clock/claim and before the first configuration write. It uses the
installed `runtime_source` schema, replaces the closed lifecycle rather than merging
it, validates the real controller Policy plus correlated worker/diagnostic/route
settings, and checks source/owner/cycle/disabled/unconsumed state. Camera4 mutation
and all old one-shot helpers are absent. Fixed wrappers use correct GNU env ordering.

Verified locally: 326 recovery Python tests; 13 fake-gateway Node tests. These include
15 new driver regressions and the prior six normal-policy regressions. Exact writer
success, schema drift with zero writes, preclock rejection, cross-role correlation,
unknown baseline, fixed wrappers, cleanup on failure and a simulated full driver
flow are covered. Synthetic execution is not live repair proof.

Read-only policy rehearsal on Watchtower UID999 passed against actual central policy
SHA256 `5beb70caf343f654d52faadd2910f143807b16edbaca8b261797af4b4c92b392`.
No file writes or clock. Current host preservation matched the closed attempt.

Next: package committed source, rehearse all three installations locally, perform
additive disabled host staging with backups, record a new prepared pilot identity,
verify imports and disabled behavior under actual accounts, wire the disabled source,
run the full installed read-only rehearsal, and export the reviewed result.

Private artifacts: `.local/replacement-prep-20261009/`; never export wholesale.
Do not run `activate`, issue access, clear stop markers, collect recordings, stop a
camera, call a model, send a notification, or start a scheduler during this task.

Installed rehearsal checkpoint: f4cdc6cb37086f0607071a1df98861dbc4135c0a
was staged disabled with pilot 978b7f03-1f83-4522-ac68-b74d41591de4. Its read-only
rehearsal found that the installed gateway stores session identity in its per-agent
SQLite database, not legacy sessions.json. No activation/credentials occurred. The
SQLite correction reads only the existing exact session identity and validates its
window; it matches the prior approved session without reading conversations. This
candidate will remain disabled/revoked as preparation evidence. The final corrected
commit and fresh prepared identity will be recorded after the repeated disabled
installation and full actual-policy rehearsal. No maintenance clock has started.
