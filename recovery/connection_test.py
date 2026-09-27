"""One-shot synthetic transport test, entirely separate from incident monitoring."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import uuid

from .bounded_process import lines
from .diagnostic_contract import canonical, identity, validate_job, validate_receipt, validate_result

RELEASE_DISABLED = Path(__file__).resolve().parents[1] / "DISABLED"
SSH_ROOT = "/opt/ddk-watchtower/bmes-recovery/ssh"
HANDSHAKE = {"type": "handshake", "protocol": "bmes-diagnostic-v1"}


def ssh_command():
    # No remote command is accepted from a config, incident, or model. The key is
    # independently forced to the reviewed relay command by Sentry's sshd.
    return ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
            "-o", "ForwardAgent=no", "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none",
            "-o", "PasswordAuthentication=no", "-o", "KbdInteractiveAuthentication=no",
            "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "ConnectTimeout=5",
            "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=1",
            "-o", "UserKnownHostsFile=" + SSH_ROOT + "/known_hosts",
            "-o", "GlobalKnownHostsFile=/dev/null", "-i", SSH_ROOT + "/id_ed25519_connection",
            "ddropkick@100.122.49.102", "bmes-diagnostic-v1"]


def job_for(config, now):
    ident = str(uuid.uuid4())
    job = dict(id=ident, incident=str(uuid.uuid4()), token=str(uuid.uuid4()), run_id=ident,
               kind="connection_test", action="connection_test", system="sentry-ser5",
               deployment=config["deployment"], policy=config["controller_policy"],
               session_key=config["session_key"], started=now, expires=now + 60, deadline=now + 60,
               component="connection_test", fault="synthetic_evidence",
               snapshot={"ref": "connection_test", "digest": hashlib.sha256(b"BMES CONNECTION TEST synthetic only v1").hexdigest(),
                         "observed_at": now, "health": "unknown", "camera_count": 0})
    validate_job(job, config, now)
    return job


def append_event(path, item):
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(canonical(item) + "\n")
        f.flush()
        os.fsync(f.fileno())


def run(config, state, transport=lines, clock=time.time):
    state = Path(state)
    if config.get("mode") != "connection-test" or RELEASE_DISABLED.exists() or (state / "DISABLED").exists():
        return {"status": "disabled", "model_invocations_requested": 0}
    if (config.get("connection_test_approved") is not True or config.get("connection_test_only") is not True
            or config.get("repairs_paused") is not True or config.get("allowed_actions") != []
            or config.get("notification_routes") != [] or config.get("system") != "sentry-ser5"
            or any(config.get(key) is not True for key in
                   ("scoped_access_verified", "session_policy_verified", "harness_verified"))):
        raise ValueError("connection pilot gates not established")
    job = job_for(config, clock())
    state.mkdir(parents=True, mode=0o700, exist_ok=True)
    reservation = state / "invocation.json"
    try:
        fd = os.open(reservation, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    except FileExistsError:
        return {"status": "already-reserved", "model_invocations_requested": 0}
    with os.fdopen(fd, "w") as f:
        f.write(canonical({"label": "CONNECTION TEST", **identity(job), "started": job["started"],
                           "deadline": job["deadline"], "outcome": "unknown"}) + "\n")
        f.flush()
        os.fsync(f.fileno())
    directory = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    accepted = result = None
    started = clock()
    status = "unknown"

    def receive(raw):
        nonlocal accepted, result
        if (state / "DISABLED").exists() or RELEASE_DISABLED.exists() or clock() >= job["deadline"]:
            raise ValueError("fenced")
        item = json.loads(raw)
        if item.get("type") == "accepted" and accepted is None and result is None:
            validate_receipt(job, item)
            accepted = item
        elif set(item) == {"type", "result"} and item["type"] == "result" and accepted is not None and result is None:
            validate_result(job, item["result"])
            result = item["result"]
        else:
            raise ValueError("unexpected connection response")
        append_event(state / "events.jsonl", {"received_at": clock(), **item})

    try:
        if (state / "DISABLED").exists() or RELEASE_DISABLED.exists():
            raise ValueError("disabled after reservation")
        code = transport(ssh_command(), canonical(job), max(0, job["deadline"] - clock()), receive)
        if code == 0 and accepted is not None and result is not None and clock() < job["deadline"]:
            status = "PASS"
    except (ValueError, TypeError, OSError, TimeoutError):
        pass  # Never print raw SSH, SDK, or model errors; never retry uncertain work.
    finally:
        fd = os.open(state / "DISABLED", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        os.close(fd)
    outcome = {"label": "CONNECTION TEST", "status": status, **identity(job),
               "accepted": accepted is not None, "schema_valid_result": result is not None,
               "elapsed_seconds": round(max(0, clock() - started), 3),
               "deadline": job["deadline"], "recording_health_verified": False,
               "model_invocations_requested": 1, "disabled": True}
    append_event(state / "events.jsonl", outcome)
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--state", required=True)
    parser.add_argument("command", choices=("handshake", "run", "status", "disable"))
    args = parser.parse_args()
    state = Path(args.state)
    if args.command == "disable":
        state.mkdir(parents=True, mode=0o700, exist_ok=True)
        (state / "DISABLED").touch(mode=0o600)
        print(canonical({"disabled": True}))
        return 0
    if args.command == "handshake":
        replies = []
        code = lines(ssh_command(), canonical(HANDSHAKE), 10, lambda raw: replies.append(json.loads(raw)))
        if code != 0 or len(replies) != 1 or set(replies[0]) != {*HANDSHAKE, "disabled"}:
            raise ValueError("invalid handshake")
        if any(replies[0][k] != v for k, v in HANDSHAKE.items()) or type(replies[0]["disabled"]) is not bool:
            raise ValueError("invalid handshake")
        print(canonical({"authenticated_relay": True, **replies[0], "model_invocations_requested": 0}))
        return 0
    if args.command == "status":
        print(canonical({"disabled": (state / "DISABLED").exists(),
                         "reserved": (state / "invocation.json").exists()}))
        return 0
    result = run(json.loads(Path(args.config).read_text()), state)
    print(canonical(result))
    return 0 if result["status"] in {"PASS", "disabled"} else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, TypeError, OSError, TimeoutError):
        print(canonical({"status": "blocked", "details": "review local pilot gates"}))
        raise SystemExit(1)
