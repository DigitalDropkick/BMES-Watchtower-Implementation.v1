#!/usr/bin/env python3
"""Staged Sentry execution adapter; disabled without a separately approved config.

No shell, camera config edits, arbitrary commands, Telegram, or model-generated
actions. A crash after reservation produces UNKNOWN and never repeats the action.
This worker and repair_receipt.py can be installed separately on Sentry in a pilot.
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
import urllib.request

if __package__:
    from .repair_receipt import receipt
else:
    from repair_receipt import receipt


COMMANDS = {"restart_recorder": ["sudo", "-n", "/usr/bin/systemctl", "restart", "agentdvr.service"]}
CAMERA_ACTION = "start_camera1_recording"
RELEASE_DISABLED = Path(__file__).resolve().parents[1] / "DISABLED"


def camera_api(command):
    """Only two literal local API URLs; no model-supplied URL, id, or shell."""
    urls = {"status": "http://127.0.0.1:8090/command/getObjects",
            "start": "http://127.0.0.1:8090/command/record?ot=2&oid=1"}
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    op = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
    with op.open(urls[command], timeout=3 if command == "status" else 7) as response:
        data = response.read(262145 if command == "status" else 4097)
    if len(data) > (262144 if command == "status" else 4096):
        raise ValueError("oversize recorder response")
    return json.loads(data)


def execute(request, config, state, runner=subprocess.run, clock=time.time, api=camera_api):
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
        if action not in {*COMMANDS, CAMERA_ACTION} or action not in config.get("allowed_actions", []):
            return answer
        now = clock()
        for key in ("expires", "deadline", "started"):
            if type(request[key]) not in (int, float) or not math.isfinite(request[key]):
                return answer
        if not request["started"] <= now < min(request["expires"], request["deadline"]) <= now + 300:
            return answer
        if action == CAMERA_ACTION:
            if (request.get("component") != "camera1" or request.get("fault") != "manual_recording_stopped"
                    or config.get("one_shot") is not True or config.get("max_actions") != 1
                    or str(uuid.UUID(config["allowance_id"])) != config["allowance_id"]
                    or type(config["allowance_expires_at"]) not in (int, float)
                    or not math.isfinite(config["allowance_expires_at"])
                    or not now < min(request["expires"], request["deadline"]) <= config["allowance_expires_at"]):
                return answer
        if config.get('controlled_pilot'):
            from recovery.pilot_safety import action_allowed
            if not action_allowed(config, request, clock()): return answer
        digest = hashlib.sha256(json.dumps(request, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(state / "worker.sqlite3", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        db = sqlite3.connect(state / "worker.sqlite3", timeout=2, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY,digest TEXT,at REAL,outcome TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS pilot_allowance (slot INTEGER PRIMARY KEY CHECK(slot=1), allowance TEXT, job TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS receipts (job TEXT PRIMARY KEY, payload TEXT)")
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT digest,outcome FROM jobs WHERE id=?", (request["id"],)).fetchone()
            if prior:
                db.rollback()
                saved_receipt = db.execute("SELECT payload FROM receipts WHERE job=?", (request["id"],)).fetchone()
                if saved_receipt and prior[0] == digest:
                    return json.loads(saved_receipt[0])
                return {**answer, "outcome": prior[1] if prior[0] == digest else "unknown"}
            if action == CAMERA_ACTION:
                if db.execute("SELECT 1 FROM pilot_allowance").fetchone():
                    db.rollback()
                    return answer
                db.execute("INSERT INTO pilot_allowance VALUES (1,?,?)", (config["allowance_id"], request["id"]))
            last = db.execute("SELECT max(at) FROM jobs").fetchone()[0]
            cooldown = config.get("cooldown_seconds", 3600)
            if type(cooldown) is not int or cooldown < 60 or (last is not None and now < last + cooldown):
                db.rollback()
                return answer
            db.execute("INSERT INTO jobs VALUES (?,?,?,'unknown')", (request["id"], digest, now))
            db.commit()  # Must survive process death BEFORE invoking systemctl.
            if action == CAMERA_ACTION:
                answer = receipt(request, config["allowance_id"])
            if ((state / "DISABLED").exists() or RELEASE_DISABLED.exists() or (state / "PAUSE_REPAIRS").exists()
                    or config.get("repairs_paused", False) or clock() >= min(request["expires"], request["deadline"])):
                return answer
            if action == CAMERA_ACTION:
                outcome = "unknown"
                try:
                    objects = api("status")["objectList"]
                    cameras = [c for c in objects if c.get("id") == 1 and c.get("typeID") == 2]
                    data = cameras[0].get("data", {}) if len(cameras) == 1 else {}
                    if data.get("online") is not True or data.get("recording") is not False or data.get("recordMode") != 2:
                        outcome = "failed"
                        answer["reason"] = "fault_no_longer_confirmed"
                    elif ((state / "DISABLED").exists() or RELEASE_DISABLED.exists() or (state / "PAUSE_REPAIRS").exists()
                          or (config.get('controlled_pilot') and not action_allowed(config, request, clock()))
                          or clock() + 7 >= min(request["expires"], request["deadline"], config["allowance_expires_at"])):
                        answer["reason"] = "cancelled_before_action"
                    else:
                        answer.update(action_attempted=True, action_started_at=clock(), reason="execution_uncertain")
                        reply = api("start")
                        outcome = "success" if isinstance(reply, dict) and reply.get("status") == "ok" else "unknown"
                        answer.update(action_finished_at=clock(), reason="api_accepted" if outcome == "success" else "execution_uncertain")
                except (KeyError, TypeError, ValueError, OSError):
                    pass  # Keep the structured uncertain receipt, including whether start was issued.
            else:
                result = runner(COMMANDS[action], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=min(10, request["expires"] - clock()), check=False)
                outcome = "success" if result.returncode == 0 else "failed"
            answer["outcome"] = outcome
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE jobs SET outcome=? WHERE id=?", (outcome, request["id"]))
            db.execute("INSERT INTO receipts VALUES (?,?)", (request["id"], json.dumps(answer, sort_keys=True)))
            db.commit()
            return answer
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
