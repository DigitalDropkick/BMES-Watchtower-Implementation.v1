"""PROPOSED Sentry-only collector entrypoint; inert unless explicitly approved.

Run under the recorder account in the proposed 90s/512M/40% CPU read-only unit.
Only stdout measurements leave this process. Transport is a separate component.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time
import subprocess
import urllib.request

from .active_video import sample
from .evidence_ingest import CAMERA_FIELDS, CAMERA_V2_FIELDS
from .recording_evidence import canonical, collect, inventory, read_index, stamp


def static_inventory(cameras):
    # Manual run state may change during the approved fault; identity may not.
    return [{k: v for k, v in c.items() if k != "recording_enabled"} for c in cameras]


def recording_status():
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    op = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
    with op.open("http://127.0.0.1:8090/command/getObjects", timeout=3) as response:
        raw = response.read(262145)
    if len(raw) > 262144:
        raise ValueError("oversize recorder status")
    value = json.loads(raw)
    # Names, URLs, credentials and microphone entries never leave Sentry.
    return {c["id"]: c.get("data", {}).get("recording") for c in value["objectList"] if c["typeID"] == 2}


def measure(root, policy):
    if policy.get("mode") != "observe" or policy.get("policy_status") != "APPROVED":
        return {"disabled": True}
    if (root / "DISABLED").exists() or Path(policy["disable_file"]).exists():
        return {"disabled": True}
    cameras, port = inventory(root)
    static = hashlib.sha256(canonical(static_inventory(cameras)).encode()).hexdigest()
    if port != 8090 or static != policy["static_inventory_digest"]:
        raise ValueError("recording inventory changed")
    obj = json.loads((root / "Media/XML/objects.json").read_bytes())
    if any(c["recorder"].get("buffer") != 0 for c in obj["cameras"]):
        raise ValueError("prebuffer timing not approved")
    # The legacy collector's manual-state field must remain internally stable
    # during each observation, but is not a permanent inventory identity.
    legacy_policy = {**policy, "inventory_digest": hashlib.sha256(canonical(cameras).encode()).hexdigest()}
    began = time.monotonic()
    # Include headroom for per-camera index reads; a requested 30s global sleep
    # produced slightly under 30s for individual measured windows on the host.
    payload = collect(root, legacy_policy, interval=35)
    status = recording_status()
    for c, row in zip(cameras, payload["cameras"]):
        for field in CAMERA_FIELDS | CAMERA_V2_FIELDS:
            row.setdefault(field, None)
        row["recording_enabled"] = c["record_mode"] != 3
        row["recording_now"] = status.get(c["id"])
        row["media_sample"] = None
        try:
            clips = read_index(root, c)
            newest = max(clips.values(), key=lambda v: v["created"])
            row["media_sample"] = sample(newest)
        except (OSError, ValueError, KeyError, TimeoutError, subprocess.SubprocessError):
            pass
    after, _ = inventory(root)
    after_objects = json.loads((root / "Media/XML/objects.json").read_bytes())
    if (static_inventory(after) != static_inventory(cameras)
            or any(c["recorder"].get("buffer") != 0 for c in after_objects["cameras"])):
        payload["configuration_unchanged"] = False
    elapsed = time.monotonic() - began
    if elapsed > 90:
        raise ValueError("collector resource window exceeded")
    payload.update(measurement_version=3, cycle_id=policy["cycle_id"], observed_at=stamp(),
                   measurement_ended_at=stamp(), measurement_seconds=elapsed)
    # End timestamp must precede observed timestamp, including sub-second ordering.
    payload["observed_at"] = stamp()
    return payload


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--policy", type=Path, required=True)
    p.add_argument("--root", type=Path, default=Path("/home/bmess-ii/agentdvr"))
    args = p.parse_args()
    try:
        print(canonical(measure(args.root, json.loads(args.policy.read_bytes()))))
    except Exception:
        print('{"error":"recording_measurement_unavailable"}')
        raise SystemExit(1)


if __name__ == "__main__":
    main()
