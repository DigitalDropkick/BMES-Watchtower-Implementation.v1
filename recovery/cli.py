"""Operator CLI and separately scheduled coordinator roles. No background imports."""
import argparse
import fcntl
import json
import os
import pwd
from pathlib import Path
import sys
import time

from .core import Engine, Policy


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="recovery/config/disabled.json")
    parser.add_argument("--state", default=".local/recovery")
    parser.add_argument("command", choices=["status", "validate", "disable", "sweep", "source",
                                           "dispatch", "diagnose", "pilot-diagnose", "verify", "notify", "ingest", "ack", "cancel", "health", "pause-repairs"])
    parser.add_argument("--event", help="Synthetic event file, simulation mode only")
    parser.add_argument("--incident")
    args = parser.parse_args(argv)
    root = Path(args.state).resolve()
    if args.command in {"disable", "pause-repairs"}:
        # Explicit local operator control, unlike disabled runtime processing.
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        control = "DISABLED" if args.command == "disable" else "PAUSE_REPAIRS"
        fd = os.open(root / control, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600) if not (root / control).exists() else None
        if fd is not None:
            os.close(fd)
        print(json.dumps({"control": control, **({"enabled": False} if control == "DISABLED" else {"repairs_paused": True})}))
        return 0
    policy = Policy.load(args.config)
    engine = Engine(root, policy)
    if args.command == "validate":
        print(json.dumps({"valid": True, "mode": policy["mode"], "policy_status": policy["policy_status"]}))
        return 0
    if args.command == "status":
        # Lease tokens are internal capability handles; omit them from console output.
        status = engine.status()
        for name in ("jobs", "notifications"):
            for row in status[name]:
                row.pop("token", None)
        print(json.dumps(status, indent=2))
        return 0
    if not engine.enabled:
        print('{"enabled":false,"processed":0}')
        return 0
    if args.command == "health":
        from .adapters import readonly
        if not engine.database.exists():
            print('{"healthy":false,"reason":"watchdog_not_started"}')
            return 1
        db = readonly(engine.database)
        try:
            row = db.execute("SELECT value FROM meta WHERE key='last_sweep'").fetchone()
            healthy = bool(row and 0 <= time.time() - float(row[0]) <= 30)
        finally:
            db.close()
        print(json.dumps({"healthy": healthy, "reason": "watchdog_recent" if healthy else "watchdog_stale"}))
        return 0 if healthy else 1
    if args.command in {"ack", "cancel"}:
        if not args.incident:
            parser.error("--incident required")
        action = engine.acknowledge if args.command == "ack" else engine.cancel
        print(json.dumps({"accepted": action(args.incident, pwd.getpwuid(os.geteuid()).pw_name)}))
        return 0
    if args.command == "ingest":
        if policy["mode"] != "simulation" or not args.event:
            parser.error("file ingestion requires simulation mode and --event")
        print(json.dumps({"incident": engine.ingest(json.loads(Path(args.event).read_text()))}))
        return 0
    if args.command == "sweep":
        engine.sweep()
        print('{"watchdog":"completed"}')
        return 0
    if policy["mode"] != "pilot":
        parser.error("live adapter roles require explicit approved pilot configuration; use tests for simulation")
    # Role locks prevent overlapping source/transport work. The watchdog has no
    # dependency on these locks; a hung transport cannot hold its scheduling path.
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_fd = os.open(root / (args.command + ".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lock_fd, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        if not engine.enabled:
            return 0
        from .adapters import IndependentVerifier, SSHWorker, OpenClawDiagnostic, TelegramNotifier, WatchtowerSource, run_job, run_notification
        if args.command == "source":
            for event in WatchtowerSource(policy).events():
                engine.ingest(event)
        elif args.command == "dispatch":
            run_job(engine, "repair", SSHWorker(policy))
        elif args.command == "pilot-diagnose":
            if policy.data.get("pilot_kind") != "diagnostic" or not engine.repairs_paused:
                raise ValueError("diagnostic-only pilot required")
            adapter = OpenClawDiagnostic(policy)
            baseline = adapter.snapshot()
            now = time.time()
            if baseline["health"] != "healthy" or not 0 <= now - baseline["observed_at"] <= 60:
                raise ValueError("fresh healthy recording baseline required")
            proof = IndependentVerifier(policy).verify({"system": policy["system"], "deployment": policy["deployment"], "basis": now - 60}, diagnostic=True)
            if not proof or proof["digest"] != baseline["digest"]:
                raise ValueError("independent growth and playback baseline required")
            # Reuse this explicit pilot incident on repeated commands. Never consume
            # any Watchtower incident or deliberately break production recording.
            incident = engine.ingest({"source": "pilot:" + policy.digest, "tenant": policy["tenant"],
                           "system": policy["system"], "deployment": policy["deployment"],
                           "component": "recorder", "fault": "diagnostic_pilot", "detected_at": now})
            if policy.data.get("setup_diagnostic_exception") is not None:
                with engine.transaction() as db:
                    if db is not None:
                        engine.audit(db, incident, engine.now(db), "owner_setup_diagnostic_exception",
                                     policy["setup_diagnostic_exception"])
            run_job(engine, "diagnose", adapter)
            if not any(job["incident"] == incident and job["kind"] == "diagnose" and job["outcome"] == "success"
                       for job in engine.status()["jobs"]):
                raise ValueError("diagnostic pilot did not produce a validated result")
        elif args.command == "diagnose":
            run_job(engine, "diagnose", OpenClawDiagnostic(policy))
        elif args.command == "verify":
            run_job(engine, "verify", IndependentVerifier(policy))
        elif args.command == "notify":
            run_notification(engine, TelegramNotifier(policy))
    print(json.dumps({"role": args.command, "completed": True}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        # Configuration, SQL, and transport exceptions can contain private paths
        # or payloads. Report a safe fixed failure; retain local ledger for diagnosis.
        print('{"error":"operation_failed_check_local_configuration"}', file=sys.stderr)
        sys.exit(1)
