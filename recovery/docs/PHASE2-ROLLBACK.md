# Phase 2 disable and rollback — private operator commands

Run from Acer using existing operator SSH. These commands do not restart services or
use staff Home/Away/Sale commands. Current new components are already **disabled**;
no incident/model job is underway in them. Revocation below is prepared, not performed.

## Disable

These idempotent commands preserve all state/results and reassert release/state stops:

```sh
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ForwardAgent=no astro@100.96.25.43 'sudo -n /usr/bin/touch /opt/ddk-watchtower/bmes-recovery/current/DISABLED /opt/ddk-watchtower/bmes-recovery/state/DISABLED /opt/ddk-watchtower/bmes-recovery/state/PAUSE_REPAIRS /opt/ddk-watchtower/bmes-recovery/connection-test-state/DISABLED'
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ForwardAgent=no sentry 'sudo -n /usr/bin/touch /home/bmess-ii/bmes-recovery-diagnostic/DISABLED /home/bmess-ii/bmes-recovery-diagnostic/state/DISABLED /home/bmess-ii/bmes-recovery-diagnostic/state/PAUSE_REPAIRS'
```

Disabled configs, empty actions/routes and false session approvals remain separate
gates. Never erase invocation reservations or SQLite rows to obtain another attempt.

If a future job is underway, disable prevents new dispatch and fences subsequent
acceptance/results when checked. It does **not** prove remote abortion of a request
already accepted by Gateway. Original timeouts/deadlines remain; uncertain work stays
unknown and must not automatically retry. Disable cannot reverse an already-performed
side effect of a future separately authorized repair.

Global disable stops this component's tracking/escalation/notification processing too.
Existing incident deadlines are retained, not extended; a human must own an open
operational incident while disabled. With a future enabled coordinator, use `cancel
--incident ID` before global disable to cancel one incident, or `pause-repairs` to
retain tracking/escalation while blocking repairs. No live ledger exists in this phase.

State-only check, no model call:

```sh
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ForwardAgent=no astro@100.96.25.43 "sudo -n -u ddk-watchtower /bin/sh -c 'cd /opt/ddk-watchtower/bmes-recovery/current && /usr/bin/python3 -B -m recovery.connection_test --config /opt/ddk-watchtower/bmes-recovery/connection-test.json --state /opt/ddk-watchtower/bmes-recovery/connection-test-state status'"
```

Current expected values: `disabled: true`, `reserved: false`. Do not reset a future
reservation. Explicit `handshake` checks static authenticated relay transport only;
do not use `ssh true` because this key always runs its forced relay command.

## Targeted access revocation

First disable both hosts above. Dedicated key fingerprint:
`SHA256:gfjg8l9XcNETfgOis/zR7CTpP39UptBTFlvUQwji4jQ`.
The following removes only the Phase 2 public-key line, preserving all other bytes,
ownership and mode. It refuses any access-file drift since inspection. Review drift
before adapting it. It prints no key material and creates no broad access backup.

```sh
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ForwardAgent=no sentry 'sudo -n /usr/bin/python3 -' <<'PY'
import hashlib, os, pathlib, socket, stat
assert os.geteuid() == 0 and socket.gethostname() == 'bmess2'
p = pathlib.Path('/home/ddropkick/.ssh/authorized_keys')
assert not p.is_symlink() and p.is_file()
raw = p.read_bytes()
expected = 'd22f86c2245e28b6f5dfce81ab8086f9d9d1465d822ff46006f041297bd454a8'
assert hashlib.sha256(raw).hexdigest() == expected, 'Access file drift; review first'
line_hash = '1113fe571f8dc57e3aa4f6963859cbb6064252774419c457d2cc646ff4c6a180'
lines = raw.splitlines(keepends=True)
matches = [line for line in lines if hashlib.sha256(line).hexdigest() == line_hash]
assert len(matches) == 1, 'Expected one scoped grant'
retained = b''.join(line for line in lines if line != matches[0])
assert hashlib.sha256(retained).hexdigest() == '530a985de333777a3ad3d8c27989b12151b8d97a8e9d36b675cf6ec8dda55873'
s = p.stat()
temporary = p.with_name('authorized_keys.phase2-revoke.tmp')
fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
with os.fdopen(fd, 'wb') as stream:
    stream.write(retained)
    stream.flush()
    os.fchown(stream.fileno(), s.st_uid, s.st_gid)
    os.fchmod(stream.fileno(), stat.S_IMODE(s.st_mode))
    os.fsync(stream.fileno())
assert p.read_bytes() == raw, 'Concurrent change; temporary file retained for review'
os.replace(temporary, p)
directory = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY)
try:
    os.fsync(directory)
finally:
    os.close(directory)
print('Removed one Phase 2 grant; original authorized-key bytes restored')
PY
```

This is one-time revocation; a second run refuses its now-outdated expected hash.
After successful Sentry revocation, optionally retire only the new Watchtower key and
host-trust files. This preserves their bytes/modes, refuses existing destinations and
never displays contents:

```sh
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ForwardAgent=no astro@100.96.25.43 'sudo -n /usr/bin/python3 -' <<'PY'
import os, pathlib, socket
assert os.geteuid() == 0 and socket.gethostname() == 'vps-vii-watchtower'
root = pathlib.Path('/opt/ddk-watchtower/bmes-recovery/ssh')
pairs = [(root / name, root / (name + '.revoked')) for name in
         ('id_ed25519_connection', 'id_ed25519_connection.pub', 'known_hosts')]
assert all(a.is_file() and not a.is_symlink() and not b.exists() and not b.is_symlink()
           for a, b in pairs), 'Unexpected path state; inspect first'
for source, destination in pairs:
    source.rename(destination)
print('Retired only the three Phase 2 scoped SSH files')
PY
```

No sudoers or Gateway rollback is needed: neither a new privilege rule nor session
was created. Preserve disabled directories, archives and ledgers for audit. No database
restore or service restart is needed. Historical releases, operator keys, recording
settings and staff commands are outside rollback. Local changes are on the dedicated
branch; switch away only after preserving new work, without resetting the original tree.
