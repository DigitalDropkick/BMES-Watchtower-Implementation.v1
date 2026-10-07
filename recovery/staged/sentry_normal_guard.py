"""Sentry-only integration hooks for a separately approved Watchtower rollout.

Existing systems and employee live-view/hardware/Telegram checks are untouched.
This module is source-only; the current production services do not import it.
"""
import json
import time

from recovery.normal_evidence import assess, recording_checks, ts, validate


def enabled(system, policy):
    return system == "sentry-ser5" and policy.get("normal_recording", {}).get("mode") == "observe"


def configured(system, policy):
    return system == "sentry-ser5" and policy.get("normal_recording", {}).get("measurement_version") == 3


def receiver_check(payload, policy, now=None):
    p = policy.get("normal_recording", {})
    if not enabled(payload.get("system_id"), policy) or p.get("policy_status") != "APPROVED":
        raise ValueError("normal evidence disabled")
    now = time.time() if now is None else now
    validate(payload, p, now)
    states = assess(payload, p, now)
    return ("healthy", []) if all(v == "recording" for v in states.values()) else ("degraded", ["recording evidence incomplete or stopped"])


def reject_regression(conn, payload):
    """Call inside BEGIN IMMEDIATE before receiver inserts history/current rows."""
    row = conn.execute("SELECT observed_at FROM blue_field_reports WHERE system_id='sentry-ser5' ORDER BY id DESC LIMIT 1").fetchone()
    if row and ts(payload["observed_at"]) <= ts(row[0]):
        raise ValueError("replayed or out-of-order Sentry report")


def guard(conn, system, policy, operational, now=None):
    now = time.time() if now is None else now
    p = policy["normal_recording"]
    row = conn.execute("SELECT payload_json FROM blue_field_current WHERE system_id=?", (system,)).fetchone()
    try:
        payload = json.loads(row[0]) if row else None
    except (ValueError, TypeError):
        payload = None
    if not enabled(system, policy):
        payload = None
    states = assess(payload, p, now)
    latest = conn.execute("SELECT cycle_id FROM blue_setup_cycles WHERE system_name=? ORDER BY id DESC LIMIT 1", (system,)).fetchone()
    if not latest or latest[0] != p["cycle_id"]:
        states = {i: "unknown" for i in range(1, 5)}
        payload = None
    cycle = conn.execute("SELECT cycle_id FROM blue_setup_cycles WHERE system_name=? AND completed_at IS NULL ORDER BY id DESC LIMIT 1", (system,)).fetchone()
    if operational == "SETUP" and cycle:
        recording_checks(conn, cycle[0], payload, {**p, "cycle_id": cycle[0]}, now)
        conn.commit()
    state = "healthy" if all(v == "recording" for v in states.values()) else "field_degraded"
    if operational in {"TRANSIT", "TEARDOWN"}:
        state = "expected_inactive"
    return state, None, "Sentry recording evidence: " + state, {"system_id": system, "recording_states": states,
            "report_status": "healthy" if state == "healthy" else "degraded"}, []


def owner_only_event(event, policy):
    """Proposed staff-routing exception for a solely Sentry application event.

Never suppress network incidents, another system's incident, or mixed causes.
The event's own timestamp binds the exception, including delayed delivery after
the window. Existing owner delivery and the new durable owner outbox continue.
"""
    try:
        p = policy["normal_recording"]
        window = p["owner_only_window"]
        if (p["policy_status"] != "APPROVED" or window["approved"] is not True
                or not 0 < ts(window["expires_at"])-ts(window["starts_at"]) <= 3600
                or not ts(window["starts_at"]) <= ts(event["observed_at"]) < ts(window["expires_at"])
                or event["new_state"] not in {"deployment_application_degraded", "deployment_observability_degraded"}):
            return False
        ctx = json.loads(event["context_json"])
        ops = ctx["operational_state"]
        systems, fields = ops["systems"], ops["field_states"]
        network = {v["name"]: v["state"] for v in ctx["members"]}
        if systems["sentry-ser5"]["state"] != "DEPLOYED" or network["sentry-ser5"] != "healthy":
            return False
        faults = []
        for name, state in systems.items():
            if state["state"] == "DEPLOYED":
                if network[name] != "healthy":
                    return False
                if fields[name]["field_state"] != "healthy":
                    faults.append(name)
        return faults == ["sentry-ser5"]
    except (KeyError, ValueError, TypeError):
        return False
