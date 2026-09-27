#!/usr/bin/env python3
"""Staged Sentry execution adapter; disabled without a separately approved config.

No shell, camera config edits, arbitrary commands, Telegram, or model-generated
actions. A crash after reservation produces UNKNOWN and never repeats the action.
This file is standalone so it can be installed separately on Sentry in a pilot.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import uuid


COMMANDS = {"restart_recorder": ["sudo", "-n", "/usr/bin/systemctl", "restart", "agentdvr.service"]}
RELEASE_DISABLED = Path(__file__).resolve().parents[1] / "DISABLED"


def execute(request, config, state, runner=subprocess.run, clock=time.time):
    state = Path(state)
    answer = {"id": request.get("id"), "token": request.get("token"), "outcome": "unknown"}
    # Before opening a ledger, reading credentials, or spawning any child.
    if config.get("mode") != "pilot" or (state / "DISABLED").exists() or RELEASE_DISABLED.exists():
        return {**answer, "outcome": "disabled"}
    if config.get("repairs_paused", False) or (state / "PAUSE_REPAIRS").exists():
        return {**answer, "outcome": "paused"}
    if config.get("approval") is not True or config.get("system") != "sentry-ser5":
        return answer
    try:
        for key in ("id", "token", "incident"):
            if str(uuid.UUID(request[key])) != request[key]:
                return answer
        if request.get("kind") != "repair" or request.get("system") != config["system"] or request.get("deployment") != config["deployment"]:
            return answer
        if request.get("policy") != config.get("controller_policy") or not config.get("controller_policy"):
            return answer
        if request.get("fault") not in config.get("repairable_faults", []):
            return answer
        action = request.get("action")
        if action not in COMMANDS or action not in config.get("allowed_actions", []):
            return answer
        now = clock()
        for key in ("expires", "deadline", "started"):
            if type(request[key]) not in (int, float) or not math.isfinite(request[key]):
                return answer
        if not request["started"] <= now < min(request["expires"], request["deadline"]) <= now + 300:
            return answer
        digest = hashlib.sha256(json.dumps(request, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(state / "worker.sqlite3", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        db = sqlite3.connect(state / "worker.sqlite3", timeout=2, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY,digest TEXT,at REAL,outcome TEXT)")
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT digest,outcome FROM jobs WHERE id=?", (request["id"],)).fetchone()
            if prior:
                db.rollback()
                return {**answer, "outcome": prior[1] if prior[0] == digest else "unknown"}
            last = db.execute("SELECT max(at) FROM jobs").fetchone()[0]
            cooldown = config.get("cooldown_seconds", 3600)
            if type(cooldown) is not int or cooldown < 60 or (last is not None and now < last + cooldown):
                db.rollback()
                return answer
            db.execute("INSERT INTO jobs VALUES (?,?,?,'unknown')", (request["id"], digest, now))
            db.commit()  # Must survive process death BEFORE invoking systemctl.
            if ((state / "DISABLED").exists() or RELEASE_DISABLED.exists() or (state / "PAUSE_REPAIRS").exists()
                    or config.get("repairs_paused", False) or clock() >= min(request["expires"], request["deadline"])):
                return answer
            result = runner(COMMANDS[action], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=min(10, request["expires"] - clock()), check=False)
            outcome = "success" if result.returncode == 0 else "failed"
            db.execute("UPDATE jobs SET outcome=? WHERE id=?", (outcome, request["id"]))
            return {**answer, "outcome": outcome}
        finally:
            db.close()
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error, subprocess.TimeoutExpired):
        return answer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--state", required=True)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(16385)
        if len(raw) > 16384:
            raise ValueError("oversized request")
        request = json.loads(raw)
        config = json.loads(Path(args.config).read_text())
        reply = execute(request, config, args.state)
    except Exception:
        reply = {"outcome": "unknown"}
    print(json.dumps(reply))


if __name__ == "__main__":
    main()
