"""Phase 3 authenticated measurement intake, separate from production alert tables.

Uses the existing report field contract and a dedicated HMAC key. Signed envelopes
travel over trusted operator SSH; no public listener, notification or model loop.
The private ledger retains only nonsecret measurements and monotonic report history.
"""
import argparse
import datetime as dt
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
import time

from bridge.vendor.blue_field_evidence import evaluate, parsed
from .recording_evidence import canonical, stamp

ROOT_FIELDS = {"system_id", "deployment_id", "inventory_version", "observed_at", "measurement_version",
               "inventory_matched", "configuration_unchanged", "measurement_started_at", "measurement_ended_at",
               "measurement_seconds", "agent", "storage", "cameras"}
CAMERA_FIELDS = {"id", "active", "recording_enabled", "recording_fresh", "growing", "playback_verified",
                 "growth_observed_at", "playback_checked_at", "completed_clip_at", "growth_started_at",
                 "reason", "decoded_frames", "sample_seconds", "duration_seconds", "recording_started_at",
                 "clip_ref", "growth_bytes", "rollovers", "growth_reason", "latest_recording_started_at"}
STORAGE_FIELDS = {"mount_verified", "baseline_confirmed", "disk_identity_digest", "free_percent", "available_bytes", "total_bytes"}
CAMERA_V2_FIELDS = {"first_keyframe_seconds", "sample_offsets_seconds", "decode_warning_samples"}


def numeric(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate(payload, policy, now):
    if not isinstance(payload, dict) or set(payload) != ROOT_FIELDS:
        raise ValueError("invalid report schema")
    if (payload["system_id"] != "sentry-ser5" or payload["deployment_id"] != policy["deployment_id"]
            or payload["inventory_version"] != policy["inventory_version"] or type(payload["measurement_version"]) is not int or payload["measurement_version"] not in {1, 2}
            or ("measurement_version" in policy and payload["measurement_version"] != policy["measurement_version"])
            or payload["inventory_matched"] is not True or payload["configuration_unchanged"] is not True):
        raise ValueError("report binding mismatch")
    observed = parsed(payload["observed_at"]).timestamp()
    start = parsed(payload["measurement_started_at"]).timestamp()
    end = parsed(payload["measurement_ended_at"]).timestamp()
    if not 0 <= now - observed <= 60 or not start < end <= observed:
        raise ValueError("stale or future report")
    seconds = payload["measurement_seconds"]
    if not numeric(seconds) or not 10 <= seconds <= 90 or abs(seconds - (observed - start)) > 3:
        raise ValueError("unbounded measurement interval")
    if not isinstance(payload["agent"], dict) or set(payload["agent"]) != {"process_alive", "http_ok"}:
        raise ValueError("invalid process schema")
    storage = payload["storage"]
    if not isinstance(storage, dict) or set(storage) != STORAGE_FIELDS or storage["disk_identity_digest"] != policy["disk_identity_digest"]:
        raise ValueError("disk binding mismatch")
    free, available, total = (storage[k] for k in ("free_percent", "available_bytes", "total_bytes"))
    if not all(numeric(n) for n in (free, available, total)) or not 0 <= available <= total or total <= 0 or abs(free - 100 * available / total) > .01:
        raise ValueError("invalid disk measurements")
    cameras = payload["cameras"]
    expected = [c["agent_id"] for c in policy["systems"]["sentry-ser5"]["cameras"]]
    if (not isinstance(cameras, list) or len(cameras) != len(expected)
            or any(not isinstance(c, dict) or type(c.get("id")) is not int for c in cameras)
            or sorted(c["id"] for c in cameras) != sorted(expected)):
        raise ValueError("inventory incomplete")
    for camera in cameras:
        fields = CAMERA_FIELDS | (CAMERA_V2_FIELDS if payload["measurement_version"] == 2 else set())
        if set(camera) - fields or any(k not in camera for k in fields - {"reason", "growth_reason"}):
            raise ValueError("camera schema incomplete")
        if camera.get("reason") is not None or camera.get("growth_reason") is not None:
            raise ValueError("recording evidence insufficient")
        growth_start, growth_end, playback, clip_start, clip_end, latest = (
            parsed(camera[k]).timestamp() for k in ("growth_started_at", "growth_observed_at", "playback_checked_at",
                "recording_started_at", "completed_clip_at", "latest_recording_started_at"))
        if (not start <= growth_start < growth_end <= observed or growth_end - growth_start < 10
                or not start <= playback <= observed or not clip_start < clip_end <= observed
                or not 0 <= now - clip_end <= policy["max_completed_clip_age_seconds"]
                or not 0 <= now - latest <= policy["max_completed_clip_age_seconds"]):
            raise ValueError("recording timestamp invalid")
        if type(camera["growth_bytes"]) is not int or camera["growth_bytes"] <= 0 or type(camera["rollovers"]) is not int or camera["rollovers"] < 0:
            raise ValueError("no measured growth")
        frames = camera["decoded_frames"]
        if not isinstance(frames, list) or len(frames) != 3 or any(type(n) is not int or n <= 0 for n in frames) or camera["sample_seconds"] != 2:
            raise ValueError("no decoded video frames")
        duration = camera["duration_seconds"]
        if not numeric(duration) or not 1 <= duration <= 3600 or abs(duration - (clip_end - clip_start)) > .01:
            raise ValueError("invalid recording duration")
        if payload["measurement_version"] == 2:
            first, offsets, warnings = (camera[k] for k in
                ("first_keyframe_seconds", "sample_offsets_seconds", "decode_warning_samples"))
            if (not numeric(first) or not 0 <= first < min(10, duration)
                    or not isinstance(offsets, list) or len(offsets) != 3
                    or any(not numeric(n) for n in offsets)
                    or offsets != [first, duration / 2, max(0, duration - 3)]
                    or type(warnings) is not int or not 0 <= warnings <= 3):
                raise ValueError("invalid bounded playback sample positions")
        import re
        if not isinstance(camera["clip_ref"], str) or not re.fullmatch(r"[a-f0-9]{64}", camera["clip_ref"]):
            raise ValueError("invalid recording reference")
    health, _ = evaluate(payload, policy, dt.datetime.fromtimestamp(now, dt.timezone.utc))
    if health != "healthy":
        raise ValueError("independent evaluation failed")
    return hashlib.sha256(canonical(payload).encode()).hexdigest()


def ingest(envelope, secret, policy, database, now=None):
    now = time.time() if now is None else now
    if not isinstance(envelope, dict) or set(envelope) != {"payload", "signature"} or len(secret) != 32:
        raise ValueError("invalid signed envelope")
    body = canonical(envelope["payload"]).encode()
    signature = hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not isinstance(envelope["signature"], str) or not hmac.compare_digest(signature, envelope["signature"]):
        raise ValueError("authentication failed")
    digest = validate(envelope["payload"], policy, now)
    payload = envelope["payload"]
    fd = os.open(database, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    with sqlite3.connect(database, timeout=2) as db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE IF NOT EXISTS blue_field_current (system_id TEXT PRIMARY KEY, payload_json TEXT, observed_at TEXT, received_at TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS evidence_reports (digest TEXT PRIMARY KEY, observed_at REAL UNIQUE, received_at REAL, payload_json TEXT)")
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute("SELECT max(observed_at) FROM evidence_reports").fetchone()[0]
        observed = parsed(payload["observed_at"]).timestamp()
        if previous is not None and observed <= previous:
            raise ValueError("replayed or out-of-order report")
        db.execute("INSERT INTO evidence_reports VALUES (?,?,?,?)", (digest, observed, now, body.decode()))
        db.execute("INSERT OR REPLACE INTO blue_field_current VALUES (?,?,?,?)", ("sentry-ser5", body.decode(), payload["observed_at"], stamp(now)))
    return {"authenticated": True, "independent_health": "healthy", "digest": digest, "observed_at": payload["observed_at"], "received_at": stamp(now)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("sign", "ingest"))
    parser.add_argument("--secret", type=Path, required=True)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--database", type=Path)
    args = parser.parse_args()
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise ValueError("oversize report")
    value = json.loads(raw)
    secret = args.secret.read_bytes()
    if args.command == "sign":
        if len(secret) != 32:
            raise ValueError("invalid key")
        value = {"payload": value, "signature": hmac.new(secret, canonical(value).encode(), hashlib.sha256).hexdigest()}
    else:
        value = ingest(value, secret, json.loads(args.policy.read_bytes()), args.database)
    print(canonical(value))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(canonical({"error": "evidence_intake_rejected", "type": type(exc).__name__}))
        raise SystemExit(1)
