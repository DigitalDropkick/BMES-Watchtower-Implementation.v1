# Argus finite reporting access cleanup — source only

`argus_access_cleanup.py` is a prepared per-role root revoker. No access manifest,
credential, key grant, watchdog or cleanup unit has been created on either host.
The inactive template is `recovery/config/argus-access-cleanup-disabled.json`.
Ordinary reporting closure and actual credential revocation are separate results.

An approved installer must create root0600 metadata at
`/var/lib/bmes-argus-observation/access/<new-plan-UUID>/ACCESS.json` on each role.
It must retain **actual absence-before** checks, exact hashes of only the newly
created credentials, the new grant line hash, candidate/source/machine hashes and
the immutable finite lease. Never include credential values in that manifest or
export it wholesale. Existing files or grants must not be overwritten to make the
absence check pass. The candidate root must remain immutable and root-owned.

The exact allowlists are:

| Role | New credential files | New SSH grant |
| --- | --- | --- |
| Argus | `/home/bmesecurity/argus-normal-observation/ssh/report_ed25519`, its `.pub`, and `/home/bmesecurity/argus-normal-observation/report-hmac.key` | None |
| Watchtower | `/etc/ddk-watchtower/field-reporter-secrets/argus-ser5` | One new exact line in `/home/astro/.ssh/authorized_keys` |

Credential directories must be root-owned and not group/other writable; the
reporting account may own/read the specific approved private files. Authorized-key
matching requires the exact prefix
`restrict,from="100.69.40.117",command="/usr/local/libexec/bmes-argus-recording-report-v1"`,
an ed25519 key and the exact new comment `bmes-argus-observation:<plan-UUID>`.
A supplied hash of an older Sentry/operator grant cannot authorize its deletion.
All unrelated authorized-key lines and network grants are preserved.

The future commands, from the corresponding immutable candidate root, are:

```sh
# Argus; new normal-observation identity only:
/usr/bin/python3 -E -s -B -m recovery.argus_access_cleanup \
  --role argus --plan-id <new-plan-UUID> --execute-scoped-cleanup

# Watchtower; same new identity, its own root-owned ACCESS manifest:
/usr/bin/python3 -E -s -B -m recovery.argus_access_cleanup \
  --role watchtower --plan-id <new-plan-UUID> --execute-scoped-cleanup
```

The Argus source path is
`/opt/bmes-argus-observation/candidates/<candidate>/recovery/argus_access_cleanup.py`;
Watchtower's is
`/opt/ddk-watchtower/argus-normal-observation/recovery/argus_access_cleanup.py`.
The CLI verifies the actual role account and SHA256 of the raw machine-id bytes,
the root-owned source and its manifest hash. It does not invoke a camera, a model,
a notification, Sentry cleanup, a service restart or a Tailscale mutation.

Before any marker or credential mutation, cleanup compares the current normal
configuration's exact plan/candidate/collector/absolute lease binding. A newer
plan stops the old cleanup. Existing mode=disabled is permitted for the same
identity. It creates one durable cleanup claim, marks only this role disabled,
sets only the matching Argus mode disabled, and hash-checks each new file before
unlinking it. Every unrelated Watchtower policy value stays unchanged. The grant
writer reuses the reviewed exact-line removal with atomic replacement; pinned
directory descriptors prevent symlink traversal. Canonical-parent and absence
checks after mutation detect replacement of a user-writable home ancestor.

Both activation/rebinding and cleanup **must use** the root-owned exclusive
`/var/lib/bmes-argus-observation/control/ACCESS.lock`. The later installer must
demonstrate this coordination before provisioning. A process restart cannot replay
an unknown cleanup claim. Changed hashes, duplicate grants, symlinks, uncertain
deletion, changed binding or a partial failure remain conflicts; no broad directory
removal, old-key restoration or automatic retry occurs. Repeating a completed
cleanup performs a read-only current-absence check and retains the original result;
restored credentials cannot be hidden behind an old successful receipt.

This adapter still requires an independently armed **per-role finite watchdog**
in the later installation. It must run outside the observation unit's process
group, use the original absolute expiry rather than a renewed relative timer,
and have an explicit finite execution timeout. Prove both arm states and synthetic
cleanup outcomes before activating reporting. The startup supervisor itself cannot
remove Watchtower credentials; it reports that boundary explicitly. A dead sender
must not be the only cleanup trigger. No watchdog installation is authorized by
this source preparation.

Local regression tests exercise actual temporary-file deletion/atomic grant
rewrites with synthetic values, fixed allowlists, absent-before/hash conflicts,
stale/newer scope, duplicate/wrong grants, symlinks, canonical-parent replacement,
unknown claims and restored credentials after a retained result. They do not prove
actual host permissions, a real reporting grant or an installed watchdog.
