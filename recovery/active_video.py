"""Read-only sampled playback of raw Agent DVR segments. No footage is exported.

An active sample is not a completed recording and never claims a clean timeline.
Recovery uses a NEW segment beginning after the controller receipt boundary;
opening samples of an older segment cannot satisfy that gate.
"""
import hashlib
import json
import math
import re
import subprocess
import time

from .recording_evidence import stamp


def warning_categories(stderr):
    patterns = {
        "timestamp": r"non.monoton|invalid.*timestamp|out of order",
        "truncated_container": r"file ended prematurely|end of file",
        "corrupt_video": r"corrupt|invalid data|decode_slice_header|error while decoding",
        "missing_parameter_set": r"non.existing PPS|SPS unavailable|missing picture",
    }
    counts = {k: len(re.findall(v, stderr, re.I)) for k, v in patterns.items()}
    # Retain unclassified diagnostics, but never return ffmpeg text or file paths.
    counts["other"] = sum(bool(line.strip()) and not any(re.search(p, line, re.I)
                         for p in patterns.values()) for line in stderr.splitlines())
    return counts


def sample(clip, runner=subprocess.run, clock=time.time):
    """At most 8s packet scan + 12s single-thread decode, two seconds of video."""
    path = clip["path"]
    if path.suffix != ".mkv" or clip["size"] <= 0:
        return None
    started = clock()
    probe = runner(["/usr/bin/ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
                    "-select_streams", "v:0", "-read_intervals", "%+10", "-show_packets",
                    "-show_entries", "packet=pts_time,flags", "-of", "json", str(path)],
                   capture_output=True, text=True, timeout=8)
    if probe.returncode or len(probe.stdout) > 131072:
        return None
    packets = json.loads(probe.stdout).get("packets", [])
    # Agent's raw MKV observed origin is zero. Refuse another origin rather than
    # silently inventing a wall-clock/media-time mapping.
    pts = [float(p["pts_time"]) for p in packets if "pts_time" in p]
    first = next((float(p["pts_time"]) for p in packets if "K" in p.get("flags", "")), None)
    if not pts or min(pts) != 0 or first is None or not math.isfinite(first) or not 0 <= first < 10:
        return None
    result = runner(["/usr/bin/nice", "-n", "10", "/usr/bin/ffmpeg", "-nostdin", "-hide_banner",
                     "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe", "-threads", "1",
                     # Decode forward to the bounded first keyframe. Input-side
                     # seeking returned exit 0 but zero frames on a genuine
                     # active raw MKV; output-side trimming decoded that sample.
                     # first <10, sample=2 and the 12s process bound are unchanged.
                     "-i", str(path), "-ss", str(first), "-t", "2", "-map", "0:v:0", "-an", "-sn", "-dn",
                     "-threads", "1", "-filter_threads", "1", "-progress", "pipe:1", "-nostats", "-f", "null", "-"],
                    capture_output=True, text=True, timeout=12)
    frames = max([int(v) for v in re.findall(r"^frame=(\d+)$", result.stdout, re.M)] or [0])
    warnings = warning_categories(result.stderr)
    after = path.stat()
    if (result.returncode or frames <= 0 or (after.st_dev, after.st_ino) != clip["inode"]
            or after.st_size < clip["size"] or any(warnings[k] for k in warnings if k != "timestamp")):
        return None
    return {"clip_ref": hashlib.sha256((str(path) + str(clip["created"])).encode()).hexdigest(),
            "recording_started_at": stamp(clip["created"]), "checked_at": stamp(clock()),
            "check_started_at": stamp(started), "sample_offset_seconds": first,
            "sample_seconds": 2, "decoded_frames": frames, "warnings": warnings,
            "container": "raw_mkv", "zero_buffer": True}
