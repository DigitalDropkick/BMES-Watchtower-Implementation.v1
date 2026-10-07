"""Additive, exclusive-create Phase 3 installation. No service/access modifications."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import pwd
import socket
import sys
import tarfile


def install(raw, phase="phase3"):
    if os.geteuid() != 0 or len(raw) > 2000000 or phase not in {"phase3", "phase31"}:
        raise ValueError("operator or package invalid")
    host = socket.gethostname()
    if host not in {"bmess2", "vps-vii-watchtower"}:
        raise ValueError("wrong host")
    sentry = host == "bmess2"
    root = Path("/home/bmess-ii" if sentry else "/opt/ddk-watchtower") / ("bmes-" + phase)
    account = pwd.getpwnam("bmess-ii" if sentry else "ddk-watchtower")
    if root.exists() or root.is_symlink():
        raise ValueError("never overwrite an existing installation")
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for m in archive:
            p = Path(m.name)
            if (not m.isfile() or p.is_absolute() or ".." in p.parts or m.name in files
                    or m.size > 500000 or len(files) > 80 or not (m.name.startswith("recovery/")
                    or m.name == "bridge/vendor/blue_field_evidence.py" or m.name == "RELEASE.json")):
                raise ValueError("invalid archive")
            files[m.name] = archive.extractfile(m).read()
    manifest = json.loads(files["RELEASE.json"])
    if manifest["mode"] != "disabled" or set(files) != set(manifest["files"]) | {"RELEASE.json"}:
        raise ValueError("invalid manifest")
    if any(hashlib.sha256(files[n]).hexdigest() != h for n, h in manifest["files"].items()):
        raise ValueError("source mismatch")
    root.mkdir(mode=0o750)
    os.chown(root, 0, account.pw_gid)
    for name, data in files.items():
        path = root / name
        parents = []
        parent = path.parent
        while parent != root:
            parents.append(parent)
            parent = parent.parent
        for parent in reversed(parents):
            if not parent.exists():
                parent.mkdir(mode=0o750)
                os.chown(parent, 0, account.pw_gid)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            os.fchown(stream.fileno(), 0, account.pw_gid)
    for name in ("evidence", "diagnostic-state" if sentry else "pilot-state", "ssh"):
        path = root / name
        path.mkdir(mode=0o700)
        os.chown(path, account.pw_uid, account.pw_gid)
    for path in [root / "DISABLED", root / ("diagnostic-state" if sentry else "pilot-state") / "DISABLED",
                 root / ("diagnostic-state" if sentry else "pilot-state") / "PAUSE_REPAIRS"]:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
        os.fchown(fd, 0, account.pw_gid)
        os.close(fd)
    return {"installed": str(root), "commit": manifest["commit"], "files": len(manifest["files"]), "diagnostics_disabled": True}


if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--phase", choices=("phase3", "phase31"), default="phase3")
        args = parser.parse_args()
        print(json.dumps(install(sys.stdin.buffer.read(2000001), args.phase)))
    except Exception as exc:
        print(json.dumps({"error": "installation_failed", "type": type(exc).__name__}))
        raise SystemExit(1)
