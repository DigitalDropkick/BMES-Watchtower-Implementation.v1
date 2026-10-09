#!/usr/bin/env python3
"""Extract a verified disabled release into a NEW user-local directory only.

No sudo, services, symlinks, credentials, existing configuration, or database changes.
Run the same installer locally to rehearse before copying to a production host.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import pwd
import tarfile


def read_release(archive, expected):
    archive = Path(archive)
    raw = archive.read_bytes()
    if len(raw) > 2_000_000 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("release checksum or size rejected")
    contents = {}
    expanded_size = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        for member in tar.getmembers():
            expanded_size += member.size
            path = Path(member.name)
            allowed = member.name == "RELEASE.json" or member.name.startswith("recovery/") or member.name == "bridge/vendor/blue_field_evidence.py"
            if (len(contents) >= 128 or expanded_size > 2_000_000 or not member.isfile() or member.size > 1_000_000 or path.is_absolute() or ".." in path.parts
                    or member.name in contents or not allowed):
                raise ValueError("unsafe archive member")
            contents[member.name] = tar.extractfile(member).read()
    manifest = json.loads(contents.pop("RELEASE.json"))
    if manifest.get("mode") != "disabled" or set(manifest["files"]) != set(contents):
        raise ValueError("invalid disabled manifest")
    for name, data in contents.items():
        if hashlib.sha256(data).hexdigest() != manifest["files"][name]:
            raise ValueError("source hash mismatch")
    configs = [json.loads(data) for name, data in contents.items()
               if name.startswith("recovery/config/") and name.endswith(".json")]
    modes = [config["mode"] for config in configs if "mode" in config]
    if not modes or any(mode != "disabled" for mode in modes):
        raise ValueError("enabled or missing release configuration")
    return contents, manifest


def install(archive, expected, destination):
    archive, destination = Path(archive), Path(destination)
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir).resolve()
    if not destination.is_absolute() or destination.parent.resolve() != home or not destination.name.startswith("bmes-recovery-disabled-"):
        raise ValueError("destination must be a new bmes-recovery-disabled-* directory directly in this account's home")
    if destination.exists() or destination.is_symlink():
        raise ValueError("destination already exists; never overwrite a release")
    contents, manifest = read_release(archive, expected)
    destination.mkdir(mode=0o700)
    for name, data in contents.items():
        target = destination / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
    (destination / "RELEASE.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (destination / "DISABLED").touch(mode=0o600)
    return {"installed": str(destination), "commit": manifest["commit"], "mode": "disabled", "files": len(contents)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    print(json.dumps(install(args.archive, args.sha256, args.destination)))


if __name__ == "__main__":
    main()
