"""Stage a verified new disabled release in the two Phase 2 approved locations.

This root-only installer creates new files; it never configures services, SSH,
sudoers, existing runtime settings, or the Gateway. It refuses existing releases.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import pwd
import socket
import tarfile


def contents(raw, expected, target):
    if len(raw) > 2_000_000 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("archive digest or size mismatch")
    files, total = {}, 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive:
            p = Path(member.name)
            total += member.size
            if (not member.isfile() or p.is_absolute() or ".." in p.parts or member.name in files
                    or total > 2_000_000 or len(files) >= 128 or member.size > 1_000_000
                    or not (member.name == "RELEASE.json" or member.name.startswith("recovery/")
                            or member.name == "bridge/vendor/blue_field_evidence.py")):
                raise ValueError("unsafe archive member")
            files[member.name] = archive.extractfile(member).read()
    manifest = json.loads(files["RELEASE.json"])
    if manifest.get("mode") != "disabled" or manifest.get("target") != target:
        raise ValueError("wrong release type")
    if set(manifest["files"]) != set(files) - {"RELEASE.json"}:
        raise ValueError("manifest file mismatch")
    for name, digest in manifest["files"].items():
        if hashlib.sha256(files[name]).hexdigest() != digest:
            raise ValueError("source checksum mismatch")
    configs = [json.loads(data) for name, data in files.items()
               if name.startswith("recovery/config/") and name.endswith(".json")]
    modes = [config["mode"] for config in configs if "mode" in config]
    if not modes or any(mode != "disabled" for mode in modes):
        raise ValueError("enabled or absent release configuration")
    return files, manifest


def write_new(path, data, uid, gid, mode=0o640):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.chown(path, uid, gid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--target", choices=("coordinator", "diagnostic"), required=True)
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise ValueError("approved root operator required")
    sentry = args.target == "diagnostic"
    if socket.gethostname() != ("bmess2" if sentry else "vps-vii-watchtower"):
        raise ValueError("wrong host")
    account = pwd.getpwnam("bmess-ii" if sentry else "ddk-watchtower")
    root = Path("/home/bmess-ii/bmes-recovery-diagnostic" if sentry else "/opt/ddk-watchtower/bmes-recovery/current")
    if root.exists() or root.is_symlink():
        raise ValueError("release already exists; never overwrite")
    for parent in root.parents:
        if parent.exists() and (parent.is_symlink() or parent.stat().st_uid not in (0, account.pw_uid)
                                or parent.stat().st_mode & 0o022):
            raise ValueError("unprotected release ancestor")
    archive = Path(args.archive)
    if archive.is_symlink() or not archive.is_file():
        raise ValueError("invalid archive path")
    files, manifest = contents(archive.read_bytes(), args.sha256, args.target)
    if not root.parent.exists():
        root.parent.mkdir(mode=0o750)
        os.chown(root.parent, 0, account.pw_gid)
    root.mkdir(mode=0o750)
    os.chown(root, 0, account.pw_gid)
    write_new(root / "DISABLED", b"Phase 2: model invocation gated\n", 0, account.pw_gid)
    for name, data in sorted(files.items()):
        path = root / name
        for parent in reversed(path.parent.parents):
            if root in parent.parents and not parent.exists():
                parent.mkdir(mode=0o750)
                os.chown(parent, 0, account.pw_gid)
        if not path.parent.exists():
            path.parent.mkdir(mode=0o750)
            os.chown(path.parent, 0, account.pw_gid)
        write_new(path, data, 0, account.pw_gid)
    base = root if sentry else root.parent
    config = json.loads(files["recovery/config/diagnostic-disabled.json" if sentry else "recovery/config/disabled.json"])
    config.update(repairs_paused=True, allowed_actions=[], primary_routes=[], escalation_routes=[])
    if sentry:
        config.update(connection_test_only=True, connection_test_approved=False, agent_id="main",
                      session_key="agent:main:subagent:bmes-recovery-diagnostics")
    write_new(base / "config.json", (json.dumps(config, indent=2) + "\n").encode(), 0, account.pw_gid)
    state_names = ("state",) if sentry else ("state", "connection-test-state")
    for name in state_names:
        state = base / name
        state.mkdir(mode=0o700)
        os.chown(state, account.pw_uid, account.pw_gid)
        for marker in ("DISABLED", "PAUSE_REPAIRS"):
            write_new(state / marker, b"", account.pw_uid, account.pw_gid, 0o600)
    if not sentry:
        write_new(base / "connection-test.json", files["recovery/config/connection-disabled.json"], 0, account.pw_gid)
    print(json.dumps({"installed": str(root), "commit": manifest["commit"], "disabled": True,
                      "files": len(manifest["files"]), "root_owner": 0, "runtime_uid": account.pw_uid}))


if __name__ == "__main__":
    main()
