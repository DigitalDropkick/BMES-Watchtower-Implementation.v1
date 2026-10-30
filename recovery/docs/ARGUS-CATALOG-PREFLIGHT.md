# Argus diagnostic catalog preflight

**Execution update, October 30:** candidate
`75663ab13b0e057cf9459f556546c22e53cf13ad` was subsequently installed into a new
disabled Argus root. All 29 source hashes matched, installed schema rehearsals
passed, and its actual-account read-only catalog check passed. No refresh, pin,
model allowance or model call occurred in this new root. The earlier successful
synthetic provider test and its consumed ledger remain in candidate `3692b99`.
See `ARGUS-INTEGRATION-CHECKPOINT.md` for execution receipts and archive hashes.

The sections below retain the source-preparation contract and explain the
implementation. Preparation itself did not change installed roots, provider keys,
model bindings, session identities or one-shot execution state.

## Observed provisioning gap

The dedicated Anthropic API-key profile was created successfully in the isolated
agent's store. A subsequent `models.authStatus` with `refresh:false` still showed
only inherited `anthropic:manual`. Session pinning then failed with
`INVALID_REQUEST: Runtime openclaw not available...`, before a session mutation.
That text did not establish that the installed runtime was missing.

One separately scoped `models.authRefresh` with
`{operation:"update",agentId:"bmes-diagnostic"}` refreshed prepared authentication
metadata. A following status showed the dedicated profile as `saved` and the
stored singleton order `["anthropic:bmes-argus-diagnostic"]`. A new administrative
pin succeeded against the same session/lifecycle identity. The retained host
comparison reported unchanged source/config, main/shared stores and process IDs.
This sequence supports stale prepared authentication metadata as the provisioning
gap. It is not proof that the provider will authenticate or complete a diagnosis.

Installed source confirms that status with `refresh:false` reads the prepared
catalog, while the supported refresh reloads shared ownership, clears status
usage cache, refreshes the provider-auth runtime snapshot and prepares the exact
agent's model runtime. The refresh is an administrative cache mutation and must
remain separately approved; it is not silently hidden inside read-only preflight.

## New implementation

`recovery/diagnostic_catalog_preflight.mjs` exposes:

- `catalogPreflight`: default read-only status operation; checks the saved local
  profile/order and exact protected snapshot before connecting, then requires the
  live prepared catalog to contain the dedicated saved API-key profile with a
  stored singleton order. It rejects inherited/config profiles, wrong provider,
  ambiguous/expired profiles, extra fallback order, malformed or stale results.
- `setupSessionWithCatalog`: a composition with the existing `setupSession`
  implementation. It requires matching candidate/session/lifecycle/config scope
  and a successful read-only catalog check **before the pin claim is created**.
  The original session restriction, identity, tool and delivery checks still run.
- A separately approved `refresh` operation: one durable administrative claim,
  one exact `models.authRefresh`, one status recheck and unchanged protected local
  snapshot. Missing prepared metadata may be refreshed; contradictory profile or
  order state requires review. An already-correct catalog needs no mutation.

No `models.list`, auth/key mutation, agent invocation, session creation or model
completion is used by catalog checking/refresh. `setupSessionWithCatalog` may
perform only its separately approved existing pin operation after the gate.

The fixed target is Argus, account `bmesecurity`, OpenClaw `2026.10.1`, agent
`bmes-diagnostic`, profile `anthropic:bmes-argus-diagnostic`, and the existing
dedicated session/lifecycle. Main production agent defaults are not selected.
Raw status responses, account identities, keys and provider errors are never
written to receipts. Output contains only an allowlisted readiness verdict.

## Future installation and execution contract

The diagnostic packager and strict installer now include this helper and
`recovery/config/openclaw-2026.10.1-catalog-contract.json`, for exactly 29 reviewed
source files. The existing profile/session setup dependencies remain included.
The installer creates a new private, empty `catalog-state` directory under the
new disabled root. No allowance or catalog approval is created. Existing roots
cannot be overwritten. No installed file is changed by this source preparation.

Before any invocation, a separately authorized installer provides a root-owned
`maintenance/catalog-preflight.json` with:

```json
{
  "schema_version": 1,
  "system": "argus-ser5",
  "approved": true,
  "operation": "check OR refresh",
  "candidate_commit": "EXACT_REVIEWED_40_HEX_COMMIT",
  "setup_id": "NEW_ADMINISTRATIVE_UUID",
  "gateway_config_sha256": "CURRENT_CONFIG_HASH",
  "inspection_sha256": "CURRENT_READ_ONLY_INSPECTION_HASH",
  "session_id": "EXISTING_DEDICATED_SESSION_UUID",
  "lifecycle_revision": "EXISTING_LIFECYCLE_UUID",
  "issued_at": 0,
  "expires": 0
}
```

These are documentation placeholders and cannot pass validation. Validity is an
absolute maximum of 900 seconds. The helper's execution deadline is at most
45 seconds with a 60-second outer process limit. Restart cannot extend either.

`inspection_sha256` is `snapshotDigest({...inspect_setup(root,"after"),
disabled:true,runtime_version:"2026.10.1"})`. The existing inspector runs under the
actual account and checks root/state disabled markers, disabled diagnostic config,
fixed profile and singleton order, session restrictions and dedicated identity.
The digest binds the credential fingerprint and main/shared/other-local/session
preservation facts without exporting raw stores. Prepare this approval before a
model allowance exists; this administrative inspector deliberately refuses
execution state outside its provisioning scope.

For refresh only, use the installer's `<candidate>/catalog-state`, owned by
`bmesecurity`, mode 0700. This is separate from diagnostic allowance state.
Records are exclusive 0600 files, atomically claimed and fsynced:

```text
catalog-<setup_id>.claim.json
catalog-<setup_id>.refreshed.json
catalog-<setup_id>.result.json
catalog-<setup_id>.unknown.json
```

A duplicate or unknown claim is never rerun. An explicit new read-only check can
inspect current readiness; it does not erase or reuse the unknown claim. No new
refresh identity should be issued simply to retry an uncertain operation.

After separately approved installation, the finite commands are:

```sh
node recovery/diagnostic_catalog_preflight.mjs --rehearse
node recovery/diagnostic_catalog_preflight.mjs --operation check
# Only with a separate matching refresh approval:
node recovery/diagnostic_catalog_preflight.mjs --operation refresh
```

The tracked `diagnostic_session_setup.mjs --operation pin` now calls
`executeSetupOperation`, loads the protected catalog context with operation
`check`, and invokes `setupSessionWithCatalog` using the **same Gateway client**
and matching catalog/session approvals. The client connects once. Catalog
readiness must pass before the original pin function can create its claim.
Session creation remains unchanged and does not require a credential profile
that has not been created yet. Refresh is still separate; the pin CLI never
refreshes automatically. Lazy module imports avoid a static circular dependency.

This wiring does not retroactively modify old installed roots. A new disabled
installation and actual-account read-only catalog check remain deployment
verification; another pin or model call is unnecessary for an already-correct
session. The source's `--rehearse` includes both session and catalog schemas.

## Validation and boundaries

Seventeen fake-SDK cases cover ready/stale catalogs, provider/profile/order
mismatches, missing local credentials, config/store drift, schema mismatch,
authentication failure, timeout, duplicate/unknown refresh, expiry, malformed
responses, output redaction, durable private files and actual pin composition.
Together with the existing 32 session tests, all 49 cases pass. Seven additional
tests exercise the same `executeSetupOperation` path used by the actual CLI:
successful gate-before-claim ordering, stale/missing approvals, identity/config
drift, schema mismatch, unchanged creation, one connection and unknown pin
execution without another attempt. Strict installer tests verify the 29-file
package and the separate empty private catalog-state directory.

Read-only Argus inspection verified 48 installed source hashes for the status,
refresh and scope entrypoints/direct imports plus schema, supplementing existing
runtime/setup contracts. This is not a whole transitive-package audit. The actual
installed validators accepted both exact status/refresh parameter objects and
rejected an extra field: three schema checks passed with zero Gateway/model RPC.
No live status/refresh/pin was executed by this new helper during preparation.

No service restart, root installation, new credential, model allowance, camera
operation or notification occurred. Existing successful live cache-refresh/pin
evidence remains separate from these mocked helper tests. Rollback for this
source-only change is omitting it from a future package; no live rollback applies.
