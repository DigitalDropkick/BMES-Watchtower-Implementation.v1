# Watchtower administrative source boundary — corrected preparation

Status: source and isolated tests only. This corrects the actual disabled
installation blocker recorded at documentation checkpoint `232b552`. Nothing in
this change installs a host component, provisions a credential, creates a live
claim or starts an observation window. The installed observation runtime73 and
administrative package2064931 are preserved as separate historical artifacts.

The actual `/opt/ddk-watchtower` directory belongs to UID999/GID988 (0750).
Its root-owned child files therefore do not provide a safe root execution path:
the directory owner can replace the child entry. The strict loader correctly
rejected that layout. This correction preserves that rejection and does not
change the service home ownership or permissions.

## Exact corrected layout

| Purpose | Path and trust boundary |
| --- | --- |
| Root-run Watchtower runtime dependencies | `/opt/bmes-argus-administration/runtime/73d0c5351480875b44b8f9ebbb908c8da29a9cdd`; all319 files copied byte for byte from the reviewed archive, with root-owned non-writable ancestors |
| Mirror installation manifest | `ADMIN-RUNTIME-INSTALLATION.json` in that root; exact fields `role=watchtower-admin`, `candidate_commit`, `archive_sha256`, `source_root`, `file_hashes` |
| Seven administrative sidecars | `/opt/bmes-argus-window-tools/<new-reviewed-commit>`; existing2064931 root is not overwritten |
| Normal receiver/monitor source | Existing `/opt/ddk-watchtower/argus-normal-observation`, executed only as UID999; no import-path, service or source replacement |
| Authoritative stop marker | `/var/lib/bmes-argus-observation/control/OBSERVATION_DISABLED`, root-owned; normal policy `disable_file` and privileged relay wrapper use this same path |
| Private claim/access/binding records | `/var/lib/bmes-argus-observation/access/<plan>/`; root0700 directories and0600 files |

The mirror archive remains
`20626828d150db24bde104b5d769364cc7d574369393e5fa8521402cc1b681ef`.
The319 archive files remain unchanged. The added manifest is independently
hash-pinned by the operator launcher and is not part of that original archive.
Source directories and public source files must be root0755/root0644 so the
separate UID999 inspection process can read the reviewed sidecar. The control
directory and its ancestors must be root-owned and traversable by UID999;
private access/config directories remain0700. No broad home permission change
is required or proposed.

The seventh sidecar is `recovery/argus_watchtower_admin.py`. The loader imports
root dependencies only from the mirror and explicitly imports the seven reviewed
sidecars. It rejects old home-based runtime roots, extra importable files,
changed source, wrong role and wrong externally pinned manifests. The private
endpoint receives the verified loader receipt explicitly and passes it to
Watchtower preparation. Missing or mismatched receipts block before a claim.

The two earlier `app-rehearsal/*.py` copies can remain in the old normal runtime.
They are not imported as root and no longer need relocation to make this mirror
loader work. The historical relocation plan is superseded; preserve those files.

## Data inspection and cleanup

The root helper never opens the service-home SQLite database or imports its
Python modules. It launches the standalone reviewed sidecar with
`runuser -u ddk-watchtower`, a clean environment and Python `-E -s -B`. That
process verifies all319 normal-runtime hashes against the mirror, the pinned
normal installation manifest, exact disabled relay/markers, original operational
state and empty first-normal-trial history. SQLite uses `mode=ro`, `query_only`
and one snapshot. It returns only an explicit metadata allowlist, with no raw
rows or source/config contents. Root access is rejected by this entrypoint.
CPU/address-space limits and an external eight-second process-group deadline
bound the check. An actual UID999 traversal check proves the root stop marker
can be observed; inaccessible controls are failures, not inferred absence.

The exact existing `authorized_keys` data remains a mutable operator-owned
boundary. Preparation now reads and atomically replaces it through its pinned
parent directory descriptor, using `O_NOFOLLOW`, the previous file hash and
identity checks. It rechecks the canonical parent afterward. An ancestor swap
retains UNKNOWN and never redirects a root write to the replacement path.

Each future Watchtower plan adds a root-only `ADMIN-BINDING.json` containing the
original plan/candidate and tools/mirror manifest pins. `ACCESS.json` keeps its
existing exact schema and records the new WT executor's source hash as
`cleanup_source_sha256`. Argus still uses its original cleanup executor.

The WT cleanup service runs from the root-safe mirror and calls the verified
sidecar loader with `--execute-watchtower-cleanup`, the full plan ID and pinned
tools/mirror manifest hashes. The new executor verifies actual root/host/account,
machine, source, original binding and exact900-second scope before mutation.
It reuses the reviewed fixed-file/hash/grant revocation primitives, disables
only the matching normal policy and root marker, and preserves unrelated policy
and grants. An old plan cannot disable a newer plan. Original claims/deadlines
never renew. A repeated completed cleanup only verifies current absence; a
recreated credential or grant remains untouched and yields a conflict.

Without explicit WT source pins, artifact generation produces an unusable WT
service (`/usr/bin/false`); the observer refuses to call that armed cleanup.
Argus service generation is unchanged. Once configured, both cleanup timers
remain one fixed absolute expiry-minus30-seconds event, not recurring timers.

The relay root wrapper returns disabled when the root control marker is present
or its control directory is unavailable. It drops to UID999 before changing to
the existing normal-runtime directory or executing any application Python.
The installed normal evaluator already accepts the proposed root `disable_file`;
no receiver or monitor patch is needed. Its existing disabled/expiry handling
withdraws confidence after reports have been accepted. Enabling Argus's normal
DEPLOYED evaluation can still feed its established notification routing.

## Minimal next disabled installation and rollback

After review, stage the319-file mirror and new seven-file sidecar package using
create-only destinations, verified archives/manifests and protected ancestors.
Preserve the current73/206 roots, source, normal policy, database, grants and
monitoring. Create or verify only the root control directory and disabled marker;
do not create a plan, access inventory, key, HMAC, grant, unit or lease. Stage the
two reviewed fixed wrappers only when absent or exactly matching an approved
prior copy, retaining a guarded backup for a replacement. No service restart or
daemon reload is needed for these inactive additions.

Required actual checks are: both role loader `--check` with externally pinned
raw manifests; the WT standalone UID999 read-only proof against actual source,
SQLite and root marker permissions; disabled relay command with stdin held open;
and before/after source/policy/state/human/report/notification/service observations.
Local tests do not establish these host results. An unexpected difference stops
the affected step. No boot/startup gate, observation lease or allowance is granted
by these checks.

For rollback, first confirm no plan or credential has been provisioned and the
old normal policy remains disabled. Keep the root stop marker present. Remove
only exact hash-matching new sidecar/mirror files and directories, or retain them
as disabled audit artifacts. Restore only exact guarded wrapper backups. Do not
restore the database, change the old normal source or remove the existing network
grant. After any future preparation, use the per-plan cleanup workflow and review
its actual revocation outcome before uninstalling code.

The new normal-policy activation driver and actual credential/arm/HMAC/report
tests remain separate work. This correction does not manufacture a boot roster,
extend the120-second startup gate, stop cameras, invoke a model or send a message.
