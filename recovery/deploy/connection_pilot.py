"""One foreground Phase 2.1 connection-test window; no services or recurring timers.

Run through the authorized operator on each pinned host. Sentry is armed first;
Watchtower invokes its installed one-shot CLI as the actual dispatcher account.
The installed runtime code remains unchanged. Credentials are never read here.
"""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import time

SESSION = "5a113577-b29f-424e-baf9-3c4444108a7d"
KEY = "agent:main:subagent:bmes-recovery-diagnostics"
POLICY = {
    "label": "CONNECTION TEST", "authorization": "p2.1.txt",
    "system": "sentry-ser5", "deployment": "CONNECTION-TEST-20260928",
    "agent_id": "main", "session_id": SESSION, "session_key": KEY,
    "gateway_version": "2026.9.3", "harness": "openclaw",
    "harness_basis": "installed raw-model execution forces openclaw",
    "modelRun": True, "promptMode": "none", "deliver": False,
    "disableMessageTool": True, "sessionEffects": "internal",
    "inheritedToolDeny": ["*"], "sendPolicy": "deny",
    "max_invocations": 1, "deadline_seconds": 60,
    "allowed_actions": [], "notification_routes": [], "repairs_paused": True,
}
DIGEST = hashlib.sha256(json.dumps(POLICY, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def emit(value):
    print(json.dumps({"at": time.time(), **value}), flush=True)


def replace_config(path, value):
    info = path.stat()
    temporary = path.with_name(path.name + ".phase21.tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, info.st_mode & 0o777)
    with os.fdopen(fd, "w") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")
        stream.flush()
        if os.geteuid() == 0:
            os.fchown(stream.fileno(), info.st_uid, info.st_gid)
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextlib.contextmanager
def window(base, sentry):
    release = base if sentry else base / "current"
    state = base / ("state" if sentry else "connection-test-state")
    path = base / ("config.json" if sentry else "connection-test.json")
    cfg = json.loads(path.read_text())
    markers = [release / "DISABLED", state / "DISABLED"]
    if cfg.get("mode") != "disabled" or not all(p.is_file() and not p.is_symlink() for p in markers):
        raise ValueError("unexpected enabled state")
    if set(p.name for p in state.iterdir()) != {"DISABLED", "PAUSE_REPAIRS"}:
        raise ValueError("state already used; never reset the budget")
    if any(path.is_symlink() for path in (base, release, state, path)):
        raise ValueError("unexpected symlink")
    manifest = json.loads((release / "RELEASE.json").read_text())
    if manifest["commit"] != "d5b84d43bc1f699aeae10e7238123771d311f839" or not all(
        hashlib.sha256((release / name).read_bytes()).hexdigest() == digest
        for name, digest in manifest["files"].items()
    ):
        raise ValueError("installed source drift")
    cfg.update(mode="disabled", deployment=POLICY["deployment"], controller_policy=DIGEST,
               agent_id="main", session_id=SESSION, session_key=KEY,
               connection_test_only=True, repairs_paused=True, allowed_actions=[],
               primary_routes=[], escalation_routes=[], notification_routes=[])
    active = dict(cfg, mode="pilot" if sentry else "connection-test", connection_test_approved=True,
                  scoped_access_verified=True, session_policy_verified=True, harness_verified=True)
    if sentry:
        active.update(approval=True, tool_free_session_approved=True)
    # Cleanup applies even if enabling fails partway through.
    try:
        replace_config(path, active)
        for marker in markers:
            marker.unlink()
        yield state
    finally:
        # Stops are restored before any configuration rewrite.
        for marker in markers:
            fd = os.open(marker, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
            os.close(fd)
        cfg.update(connection_test_approved=False, approval=False, tool_free_session_approved=False)
        replace_config(path, cfg)


def main():
    host = socket.gethostname()
    if os.geteuid() != 0 or host not in {"bmess2", "vps-vii-watchtower"}:
        raise ValueError("wrong operator or host")
    sentry = host == "bmess2"
    base = Path("/home/bmess-ii/bmes-recovery-diagnostic" if sentry else "/opt/ddk-watchtower/bmes-recovery")
    for path in (base, base / ("config.json" if sentry else "connection-test.json")):
        if path.stat().st_uid != 0 or path.stat().st_mode & 0o022:
            raise ValueError("unprotected operator configuration")

    def interrupted(signum, frame):
        raise SystemExit("operator connection interrupted; disabling")

    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    if sentry and hashlib.sha256(Path('/home/bmess-ii/.openclaw/openclaw.json').read_bytes()).hexdigest() != 'ea5b19dde2a60c33ca05d570d55ce88c24d2e46c405a2804e6a76c8dd58ab59f':
        raise ValueError("Gateway configuration drift")
    with window(base, sentry) as state:
        emit({"stage": "armed", "host_role": "sentry" if sentry else "watchtower",
              "policy_digest": DIGEST, "session_id": SESSION, "maximum_window_seconds": 150 if sentry else 70})
        if sentry:
            # Foreground, single-use timeout guard. No scheduled service is installed.
            expires = time.monotonic() + 150
            while time.monotonic() < expires and not (state / "DISABLED").exists():
                time.sleep(0.2)
        else:
            command = ["sudo", "-n", "-u", "ddk-watchtower", "/usr/bin/python3", "-B", "-m",
                       "recovery.connection_test", "--config", str(base / "connection-test.json"),
                       "--state", str(state), "run"]
            done = subprocess.run(command, cwd=base / "current", timeout=70, check=False)
            emit({"stage": "dispatcher_finished", "exit_code": done.returncode})
    emit({"stage": "disabled", "host_role": "sentry" if sentry else "watchtower"})


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        emit({"stage": "operator_error", "error_type": type(exc).__name__})
        raise SystemExit(1)
