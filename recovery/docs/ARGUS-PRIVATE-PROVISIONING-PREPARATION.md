# Private two-host report provisioning — prepared only

`argus_private_provisioning.py` closes the private credential handoff seam. The earlier
six-file package is installed and import-checked on Argus only; the new seven-file
candidate and Watchtower root-runtime correction are local preparation. The private
endpoint has never been invoked live. Watchtower's earlier installation stopped at
its service-owned source ancestor. Read `ARGUS-ADMINISTRATIVE-RESULT-20261030.md`. The current site boot missed the
approved120-second capture gate; this work does not reopen that gate, extend a
lease, create credentials or activate normal observation.

The only operation is **prepare disabled**. Neither this module nor its CLI clears
observation markers, enables normal/relay policy, collects footage, calls a model
or sends a notification. Each host's protected request must independently approve
the exact same new plan and original900-second lease. The coordinator requires
more than700seconds remaining before it starts; no date is generated or refreshed.

## Exact proposed interfaces

The proposed trusted root sidecar package has exactly seven reviewed files under
`/opt/bmes-argus-window-tools/<40hex-tools-commit>` with its pinned
`TOOLS-INSTALLATION.json`. The independently reviewed bootstrap loader verifies
all319 immutable runtime73 files and all seven sidecars before importing them.
Argus keeps its existing immutable runtime path. Watchtower root code uses the
separately verified mirror at
`/opt/bmes-argus-administration/runtime/73d0c5351480875b44b8f9ebbb908c8da29a9cdd`;
the service account retains its existing normal receiver runtime. No root import
is authorized from the service-owned `/opt/ddk-watchtower` ancestor.

Each role's later approved private request belongs at root-protected:

```
/var/lib/bmes-argus-observation/provision-requests/<plan-UUID>/argus.json
/var/lib/bmes-argus-observation/provision-requests/<plan-UUID>/watchtower.json
```

The operator's local coordinator takes a0600 public configuration containing
schema_version1, modeprepare, policy_statusAPPROVED, approvaltrue, systemargus-ser5,
plan_id, tools_commit, original issued_at/expires_at and source_bindings for both
roles. Each source binding contains tools_manifest_sha256 and
installed_manifest_sha256. It contains no credential value.

From the reviewed local source tree, the proposed command is:

```sh
python3 -E -s -B -m recovery.argus_private_provisioning \
  --config /home/astro/.local/state/bmes-argus-provisioning/window.json \
  --state-root /home/astro/.local/state/bmes-argus-provisioning/runs \
  --execute-approved-prepare
```

This is not authority to populate an approved request or start a new window. A
new create-only local plan directory and CLAIM.json precede any subprocess. An
existing plan directory, including an interrupted attempt, prevents another run.
The final RESULT.json contains only redacted receipts and cleanup requirements.

The coordinator uses existing pinned operator SSH access to
`bmesecurity@100.69.40.117` and `astro@100.96.25.43`, with batch mode, one connection
attempt, no forwarding/proxy/control-master, and fixed root loader arguments. It
preserves the existing local SSH authentication agent if one is configured. No
reporting credential is used for this administrative channel.

## Private protocol and deadlines

Only captured subprocess pipes carry the secret bundle. The endpoint rejects
terminal and regular-file stdin/stdout before provisioning. Framing is a4-byte
network-order length followed by at most65536bytes of strict JSON: duplicate keys,
nonfinite numbers, Boolean schema versions, oversized frames and mismatched
plan/transfer identities are rejected. A WT readiness frame is required before
sending any credential bundle. The verified loader passes its actual receipt to
the endpoint and through to the Watchtower provisioner. Missing, wrong-role or
old home-runtime receipts are rejected before readiness; the provisioner then
checks exact current manifest pins. The bundle cannot supply this authority.
The HMAC/public-key bundle is never written to a
local temporary file, command argument, public stdout, exception, log or audit.
SSH stderr is discarded; only validated redacted result fields are retained.

The Argus endpoint invokes the actual one-shot provisioner. Its independent
watchdog must be verified before canonical credentials exist. The supplied
create-only arm backend checks both unit files and loaded names are absent,
retains a durable install claim, writes exact fixed-date service/timer artifacts,
fsyncs the unit directory, reloads PID1 and arms only that timer. An existing
short-prefix unit is a conflict, not an overwrite. The observer separately checks
the actual ACCESS/current binding and loaded timer deadline.

During the private callback, one8-second Argus deadline covers bundle send and
receipt receive inside the provisioner's10-second callback bound. The local
coordinator uses one6-second deadline for *all* WT connection/readiness, bundle,
prepare, result and peer-return phases, reserving two seconds for transit. Phases
do not renew it. A valid but late result remains UNKNOWN. Endpoint processes have
an independent30-second exit watchdog and the actual remote command has an OS
`timeout --kill-after=2s 40s`. The coordinator itself is bounded32seconds and stops
only its captured process groups. A reaped child is never signaled again.

The Watchtower endpoint invokes the actual protected prepare implementation. It
may create only its exact manifest-bound secret and forced reporting grant after
its own watchdog is verified. It leaves normal evidence and relay policies
inactive. A successful result must match the plan, policy digest, newline-normalized
HMAC/public hashes, actual cleanup evidence and false enable states. Argus success
must report all three credential files completely written, confirmed peer receipt
and a bound ACCESS digest. Partial writes use null credentials_created and an
explicit partial_or_unknown state; integer1 cannot masquerade as a Boolean.

## Unknown outcomes and remaining gates

Neither external Argus callback holds ACCESS.lock. A real concurrent cleanup can
acquire it and remove credentials during a stalled handoff; the later receipt
cannot recreate them or mark preparation successful. Unknown/late/partial outcomes
retain claims and cleanup_required. The coordinator never retries a role or starts
a new identity. It reports whether a remote role was started; losing the SSH
response is not evidence that no remote work occurred. Independent per-role
watchdogs remain responsible for the immutable expiry; a separately authorized
operator can invoke the existing scoped cleanup sooner. Captured-process cleanup
is not credential revocation.

The helper's disabled preparation is distinct from later both-role attestation,
new-key authenticated disabled preflight, ready preflight, approved policy/transport
enable and the single finite next-boot observation. Those operations are not
implemented or implied by this prepare CLI. No live sidecar, credential, timer,
normal report or delivery proof is claimed here.

## Verification

Local tests use the actual Argus and Watchtower prepare implementations through
two real captured Python subprocesses. Only host/account/systemd boundaries,
filesystem roots, clocks and cryptographic values are synthetic. They prove exact
shared schema compatibility, successful and deliberately delayed handoff, truthful
partial writes, wrong/unknown peer results, durable duplicate prevention, bounded
blocked peers and the independent endpoint watchdog. Public receipts/audit files
are checked for synthetic secret leakage. Separate tests cover frame parsing,
process ownership, completed-child cleanup and success consistency. The actual
earlier six-file source loader was separately rehearsed for both roles with real archived runtime73;
ownership/host metadata was simulated and no endpoint or credential operation was
called. The new seven-file composition needs its own recorded rehearsal. Actual-host installation/permissions, timing,
SSH forwarding and provider-independent reporting remain unperformed.
