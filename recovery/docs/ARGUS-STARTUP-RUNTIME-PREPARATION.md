# Argus finite startup runtime preparation

Source preparation only. This module is uninstalled and has not run on Argus.
It does not reopen the closed October 30 observation trial or manufacture early
boot measurements. Current late-boot qualification remains unknown. No recurring
hook, reporting access, normal receiver refresh or notification authority is
created by this source work.

`recovery.argus_startup_runtime.Runtime` supplies the actual hooks used by the
finite supervisor: bounded metadata, passive source presence and frozen-cohort
recording workers, a fixed unprivileged sender, and cleanup/accounting. Defaults
are disabled/PROPOSED with unresolved bindings. Disabled methods return before
host, policy/key, state, process or network reads.

## Protected execution boundary

The approved future candidate must be installed as root under exactly
`/opt/bmes-argus-observation/candidates/<40-hex candidate>`. All code parents,
including `recovery` and `recovery/staged`, must be root-owned and not writable
by group/others. The shared source manifest includes the runtime, supervisor,
normal transport/guard, baseline collector and all eight required collector/core
modules. A trusted installer/launcher must verify this complete immutable tree
**before starting root Python**. In-process import/hash checks detect drift;
they do not sandbox a malicious package already imported by Python.

Root configuration is `/var/lib/bmes-argus-observation/startup-config.json`
(root0600). Root state is `/var/lib/bmes-argus-observation/startup-state`
(root0700); control is `/var/lib/bmes-argus-observation/control` (root0755).
All ancestors must be root-owned and non-writable by other accounts. A
root-owned child of a user-writable home directory is insufficient.

Reporting credentials remain under
`/home/bmesecurity/argus-normal-observation`; the root parent never reads them.
The fixed sender uses `runuser -u bmesecurity`, the immutable candidate cwd,
Python `-E -s -B`, and only the fixed `transport-send.json` path. The existing
transport validates its scoped key, pinned host keys, fixed SSH destination and
fixed forced command. No caller-supplied command or destination is accepted.
Recorder/procfs metadata needs root; the existing decoder wrapper explicitly
executes ffprobe/ffmpeg with UID/GID1000, no supplemental groups and only
`file,pipe` media protocols.

## Future service requirements, not an activation instruction

After separate installation, credential, receiver/delivery and finite-window
approval, the trusted launcher would run this exact command from the immutable
candidate WorkingDirectory:

```
/usr/bin/python3 -E -s -B -m recovery.argus_startup_supervisor --config /var/lib/bmes-argus-observation/startup-config.json
```

The already-running unit must be exactly
`bmes-argus-startup-<first12 plan UUID hex>.service` with root user, Type=exec,
CPUQuota=40%, MemoryMax=512M, Nice=10, PrivateTmp=yes, NoNewPrivileges=yes,
ProtectSystem=strict, ProtectHome=read-only, KillMode=control-group,
TimeoutStopSec<=2s, and finite RuntimeMaxSec no greater than the immutable
absolute lease (proposed900s; hard maximum1800s). CPU/MemoryAccounting must be
enabled to yield required counters. The module does not create or launch a unit.

PID1 creates empty root0700
`RuntimeDirectory=bmes-argus-baseline-<full plan UUID hex>`. The only writable
paths are the exact startup-state, control, and corresponding `/run` directory.
Recorder/storage paths remain read-only. The executing process must actually
belong to this service cgroup. `arm()` creates an exclusive ownership receipt
bound to the invocation ID and original lease; a restart cannot adopt it.

Each worker is a separate bounded process group: at most90seconds, bounded
input/output, stderr discarded. It shares the service resource caps. Presence
uses the fixed10-second passive sample; recording uses the actual frozen-cohort
collector with35-second growth and bounded decoding. The supervisor alone owns
durable single-use sequence reservations and exact authenticated receiver ACKs.
A failed, changed, late or unknown worker result is never automatically retried.
Missing witnesses remain in the raw report/unknown audit; expected cohorts never
shrink. Reporting runs cannot alter cameras or invoke agents.

## Shutdown and proof limits

`finish()` independently attempts the exact run and root control disable markers
then captures CPU/memory/I/O counters while the same invocation is still loaded.
An unavailable counter remains null. `accounting_complete` covers only the
required numeric CPUUsageNSec and positive MemoryPeak; optional current memory,
tasks and I/O remain individually nullable. Marker failure or accounting failure
is explicit. It never stops an unrelated unit, clears a marker or restores footage.
The supervisor attempts the own-plan authenticated close first. A sender already
disabled refuses even a close request; receiver lease expiry independently
withdraws confidence. Local `finish()` does not pretend to revoke credentials;
that remains a separately approved installer/operator cleanup step.

Focused tests execute the real hook implementation against synthetic host/unit
boundaries, both actual worker branches, the real disabled CLI and real bounded
local subprocess transport. These prove local logic only. Actual Argus service
sandbox/imports, storage permissions, inherited cgroup limits, shared-source
installation, scoped authenticated normal receiver and retained loaded-unit
metrics remain unperformed. No current-boot or recording health is inferred from
these tests.
