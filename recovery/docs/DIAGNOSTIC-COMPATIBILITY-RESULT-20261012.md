# Diagnostic runtime compatibility preparation — October 12, 2026

Candidate: `5016dceadde0dac2c828261b2f57ef0c13c6cb3b` (local only).
Diagnostic archive SHA256: `6f8592dc64dd55dfabb597cf360a00b3e1999053999fc06cd235c0ef5a712ca7`.

**Local candidate prepared and tested. No live installation or model invocation.**
Vega resumed clean documentation commit `2a944a70b0ae38bf774c47ca5555d00cb2358bcf`
in `/home/astro/Projects/bmes-observation-demo-20261008`, branch
`prepare/diagnostic-runtime-20261012`. Exact candidate/archive hashes and the final
documentation revision are recorded in `DIAGNOSTIC-CANDIDATE-RELEASE.json` and the
Desktop export manifest. The installation/verification scope is consolidated in
`NEXT-DIAGNOSTIC-CANDIDATE-SCOPE.md`.

Read `CLOCK-PROVIDER-REVIEW-20261012.md` first for the starting state; an unchanged
copy is included in this export. Section A clock/accounting installation and its
five actual-account accounting trials were **not repeated**. No clock check,
maintenance claim, readiness timestamp, new pilot identity, report, key, camera
operation, repair, model call, message, service restart or recurring job occurred.

## Compatibility findings from the actual installation

Sentry's runtime account is `bmess-ii`, UID 1000, home `/home/bmess-ii`;
administrative SSH remains `ddropkick`. Package root is
`/home/bmess-ii/.npm-global/lib/node_modules/openclaw`, version **2026.10.1**.
Watchtower administrative access is `astro`, runtime `ddk-watchtower`; neither
account nor access policy changed.

| Concern | Historical 2026.9.3 adapter | Actual 2026.10.1 finding / correction |
|---|---|---|
| Runtime gate | Exact 9.3 version, SDK path | Separate bound adapter; exact 10.1 plus SHA256 of 30 inspected contract files. No version-only bypass. |
| Invocation | Gateway `agent`, read/write scopes, existing session UUID | Same RPC and scopes; require existing UUID **and lifecycle revision**; no `operator.admin` escalation. |
| Model selection | Delegates to `main` defaults | Explicit proposed diagnostic agent, canonical provider/model session pin and model fallback list `[]`. Per-request provider/model overrides require admin; adapter does not request them. |
| Credential pin | No explicit profile | Session user pin alone **retains same-provider failover candidates**. Require diagnostic-agent-local singleton auth order and a distinct local API-key profile. |
| Credential storage | Older JSON-shaped assumptions | Agent store/state SQLite plus shared `state/openclaw.sqlite`; `auth.sharedStore` is `state-db`. Auth order comes from `auth_profile_state`, not the secrets row. |
| Agent roster | Legacy list-shaped inspection | Current configuration uses `agents.entries`. `main.model` explicitly selects Anthropic/Sonnet 5.5, with no model fallbacks. |
| Tool/delivery restrictions | Inventory plus raw-model request | Retain wildcard denial, web search off, send policy deny and effective inventory check; `modelRun:true`, `promptMode:none`, `sessionEffects:internal`, `deliver:false`, message tool disabled. |
| Results | Correlated acceptance and one JSON text | Also require runtime provider/model/harness, requested/effective/response model, no reroute/fallback/tool success/delivery and exactly one successful execution-trace attempt; Python enforces the closed BMES result schema. |
| Durable accounting | Reserve unknown before transport | Retained. Duplicate completed/unknown jobs never redispatch; new IDs cannot replenish a one-shot ledger. Separate smoke reservation closes even on uncertain results. |

The old restricted `main` session still exists with its original UUID/lifecycle
revision and stored denial policy, but has **no provider/model/profile pin**.
It was not reset or reused. A shared production Anthropic API-key profile exists;
no credential value was printed, copied to this worktree, or used for a request.
The new `bmes-diagnostic` agent does not yet exist.

The roster finding refines the earlier review: a legacy-list inspection did not
establish absence of a `main` override. Current `agents.entries.main` positively
shows the explicit Anthropic selection. That is production configuration evidence,
**not owner approval of a diagnostic binding**.

## Proposed binding and isolation

Original Phase 2.1 records used the then-existing `xai/grok-4.6` route. The retained
instructions did not explicitly select its replacement for diagnostics. Addam
asked whether keeping the same provider was preferable. Recommendation:

- Provider/model: **`anthropic/claude-sonnet-5-5` — PROPOSED**.
- New diagnostic-only agent: `bmes-diagnostic`.
- New restricted session key:
  `agent:bmes-diagnostic:subagent:bmes-recovery-diagnostics`; its future UUID and
  lifecycle revision must be obtained from supported setup, never invented here.
- Agent-local credential profile: `anthropic:bmes-sentry-diagnostic`, `api_key`.
  Local auth order contains **only that profile**. Production `main`, its default,
  shared credential, order and existing session remain unchanged.
- Explicit built-in `openclaw` harness; no model or profile fallbacks, custom
  Anthropic proxy/credential route, key reference, OAuth replacement or ambient-key
  substitution. Missing/changed/duplicate profiles or unapproved binding fail closed.
- Root-owned host-local binding records actual runtime source contract, session
  identity/revision, provider/model/profile, credential-record fingerprint, config
  fingerprint and digest of the owner's exact selection. Fingerprints containing
  credential-derived material stay host-local. Exported template values are null.

Adding a separate agent is justified by the 10.1 failover behavior: changing
`main`'s auth order to isolate a diagnostic would change production-agent behavior.
The new local order instead excludes production credentials from this diagnostic.
Its workspace/agent directory are explicit, tools denied, heartbeat disabled and
no channel routing, timer or external delivery configured.

One registration interaction also needs explicit later approval: Sentry's main
agent currently inherits a six-hour heartbeat. The new diagnostic's explicit
zero heartbeat would otherwise remove main from enrollment. The pure proposal
builder adds `main.heartbeat:{}` to preserve its inherited schedule; installed
runtime functions verify the unchanged active cadence. No production agent was
modified here. That narrowly identified companion setting and hot-reload effects
are included in the proposed scope, not silently treated as already authorized.

The returned runtime metadata intentionally omits the precise credential profile
ID (`credentialSource` reports `kind:profile`). We do **not** claim it supplies an
independent profile-ID attestation. Exact profile selection is established through
the pinned source semantics, singleton local auth order, duplicate rejection and
unchanged binding checks before/after dispatch. Provider acceptance remains untested.
Runtime-reported fallback, unknown/missing metadata, alternative response-model
names, extra attempts or loss of restriction produce **unknown**, never success.

Same-provider diagnostics simplify this pilot, but share Anthropic's availability.
Independent deterministic detection, deadlines, verification and escalation do not
depend on a model being responsive. No hidden second provider is added.

Anthropic's [model overview](https://platform.claude.com/docs/en/models/overview)
lists `claude-sonnet-5-5`; this confirms the public identifier, not access for this
account. OpenClaw's [credential semantics](https://docs.openclaw.ai/auth-credential-semantics)
describe session pins retaining ordered retry candidates. Installed package code,
not current web documentation alone, is the compatibility basis.

## Implementation and verification

New modules: `diagnostic_binding.py` (read-only SQLite/hash/binding checks),
`openclaw_bound_gateway.mjs` (restricted 10.1 transport/result checks),
`diagnostic_runtime_probe.mjs` (finite read-only installed-code regression), and
`diagnostic_smoke.py` (new synthetic-only single-use runner), and
`diagnostic_registration.py` (pure proposed delta with heartbeat preservation).
Three configuration/contract files ship unapproved or disabled. Worker dispatch
selects the new adapter only for the new exact contract; historic 9.3 implementation
and tests remain available for history, never as a 10.1 fallback.

Activation preflight now checks runtime/provider/profile first as `bmess-ii`,
before reading readiness or creating a claim/allowance. Full plan construction
uses the new session binding, not the consumed `main` diagnostic session. A second
check immediately before any future stop rejects intervening binding drift;
clock freshness is checked before and after that bounded inspection. The original
two-second clock gate, 240-second readiness gate and pilot deadlines are unchanged.

Validation evidence in the export:

- Recovery Python suite and focused Python/Node regressions; final counts and
  logs are in `DIAGNOSTIC-CANDIDATE-RELEASE.json` and `TEST-RESULTS.txt`.
- Actual new Python worker → bounded Node process → new JS adapter → fake Gateway
  → closed Python result validation, including authentication failure and malicious
  schema content. All inputs/credentials in these tests are synthetic.
- Runtime versions/source drift, altered restrictions, session/provider/profile
  mismatch, duplicate JSON, missing/rotated credentials, ambiguous order, fallback,
  timeout, late/malformed/unmatched responses and consumed/unknown replay coverage.
- **Actual Sentry account, read-only:** all 30 contract hashes verified; tracked
  installed-module probe passed eight checks: request schema, rejection of a made-up
  `authProfileId` RPC parameter, raw-model tool suppression, local auth-order
  precedence after store merge, the pin-alone failover behavior, singleton auth
  attempts, user-pinned model fallback suppression and heartbeat preservation. Synthetic inputs only;
  zero Gateway/model requests. Raw successful/failed local test outputs retained.
- Disabled package/import/CLI rehearsal and release hash verification are recorded
  in the release manifest. No archive was transferred to a production root.

A full regression run caught the new pre-stop read preceding the old clock
freshness check. Ordering was corrected and the existing clock rejection test
retained: invalid timing still blocks before any remote request/stop intent.

## Preserved live state and limits

Read-only final comparisons match all files and metadata of installed `4559a13`
on all three roles (62 source files each), all stop markers and unused state.
Prepared `57b6d732-bc42-4f0e-ad78-58656a98a13c` still has no live approval, readiness,
lease, claim, credentials or allowance. Closed `61034f49`/candidate `737379ca` files
match on every role. Prior roots/windows, administrator key/host pins and owner
TCP/22 grant remain unchanged. Sentry stays in the same SETUP cycle; 34 reports,
human rows and four technical PENDING values are preserved. Recorder PID/config
match; Camera1 Manual and Camera4 Constant are preserved. Existing monitoring is active.

No fresh recording health or recovery is inferred from these checks. No real
provider authentication, diagnostic completion, newly registered-agent tool
inventory, session creation or credential provisioning has been exercised. Those
are explicitly gated in the next scope. No restoration-readiness request is needed.

Rollback now: **none on production**; nothing was installed. Keep this branch for
review or switch a clean local worktree to `2a944a70b0ae38bf774c47ca5555d00cb2358bcf`.
Do not reset/amend history or run the old installation rollback for this preparation.
No push, merge or publication occurred.
