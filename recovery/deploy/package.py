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
    parser.add_argument("--target", choices=["coordinator", "worker", "diagnostic", "repair-pilot"], default="coordinator")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    paths = ["recovery", "bridge/vendor/blue_field_evidence.py"]
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", *paths], cwd=root, text=True)
    if dirty:
        raise SystemExit("Commit and review recovery source before packaging")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    names = subprocess.check_output(["git", "ls-files", "--", *paths], cwd=root, text=True).splitlines()
    # A complete repair-pilot bundle is a reviewed staging artifact, not permission
    # to install patches or enable services. No old one-shot/window helpers or demo
    # inputs belong in its runtime. Legacy targets retain their original selection.
    names = [name for name in names if not name.startswith(("recovery/tests/", "recovery/demo/"))]
    if args.target == "repair-pilot":
        names = [name for name in names if
                 name.startswith("recovery/config/") or name.startswith("recovery/deploy/activation/") or
                 (name.startswith("recovery/") and name.count("/") == 1 and
                  name.endswith((".py", ".mjs")) and name != "recovery/connection_test.py") or
                 name == "bridge/vendor/blue_field_evidence.py" or
                 name in {"recovery/staged/sentry_normal_guard.py", "recovery/staged/sentry-normal-receiver.patch",
                          "recovery/staged/sentry-normal-field-guard.patch", "recovery/staged/sentry-owner-route.patch",
                          "recovery/deploy/verify_release.py", "recovery/deploy/stage_repair_candidate.py", "recovery/deploy/repair_service_wiring.py",
                          "recovery/deploy/install_disabled.py", "recovery/deploy/maintenance_policy.py",
                          "recovery/staged/sentry-fresh-readiness.patch", "recovery/staged/sentry_readiness_gate.py",
                          "recovery/deploy/bmes-repair-pilot@.service",
                          "recovery/deploy/bmes-repair-pilot@.timer", "recovery/deploy/sentry-evidence-proposed.service",
                          "recovery/deploy/sentry-evidence-proposed.timer"}]
        # The adapters import the fixed SSH argv builder here, without invoking
        # the old test. The CLI/module must exist even though no helper is run.
        names.append("recovery/connection_test.py")
    else:
        names = [name for name in names if not name.startswith("recovery/staged/")]
    if args.target == "worker":
        names = [name for name in names if name in ("recovery/worker.py", "recovery/repair_receipt.py", "recovery/config/worker-disabled.json", "recovery/deploy/verify_release.py")]
    if args.target == "diagnostic":
        names = [name for name in names if name in ("recovery/diagnostic_worker.py", "recovery/diagnostic_contract.py",
                 "recovery/bounded_process.py", "recovery/openclaw_gateway.mjs",
                 "recovery/openclaw_bound_gateway.mjs", "recovery/diagnostic_binding.py", "recovery/diagnostic_smoke.py", "recovery/diagnostic_runtime_probe.mjs",
                 "recovery/diagnostic_registration.py",
                 "recovery/diagnostic_hosts.py", "recovery/config/argus-diagnostic-disabled.json",
                 "recovery/config/argus-diagnostic-binding-proposed.json", "recovery/config/argus-diagnostic-smoke-disabled.json",
                 "recovery/deploy/stage_diagnostic.py",
                 "recovery/diagnostic_register.mjs", "recovery/config/registration-runtime-contract.json",
                 "recovery/diagnostic_profile_setup.py", "recovery/diagnostic_profile_setup.mjs",
                 "recovery/config/openclaw-2026.10.1-profile-setup-contract.json",
                 "recovery/diagnostic_session_setup.mjs", "recovery/config/openclaw-2026.10.1-session-setup-contract.json",
                 "recovery/diagnostic_catalog_preflight.mjs", "recovery/config/openclaw-2026.10.1-catalog-contract.json",
                 "recovery/connection_test.py", "recovery/config/diagnostic-binding-proposed.json",
                 "recovery/config/diagnostic-smoke-disabled.json", "recovery/config/openclaw-2026.10.1-contract.json",
                 "recovery/config/diagnostic-disabled.json", "recovery/deploy/verify_release.py")]
    contents = {name: (root / name).read_bytes() for name in names}
    for name, data in contents.items():
        if name.startswith("recovery/config/") and name.endswith(".json"):
            config = json.loads(data)
            if "mode" in config and config["mode"] != "disabled":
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
