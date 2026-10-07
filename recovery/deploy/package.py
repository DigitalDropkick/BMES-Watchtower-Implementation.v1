#!/usr/bin/env python3
"""Build a source-only disabled release from a clean committed recovery tree."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--target", choices=["coordinator", "worker", "diagnostic"], default="coordinator")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    paths = ["recovery", "bridge/vendor/blue_field_evidence.py"]
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", *paths], cwd=root, text=True)
    if dirty:
        raise SystemExit("Commit and review recovery source before packaging")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    names = subprocess.check_output(["git", "ls-files", "--", *paths], cwd=root, text=True).splitlines()
    # Staged reporter/receiver changes are explicitly not authorized for deployment.
    # Tests and their synthetic source fixtures stay in the development checkout.
    names = [name for name in names if not name.startswith(("recovery/staged/", "recovery/tests/"))]
    if args.target == "worker":
        names = [name for name in names if name in ("recovery/worker.py", "recovery/repair_receipt.py", "recovery/config/worker-disabled.json", "recovery/deploy/verify_release.py")]
    if args.target == "diagnostic":
        names = [name for name in names if name in ("recovery/diagnostic_worker.py", "recovery/diagnostic_contract.py",
                 "recovery/bounded_process.py", "recovery/openclaw_gateway.mjs",
                 "recovery/config/diagnostic-disabled.json", "recovery/deploy/verify_release.py")]
    contents = {name: (root / name).read_bytes() for name in names}
    for name in ["recovery/config/disabled.json", "recovery/config/worker-disabled.json", "recovery/config/diagnostic-disabled.json", "recovery/config/connection-disabled.json"]:
        if name in contents and json.loads(contents[name])["mode"] != "disabled":
            raise SystemExit("Release configuration must be disabled")
    manifest = {"commit": commit, "mode": "disabled", "target": args.target, "files":
                {name: hashlib.sha256(data).hexdigest() for name, data in contents.items()}}
    contents["RELEASE.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    output = Path(args.output).resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    archive = output / ("bmes-recovery-" + args.target + "-" + commit[:12] + ".tar.gz")
    with archive.open("xb") as target:
        with gzip.GzipFile(fileobj=target, mode="wb", mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w") as tar:
                for name, data in sorted(contents.items()):
                    info = tarfile.TarInfo(name)
                    info.size, info.mode, info.mtime = len(data), 0o600, 0
                    tar.addfile(info, io.BytesIO(data))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (output / (archive.name + ".sha256")).write_text(digest + "  " + archive.name + "\n")
    print(json.dumps({"archive": str(archive), "sha256": digest, "commit": commit, "files": len(contents)}))


if __name__ == "__main__":
    main()
