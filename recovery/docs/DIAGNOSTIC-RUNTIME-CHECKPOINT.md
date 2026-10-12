# Diagnostic compatibility checkpoint — October 12, 2026

Candidate: `5016dceadde0dac2c828261b2f57ef0c13c6cb3b` (local only).
Diagnostic archive SHA256: `6f8592dc64dd55dfabb597cf360a00b3e1999053999fc06cd235c0ef5a712ca7`.

LOCAL PREPARATION COMPLETE; NO LIVE INSTALLATION/PROVIDER TEST.

Read `CLOCK-PROVIDER-REVIEW-20261012.md`, then
`DIAGNOSTIC-COMPATIBILITY-RESULT-20261012.md` and
`NEXT-DIAGNOSTIC-CANDIDATE-SCOPE.md`. Exact source commit, package hashes,
test counts and verification are in `DIAGNOSTIC-CANDIDATE-RELEASE.json`.
Desktop `BMES-Diagnostic-Compatibility-20261012/EXPORT-MANIFEST.json`
records the final documentation/export commit. All commits are local.

Worktree `/home/astro/Projects/bmes-observation-demo-20261008`.
Branch `prepare/diagnostic-runtime-20261012`.
Parent `2a944a70b0ae38bf774c47ca5555d00cb2358bcf`.

Installed `4559a13fb59a05196a85a51da77db4a2acb99cc1` and prepared unused
`57b6d732-bc42-4f0e-ad78-58656a98a13c` remain disabled and unmodified.
Closed 61034f49 and all prior histories/budgets/access state remain preserved.
Section A clock/accounting was not repeated. No new pilot identity, key, claim,
readiness, lease, model invocation, report, action, notification, service reload
or new live agent was created.

The actual package is 2026.10.1, with `agents.entries.main` explicitly set to
Anthropic/Sonnet 5.5. Current old isolated main session has no model/profile pin.
New adapter checks 30 runtime-source hashes, exact identity/lifecycle/provider/model/
profile, agent-local singleton auth order, restrictions and runtime completion.
User profile pins alone do not disable 10.1 same-provider rotation. A dedicated
agent/profile is proposed to preserve production authentication. Registration also
needs an explicitly approved `main.heartbeat:{}` companion to preserve the current
six-hour heartbeat while the diagnostic heartbeat is zero. Pure installed-runtime
checks cover that interaction. No runtime setting has been changed.

Provider recommendation remains **PROPOSED** `anthropic/claude-sonnet-5-5`, dedicated
`anthropic:bmes-sentry-diagnostic`, agent `bmes-diagnostic`. Addam asked for advice
about using the same provider; that was not converted into explicit activation or
credential approval. No key needed during preparation. The actual provider/key
acceptance and new effective session tools remain untested.

The new synthetic smoke has a separate immutable reservation, one logical call,
60-second absolute deadline, automatic stop marker, and zero repair/delivery routes.
Source-only tests use synthetic state and fake Gateway replies. Actual Sentry checks
only read package/config/SQLite metadata or exercise pure SDK functions with synthetic
objects as UID1000. No raw conversation, footage or credential value was exported.

Private artifacts `.local/diagnostic-runtime-20261012/`; never export wholesale.
Redacted export includes the starting clock/provider review, new scope/results,
source diff, disabled package, test logs and selected sanitized evidence only.

Next task requires owner approval of the exact binding, disabled diagnostic-target
installation, isolated registration/heartbeat-preservation/hot-reload effects, and
the separately budgeted provider smoke. No restoration-readiness question now.
Do not install a new repair candidate or rebind 57b6d732 as a side effect. A later
repair pilot needs its own newly approved identity/candidate, driver rehearsal,
fresh evidence/clock/readiness and fixed maintenance window.

Safe local resume:

```bash
cd /home/astro/Projects/bmes-observation-demo-20261008
git status --short --branch
git log -3 --oneline
python3 -m unittest discover -s recovery/tests -q
node --test recovery/tests/openclaw_bound_gateway.test.mjs recovery/tests/openclaw_gateway.test.mjs
```

No production rollback needed for this task. Keep the branch or switch a clean
worktree back to the parent without reset/amend. The installed Section A rollback
remains available in its original report and was not run.
