"""Sentry-only integration hooks for a separately approved Watchtower rollout.

Existing systems and employee live-view/hardware/Telegram checks are untouched.
This module is source-only; the current production services do not import it.
"""
import datetime as dt
import json
import time

from recovery.normal_evidence import assess, recording_checks, ts, validate


def received_at():
    """Keep real receiver precision; never round/clamp to a sender's timestamp."""
    return dt.datetime.fromtimestamp(time.time(), dt.timezone.utc).isoformat(timespec="microseconds")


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


def reject_regression(conn, payload, policy=None):
    """Call inside BEGIN IMMEDIATE before receiver inserts history/current rows."""
    if policy and policy.get('normal_recording', {}).get('observation_window'):
        from recovery.observation_window import check
        check(policy['normal_recording'], conn=conn)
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


def routing_context(event, policy):
    """Validate the actual group, complete member set and deployment binding."""
    p = policy["normal_recording"]
    window = p["owner_only_window"]
    if (p.get("mode") != "observe" or p["policy_status"] != "APPROVED"
            or window["approved"] is not True or event["group_name"] != "blue_moon_portable"
            or not 0 < ts(window["expires_at"])-ts(window["starts_at"]) <= 3600):
        raise ValueError("routing window not approved")
    ctx = json.loads(event["context_json"])
    systems, fields = (ctx["operational_state"][k] for k in ("systems", "field_states"))
    network = {v["name"]: v["state"] for v in ctx["members"]}
    expected = set(window["expected_systems"])
    if ("sentry-ser5" not in expected or set(systems) != expected or set(fields) != expected
            or set(network) != expected or len(network) != len(ctx["members"])
            or systems["sentry-ser5"]["state"] != "DEPLOYED"
            or systems["sentry-ser5"]["changed_at"] != window["deployment_state_changed_at"]):
        raise ValueError("routing deployment context changed")
    faults = []
    for name, state in systems.items():
        if state["state"] == "DEPLOYED":
            if network[name] != "healthy":
                raise ValueError("network incident is not a recording pilot")
            if fields[name]["field_state"] != "healthy":
                faults.append(name)
    return window, faults


def owner_only_event(event, policy):
    """Only the approved Sentry degradation, with no network/mixed cause."""
    try:
        window, faults = routing_context(event, policy)
        return (ts(window["starts_at"]) <= ts(event["observed_at"]) < ts(window["expires_at"])
                and event["new_state"] in {"deployment_application_degraded", "deployment_observability_degraded"}
                and faults == ["sentry-ser5"])
    except (KeyError, ValueError, TypeError, IndexError):
        return False


def owner_only_route(conn, event, policy):
    """Pair a healthy transition with its complete preceding pilot-only chain.

    Uses durable topology/delivery history, including after restart/window expiry.
    Missing history or a mixed/prior staff incident preserves ordinary staff delivery.
    This does not touch the existing owner outbox or invent a recovery message.
    """
    if owner_only_event(event, policy):
        return True
    try:
        if event["new_state"] != "healthy":
            return False
        _, faults = routing_context(event, policy)
        if faults:
            return False
        baseline = conn.execute("SELECT id,observed_at FROM topology_group_events WHERE group_name=? "
                                "AND new_state='healthy' AND id<? ORDER BY id DESC LIMIT 1",
                                (event["group_name"], event["id"])).fetchone()
        if not baseline:
            return False
        chain = conn.execute("SELECT * FROM topology_group_events WHERE group_name=? AND id>? AND id<? "
                             "ORDER BY id LIMIT 129", (event["group_name"], baseline["id"], event["id"])).fetchall()
        if not 1 <= len(chain) <= 128:
            return False
        previous_state, previous_time = "healthy", ts(baseline["observed_at"])
        for prior in chain:
            if (prior["old_state"] != previous_state or ts(prior["observed_at"]) < previous_time
                    or not owner_only_event(prior, policy)):
                return False
            previous_state, previous_time = prior["new_state"], ts(prior["observed_at"])
        if event["old_state"] != previous_state or ts(event["observed_at"]) < previous_time:
            return False
        # A staff recipient who already received a fault must still receive its
        # legitimate recovery, even if it preceded installation of this filter.
        sent = conn.execute("SELECT 1 FROM blue_alert_deliveries d JOIN topology_group_events e ON e.id=d.event_id "
                            "WHERE e.group_name=? AND e.id>? AND e.id<? AND d.sent_at IS NOT NULL LIMIT 1",
                            (event["group_name"], baseline["id"], event["id"])).fetchone()
        return not sent
    except (KeyError, ValueError, TypeError, IndexError):
        return False
