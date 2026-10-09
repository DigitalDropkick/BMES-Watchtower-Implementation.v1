#!/usr/bin/env python3
"""Verify installed file hashes/configs without importing runtime adapters."""
import hashlib
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[2]
    manifest = json.loads((root / "RELEASE.json").read_text())
    for name, expected in manifest["files"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("invalid manifest path")
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError("source hash mismatch")
        if name.startswith("recovery/config/") and name.endswith(".json"):
            config = json.loads((root / name).read_text())
            if "mode" in config and config["mode"] != "disabled":
                raise ValueError("release enabled unexpectedly")
    if not (root / "DISABLED").exists():
        raise ValueError("disabled deployment marker absent")
    print(json.dumps({"verified_files": len(manifest["files"]), "commit": manifest["commit"], "mode": "disabled"}))


if __name__ == "__main__":
    main()
