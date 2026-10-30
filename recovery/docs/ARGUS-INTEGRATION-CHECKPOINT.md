# Argus Anthropic integration — October 30, 2026

IN PROGRESS. No camera, repair, model or notification operation has occurred.

## Actual disabled diagnostic installation

Candidate `82b0013a27c9952ef1fb4a2eab16731af5ec8bb5` was installed into
`/home/bmesecurity/diagnostic-candidates/82b0013a27c9952ef1fb4a2eab16731af5ec8bb5`.
Archive SHA256: `9a183fbef003364740ec3172c4ae2f6044fd8699228ae457787eddd474b290ec`.
All 27 source hashes matched. Both root/state disable and repair-pause markers
remain present. Actual-account runtime/schema rehearsals passed.

The supported local SDK registered `bmes-diagnostic`; the running Gateway's
read-only `agents.list` confirms it alongside `main`, which remains default.
No Gateway restart occurred. Configuration changed only by the reviewed
multi-agent preservation delta. Post-write config hash:
`71ccb9a189cae49c1df5f49b7d691c7e31172579124aa152d136604f18a8c562`.
Gateway PID 1644 and recorder PID 12409 were preserved.

One new session was created and restricted without an initial turn:
session `bd7dbe47-d584-47dd-bc15-838dcf814546`, lifecycle
`5895d56a-3139-4af2-98e7-5534cbdddd01`. Actual effective tool count is zero,
delivery is denied, and model calls remain zero. Provisioning receipts remain
in the original candidate state; do not repeat registration or creation.

The pre-key inspection correctly stopped on npm's 0664 files. A source-only
correction now accepts the verified owner-private group only, checks every
ancestor and primary/explicit group membership, rejects other writers and
world-write, and retains exact runtime hashes. Protected approval/auth paths
remain strict. Ten focused profile tests and the corrected actual-account
off-path inspection passed. Install this correction as a new disabled root;
reuse the established restricted session without repeating its creation.

Worktree: `/home/astro/Projects/bmes-argus-anthropic-20261030`.
Branch: `prepare/argus-anthropic-20261030`.
Parent: `3135acdee1d23c37581a739e3c40f50ce3520658`, previously verified on GitHub.
The original Sentry worktrees, identities, consumed allowances and installed
candidate roots are preserved. This branch does not extend a Sentry maintenance
exception to Argus.

## Current verified access and runtime

- Supplied address `100.111.222.8` rejected `ddropkick` public-key login. No
  changes were made there. Saved SSH alias and current Tailscale inventory identify
  Argus as `100.69.40.117`, hostname `bmesecurity-SER`.
- Successful login is `bmesecurity`, UID 1000, home `/home/bmesecurity`.
  OpenClaw runs under that same account; gateway PID 1644 at preflight.
- Argus and Sentry both run OpenClaw 2026.10.1 and match all 30 reviewed runtime
  file hashes. Both select `anthropic/claude-sonnet-5-5`, no model fallbacks;
  heartbeat model is `anthropic/claude-haiku-5-5`. This is configuration evidence,
  not authenticated provider execution.
- Sentry is reachable. Its production agent is already Anthropic; there is no
  reason to replace its production key or provider setting for this task.

## Recording and readiness differences

Argus runs `AgentDVR.service` as root from `/opt/AgentDVR` (PID 12409 at audit),
not Sentry's user/service/path. It has 14 configured views, 11 enabled and six
with recent recording-file metadata (11–16). Views 12 and 13 share a source and
cached device identity; 11, 14, 15 and 16 are separate. This matches Addam's five
physical cameras, one with two views. No footage or credentials leave the host.
These are configuration, passive network-cache and file-metadata observations;
fresh byte growth and playable video have not been measured on Argus.

Watchtower marks `argus-ser5` DEPLOYED, with no open SETUP cycle, zero normal
field reports and no Argus normal recording policy mapping. Its existing alert
behavior must be reviewed before any normal evidence intake is enabled. The
Sentry SETUP-only no-alert justification does not apply.

Owner requests: most deployments use four cameras; determine startup inventory,
compare the same device/view identities five minutes after first check-in, and
hold the qualifying baseline until the next boot. Do not substitute counts for
identity, reduce a baseline on a dropout, or claim that current file metadata
proves which cameras were recording at boot. Current boot: 16:51:52 UTC.

## Work underway

- Explicit Sentry/Argus diagnostic host/account/path/profile binding, with legacy
  Sentry behavior retained. Argus permits Anthropic diagnostics with null repair
  advice only; no Sentry Camera1 action or maintenance exception is imported.
- New disabled-only installer, guarded against source/hash/account/root drift.
- Secure dedicated profile entry using the actual installed credential helpers;
  key entry must stay in a hidden terminal prompt, never chat, argv or Git.
- Registration must preserve main's inherited heartbeat and use the supported
  local config writer. **Do not use Gateway config.patch/apply: it schedules a
  restart.** The actual SDK requires first-multiagent ownership materialization:
  explicit main workspace, system/talk ownership, ownership mode and a Telegram
  wildcard route back to main. Those preserve the previously implicit main roles;
  arbitrary routing changes are rejected. The corrected writer passed an actual
  installed-SDK off-path synthetic write, and the actual Argus read-only projection
  and cron/Gateway-lock compatibility guard passed. Live hot application is still
  unperformed at this source checkpoint.
- Pure boot-baseline logic and synthetic regression coverage; no recurring
  collector or production observation is authorized by those tests.

Private audit and test artifacts: `.local/argus-20261030/` (ignored, never export
wholesale). A final execution report will distinguish installed files, actual
account rehearsals, synthetic tests, provider execution and remaining integration.

Next: finish source review/tests, commit and hash the candidate, install its
diagnostic-only package disabled, run actual-account runtime/import/disabled
checks, then prepare scoped registration and secure key entry. No consumed
Sentry helper may be reused.

Source checkpoint validation: 440 Python tests and 122 Node tests passed on
October 30. Whitespace validation passed. Actual installed-SDK off-path
registration and credential-store fixtures passed without production writes or
model calls. The disabled diagnostic package includes 27 hash-listed source
files. Registration, session provisioning and private key entry are distinct
steps; no invocation allowance is granted by installing them.

The owner subsequently confirmed continuous recording for baseline cameras and
extended availability to approximately three to four hours before tonight's
deployment. That preference does not convert unmeasured footage into recording
proof. View 16 is encoded MP4, while 11–15 are raw MKV; complete encoded playback
may await a 900-second segment. Current boot-time capture is absent, and index
timestamps span a recorder restart. Keep those limits explicit when preparing
the observation path and its fixed five-minute inventory comparison.
