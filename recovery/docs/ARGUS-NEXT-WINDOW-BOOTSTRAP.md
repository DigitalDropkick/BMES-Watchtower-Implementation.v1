# Prepared Argus next-window artifacts and remaining bootstrap

**Later correction:** read `ARGUS-ADMIN-CORRECTION-RESULT-20261030.md`,
`ARGUS-WATCHTOWER-ROOT-SAFE-ADMIN.md` and `ARGUS-NEXT-BOOT-EXECUTABLE-GAPS.md`
first. The design below records the older six-sidecar/home-source preparation.
The reviewed correction uses seven sidecars, a protected Watchtower mirror and
an explicit root control marker. Its preparation helpers still do not implement
guarded activation/start/final-cleanup orchestration. Do not use this historical
design as a ready-to-run live-window command or invent missing glue at boot.

Current execution status: Argus helpers are installed disabled; Watchtower privileged
installation is blocked by its service-owned source ancestor. Read
`ARGUS-ADMINISTRATIVE-RESULT-20261030.md` before using this design.

These additive administrative files are separate from installed runtime candidate
`73d0c5351480875b44b8f9ebbb908c8da29a9cdd`. They do not replace that candidate,
create a reporting credential, claim an observation, install a service or enable
collection. The existing Argus and Sentry Tailscale grants remain unchanged.

## Actual runtime fixture result

`recovery/deploy/argus_runtime_fixture.py` is byte-for-byte the off-path fixture
whose SHA256 is
`66ad0dd938bbd4092dbd36f9a7f5e117996e90d8169001a0d27884ad4342be1b`.
On Argus, synthetic fixture identity `976702df-0d4d-4e09-9acb-5c4c5edc0d14`
passed all five cases in 0.278628 seconds. The installed Runtime checked the real
root/account/source/cgroup, exact 40% CPU/512MiB sandbox and 90-second unit limit.
It captured CPUUsageNSec=193345000 and MemoryPeak=20942848 while loaded.

The first guard proved that the real installed disable marker rejects execution.
Only the synthetic success case remapped marker operations into its own `/run`
directory; the real policy and markers remained unchanged. The other cases were
an injected invalid memory cap, an injected expired clock, actual create-only
ownership and duplicate-arm rejection, followed by actual accounting/fixture
cleanup. Recording metadata, collectors and transport were prohibited. This is
not a successful production observation or credential-revocation test. The exact
fixture unit was stopped, became not-found, and its runtime directory disappeared.

## Generate future public artifacts locally

Only after the owner identifies the actual power-on opportunity, choose one new
UUID and one absolute approved start/end pair exactly 900 seconds apart. Do not
use the fixture UUID or extend a consumed lease. Generate into a new directory:

```sh
python3 -B -m recovery.deploy.argus_window_artifacts \
  --plan-id <new-UUID> --issued-at <absolute-Unix-start> \
  --expires-at <absolute-Unix-start-plus-900> --output <new-private-directory>
```

The seven artifacts contain two fixed Watchtower wrappers, an independent
cleanup service/timer pair for each host, and a disabled `WINDOW.json` receipt.
They contain no credentials and are not installed by this command.

The forced wrapper is `/usr/local/libexec/bmes-argus-recording-report-v1`.
It accepts zero arguments, requires the literal SSH original command and account
`astro`, then uses existing noninteractive root access to run only
`/usr/local/libexec/bmes-argus-relay-root`. That root-owned helper accepts no
arguments, requires root, changes to the immutable Watchtower role directory,
and executes the fixed relay as `ddk-watchtower` with a clean environment and
22-second outer bound. No sudo rule is generated. If the actual existing sudo
policy cannot run that exact helper, stop that access step rather than broadening
permissions or falling back to another account.

Each timer names only its own plan's cleanup service and has one absolute
calendar deadline at `expires_at - 30`. `Persistent=yes` catches a missed deadline
after a later boot; it does not renew the lease or run collection. The service
uses the exact installed cleanup adapter, role and plan. It has no restart,
a 25-second runtime bound plus two-second kill allowance, no network, and a
restricted filesystem. Argus may write only its new root state/config/control
and report directory; Watchtower needs its new root access metadata, the existing
policy directory for atomic replacement, the exact authorized-key directory, and
the existing observation marker file. The reviewed adapter still narrows every
mutation to its hash-bound plan and fixed file allowlist.

`observe_watchdog(role, plan, issued, expires, access_sha256)` is the shared
bounded read-only arm verifier. `access_sha256` means the canonical digest of the
parsed ACCESS manifest, matching the cleanup adapter, not the differently
formatted file's raw hash. It checks protected unit files against the exact
generated text, rejects drop-ins and pending daemon reload, and requires one
active unused timer with the original absolute deadline and its exact unused
service. The returned arm receipt binds the role, full UUID, candidate, manifest
digest, fixed dates and actual unit-file hashes. The pure `verify_watchdog`
function tests the same contract using synthetic manager observations.

Installers must create unit files exclusively and refuse any existing file or
loaded unit at the 12-hex shortened name. They must not overwrite another full
UUID that happens to share that prefix. The verifier rejects such a collision,
but that cannot undo an earlier unsafe installer overwrite. Neither function
installs, starts, stops or enables a unit.

## Verified sidecar import boundary

The additional administrative modules belong under
`/opt/bmes-argus-window-tools/<40-hex-tools-commit>` on both hosts. They do not
belong inside installed runtime73. The root-owned `TOOLS-INSTALLATION.json` has
exactly `commit` and `source_sha256`, covering these six relative files:

```text
recovery/deploy/argus_bootstrap_loader.py
recovery/deploy/argus_window_artifacts.py
recovery/argus_report_provision.py
recovery/argus_watchtower_provision.py
recovery/argus_window_coordinator.py
recovery/argus_private_provisioning.py
```

The caller pins both the sidecar manifest's raw SHA256 and the installed role
manifest's raw SHA256. The installed Argus filename is `INSTALL-MANIFEST.json`;
Watchtower's is `INSTALLATION.json`. The loader validates the existing archive
identity, all 319 runtime source hashes, protected ancestors and the complete
sidecar hash map before importing any recovery module. It rejects foreign
already-imported packages and unexpected importable files. The original runtime
and cleanup modules still come from candidate73; only the six explicitly reviewed
administrative module names are injected from the sidecar directory. It does not
add the sidecar directory as an unrestricted Python package search path.

The read-only check command is:

```sh
/usr/bin/python3 -E -s -B /opt/bmes-argus-window-tools/<tools-commit>/recovery/deploy/argus_bootstrap_loader.py \
  --role <argus-or-watchtower> --tools-commit <tools-commit> \
  --tools-manifest-sha256 <expected-raw-hash> \
  --installed-manifest-sha256 <expected-role-raw-hash> --check
```

The same flags with `--attest-local --plan-id <new-UUID>` invoke only the verified
read-only coordinator. A later explicitly authorized provisioning controller may
use `--private-endpoint --plan-id <new-UUID>`; that path delegates only to the
verified bounded private protocol and prints no extra result or credential data.
Missing modules, incompatible endpoint contracts or wrong manifests fail closed.
The executable loader itself must be verified by the trusted root launcher before
Python starts. In-process checking cannot sandbox already executing hostile code.

Six fresh-process local loader tests use synthetic filesystem ownership boundaries
but actual Python imports and temporary files. They cover both role manifests,
changed/missing source, unmanifested Python files and a preloaded foreign package.
They do not establish a host sidecar installation or private credential transfer.

## Ordered executable integration work still required

The artifact generator is **not a credential provisioner or complete installer**.
The next session can perform these steps through existing authorized SSH access;
they are not routine work being handed to the owner.

1. Recheck installed hashes/accounts, disabled controls, actual DEPLOYED timestamp,
   recorder configuration and volume/inventory binding. Confirm all canonical new
   credential paths and the exact new grant are absent. Preserve unrelated files.
   Pin the existing verified Watchtower host public key; do not trust a new scan
   without comparing it with the already authorized host identity.
2. Install the two public wrappers as root-owned, non-writable files only after
   verifying absence or exact reviewed hashes. As actual `astro`, verify the fixed
   wrapper with `SSH_ORIGINAL_COMMAND=bmes-argus-recording-report-v1` and the relay
   policy still disabled. It must return disabled without stdin/key/network use.
   Do not create a new sudo rule when existing authorized access suffices.
3. Under each host's exclusive
   `/var/lib/bmes-argus-observation/control/ACCESS.lock`, bind only the new disabled
   Argus configuration to the same plan/candidate/collector/absolute lease. Retain
   the old full Watchtower policy hash and preserve every unrelated section.
   Capture private rollback metadata and reject state/source/binding drift.
4. Generate only one new Ed25519 report key and one random HMAC secret through
   bounded host-local preparation. Prepare each exact final-file SHA256 before
   installation; record actual absence-before and the exact new grant-line hash
   in root0600 per-role `access/<UUID>/ACCESS.json`. The manifest also pins the raw
   machine-id hash and cleanup source hash. Never place private key or HMAC bytes
   in local logs, command arguments, JSON receipts or exported artifacts.
5. Copy the HMAC only through a bounded SSH stdin/stdout pipe between the two
   existing authorized sessions, not through a local file or printed result.
   Verify both endpoint file hashes privately. Keep root-owned credential
   directories, the report private key readable only by `bmesecurity`, and the
   Watchtower secret readable only by the existing receiver account/group.
   The coordinated private handoff is now implemented and locally rehearsed in
   `argus_private_provisioning.py`; actual provisioning remains unperformed.
   Existing Sentry provisioning entrypoints have the wrong identity, SETUP gate
   and paths and must not be invoked wholesale.
6. Install and arm both independent exact-plan cleanup service/timer pairs while
   observation remains disabled, then inspect their actual `Unit`, `OnCalendar`,
   next deadline, active state, service command, source hashes and sandbox. Test
   the per-role wrapper/cleanup filesystem permissions with synthetic off-path
   data first. Capture the arm receipts before any reporting enable. Watchdog
   execution cannot be deferred to the same observation process it protects.
7. Add only the exact new forced-command line:

   ```text
   restrict,from="100.69.40.117",command="/usr/local/libexec/bmes-argus-recording-report-v1" ssh-ed25519 <new-public-key> bmes-argus-observation:<new-UUID>
   ```

   Preserve every other authorized-key byte. Recheck source, state, lease time,
   cleanup arm and new credential hashes under the same coordination lock before
   enabling only this plan. Abort on any partially known provisioning result;
   retain evidence and execute its scoped cleanup, never overwrite an old key.
8. Run the actual new-key authenticated read-only preflight, validate the receiver
   source/bindings/state acknowledgment and the two-second clock bound, then
   launch the exact capped startup unit once. Retain failures; no automatic retry,
   no second window, and no recorder or Gateway restart.
9. At completion, preserve committed evidence, attempt exact-plan receiver closure,
   disable both roles and run both scoped ACCESS cleanups. Verify current key/grant
   absence and both disabled policies separately from the old cleanup receipt.
   Stop/disable only these two exact watchdog timers after their results are
   retained. Do not remove prior evidence, shared reporting source or owner grants.

All canonical credentials stay inactive until both independent arm proofs and
current lease checks pass. A provisioning failure before arm is an unresolved
administrative cleanup obligation, not permission to enable reporting.

## Cold-boot timing and honest acceptance

Argus can be packed with the completed disabled installation. No further Argus
change is required before packing. The current candidate has no enabled one-use
boot launcher and no new reporting credentials; it cannot autonomously start the
next trial merely because the host boots.

Watchtower can be prepared before power-on. The remaining Argus command must wait
for actual SSH/Tailscale availability, perform the bounded new-key preflight and
start the ten-second passive witness early enough that its **completed** evidence
is within boot+120 seconds. The 0.279-second synthetic runtime fixture and prior
0.199-second TCP connection are useful measurements, but neither establishes
cold-boot access/provisioning time. No guaranteed 120-second timing budget has
been demonstrated. If that bound is missed, preserve an incomplete qualification;
never backdate the capture, reset the boot anchor, reboot to try again, or widen
the approved 900-second lease.

The five-minute cohort comparison, actual normal arrival, real >180-second expiry
and resumed sampled confidence still need this later live window. Approximately
900-second encoded segments may remain unplayable before the fixed trial ends.
A sampled transition PASS requires at least one identical qualifying view;
`all_views_qualified` remains separate, and unknown views are not dropped.
