# Argus Watchtower preparation and peer verification

The installed-home source assumption below was rejected by the actual root
preflight. The current correction and installation procedure are in
[ARGUS-WATCHTOWER-ROOT-SAFE-ADMIN.md](ARGUS-WATCHTOWER-ROOT-SAFE-ADMIN.md).
That procedure uses a byte-identical runtime mirror and seven sidecars. Its
root marker and UID999 data-proof requirements supersede the older layout and
staging-copy relocation proposal in this historical preparation note.

This is source preparation. No sidecar, credential, grant or cleanup timer has
been installed by this change, and no observation window has started. The live
observation runtime remains candidate `73d0c5351480875b44b8f9ebbb908c8da29a9cdd`,
disabled. The installed source is not rewritten to add administrative helpers.

`argus_watchtower_provision.prepare()` accepts the exact private in-memory bundle
produced by `argus_report_provision` and a separate, protected Watchtower plan.
The literal template is `recovery/config/argus-watchtower-provision-disabled.json`.
Its default returns before reading credentials or acquiring a claim. Approval
must explicitly replace its incomplete bindings; it cannot infer them from a
prior trial. A prepared or uncertain plan cannot be retried.

Preparation checks the installed source, actual accounts, original operational
state, empty first-normal-trial history, previous file hashes and exact reviewed
wrappers. It takes the shared `ACCESS.lock`, exclusively claims the new plan,
writes its cleanup inventory, and retains the intended normal policy disabled.
Only after the independent absolute cleanup timer is created, enabled and
verified against the actual ACCESS inventory/current binding can it create the
new HMAC file and exact new report grant. All previous authorized-key lines and
unrelated policy sections are preserved. File ownership/content and parent
directory entries are synchronized before a successful receipt. An uncertain
write is retained as UNKNOWN with a cleanup obligation; it is never retried.

The lease is exactly 900 seconds, with independent cleanup due 30 seconds before
expiry. Existing files or loaded units, including a collision in the abbreviated
unit name, block preparation. Timer files include the full plan identity and are
verified byte for byte. The executable entrypoint has a 60-second independent
deadline; the private transport must impose its own bounded endpoint deadline
when calling the function directly. No source or credentials are printed in
error messages.

`argus_window_coordinator.collect_arms()` makes one bounded, read-only operator
SSH request per role. Both requests use externally pinned raw sidecar/runtime
manifest hashes and the canonical digest of each role's ACCESS inventory. They
must return actual root/account/host/source/unit/current-binding evidence. The
retained wall-clock and monotonic measurements must support the existing
two-second bound. There is no retry, clock change or passed-flag substitution.
This peer attestation alone is not a fresh recording baseline or permission to
activate observation.

## Verified loader and the existing Watchtower staging copies

The common helper directory is
`/opt/bmes-argus-window-tools/<approved-tools-commit>`. The verified launcher is
`recovery/deploy/argus_bootstrap_loader.py`. It first verifies all 319 installed
candidate source files and the exact six reviewed sidecars, then imports the
sidecars explicitly while preserving the original runtime package location.
The Argus runtime manifest is `INSTALL-MANIFEST.json`; Watchtower's is
`INSTALLATION.json`. Only Watchtower's three operational marker entries are
excluded from source hash verification.

There is a concrete prerequisite before the strict Watchtower launcher can run:
Section A retained two off-path patch-rehearsal copies inside the installed root.
They are outside its source manifest. The loader correctly rejects these extra
importable files. Do not relax that rejection. During the separately authorized
disabled sidecar installation, preserve these exact files in the existing
root-only rollback directory, using create-only destinations, verify both source
and retained-copy hashes, and remove only the two unchanged staging copies:

| File relative to `/opt/ddk-watchtower/argus-normal-observation` | SHA256 |
| --- | --- |
| `app-rehearsal/field_report_receiver.py` | `170bf46cba0c75138a6cefccc8e9f2d2e0529bac237c4221a11246df0324ea49` |
| `app-rehearsal/blue_field_guard.py` | `15b0fd19a8e6891a3ea2801ba86eace247a9bab88d126957737b3f6af9dc7723` |

The existing rollback directory is
`/var/backups/bmes-argus-observation/20261030T2115Z-73d0c5351480`.
This relocation has not been performed. It does not replace the live app files
or modify candidate source. Drift or a conflicting destination stops that step.

## Remaining integration and activation checks

The reviewed preparation functions and bounded peer collector are implemented.
The two-host private transport and full shared-loader rehearsal now pass locally
with both actual preparation functions. Actual Watchtower preflight found its
service-owned runtime ancestor and blocked installation before mutation. Read
`ARGUS-ADMINISTRATIVE-RESULT-20261030.md`; a corrected root-source/control layout
is required. Actual Watchtower sidecar imports, provisioning, cleanup arm, new-key
route, HMAC and revocation tests remain unperformed.

After both role cleanup arms are verified, a later activation driver may enable
only the scoped reporting transport while normal intake remains disabled. A
signed HTTP 200 preflight with `ready:false` and
`normal_observation_disabled` demonstrates an authenticated disabled route; it
is not acceptance of a recording report. Only afterward may the separately
authorized driver enable the matching normal policy and require a fresh
`ready:true` response with matching original source/state/lease bindings. The
Argus startup driver still requires the genuine startup gate, fresh clock check,
bounded resources and all other technical prerequisites. This preparation
module does not implement or execute those activation steps.

Enabling Argus normal evaluation can feed its existing DEPLOYED-system alert and
recovery routing. It is not notification-free. No quiet suppression, human
approval change, camera setting, model allowance or Sentry repair action is part
of this source work. Source rollback is omitting these uninstalled sidecars;
future credential rollback uses the exact per-plan ACCESS inventory, retains
evidence, and must not restore an old database or policy wholesale.
