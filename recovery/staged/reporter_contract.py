"""Uninstalled, transport-free adapter for independently measured recording evidence.

The real collector, approved camera mapping, and authenticated sender are still
operator integration gates. This module never examines footage or derives truth
from service status. Unknown measurements stay unknown and fail strict verification.
"""
from bridge.vendor.blue_field_evidence import camera_mapping, number, parsed


def report(policy, measurements):
    if (policy.get("policy_status") != "APPROVED" or policy.get("system_id") != "sentry-ser5"
            or not policy.get("deployment_id") or not policy.get("inventory_version")):
        raise ValueError("approved deployment and inventory required")
    mapping = camera_mapping(policy)
    observed = measurements["observed_at"]
    parsed(observed)

    def flags(source, names):
        values = {key: source.get(key) for key in names}
        if any(v is not None and type(v) is not bool for v in values.values()):
            raise ValueError("measurement flags must be booleans or unknown")
        return values

    agent = flags(measurements.get("agent", {}), ("process_alive", "http_ok"))
    source_storage = measurements.get("storage", {})
    storage = flags(source_storage, ("mount_verified", "baseline_confirmed"))
    free = source_storage.get("free_percent")
    if free is not None and (not number(free) or not 0 <= free <= 100):
        raise ValueError("invalid free-space measurement")
    storage["free_percent"] = free
    cameras = measurements.get("cameras", [])
    if not isinstance(cameras, list) or any(not isinstance(c, dict) or type(c.get("id")) is not int for c in cameras):
        raise ValueError("invalid camera measurements")
    by_id = {c["id"]: c for c in cameras}
    if len(by_id) != len(cameras) or set(by_id) - set(mapping.values()):
        raise ValueError("unapproved or duplicate camera measurement")
    output = []
    for _, agent_id in sorted(mapping.items()):
        source = by_id.get(agent_id, {})
        camera = {"id": agent_id, **flags(source, ("active", "recording_enabled", "recording_fresh", "growing", "playback_verified"))}
        for key in ("growth_observed_at", "playback_checked_at", "completed_clip_at"):
            value = source.get(key)
            if value is not None:
                if parsed(value) > parsed(observed):
                    raise ValueError("measurement after report timestamp")
            camera[key] = value
        # Never replace missing growth/playback evidence with current process state.
        if camera["growth_observed_at"] is None:
            camera["growing"] = None
        if camera["playback_checked_at"] is None or camera["completed_clip_at"] is None:
            camera["playback_verified"] = None
        output.append(camera)
    return {"system_id": "sentry-ser5", "deployment_id": policy["deployment_id"],
            "inventory_version": policy["inventory_version"], "observed_at": observed,
            "agent": agent, "storage": storage, "cameras": output}
