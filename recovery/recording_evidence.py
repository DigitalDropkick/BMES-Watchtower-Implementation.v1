"""Sentry-local, bounded read-only recording measurements; never emits media paths.

Agent DVR JSON supplies camera/directory associations and its read-only recording
index supplies capture timestamps. Useful work requires stat byte deltas AND video
frames decoded from a closed, stable indexed recording. No camera API actions.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import time
import urllib.request


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def stamp(value=None):
    return dt.datetime.fromtimestamp(time.time() if value is None else value, dt.timezone.utc).isoformat()


def timestamp(ticks):
    if type(ticks) is not int or ticks <= 621355968000000000:
        raise ValueError("invalid recording timestamp")
    return (ticks - 621355968000000000) / 10000000


def under(root, part):
    path = root / part
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("unsafe recording path")
    return path


def inventory(root):
    objects = json.loads((root / "Media/XML/objects.json").read_bytes())
    config = json.loads((root / "Media/XML/config.json").read_bytes())
    cameras = []
    for c in objects["cameras"]:
        if type(c["id"]) is not int or c["id"] < 1 or not re.fullmatch(r"[A-Za-z0-9_-]+", c["directory"]):
            raise ValueError("invalid camera association")
        media = next(m for m in config["MediaDirectories"] if m["ID"] == c["settings"]["directoryIndex"])
        base = Path(media["Entry"])
        base = base if base.is_absolute() else root / base
        cameras.append({"id": c["id"], "directory": c["directory"], "media": str(base.resolve()),
                        "media_id": media["ID"], "active": c["settings"]["active"],
                        "recording_enabled": c["recorder"]["recording"],
                        "segment_seconds": c["recorder"]["maxrecordtime"],
                        "record_mode": c["detector"]["recordmode"], "schedule_enabled": c["settings"]["schedule"]})
    if not cameras or len(cameras) > 64 or len({c["id"] for c in cameras}) != len(cameras):
        raise ValueError("invalid camera inventory")
    return sorted(cameras, key=lambda c: c["id"]), config["ServerPort"]


def disk(path):
    result = subprocess.run(["/usr/bin/findmnt", "-J", "-T", str(path), "-o", "TARGET,SOURCE,FSTYPE,UUID,MAJ:MIN"],
                            capture_output=True, text=True, timeout=5, check=True)
    mount = json.loads(result.stdout)["filesystems"][0]
    if not mount.get("uuid"):
        raise ValueError("disk identity unavailable")
    fs = os.statvfs(path)
    return {"identity": {k: mount[k] for k in ("target", "source", "fstype", "uuid", "maj:min")},
            "available_bytes": fs.f_bavail * fs.f_frsize, "total_bytes": fs.f_blocks * fs.f_frsize,
            "free_percent": 100 * fs.f_bavail / fs.f_blocks}


def read_index(root, camera):
    db = sqlite3.connect((root / "Media/XML/fileDB.db3").resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA query_only=ON")
        rows = db.execute("SELECT ID,Filename,CreatedDateTicksUTC,DurationSeconds,SizeBytes FROM AgentFile "
                          "WHERE ObjectTypeId=2 AND ObjectId=? AND Archived=0 AND IsTimelapse=0 "
                          "ORDER BY CreatedDateTicksUTC DESC LIMIT 12", (camera["id"],)).fetchall()
        base = under(Path(camera["media"]) / "video", camera["directory"])
        found = {}
        for row in rows:
            if Path(row["Filename"]).name != row["Filename"] or Path(row["Filename"]).suffix.lower() not in {".mkv", ".mp4"}:
                raise ValueError("unsupported recording index path")
            path = under(base, row["Filename"])
            try:
                info = path.stat()
            except FileNotFoundError:
                continue  # Index may retain pruned recordings; no existence proof fabricated.
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("recording is not a regular file")
            found[row["ID"]] = {"path": path, "size": info.st_size, "inode": (info.st_dev, info.st_ino),
                                "mtime_ns": info.st_mtime_ns, "created": timestamp(row["CreatedDateTicksUTC"]),
                                "duration": row["DurationSeconds"], "indexed_bytes": row["SizeBytes"]}
        return found
    finally:
        db.close()


def growth(before, after, start, end):
    """Sum positive deltas across rollover without treating deletion/replacement as growth."""
    added = 0
    rollover = 0
    for key, current in after.items():
        prior = before.get(key)
        if prior:
            if prior["inode"] != current["inode"] or current["size"] < prior["size"]:
                return None, rollover, "file_replaced_or_truncated"
            added += current["size"] - prior["size"]
        elif start <= current["created"] <= end:
            added += current["size"]
            rollover += 1
        else:
            return None, rollover, "unmeasured_new_index_entry"
    if any(before[k].get("indexed_bytes", 0) != before[k]["size"] or before[k]["size"] <= 0
           for k in set(before) - set(after)):
        # Missing a prior active/final byte count prevents a complete interval claim.
        return None, rollover, "file_disappeared_during_measurement"
    return added, rollover, None


def recorder_writers(pid):
    writers = set()
    for fd in Path(f"/proc/{pid}/fd").iterdir():
        try:
            info = Path(f"/proc/{pid}/fdinfo/{fd.name}").read_text()
            flags = int(re.search(r"^flags:\s+(\d+)$", info, re.M)[1], 8)
            if flags & os.O_ACCMODE in (os.O_WRONLY, os.O_RDWR):
                st = fd.stat()
                writers.add((st.st_dev, st.st_ino))
        except FileNotFoundError:
            continue
    return writers


def decode(clip, pid):
    """Decode bounded opening-keyframe/middle/end samples; report the opening delay."""
    path = clip["path"]
    if clip["indexed_bytes"] <= 0 or clip["indexed_bytes"] != clip["size"] or clip["duration"] <= 0:
        return {"playback_verified": None, "reason": "recording_not_finalized"}
    if clip["inode"] in recorder_writers(pid):
        return {"playback_verified": None, "reason": "recording_still_open"}
    probe = subprocess.run(["/usr/bin/ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_entries",
                            "format=start_time,duration", "-of", "json", str(path)], capture_output=True, text=True, timeout=8)
    if probe.returncode:
        return {"playback_verified": False, "reason": "probe_failed"}
    metadata = json.loads(probe.stdout)["format"]
    duration = float(metadata["duration"])
    if "start_time" not in metadata:
        return {"playback_verified": None, "reason": "recording_time_origin_unverified"}
    start_time = float(metadata["start_time"])
    if not 1 <= duration <= 3600 or abs(duration - clip["duration"]) > 10:
        return {"playback_verified": None, "reason": "recording_duration_inconsistent"}
    packets = subprocess.run(["/usr/bin/ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
                              "-select_streams", "v:0", "-read_intervals", "%+10", "-show_packets",
                              "-show_entries", "packet=pts_time,flags", "-of", "json", str(path)],
                             capture_output=True, text=True, timeout=8)
    if packets.returncode or len(packets.stdout) > 131072:
        return {"playback_verified": None, "reason": "opening_keyframe_unverified"}
    first = next((float(p["pts_time"]) - start_time for p in json.loads(packets.stdout).get("packets", [])
                  if "K" in p.get("flags", "")), None)
    if first is None or not math.isfinite(first) or not 0 <= first < min(10, duration):
        return {"playback_verified": None, "reason": "opening_keyframe_unverified"}
    offsets = [first, duration / 2, max(0, duration - 3)]
    frames, warning_samples = [], 0
    for offset in offsets:
        cmd = ["/usr/bin/nice", "-n", "10", "/usr/bin/ffmpeg", "-nostdin", "-hide_banner", "-v", "error", "-xerror",
               "-protocol_whitelist", "file,pipe", "-threads", "1", "-ss", str(offset), "-i", str(path),
               "-t", "2", "-map", "0:v:0", "-an", "-sn", "-dn", "-threads", "1", "-filter_threads", "1",
               "-progress", "pipe:1", "-nostats", "-f", "null", "-"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
        count = max([int(n) for n in re.findall(r"^frame=(\d+)$", proc.stdout, re.M)] or [0])
        if proc.returncode or count < 1:
            return {"playback_verified": False, "reason": "video_decode_failed"}
        frames.append(count)
        warning_samples += bool(proc.stderr.strip())
    end = path.stat()
    if ((end.st_dev, end.st_ino) != clip["inode"] or end.st_size != clip["size"]
            or end.st_mtime_ns != clip["mtime_ns"] or clip["inode"] in recorder_writers(pid)):
        return {"playback_verified": None, "reason": "recording_changed_during_decode"}
    return {"playback_verified": True, "reason": None, "decoded_frames": frames, "sample_seconds": 2,
            "first_keyframe_seconds": first, "sample_offsets_seconds": offsets,
            "decode_warning_samples": warning_samples,
            "duration_seconds": duration, "recording_started_at": stamp(clip["created"]),
            "completed_clip_at": stamp(clip["created"] + duration), "playback_checked_at": stamp(),
            "clip_ref": hashlib.sha256((str(path) + str(clip["created"])).encode()).hexdigest()}


def collect(root, policy, interval=20):
    if not 10 <= interval <= 60:
        raise ValueError("bounded measurement interval required")
    cameras, port = inventory(root)
    mapping_digest = hashlib.sha256(canonical(cameras).encode()).hexdigest()
    pid = int(subprocess.check_output(["systemctl", "show", "agentdvr.service", "--property=MainPID", "--value"], text=True))
    if pid <= 0:
        raise ValueError("recorder process unavailable")
    disks = {c["media"]: disk(c["media"]) for c in cameras}
    bound = policy.get("inventory_digest") == mapping_digest and policy.get("camera_ids") == [c["id"] for c in cameras]
    mounts_match = all(policy.get("disks", {}).get(path) == d["identity"] for path, d in disks.items())
    began, monotonic = time.time(), time.monotonic()
    snapshots, results = {}, []
    for camera in cameras:
        row = {"id": camera["id"], "active": camera["active"], "recording_enabled": camera["recording_enabled"],
               "recording_fresh": None, "growing": None, "playback_verified": None,
               "growth_observed_at": None, "playback_checked_at": None, "completed_clip_at": None}
        try:
            snapshots[camera["id"]] = read_index(root, camera)
            row["growth_started_at"] = stamp()
        except (OSError, ValueError, KeyError, sqlite3.Error):
            row["reason"] = "measurement_unavailable"
        results.append(row)
    for camera, row in zip(cameras, results):
        try:
            completed = [clip for clip in snapshots.get(camera["id"], {}).values() if clip["indexed_bytes"] > 0]
            if completed:
                clip = max(completed, key=lambda c: c["created"])
                row.update(decode(clip, pid))
            else:
                row["reason"] = "no_completed_recording"
        except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError):
            row["reason"] = "measurement_unavailable"
    remaining = interval - (time.monotonic() - monotonic)
    if remaining > 0:
        time.sleep(remaining)
    ended = time.time()
    for camera, row in zip(cameras, results):
        try:
            after = read_index(root, camera)
            if camera["id"] not in snapshots or not after:
                raise ValueError("missing recording")
            sampled = time.time()
            start = dt.datetime.fromisoformat(row["growth_started_at"]).timestamp()
            size, rolled, error = growth(snapshots[camera["id"]], after, start, sampled)
            row.update({"growth_bytes": size, "rollovers": rolled, "growth_reason": error,
                        "growth_observed_at": stamp(sampled) if size is not None else None,
                        "growing": size > 0 if size is not None else None})
            newest = max(after.values(), key=lambda c: c["created"])
            row["latest_recording_started_at"] = stamp(newest["created"])
            row["recording_fresh"] = (size > 0 and 0 <= sampled - newest["created"] <= camera["segment_seconds"] + 60) if size is not None else None
        except (OSError, ValueError, KeyError, sqlite3.Error):
            row["growth_reason"] = "measurement_unavailable"
    ended = time.time()
    after_cameras, _ = inventory(root)
    after_pid = int(subprocess.check_output(["systemctl", "show", "agentdvr.service", "--property=MainPID", "--value"], text=True))
    unchanged = cameras == after_cameras and pid == after_pid
    if not unchanged:
        bound = False
    end_disks = {path: disk(path) for path in disks}
    mounts_match = mounts_match and all(end_disks[p]["identity"] == disks[p]["identity"] for p in disks)
    http_ok = False
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    try:
        with urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{int(port)}/", timeout=3) as response:
            http_ok = response.status == 200
    except OSError:
        pass
    return {"system_id": "sentry-ser5", "deployment_id": policy["deployment_id"],
            "inventory_version": policy["inventory_version"], "observed_at": stamp(),
            "measurement_version": 2, "inventory_matched": bound, "configuration_unchanged": unchanged,
            "measurement_started_at": stamp(began), "measurement_ended_at": stamp(ended),
            "measurement_seconds": time.monotonic() - monotonic,
            "agent": {"process_alive": pid == after_pid and Path(f"/proc/{pid}").exists(), "http_ok": http_ok},
            "storage": {"mount_verified": mounts_match, "baseline_confirmed": mounts_match and policy.get("baseline_source") == "existing_recorder_configuration",
                        "disk_identity_digest": hashlib.sha256(canonical({p:d["identity"] for p,d in end_disks.items()}).encode()).hexdigest(),
                        "free_percent": min(d["free_percent"] for d in end_disks.values()),
                        "available_bytes": min(d["available_bytes"] for d in end_disks.values()),
                        "total_bytes": min(d["total_bytes"] for d in end_disks.values())}, "cameras": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--interval", type=int, default=20)
    args = parser.parse_args()
    print(canonical(collect(args.root, json.loads(args.policy.read_bytes()), args.interval)))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Raw FFmpeg/JSON/SQL exceptions can include local paths or sensitive config.
        print('{"error":"recording_measurement_unavailable"}')
        raise SystemExit(1)
