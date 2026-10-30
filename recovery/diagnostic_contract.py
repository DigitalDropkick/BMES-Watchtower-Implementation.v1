"""Small credential-free wire contract. Agent prose never enters the ledger."""
import json
import math
import re
import uuid


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def identity(job):
    return {"job": job["id"], "incident": job["incident"], "run_id": job["run_id"],
            "session_key": job["session_key"]}


def validate_job(job, config, now):
    for field in ("id", "incident", "token", "run_id"):
        if str(uuid.UUID(job[field])) != job[field]:
            raise ValueError("invalid identity")
    connection = job["kind"] == "connection_test"
    if connection and config.get("connection_test_approved") is not True:
        raise ValueError("connection test not approved")
    if config.get("connection_test_only") is True and not connection:
        raise ValueError("connection-only relay")
    if (job["run_id"] != job["id"] or job["kind"] not in {"diagnose", "connection_test"}
            or job["action"] != ("connection_test" if connection else "investigate")):
        raise ValueError("invalid diagnostic job")
    session_key = config.get("session_key") or "agent:" + config["agent_id"] + ":bmes-recovery-diagnostics"
    if session_key not in {"agent:" + config["agent_id"] + suffix for suffix in
                           (":bmes-recovery-diagnostics", ":subagent:bmes-recovery-diagnostics")}:
        raise ValueError("unapproved session key")
    if (config.get('system') not in {'sentry-ser5', 'argus-ser5'}
            or job["system"] != config['system'] or job["deployment"] != config["deployment"]
            or job["policy"] != config["controller_policy"] or not config["controller_policy"]
            or job["session_key"] != session_key):
        raise ValueError("scope mismatch")
    for key in ("expires", "deadline", "started"):
        if not finite(job[key]):
            raise ValueError("invalid time")
    if not job["started"] <= now < min(job["expires"], job["deadline"]) <= now + 90:
        raise ValueError("expired or unbounded job")
    if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", job["component"]) or not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", job["fault"]):
        raise ValueError("invalid fault")
    validate_snapshot(job["snapshot"], connection_test=connection)


def validate_snapshot(snapshot, connection_test=False):
    required = {"ref", "digest", "observed_at", "health", "camera_count"}
    if set(snapshot) not in (required, required | {"checks"}):
        raise ValueError("invalid evidence summary")
    if snapshot["ref"] != ("connection_test" if connection_test else "receiver") or not re.fullmatch(r"[a-f0-9]{64}", snapshot["digest"]):
        raise ValueError("invalid evidence reference")
    if snapshot["health"] not in {"healthy", "unhealthy", "unknown", "missing"}:
        raise ValueError("invalid health")
    if not finite(snapshot["observed_at"]) or snapshot["observed_at"] < 0:
        raise ValueError("invalid observation")
    if type(snapshot["camera_count"]) is not int or not 0 <= snapshot["camera_count"] <= 128:
        raise ValueError("invalid camera count")
    if connection_test and (set(snapshot) != required or snapshot["health"] != "unknown" or snapshot["camera_count"] != 0):
        raise ValueError("connection test cannot claim recording evidence")
    if "checks" in snapshot:
        checks = snapshot["checks"]
        if set(checks) != {"agent", "storage", "cameras"}:
            raise ValueError("invalid evidence checks")
        if set(checks["agent"]) != {"process_alive", "http_ok"} or set(checks["storage"]) != {"mount_verified", "baseline_confirmed", "free_percent"}:
            raise ValueError("invalid system checks")
        flags = list(checks["agent"].values()) + [checks["storage"][k] for k in ("mount_verified", "baseline_confirmed")]
        free = checks["storage"]["free_percent"]
        if free is not None and (not finite(free) or not 0 <= free <= 100):
            raise ValueError("invalid free space")
        cameras = checks["cameras"]
        if not isinstance(cameras, list) or len(cameras) > 16:
            raise ValueError("invalid camera summary")
        slots = set()
        fields = {"active", "recording_enabled", "recording_fresh", "growing", "playback_verified"}
        for camera in cameras:
            if set(camera) != fields | {"slot"} or type(camera["slot"]) is not int or not 1 <= camera["slot"] <= 16 or camera["slot"] in slots:
                raise ValueError("invalid camera summary")
            slots.add(camera["slot"])
            flags.extend(camera[k] for k in fields)
        if any(value is not None and type(value) is not bool for value in flags):
            raise ValueError("nonboolean measurement")


def validate_receipt(job, receipt):
    if receipt != {"type": "accepted", **identity(job)}:
        raise ValueError("unmatched acceptance")


def validate_result(job, result):
    if not isinstance(result, dict) or set(result) != {"schema", "classification", "proposed_action", "evidence", *identity(job)}:
        raise ValueError("unexpected result fields")
    if type(result["schema"]) is not int or result["schema"] != 1:
        raise ValueError("unsupported schema")
    if any(result[k] != v for k, v in identity(job).items()):
        raise ValueError("unmatched result")
    classifications = ({"connection_test"} if job.get("kind") == "connection_test" else
                       {"recording_fault", "evidence_gap", "no_fault_observed", "inconclusive"})
    if result["classification"] not in classifications:
        raise ValueError("invalid classification")
    # Argus currently has a diagnostic-only scope. Sentry's fixed repair names
    # do not describe its recorder inventory or confer repair authority there.
    permitted = ({None} if job.get('system') == 'argus-ser5' else
                 {None, "start_camera1_recording"} if job.get('fault') == 'manual_recording_stopped' else
                 {None, "restart_recorder", "start_camera1_recording"})
    if result["proposed_action"] not in permitted:
        raise ValueError("invalid proposed action")
    if job.get("kind") == "connection_test" and result["proposed_action"] is not None:
        raise ValueError("connection test cannot propose repairs")
    evidence = result["evidence"]
    expected = {key: job["snapshot"][key] for key in ("ref", "digest", "observed_at")}
    if not isinstance(evidence, list) or evidence != [expected]:
        raise ValueError("unbound evidence citation")


def prompt(job):
    example = {"schema": 1, **identity(job), "classification": "inconclusive",
               "proposed_action": None,
               "evidence": [{key: job["snapshot"][key] for key in ("ref", "digest", "observed_at")}]}
    if job.get("kind") == "connection_test":
        example["classification"] = "connection_test"
        return ("CONNECTION TEST ONLY. This is synthetic, nonsecret test data; no production "
                "incident or recording is represented. Do not inspect the host, call tools, "
                "send messages, propose repairs, or assert recording health or recovery. "
                "Return exactly this JSON object, preserving every identifier and evidence "
                "reference. No prose or extra fields.\n" + canonical(example))
    advice = ("This Argus scope permits diagnosis only. proposed_action must be null; no repair action is approved. "
              if job['system'] == 'argus-ser5' else
              "You may propose start_camera1_recording or null only. " if job.get('fault') == 'manual_recording_stopped'
              else "You may propose restart_recorder or start_camera1_recording only as advice for deterministic policy review. ")
    label = {'sentry-ser5': 'Sentry', 'argus-ser5': 'Argus'}[job['system']]
    return (f"Investigate this {label} recording incident using only the supplied receiver summary. "
            "Do not modify anything, send messages, request more permissions, or run staff commands. "
            "The caller enforces a snapshot-only turn. Missing evidence is not a recording failure. "
            + advice +
            "You cannot verify recovery. Return exactly one JSON object matching this example, "
            "with classification recording_fault, evidence_gap, no_fault_observed, or inconclusive. "
            "No prose, shell commands, extra fields, or paths.\n"
            + canonical({"incident": identity(job), "component": job["component"], "fault": job["fault"],
                         "deadline": job["deadline"], "evidence": job["snapshot"], "result_schema": example}))
