"""Single foreground real-evidence pilot window. Always reassert disabled markers."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import sqlite3
import subprocess
import time

from .connection_pilot import replace_config


def check_bridge_stop(root, expected):
    """Inspect the installed bridge stop resolver as its runtime, without Gateway access."""
    script = ("const root=process.argv[1];const {runtimeDisabled}=await import("
              "'file://'+root+'/recovery/openclaw_gateway.mjs');"
              "if(runtimeDisabled(root)!==(process.argv[2]==='true'))process.exit(1);")
    subprocess.run(["sudo", "-n", "-u", "bmess-ii", "/usr/bin/node", "--input-type=module", "-e",
                    script, str(root), "true" if expected else "false"],
                   check=True, capture_output=True, timeout=10)


@contextlib.contextmanager
def window(root, sentry):
    state = root / ("diagnostic-state" if sentry else "pilot-state")
    path = root / ("diagnostic.json" if sentry else "pilot.json")
    cfg = json.loads(path.read_bytes())
    markers = [root / "DISABLED", state / "DISABLED"]
    if cfg["mode"] != "disabled" or not all(p.is_file() and not p.is_symlink() for p in markers):
        raise ValueError("unexpected enabled state")
    if any(p.name not in {"DISABLED", "PAUSE_REPAIRS"} for p in state.iterdir()):
        raise ValueError("pilot state already used; never reset")
    manifest = json.loads((root / "RELEASE.json").read_bytes())
    if not all(hashlib.sha256((root / name).read_bytes()).hexdigest() == h for name, h in manifest["files"].items()):
        raise ValueError("source drift")
    if cfg.get("repairs_paused") is not True or cfg.get("allowed_actions") != [] or cfg.get("primary_routes") != [] or cfg.get("escalation_routes") != []:
        raise ValueError("actions or notifications enabled")
    active = {**cfg, "mode": "pilot"}
    if sentry:
        if cfg.get("one_shot") is not True or cfg.get("connection_test_approved") is not False:
            raise ValueError("invalid one-shot relay")
        active.update(approval=True, tool_free_session_approved=True)
    try:
        replace_config(path, active)
        for marker in markers:
            marker.unlink()
        yield state
    finally:
        for marker in markers:
            fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o640)
            os.close(fd)
        if sentry:
            cfg.update(approval=False, tool_free_session_approved=False)
        replace_config(path, cfg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("phase3", "phase31"), default="phase3")
    args = parser.parse_args()
    if os.geteuid() != 0 or socket.gethostname() not in {"bmess2", "vps-vii-watchtower"}:
        raise ValueError("wrong operator/host")
    sentry = socket.gethostname() == "bmess2"
    root = Path("/home/bmess-ii" if sentry else "/opt/ddk-watchtower") / ("bmes-" + args.phase)
    for sig in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: (_ for _ in ()).throw(SystemExit("interrupted; disabling")))
    for p in (root, root / ("diagnostic.json" if sentry else "pilot.json")):
        if p.is_symlink() or p.stat().st_uid != 0 or p.stat().st_mode & 0o022:
            raise ValueError("unprotected configuration")
    code = 0
    if sentry:
        check_bridge_stop(root, True)
    with window(root, sentry) as state:
        if sentry:
            check_bridge_stop(root, False)
        print(json.dumps({"stage": "armed", "at": time.time(), "sentry": sentry}), flush=True)
        if sentry:
            end = time.monotonic() + 150
            while time.monotonic() < end and not (state / "DISABLED").exists():
                time.sleep(.2)
        else:
            proc = subprocess.run(["sudo", "-n", "-u", "ddk-watchtower", "/usr/bin/python3", "-B", "-m", "recovery.cli",
                "--config", str(root / "pilot.json"), "--state", str(state), "pilot-diagnose"], cwd=root, timeout=70)
            code = proc.returncode
    print(json.dumps({"stage": "disabled", "at": time.time(), "sentry": sentry, "command_exit": code}), flush=True)
    return code


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"error": "phase3_window_failed", "type": type(exc).__name__}))
        raise SystemExit(1)
