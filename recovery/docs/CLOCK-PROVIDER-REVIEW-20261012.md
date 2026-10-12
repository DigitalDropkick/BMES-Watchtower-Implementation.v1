# Clock/accounting status and provider migration review — October 12, 2026

**Section A remains completed and installed disabled. The live diagnostic path
now needs compatibility work before any Section B activation can be considered.**
Today's inspection found OpenClaw 2026.10.1 on Sentry; approved candidate 4559a13
requires 2026.9.3. The owner's reported provider migration is reflected in the
configured default `anthropic/claude-sonnet-5-5`. Neither provider configuration
nor runtime was changed by this review. No new key is needed for this read-only
stage; do not paste one in a conversation or export.

## What is current

The repeated Section A approval refers to work completed October 10. It was not
used to reinstall, refresh services, repeat consumed fixtures, create another
identity or reopen a maintenance clock. Read the original
`CLOCK-ACCOUNTING-INSTALLATION-RESULT-20261010.md` for the actual five accounting
cases, preserved expected failures, clock measurements and rollback.

Read-only checks on October 12 confirmed:

- Installed candidate `4559a13fb59a05196a85a51da77db4a2acb99cc1`: all 62 source
  hashes and retained file metadata match on Watchtower, Sentry collector and
  Sentry worker. All configs remain disabled and candidate/fixture units unloaded.
- Approved archive SHA256
  `e2b2e1de0a85aa34d7f62799477ca6b81f7cbeec090a03abc9104cf47d12233d` and all original
  export-manifest files match. The approved source package was not replaced.
- The four shared-wiring files, saved backups and guarded rollback helper match
  the installation report. Receiver and bridge are active under `ddk-watchtower`,
  with the same PIDs 2332807 and 2332819; loopback receiver TCP/8792 accepts a
  connection. No application request, report or refresh was needed for this check.
- Sentry remains SETUP in cycle `4527399c-cf39-4aed-ab6a-6956b4dc573f`, with
  unchanged state timestamp `2026-10-07T00:26:18Z`. Four technical rows remain
  PENDING. Human rows/confirmations and the 34 retained reports are unchanged.
- Recorder camera objects, inventory/storage binding and recorder PID 1767
  match the installation audit. Camera1 remains Manual and Camera4 Constant.
  This does not establish fresh recording health or continuous coverage.
- Prepared pilot `57b6d732-bc42-4f0e-ad78-58656a98a13c` is unused, disabled and
  has no live approval, readiness, lease, issued allowance or temporary access.
  Closed pilot `61034f49-7ccf-4f14-8303-23ce82a8611a` stays closed; its role files,
  revoked credentials and previous evidence are preserved.
- Administrative key/host-pin hashes and the owner's effective TCP/22 grant
  remain unchanged. The scheduled monitor stays active. No live state was edited.

The 363 Python tests, eight isolated rollback cases, five actual-account synthetic
cases and clock bounds 0.552669071s / 0.439430744s remain **October 10 results**.
They were not rerun. In particular, the older full-driver rehearsal does not prove
compatibility with the newly installed OpenClaw runtime. The two-second rejection
rule is unchanged; future activation still needs fresh clock checks.

## Provider and credential path: observed facts

Sentry's local configuration reports default model
`anthropic/claude-sonnet-5-5`, no configured fallback list entries, and an Anthropic
API-key auth profile. This verifies configuration, not provider acceptance or
model availability. No provider API request, model invocation or billing check
was performed.

The existing restricted session `agent:main:subagent:bmes-recovery-diagnostics`
still exists and has a valid session entry. Its inspected metadata has no
model/provider/auth-profile override; the current session-window model/provider
columns are null. Its stored policy retains wildcard tool denial, web search
disabled and delivery denied. Those stored restrictions have not been proved
effective under a new model call or the changed runtime in this review.

The reviewed relay does not contain a hard-coded xAI/Grok API key. Its path is:

1. Watchtower dispatches the bounded diagnostic job to the Sentry relay.
2. `recovery/openclaw_gateway.mjs` reads the existing local Gateway token in
   memory from Sentry's `openclaw.json`, authenticating to loopback port 18789.
3. Its request selects the existing `main` agent and restricted session, with
   `deliver:false`, `disableMessageTool:true`, `modelRun:true` and
   `promptMode:'none'`. It supplies no direct provider API key, explicit model or
   dedicated auth profile; model/provider resolution is delegated to OpenClaw.

The Gateway token and a model-provider API key have different purposes. Replacing
one with the other would be incorrect. A dedicated new Anthropic key for this pilot
requires a supported, explicit profile binding, without silently replacing the
production agent's normal credential or changing its default provider.

No credential value, conversation, camera source or footage was printed/exported.
Credential-store structure was inspected read-only; a narrow legacy-shaped profile
query found no matching entries, which is **not proof of a missing key**. Credential
availability, validity and the correct new-runtime provisioning mechanism remain
unverified. A first package-file search failed because Sentry lacks `rg`; the
failure was retained and the finite metadata search used Python instead. No package
was installed to support inspection.

## Concrete compatibility conflict and required next engineering scope

An actual-account read-only check as `bmess-ii` (UID 1000) reported:

| Check | Result |
|---|---|
| Candidate diagnostic policy package version | `2026.9.3` |
| Installed OpenClaw package version | `2026.10.1` |
| Version compatibility | FAIL: versions differ |
| Candidate root / diagnostic-state markers | Both disabled |
| Diagnostic config mode | `disabled` |
| Model calls / state mutations | 0 / 0 |

The explicit package checks in `diagnostic_worker.py` and
`openclaw_gateway.mjs` must not be bypassed by changing a version string and
assuming compatibility. The JS bridge would reject the current installed package.
Also, current preparation validates session identity and configuration schema,
but does not validate this installed runtime version or bind a provider/profile
before a maintenance claim. Therefore a fresh run of that unchanged rehearsal
alone would not resolve the newly observed conflict. No activation was attempted.

Before requesting any new secret or live window, prepare a separate reviewed
candidate that:

1. Inspects the installed 2026.10.1 SDK/protocol and its actual auth-profile
   mechanism; verifies request restrictions, correlated acceptance and result
   handling off-path with synthetic fixtures and zero model calls.
2. Checks runtime version, SDK compatibility and the expected model/provider/profile
   binding during preflight **before claim, allowances or camera interruption**.
   Tests rejection of drift, missing credentials, unexpected fallback and altered
   session/tool policy without consuming a pilot budget.
3. Provides a scoped, supported credential profile for the owner's requested
   dedicated key. Confirm the secure host-local entry procedure before asking for
   that key. Keep the production default, Gateway token and old credentials intact.
4. Returns the exact new candidate, disabled installation/rehearsal scope and
   any additional permissions required. Do not amend the installed 4559a13 package
   or silently rebind its prepared owner record to different code.

This is a documented prerequisite, not completed adapter migration or permission
to modify live provider settings. Section B remains unauthorized. No restoration
readiness reply or API key is required from the owner now.

## Handoff and rollback

Worktree `/home/astro/Projects/bmes-observation-demo-20261008`, branch
`install/sentry-clock-accounting-disabled-20261010`; starting handoff
`b51026550a97f9a0c37a43cd2b794131129a10bf`. This follow-up changes documentation
only; the export manifest records its commit. No runtime source was altered.

Private read-only artifacts: `.local/clock-provider-review-20261012-5hs_7x44/`.
Redacted Desktop handoff: `BMES-Clock-Provider-Review-20261012/`.
Original October 10/11 exports remain unchanged. The new handoff contains only
selected nonsecret evidence, not copies of runtime credential stores.

No live rollback is required. The retained installation rollback is still:

```bash
ssh -T astro@100.96.25.43 'sudo -n /usr/bin/python3 /var/backups/bmes-clock-install-20261010-4559a13/rollback-checked.py'
```

SHA256 `1d5545d728717b4ddf3322dbafc136e38f888b3bdcc955055cf6f463222f0c5c`.
Its current-state/cycle/disabled/PENDING/file-hash guards remain unchanged. It
restores only the approved prior policy/drop-ins and refreshes receiver/bridge;
it does not revert the owner's OpenClaw/provider migration or any database.
Do not run it merely to resolve this version mismatch.
