"""Staged normal Sentry evidence: negative evidence is data, never a green pass.

No live defaults, socket, sender, database creation, or scheduling at import.
The existing HMAC HTTP receiver can preserve this payload unchanged. Its staged
Sentry guard must call assess instead of trusting the legacy healthy verdict.
"""
import datetime as dt
import hashlib
import math
import re

from bridge.vendor.blue_field_evidence import parsed
from .evidence_ingest import ROOT_FIELDS, CAMERA_FIELDS, CAMERA_V2_FIELDS, STORAGE_FIELDS
from .recording_evidence import canonical


def finite(n):
    return type(n) in (int, float) and math.isfinite(n)


def ts(value):
    return parsed(value).timestamp()


def validate(payload, policy, now):
    """Authenticity is handled by the receiver. This validates complete binding.

    Unknown measurements must be explicitly null, not omitted. A valid negative
    report can withdraw confidence; it cannot be used as recording/recovery proof.
    Optional playback may be old: retain its timestamps/warnings as data, and
    enforce its age only when assessing positive recording or recovery proof.
"""
    if policy.get("mode") != "observe" or policy.get("policy_status") != "APPROVED":
        raise ValueError("normal policy not approved")
    if policy.get("observation_window"):
        from .observation_window import check
        check(policy, now=now)
    if policy.get('maintenance_window'):
        from .maintenance import check
        check(policy, now=now)
    if not isinstance(payload, dict) or set(payload) != ROOT_FIELDS | {"cycle_id"}:
        raise ValueError("normal report schema")
    if (payload["measurement_version"] != 3 or type(payload["measurement_version"]) is not int
            or payload["system_id"] != "sentry-ser5"
            or any(payload[k] != policy[k] for k in ("deployment_id", "inventory_version", "cycle_id"))
            or payload["inventory_matched"] is not True or payload["configuration_unchanged"] is not True):
        raise ValueError("normal report binding")
    observed, start, end = (ts(payload[k]) for k in ("observed_at", "measurement_started_at", "measurement_ended_at"))
    if (not 0 <= now - observed <= policy["report_fresh_seconds"] or not start < end <= observed
            or not finite(payload["measurement_seconds"]) or not 10 <= payload["measurement_seconds"] <= 90
            or abs(observed - start - payload["measurement_seconds"]) > 3):
        raise ValueError("normal report timing")
    if (not isinstance(payload["agent"], dict) or set(payload["agent"]) != {"process_alive", "http_ok"}
            or any(type(v) is not bool for v in payload["agent"].values())):
        raise ValueError("normal process schema")
    disk = payload["storage"]
    if (not isinstance(disk, dict) or set(disk) != STORAGE_FIELDS
            or disk["disk_identity_digest"] != policy["disk_identity_digest"]
            or any(type(disk[k]) is not bool for k in ("mount_verified", "baseline_confirmed"))):
        raise ValueError("normal storage binding")
    free, available, total = (disk[k] for k in ("free_percent", "available_bytes", "total_bytes"))
    if (not all(finite(v) for v in (free, available, total)) or not 0 <= available <= total or total <= 0
            or abs(free - 100 * available / total) > .01):
        raise ValueError("normal storage measurements")
    cameras = payload["cameras"]
    if (not isinstance(cameras, list) or len(cameras) != 4
            or any(not isinstance(c, dict) or type(c.get("id")) is not int for c in cameras)
            or sorted(c["id"] for c in cameras) != [1, 2, 3, 4]
            or policy["camera_ids"] != [1, 2, 3, 4]):
        raise ValueError("normal inventory")
    sample_refs = set()
    for c in cameras:
        if set(c) != CAMERA_FIELDS | CAMERA_V2_FIELDS | {"recording_now", "media_sample"}:
            raise ValueError("normal camera schema")
        for k in ("active", "recording_enabled", "recording_fresh", "growing", "playback_verified", "recording_now"):
            if c[k] is not None and type(c[k]) is not bool:
                raise ValueError("normal camera flags")
        for k in ("reason", "growth_reason"):
            if c[k] is not None and (not isinstance(c[k], str) or not re.fullmatch(r"[a-z_]{1,64}", c[k])):
                raise ValueError("normal reason")
        for k in ("growth_started_at", "growth_observed_at", "playback_checked_at", "completed_clip_at",
                  "recording_started_at", "latest_recording_started_at"):
            if c[k] is not None and not 0 <= ts(c[k]) <= observed:
                raise ValueError("normal camera timestamp")
        for k in ("sample_seconds", "duration_seconds", "first_keyframe_seconds"):
            if c[k] is not None and (not finite(c[k]) or c[k] < 0):
                raise ValueError("normal camera number")
        for k in ("decoded_frames", "sample_offsets_seconds"):
            if c[k] is not None and (not isinstance(c[k], list) or len(c[k]) != 3
                                    or any(not finite(n) or n < 0 for n in c[k])):
                raise ValueError("normal camera samples")
        if c["decode_warning_samples"] is not None and (type(c["decode_warning_samples"]) is not int or not 0 <= c["decode_warning_samples"] <= 3):
            raise ValueError("normal warning count")
        if c["clip_ref"] is not None and (not isinstance(c["clip_ref"], str) or not re.fullmatch(r"[a-f0-9]{64}", c["clip_ref"])):
            raise ValueError("normal clip reference")
        if c["growth_bytes"] is not None:
            a, b = ts(c["growth_started_at"]), ts(c["growth_observed_at"])
            if (type(c["growth_bytes"]) is not int or c["growth_bytes"] < 0 or not start <= a < b <= observed
                    or not 10 <= b-a <= 90 or c["growing"] is not (c["growth_bytes"] > 0)
                    or c["growth_reason"] is not None or type(c["rollovers"]) is not int or c["rollovers"] < 0):
                raise ValueError("normal byte measurements")
        elif c["growing"] is not None:
            raise ValueError("missing byte measurement")
        s = c["media_sample"]
        if s is not None:
            fields = {"clip_ref", "recording_started_at", "checked_at", "check_started_at", "sample_offset_seconds",
                      "sample_seconds", "decoded_frames", "warnings", "container", "zero_buffer"}
            if (not isinstance(s, dict) or set(s) != fields or s["container"] != "raw_mkv" or s["zero_buffer"] is not True
                    or not isinstance(s["clip_ref"], str) or not re.fullmatch(r"[a-f0-9]{64}", s["clip_ref"])
                    or type(s["decoded_frames"]) is not int or s["decoded_frames"] <= 0
                    or not finite(s["sample_offset_seconds"]) or not 0 <= s["sample_offset_seconds"] < 10
                    or s["sample_seconds"] != 2):
                raise ValueError("normal media sample")
            if (not start <= ts(s["check_started_at"]) <= ts(s["checked_at"]) <= observed
                    or not 0 <= ts(s["recording_started_at"]) <= observed
                    or ts(s["recording_started_at"]) + s["sample_offset_seconds"] + 2 > ts(s["checked_at"])):
                raise ValueError("normal media timing")
            w = s["warnings"]
            if (not isinstance(w, dict) or set(w) != {"timestamp", "truncated_container", "corrupt_video", "missing_parameter_set", "other"}
                    or any(type(n) is not int or not 0 <= n <= 10000 for n in w.values())
                    or any(w[k] for k in w if k != "timestamp")):
                raise ValueError("unsafe media diagnostics")
            if s["clip_ref"] in sample_refs:
                raise ValueError("recording sample reused across cameras")
            sample_refs.add(s["clip_ref"])
    return hashlib.sha256(canonical(payload).encode()).hexdigest()


def assess(payload, policy, now):
    """No cached PASS: callers must reevaluate on every sweep, even without input."""
    unknown = {i: "unknown" for i in range(1, 5)}
    try:
        validate(payload, policy, now)
        if (payload["agent"] != {"process_alive": True, "http_ok": True}
                or not all(payload["storage"][k] is True for k in ("mount_verified", "baseline_confirmed"))
                or payload["storage"]["free_percent"] < 10):
            return unknown
        result = {}
        for c in payload["cameras"]:
            state = "unknown"
            if c["active"] is True and c["recording_enabled"] is True:
                if c["growth_bytes"] == 0 and c["recording_now"] is False:
                    if ts(c["growth_observed_at"])-ts(c["growth_started_at"]) >= 30:
                        state = "stopped"
                elif (c["growth_bytes"] and c["media_sample"] is not None and c["recording_now"] is True
                      and 0 <= now-ts(c["media_sample"]["recording_started_at"]) <= policy["media_age_seconds"]):
                    state = "recording"
            result[c["id"]] = state
        return result
    except (ValueError, TypeError, KeyError, OverflowError):
        return unknown


def recovered(payload, policy, boundary, now):
    """Conservative: all four need a newly started raw segment after receipt.

Wait for normal rollover; never force finalization or stretch the incident deadline.
The 2s guard covers the approved maximum inter-host clock uncertainty. An old
playable clip plus positive byte growth is expressly insufficient.
"""
    if not finite(boundary) or any(v != "recording" for v in assess(payload, policy, now).values()):
        return False
    return all(ts(c["growth_started_at"]) > boundary + 2
               and ts(c["media_sample"]["recording_started_at"]) > boundary + 2
               for c in payload["cameras"])


def continuity(history, policy, boundary, now):
    """Other cameras must keep passing measured windows throughout the pilot.

This establishes sampled continuity, not an assertion that every frame is clean.
No missing interval longer than the report freshness budget may be hidden.
"""
    try:
        reports = sorted(history, key=lambda p: ts(p["observed_at"]))
        relevant = [p for p in reports if ts(p["observed_at"]) >= boundary-policy["report_fresh_seconds"]]
        if (not relevant or ts(relevant[0]["observed_at"]) > boundary
                or now-ts(relevant[-1]["observed_at"]) > policy["report_fresh_seconds"]):
            return False
        previous = None
        for p in relevant:
            at = ts(p["observed_at"])
            if at > now or (previous is not None and not 0 < at-previous <= policy["report_fresh_seconds"]):
                return False
            # Historical reports are evaluated at arrival-time observation, not now.
            states = assess(p, policy, at)
            if any(states[i] != "recording" for i in [2, 3, 4]):
                return False
            previous = at
        return True
    except (ValueError, KeyError, TypeError):
        return False


def recording_checks(conn, cycle, payload, policy, now):
    """Staged SETUP projection: only four growth rows; human/live checks untouched."""
    if cycle != policy["cycle_id"]:
        raise ValueError("setup cycle mismatch")
    states = assess(payload, policy, now)
    for camera, state in states.items():
        status = "PASS" if state == "recording" else "FAIL" if state == "stopped" else "PENDING"
        conn.execute("UPDATE blue_readiness_checks SET status=?,source='recording_evidence',updated_by='auto:sentry-ser5',updated_at=? "
                     "WHERE cycle_id=? AND system_name='sentry-ser5' AND check_key=?",
                     (status, dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat(),
                      cycle, f"recording_{camera}_growing"))
    return states
