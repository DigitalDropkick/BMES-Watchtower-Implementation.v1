"""Finite, local-only Argus recording measurements; no receiver or action route.

The root supervisor reads recorder descriptors. Every decoder runs as bmesecurity.
Media, filenames, source addresses and credentials never appear in the result.
An observed inventory is separate from recording confidence and boot qualification.
"""
import argparse
import datetime as dt
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import pwd
import re
import socket
import sqlite3
import stat
import subprocess
import time
import urllib.parse
import urllib.request

from .active_video import sample as raw_sample, warning_categories
from .recording_evidence import canonical, disk, growth, inventory, read_index, recorder_writers, stamp

SYSTEM = 'argus-ser5'
ROOT = Path('/opt/AgentDVR')
UNIT = 'AgentDVR.service'
USER = 'bmesecurity'
UID = 1000
VIEW_IDS = [11, 12, 13, 14, 15, 16]
GROUPS = [[11], [12, 13], [14], [15], [16]]
MOVIE_NAME = re.compile(r'([1-9][0-9]*)_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_\d{3}\.(mkv|mp4)')


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def require(value, reason):
    if not value:
        raise ValueError(reason)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


class Budget:
    def __init__(self, seconds=75, monotonic=time.monotonic):
        self.monotonic = monotonic
        self.end = monotonic() + seconds

    def remaining(self):
        return max(0, self.end - self.monotonic())

    def timeout(self, requested):
        require(self.remaining() >= 1, 'collection_budget_exhausted')
        return min(requested, self.remaining())


def run_metadata(argv, timeout=5):
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=True,
                          env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C'})


def decoder_runner(budget, warnings, run=subprocess.run, diagnostics=None):
    """Fixed binaries, no network protocols, and no root decoder process."""
    def execute(argv, **kwargs):
        require(argv[0] in ('/usr/bin/ffprobe', '/usr/bin/nice'), 'unsupported_decoder')
        if argv[0] == '/usr/bin/nice':
            require(argv[:4] == ['/usr/bin/nice', '-n', '10', '/usr/bin/ffmpeg'], 'unsupported_decoder')
        require('-protocol_whitelist' in argv and argv[argv.index('-protocol_whitelist') + 1] == 'file,pipe',
                'decoder_protocol_policy')
        kwargs.update(timeout=budget.timeout(kwargs.get('timeout', 12)), user=UID, group=UID,
                      extra_groups=[], env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C'},
                      cwd='/')
        result = run(argv, **kwargs)
        require(len(result.stdout) + len(result.stderr) <= 1048576, 'decoder_output_limit')
        categories = warning_categories(result.stderr)
        for key, count in categories.items():
            warnings[key] += count
        if diagnostics is not None:
            # Counts describe actual emitted lines; repetition summaries are not
            # expanded into an invented number of independent video faults.
            diagnostics['sei_truncated'] += len(re.findall(r'^.*SEI type .* size .* truncated at .*$', result.stderr, re.M))
            diagnostics['repeated_diagnostic_lines'] += len(re.findall(r'^\s*Last message repeated \d+ times\s*$', result.stderr, re.M))
        return result
    return execute


def instance():
    data = dict(line.split('=', 1) for line in run_metadata(
        ['systemctl', 'show', UNIT, '-p', 'MainPID', '-p', 'User', '-p', 'ActiveState']).stdout.splitlines())
    require(data.get('User') == 'root' and data.get('ActiveState') == 'active', 'recorder_unavailable')
    pid = int(data['MainPID'])
    require(pid > 1, 'recorder_unavailable')
    # Fields following the final ')' start at Linux proc field 3; field 22 is starttime.
    proc = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
    boot = next(int(line.split()[1]) for line in Path('/proc/stat').read_text().splitlines()
                if line.startswith('btime '))
    return {'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
            'boot_started_at': boot, 'recorder_pid': pid, 'recorder_start_ticks': int(proc[19])}


def source_host(camera):
    settings = camera['settings']
    hosts = []
    for name in ('onvifident', 'videosourcestring'):
        value = settings.get(name)
        if value:
            host = urllib.parse.urlsplit(value).hostname
            if host:
                hosts.append(str(ipaddress.ip_address(host)))
    require(hosts and len(set(hosts)) == 1, 'ambiguous_source_identity')
    return hosts[0]


def inventory_snapshot(root=ROOT):
    """Private paths/source material stay in the returned _cameras field only."""
    cameras, port = inventory(root)
    require(port == 8090, 'recorder_port_changed')
    obj = json.loads((root / 'Media/XML/objects.json').read_bytes())
    require([c['id'] for c in cameras if c['id'] in VIEW_IDS] == VIEW_IDS, 'selected_view_missing')
    selected = [c for c in obj['cameras'] if c['id'] in VIEW_IDS]
    require(all(c['recorder']['buffer'] == 0 for c in selected), 'prebuffer_not_approved')
    require(all(c['recorder']['maxrecordtime'] == 900 for c in selected), 'segment_duration_changed')
    # Both names were verified in installed build7190. Inventory hashes still
    # pin each actual setting, so accepting the supported contract does not grant
    # permission to change a camera or silently accept configuration drift.
    require(all(type(c['detector']['recordmode']) is int and c['detector']['recordmode'] in (0, 6)
                for c in selected), 'recording_mode_not_supported')
    require(all(c['settings']['active'] is True for c in selected), 'selected_view_disabled')
    expected_encoders = {11: 'Raw Live', 12: 'Raw Record', 13: 'Raw Live', 14: 'Raw Live',
                         15: 'Raw Live', 16: 'Encode'}
    require(all(c['gpuNew']['encoderMethod'] == expected_encoders[c['id']] for c in selected),
            'encoder_mode_changed')
    neighbor_rows = json.loads(run_metadata(['/usr/sbin/ip', '-j', 'neigh']).stdout)
    neighbors = {}
    for row in neighbor_rows:
        mac = row.get('lladdr', '').lower()
        if re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', mac):
            neighbors.setdefault(row['dst'], set()).add(mac)
    groups, views = {}, {}
    for camera in selected:
        host = source_host(camera)
        macs = neighbors.get(host, set())
        require(len(macs) == 1, 'device_mapping_unavailable')
        device = digest({'system': SYSTEM, 'neighbor_mac': next(iter(macs))})
        groups.setdefault(device, []).append(camera['id'])
        # Hash all static recording settings locally, including source selection.
        definition = json.loads(canonical(camera))
        definition.pop('newrecordingcount', None)
        definition['recorder'].pop('recording', None)
        definition['settings'].pop('usedbytes', None)
        # A global schedule can change recording behavior without changing the
        # per-camera schedule-enabled flag. Bind it into every view definition.
        views[camera['id']] = digest({'camera': definition, 'global_schedule': obj.get('schedule')})
    groups = {key: sorted(value) for key, value in groups.items()}
    require(sorted(groups.values()) == GROUPS, 'device_view_grouping_changed')
    selected_paths = [c for c in cameras if c['id'] in VIEW_IDS]
    require(len({(c['media'], c['directory']) for c in selected_paths}) == 6, 'ambiguous_storage_mapping')
    disks = {c['media']: disk(c['media']) for c in selected_paths}
    require(len(disks) == 1, 'multiple_recording_volumes_not_approved')
    storage = {p: value['identity'] for p, value in disks.items()}
    return {'configured_views': [c['id'] for c in cameras],
            'enabled_views': [c['id'] for c in cameras if c['active']],
            'selected_views': VIEW_IDS, 'device_groups': groups, 'view_digests': views,
            'recording_modes': {c['id']: c['detector']['recordmode'] for c in selected},
            'schedule_enabled': {c['id']: c['settings']['schedule'] for c in selected},
            'global_schedule_entry_count': len(obj.get('schedule', {}).get('entries', [])),
            'inventory_sha256': digest({'groups': groups, 'views': views}),
            'storage_sha256': digest(storage),
            'storage': {'mount_verified': True, 'free_percent': min(v['free_percent'] for v in disks.values()),
                        'available_bytes': min(v['available_bytes'] for v in disks.values()),
                        'total_bytes': min(v['total_bytes'] for v in disks.values())},
            '_cameras': selected_paths}


def birth_time(path, runner=run_metadata):
    """Kernel creation time is used only for growth across new-file rollover.

    It is never exported as a recording timestamp or used as playback timing.
    Filenames differ from capture timestamps on this installed recorder.
    """
    value = runner(['/usr/bin/stat', '--format=%w', '--', str(path)], timeout=2).stdout.strip()
    require(value != '-', 'file_birth_time_unavailable')
    parsed = dt.datetime.fromisoformat(value)
    require(parsed.tzinfo is not None, 'file_birth_time_unavailable')
    return parsed.timestamp()


def snapshot(root, camera, birth=birth_time, prior=None, budget=None):
    indexed = read_index(root, camera)
    by_name = {clip['path'].name: clip for clip in indexed.values()}
    base = Path(camera['media']) / 'video' / camera['directory']
    require(not base.is_symlink() and base.resolve().is_relative_to(Path(camera['media']).resolve()),
            'unsafe_media_directory')
    names = []
    with os.scandir(base) as entries:
        for count, entry in enumerate(entries, 1):
            require(count <= 20000, 'directory_scan_limit')
            if Path(entry.name).suffix.lower() not in ('.mkv', '.mp4'):
                continue
            match = MOVIE_NAME.fullmatch(entry.name)
            require(match and int(match[1]) == camera['id'] and not entry.is_symlink(),
                    'ambiguous_recording_association')
            names.append(entry.name)
    # Fixed naming layout sorts chronological candidates; indexed entries are
    # included independently so index finalization cannot change file identity.
    selected = set(sorted(names)[-12:]) | set(by_name)
    found = {}
    for name in selected:
        if budget is not None:
            require(budget.remaining() >= 2, 'collection_budget_exhausted')
        path = base / name
        try:
            before = path.stat()
        except FileNotFoundError:
            continue
        require(stat.S_ISREG(before.st_mode) and not path.is_symlink(), 'unsafe_recording_file')
        clip = dict(by_name.get(name, {}))
        # Only new files at the end need birth-time proof. Existing inode deltas
        # do not depend on creation timestamps, and no per-file process is needed
        # for the initial snapshot or every retained historical clip.
        created = (prior[name].get('birth_at') if prior is not None and name in prior
                   else birth(path) if prior is not None else None)
        after = path.stat()
        require((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino), 'recording_replaced')
        clip.update(path=path, size=after.st_size, inode=(after.st_dev, after.st_ino),
                    mtime_ns=after.st_mtime_ns, birth_at=created,
                    indexed=name in by_name, indexed_bytes=clip.get('indexed_bytes', 0))
        # Unindexed growth entries have no trustworthy recording start timestamp.
        clip.setdefault('created', None)
        found[name] = clip
    return found


def measured_growth(before, after, start, end):
    # Stable filename/inode keys survive the MP4 transition into the SQLite index.
    # A new file must have kernel birth time inside this actual observation.
    if any(not number(clip.get('birth_at')) for key, clip in after.items() if key not in before):
        return None, 0, 'file_birth_time_unavailable'
    def project(rows):
        return {key: {**clip, 'created': clip['birth_at']} for key, clip in rows.items()}
    return growth(project(before), project(after), start, end)


def recording_status():
    # Same installed read-only endpoint as the earlier collector; intentionally
    # avoid importing its Sentry receiver/evaluator and reporting dependencies.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    opener = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
    with opener.open('http://127.0.0.1:8090/command/getObjects', timeout=3) as response:
        raw = response.read(262145)
    require(len(raw) <= 262144, 'recorder_status_oversize')
    result = {}
    for camera in json.loads(raw)['objectList']:
        if camera.get('typeID') == 2:
            require(type(camera.get('id')) is int and camera['id'] not in result, 'ambiguous_recorder_status')
            result[camera['id']] = camera.get('data', {}).get('recording')
    return result


def sample_mp4(clip, pid, runner, writers=recorder_writers):
    require(clip['indexed'] and clip['indexed_bytes'] == clip['size'] > 0
            and number(clip.get('duration')) and 0 < clip['duration'] <= 3600,
            'encoded_recording_not_finalized')
    require(clip['inode'] not in writers(pid), 'recording_still_open')
    path = clip['path']
    probe = runner(['/usr/bin/ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe',
                    '-show_entries', 'format=start_time,duration', '-of', 'json', str(path)],
                   capture_output=True, text=True, timeout=8)
    require(probe.returncode == 0 and len(probe.stdout) <= 131072, 'encoded_metadata_unavailable')
    data = json.loads(probe.stdout)['format']
    duration, origin = float(data['duration']), float(data['start_time'])
    require(math.isfinite(duration) and math.isfinite(origin) and 1 <= duration <= 3600
            and abs(duration - clip['duration']) <= 10 and 0 <= origin < 10,
            'encoded_time_origin_unverified')
    # A finalized encoded segment can be 15 minutes long. Inspect its last few
    # seconds rather than presenting old opening frames as current evidence.
    # Closed-file/index/FD proof remains mandatory; never seek an active MP4.
    target = max(0, duration - 5)
    packets = runner(['/usr/bin/ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe',
                      '-select_streams', 'v:0', '-read_intervals', f'{origin + target}%+5', '-show_packets',
                      '-show_entries', 'packet=pts_time,flags', '-of', 'json', str(path)],
                     capture_output=True, text=True, timeout=8)
    require(packets.returncode == 0 and len(packets.stdout) <= 131072, 'encoded_keyframe_unavailable')
    frames = json.loads(packets.stdout).get('packets', [])
    keys = [float(row['pts_time']) - origin for row in frames if 'K' in row.get('flags', '')]
    eligible = [value for value in keys if number(value) and max(0, duration - 10) <= value <= duration - 2]
    first = max(eligible) if eligible else None
    require(number(first), 'encoded_keyframe_unavailable')
    began = time.time()
    decoded = runner(['/usr/bin/nice', '-n', '10', '/usr/bin/ffmpeg', '-nostdin', '-hide_banner',
                      '-v', 'error', '-xerror', '-protocol_whitelist', 'file,pipe', '-threads', '1',
                      '-ss', str(first), '-i', str(path), '-t', '2', '-map', '0:v:0', '-an', '-sn', '-dn',
                      '-threads', '1', '-filter_threads', '1', '-progress', 'pipe:1', '-nostats', '-f', 'null', '-'],
                     capture_output=True, text=True, timeout=12)
    count = max([int(n) for n in re.findall(r'^frame=(\d+)$', decoded.stdout, re.M)] or [0])
    warnings = warning_categories(decoded.stderr)
    require(decoded.returncode == 0 and count > 0 and not any(warnings[k] for k in warnings if k != 'timestamp'),
            'encoded_video_decode_failed')
    after = path.stat()
    require((after.st_dev, after.st_ino) == clip['inode'] and after.st_size == clip['size']
            and after.st_mtime_ns == clip['mtime_ns'] and clip['inode'] not in writers(pid),
            'encoded_recording_changed')
    return {'clip_ref': digest({'path': str(path), 'created': clip['created']}),
            'recording_started_at': stamp(clip['created']), 'check_started_at': stamp(began),
            'checked_at': stamp(), 'sample_offset_seconds': first, 'sample_seconds': 2,
            'decoded_frames': count, 'warnings': warnings, 'container': 'encoded_mp4',
            'zero_buffer': True, 'closed_fd_verified': True, 'duration_seconds': duration}


def validate_policy(policy, now):
    require(policy.get('system') == SYSTEM and policy.get('approval') is True
            and policy.get('policy_status') == 'APPROVED' and policy.get('mode') == 'observe', 'policy_inactive')
    require(policy.get('view_ids') == VIEW_IDS and policy.get('device_view_groups') == GROUPS,
            'unsupported_inventory')
    require(policy.get('interval_seconds') == 35 and policy.get('internal_seconds') == 75
            and policy.get('external_seconds') == 90 and policy.get('media_age_seconds') == 1200,
            'unsupported_resource_or_freshness_policy')
    require(number(policy.get('expires_at')) and now < policy['expires_at'] <= now + 1800,
            'observation_expired_or_unbounded')
    for key in ('inventory_sha256', 'storage_sha256', 'operational_binding_sha256'):
        require(isinstance(policy.get(key), str) and re.fullmatch('[0-9a-f]{64}', policy[key]), 'missing_binding')
    require(isinstance(policy.get('instance'), dict) and set(policy['instance']) == {
        'boot_id', 'boot_started_at', 'recorder_pid', 'recorder_start_ticks'}, 'missing_instance_binding')
    marker = Path(policy.get('disable_file', ''))
    ephemeral_marker = re.fullmatch(r'/run/bmes-argus-observation-[a-f0-9]{32}/OBSERVATION_DISABLED', str(marker))
    require(marker.is_absolute() and marker.name == 'OBSERVATION_DISABLED'
            and (marker.is_relative_to('/home/bmesecurity') or ephemeral_marker), 'unsafe_disable_marker')
    require(not marker.exists(), 'observation_disabled')


def collect(policy, *, clock=time.time, monotonic=time.monotonic, sleep=time.sleep):
    # This branch precedes host/account reads, marker access, stdin or subprocesses.
    if policy.get('mode') != 'observe' or policy.get('policy_status') != 'APPROVED' or policy.get('approval') is not True:
        return {'disabled': True, 'system': SYSTEM}
    validate_policy(policy, clock())
    require(socket.gethostname() == 'bmesecurity-SER' and os.geteuid() == 0, 'root_readonly_supervisor_required')
    account = pwd.getpwnam(USER)
    require(account.pw_uid == UID and account.pw_gid == UID and account.pw_dir == '/home/bmesecurity', 'account_drift')
    began, tick = clock(), monotonic()
    budget = Budget(policy['internal_seconds'], monotonic)
    original_instance = instance()
    require(original_instance == policy['instance'], 'recorder_or_boot_drift')
    initial = inventory_snapshot()
    require(all(initial[k] == policy[k] for k in ('inventory_sha256', 'storage_sha256')), 'inventory_or_storage_drift')
    before, results = {}, {}
    for camera in initial['_cameras']:
        row = {'id': camera['id'], 'growth_bytes': None, 'growth_measured': False, 'rollovers': None,
               'growth_started_at': None, 'growth_observed_at': None, 'growth_reason': None,
               'recording_now': None, 'sample': None, 'sample_reason': None,
               'warnings': {k: 0 for k in warning_categories('')},
               'diagnostic_categories': {'sei_truncated': 0, 'repeated_diagnostic_lines': 0},
               'confidence': 'unknown'}
        results[camera['id']] = row
        try:
            # Bound all stat observations by the declared interval; timestamps
            # taken only after the snapshot could precede a counted byte change.
            row['growth_started_at'] = stamp(clock())
            before[camera['id']] = snapshot(ROOT, camera, budget=budget)
        except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError):
            row['growth_reason'] = 'snapshot_unavailable'
    growth_wait_until = monotonic() + policy['interval_seconds']
    # Decode inside the measured interval where possible. Global budget reserves
    # time for final snapshots; subprocess timeouts never extend the absolute end.
    for camera in initial['_cameras']:
        row = results[camera['id']]
        try:
            require(budget.remaining() >= 15, 'collection_budget_exhausted')
            clips = before.get(camera['id'], {})
            candidates = [clip for clip in clips.values() if clip.get('indexed') and number(clip.get('created'))]
            if camera['id'] == 16:
                candidates = [clip for clip in candidates if clip['indexed_bytes'] == clip['size'] > 0]
            require(candidates, 'playable_candidate_unavailable')
            clip = max(candidates, key=lambda c: c['created'])
            estimated_media_at = clip['created']
            if camera['id'] == 16 and number(clip.get('duration')):
                estimated_media_at += max(0, clip['duration'] - 2)
            require(0 <= clock() - estimated_media_at <= policy['media_age_seconds'], 'playable_candidate_stale')
            runner = decoder_runner(budget, row['warnings'], diagnostics=row['diagnostic_categories'])
            value = sample_mp4(clip, original_instance['recorder_pid'], runner) if camera['id'] == 16 else raw_sample(clip, runner=runner, clock=clock)
            require(value is not None, 'sample_unverified')
            row['sample'] = value
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, subprocess.SubprocessError) as error:
            # Preserve precise fixed diagnostic categories without exposing an
            # arbitrary exception string that may contain a media path or URL.
            safe_reasons = {'collection_budget_exhausted', 'playable_candidate_unavailable',
                            'playable_candidate_stale', 'sample_unverified', 'encoded_recording_not_finalized',
                            'recording_still_open', 'encoded_metadata_unavailable', 'encoded_time_origin_unverified',
                            'encoded_keyframe_unavailable', 'encoded_video_decode_failed', 'encoded_recording_changed'}
            row['sample_reason'] = (str(error) if type(error) is ValueError and str(error) in safe_reasons
                                    else 'sample_unavailable_or_incomplete')
            if row['sample_reason'] == 'sample_unverified' and row['diagnostic_categories']['sei_truncated']:
                row['sample_reason'] = 'sei_truncation_diagnostics'
    remaining = growth_wait_until - monotonic()
    if remaining > 0:
        sleep(min(remaining, budget.remaining()))
    try:
        status = recording_status()
    except (OSError, ValueError, KeyError, TypeError):
        status = {}
    for camera in initial['_cameras']:
        row = results[camera['id']]
        row['recording_now'] = status.get(camera['id']) if type(status.get(camera['id'])) is bool else None
        try:
            require(budget.remaining() >= 1, 'collection_budget_exhausted')
            later = snapshot(ROOT, camera, prior=before.get(camera['id']), budget=budget)
            require(camera['id'] in before and later, 'growth_snapshot_missing')
            end = clock()
            start = dt.datetime.fromisoformat(row['growth_started_at']).timestamp()
            require(30 <= end - start <= 90, 'growth_interval_incomplete')
            amount, rollover, error = measured_growth(before[camera['id']], later, start, end)
            row.update(growth_bytes=amount, rollovers=rollover, growth_reason=error,
                       growth_measured=amount is not None, growth_observed_at=stamp(end))
            sample_fresh = (row['sample'] is not None and 0 <= end - dt.datetime.fromisoformat(
                row['sample']['recording_started_at']).timestamp() - row['sample'].get('sample_offset_seconds', 0)
                            <= policy['media_age_seconds'])
            if amount is not None and amount > 0 and sample_fresh and row['recording_now'] is True:
                row['confidence'] = 'sampled_recording'
            elif amount == 0:
                # Detect mode may legitimately have no new video. This is not
                # evidence of a fault and cannot grant recording confidence.
                row['growth_reason'] = 'no_growth_observed'
        except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError):
            row['growth_reason'] = 'growth_unavailable_or_incomplete'
    try:
        require(budget.remaining() >= 1, 'collection_budget_exhausted')
        final = inventory_snapshot()
        unchanged = (instance() == original_instance and all(initial[k] == final[k]
                     for k in ('inventory_sha256', 'storage_sha256')))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        unchanged = False
    active = (not Path(policy['disable_file']).exists() and clock() < policy['expires_at'])
    if not unchanged or not active:
        for row in results.values():
            row['confidence'] = 'unknown'
    public_inventory = {key: value for key, value in initial.items() if key != '_cameras'}
    return {'schema_version': 1, 'system': SYSTEM, 'evidence_kind': 'real-recording-measurement',
            'scope': 'isolated_local_observation', 'measurement_started_at': stamp(began),
            'observed_at': stamp(clock()), 'elapsed_seconds': monotonic() - tick,
            'policy_sha256': digest(policy), 'instance': original_instance,
            'operational_binding_sha256': policy['operational_binding_sha256'],
            'configuration_unchanged': unchanged, 'window_still_active': active,
            'inventory': public_inventory, 'views': list(results.values()),
            'boot_inventory_qualified': False, 'boot_inventory_reason': 'no_authenticated_startup_capture',
            'claim': 'sampled recording only; no continuous timeline, repair or deployment proof'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', required=True, type=Path)
    args = parser.parse_args()
    try:
        print(canonical(collect(json.loads(args.policy.read_bytes()))))
    except Exception:
        # Exceptions can contain filenames or source configuration. Never emit them.
        print('{"error":"argus_recording_measurement_unavailable","confidence":"unknown"}')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
