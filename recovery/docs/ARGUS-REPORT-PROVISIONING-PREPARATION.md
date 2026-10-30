# Argus finite reporting provisioning — prepared, not installed

Status: Argus administrative source is installed disabled and import-checked;
Watchtower is blocked by its privileged source ancestry. See
`ARGUS-ADMINISTRATIVE-RESULT-20261030.md`. No reporting credentials were created.

This helper prepares the reporting credentials for one separately
approved900-second normal observation. It does not activate transport, collect
recordings, invoke a model, alter cameras, send notifications or install a timer.
The installed73d0c535 runtime and all closed trials remain unchanged.

`prepare(request, handoff=..., arm_cleanup=...)` defaults disabled before any I/O.
An active request must bind the exact candidate, actual boot/machine/account,
all12 installed source hashes, cleanup/helper/watchdog source hashes, one new
UUID and immutable900-second lease. Existing startup/sender/pinned-known-host
hashes are mandatory. The currently unresolved startup configuration must be
disabled; an existing prepared/consumed plan or credential is never adopted.
The complete proposed configuration is checked through the candidate's actual
runtime schema; tests also exercise its full supervisor validation.

Root state uses the existing ACCESS.lock and create-only access/<UUID> claim.
The complete bound startup policy is written disabled/PROPOSED/approvalfalse.
The cryptography backend generates ed25519/OpenSSH and64hex HMAC entirely in
memory; no staging key copies are written. Its import check occurs before the
claim. Parent verified Argus's installed cryptography41.0.7 read-only; production
key generation remains unperformed.

ACCESS.json records the exact canonical three credential files, actual
absence-before and their exact byte hashes, original lease and cleanup source.
Only after that manifest and matching disabled configuration exist may the
trusted callback install/arm the role's exact watchdog. Its return value is not
accepted as proof: the separately hash-pinned observer checks actual root-owned
service/timer files and PID1 state/deadline. CLEANUP-ARM.json retains that evidence.
Private key/HMAC files are UID/GID1000 mode0600; public key0644; parents stay
root-owned. Hashes include trailing newlines. No provider key is requested or
created.

Neither external callback holds ACCESS.lock. Each callback has a10-second
SIGALRM bound, no automatic retry, and is called from the main Python thread
without an existing alarm. After reacquiring the lock, the helper checks the
fixed deadline, absence of any cleanup claim and unchanged disabled configuration.
Canonical writes each repeat the deadline check. A late successful peer receipt
or concurrent revoker cannot cause credentials to be recreated or mark the plan
prepared. The independent watchdog can obtain its lock even if peer communication
fails. An actual concurrent local revoker regression verifies this boundary.

The private handoff bundle is schema1/system/plan/candidate/issued/expires/
collector digest/normal_policy/source_sha256/public_key/hmac_key_hex. The trusted
coordinator must transfer it directly through a bounded captured pipe to the
Watchtower provisioner, never print it, write it to a temporary file or expose it
in command arguments. The redacted peer receipt must match plan, policy digest
and exact canonical credential hashes. Public return values contain no secrets.

Failure preserves a consumed UNKNOWN claim, disabled controls, exact ACCESS
metadata when created, and cleanup_required. It never retries provisioning or
resets the lease. The separately armed watchdog remains responsible for bounded
revocation; the coordinator should also invoke the existing scoped cleanup after
an unknown result once the helper has released the lock. No broad removal is
permitted. A failure before ACCESS/credential creation retains only its closed
preparation state.

Remaining executable integration: the root-owned sidecar loader and bounded
private two-host coordinator must be installed/rehearsed separately. The sidecar
must explicitly load this helper and the reviewed watchdog observer while importing
runtime modules from the immutable73 candidate; copying new code into73 is not
permitted. The loader and private coordinator now pass local rehearsals; the actual
Argus loader passed, while the Watchtower root-source check blocked installation. Pinned
known_hosts is a required nonsecret precursor and is not manufactured by this
helper. Both-role attestation, disabled authenticated preflight, actual ready
preflight, final enable and one-time launch remain separate gates. This helper
has **no enable operation** and is not evidence those integration gates passed.

Tests use synthetic credentials/files/crypto only, including partial writes,
unknown/late handoff, real callback timeout, duplicate claims, expiry, independent
watchdog-before-write ordering, actual schema validation and concurrent scoped
revocation. No live key, report or host mutation was performed for these tests.
