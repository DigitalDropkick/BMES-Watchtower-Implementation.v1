"""Finite passive Argus source-presence preparation; never a recording test.

No startup hook, report ingress, network probes, camera control, file writes or
credential handling. ActualReader reads local procfs, kernel route/neighbor/TCP
tables and the recorder's fixed loopback status endpoint. Raw addresses and
source settings are used only in memory and omitted from the public result.
"""
import copy
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import socket
import subprocess
import time
import urllib.parse
import urllib.request
import uuid

from .boot_inventory import digest


SYSTEM = 'argus-ser5'
ROOT = Path('/opt/AgentDVR')
UNIT = 'AgentDVR.service'
AGENT_SHA256 = '408209c1287cbb555ac9bd662e9198306ca4f7fe8197b3b896e5b7fe3b0749b5'
DEFAULT_POLICY = {'mode': 'disabled', 'policy_status': 'PROPOSED', 'approval': False,
                  'system': SYSTEM, 'window_seconds': 10, 'maximum_seconds': 75,
                  'configuration_sha256': None, 'machine_sha256': None,
                  'helper_sha256': None, 'issued_at': None, 'expires_at': None}
KNOWN_NEIGHBOR_STATES = {'REACHABLE', 'STALE', 'DELAY', 'PROBE', 'PERMANENT'}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def bounded_read(path, limit):
    path = Path(path)
    require(not path.is_symlink() and path.is_file(), 'unsafe_local_metadata')
    with path.open('rb') as stream:
        value = stream.read(limit + 1)
    require(len(value) <= limit, 'local_metadata_limit')
    return value


def source_address(camera):
    hosts = set()
    for key in ('onvifident', 'videosourcestring'):
        value = camera.get('settings', {}).get(key)
        if value:
            try:
                address = ipaddress.ip_address(urllib.parse.urlsplit(value).hostname)
                if address.version == 4 and address.is_private and not (
                        address.is_loopback or address.is_multicast or address.is_unspecified):
                    hosts.add(str(address))
                else:
                    return None
            except (ValueError, TypeError, AttributeError):
                return None
    return next(iter(hosts)) if len(hosts) == 1 else None


def configuration(objects):
    """Keep canonical current collector view hashes; broaden only enumeration.

    A new static configuration binding is required: the current finite
    collector's inventory hash also includes its fixed live six-view grouping.
    """
    require(objects.get('Version') == 7190 and type(objects.get('Version')) is int,
            'unsupported_recorder_contract')
    cameras = objects.get('cameras')
    require(isinstance(cameras, list) and 0 < len(cameras) <= 64, 'invalid_configured_views')
    views = {}
    schedule = objects.get('schedule')
    schedule_verified = isinstance(schedule, dict) and isinstance(schedule.get('entries'), list)
    global_empty = schedule_verified and schedule['entries'] == []
    for camera in cameras:
        slot = camera.get('id')
        require(type(slot) is int and 1 <= slot <= 256 and slot not in views,
                'ambiguous_configured_view')
        settings, recorder = camera.get('settings'), camera.get('recorder')
        require(isinstance(settings, dict) and isinstance(recorder, dict)
                and type(settings.get('active')) is bool, 'incomplete_configured_view')
        normalized = copy.deepcopy(camera)
        normalized.pop('newrecordingcount', None)
        normalized['recorder'].pop('recording', None)
        normalized['settings'].pop('usedbytes', None)
        view_id = digest({'camera': normalized, 'global_schedule': schedule})
        address = source_address(camera)
        mode, scheduled = camera.get('detector', {}).get('recordmode'), settings.get('schedule')
        recording_policy = ('continuous' if mode == 6 and type(mode) is int and type(scheduled) is bool and global_empty
                            else 'other' if type(mode) is int and type(scheduled) is bool and schedule_verified else 'unknown')
        views[slot] = {'slot': slot, 'enabled': settings['active'], 'view_id': view_id,
            'device_id': None, 'source_address_id': digest({'system': SYSTEM, 'source_address': address}) if address else None,
            'stream_id': digest({'system': SYSTEM, 'source_selection': {
                key: settings.get(key) for key in ('onvifident', 'videosourcestring')}}) if address else None,
            'recording_policy': recording_policy, '_address': address}
    return {'sha256': digest({'configured_views': {str(k): v['view_id'] for k, v in sorted(views.items())}}),
            'views': views}


def parse_tcp_info(text):
    """Parse fixed `ss -tinHe4 state established` output, retaining no commands.

    Linux may omit bytes_received before any data; missing counters stay unknown.
    Only IPv4, numeric, established records with kernel inode/cookie are admitted.
    """
    require(isinstance(text, str) and len(text) <= 1048576, 'tcp_metadata_limit')
    rows, current = [], None
    for line in text.splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            fields = line.split()
            require(len(fields) >= 4 and fields[0].isdigit() and fields[1].isdigit(), 'unsupported_tcp_metadata')
            def endpoint(value):
                address, port = value.rsplit(':', 1)
                require(ipaddress.ip_address(address).version == 4 and port.isdigit()
                        and 0 < int(port) <= 65535, 'unsupported_tcp_endpoint')
                return address, int(port)
            local, remote = endpoint(fields[2]), endpoint(fields[3])
            inode, cookie = re.findall(r'\bino:(\d+)\b', line), re.findall(r'\bsk:([0-9a-f]+)\b', line)
            require(len(inode) == len(cookie) == 1 and int(inode[0]) > 0, 'missing_tcp_identity')
            current = {'inode': int(inode[0]), 'cookie': cookie[0], 'local': local,
                       'remote': remote, 'received_bytes': None}
            rows.append(current)
            require(len(rows) <= 2048, 'tcp_count_limit')
        else:
            require(current is not None, 'unassociated_tcp_counters')
            values = re.findall(r'\bbytes_received:(\d+)\b', line)
            require(len(values) <= 1 and (not values or current['received_bytes'] is None), 'duplicate_tcp_counter')
            if values:
                current['received_bytes'] = int(values[0])
                require(current['received_bytes'] <= 2**64 - 1, 'tcp_counter_limit')
    return rows


def public_presence(before, after):
    """Join finite private snapshots without exporting addresses/MACs/socket IDs."""
    require(before['configuration']['sha256'] == after['configuration']['sha256'], 'configuration_drift')
    require(before['instance'] == after['instance'], 'recorder_or_boot_drift')
    began, ended = before['started_at'], after['observed_at']
    require(began <= before['observed_at'] <= after['started_at'] <= ended
            and 1 <= ended - began <= 75, 'invalid_presence_interval')
    instance_hash = digest(before['instance'])
    descriptors, witnesses, unknowns = [], [], []
    for slot, configured in sorted(before['configuration']['views'].items()):
        view = {k: v for k, v in configured.items() if not k.startswith('_')}
        address = configured['_address']
        left, right = before['sources'].get(address, {}), after['sources'].get(address, {})
        reason = None
        if address is None:
            reason = 'source_address_unresolved'
        elif not left.get('on_link') or not right.get('on_link'):
            reason = 'on_link_route_unverified'
        elif not left.get('mac') or left.get('mac') != right.get('mac'):
            reason = 'device_identity_unverified_or_changed'
        else:
            view['device_id'] = digest({'system': SYSTEM, 'neighbor_mac': left['mac']})
        status_before, status_after = before['status'].get(slot, {}), after['status'].get(slot, {})
        flags = {key + '_' + when: status.get(key) for when, status in
                 [('at_start', status_before), ('at_end', status_after)] for key in ('connected', 'connecting')}
        sockets_before, sockets_after = left.get('sockets', {}), right.get('sockets', {})
        common = set(sockets_before) & set(sockets_after)
        valid = [(sockets_before[key], sockets_after[key]) for key in common
                 if type(sockets_before[key]) is int and type(sockets_after[key]) is int]
        if reason is None and any(last < first for first, last in valid):
            reason = 'source_counter_reset'
        if reason is None and not all(type(v) is bool for v in flags.values()):
            reason = 'runtime_presence_flags_unavailable'
        positive = [(first, last) for first, last in valid if last > first]
        if reason is None and not positive:
            reason = 'no_stable_owned_socket_byte_growth'
        if reason is None and not (flags['connected_at_start'] and flags['connected_at_end']
                                  and not flags['connecting_at_start'] and not flags['connecting_at_end']):
            reason = 'runtime_view_not_connected_at_both_bounds'
        if reason is None:
            # One stable socket proves source presence. Summing changing socket
            # populations could manufacture a positive counter; never do that.
            first, last = max(positive, key=lambda pair: pair[1] - pair[0])
            witness = {k: view[k] for k in ('slot', 'device_id', 'view_id', 'source_address_id', 'stream_id')}
            witness.update(recorder_instance_sha256=instance_hash, socket_owner_verified=True,
                           on_link_identity_verified=True, **flags, received_bytes_start=first,
                           received_bytes_end=last, socket_byte_scope='physical_source_address',
                           started_at=began, observed_at=ended)
            witnesses.append(witness)
        else:
            unknowns.append({'slot': slot, 'reason': reason})
        descriptors.append(view)
    return {'configuration_sha256': before['configuration']['sha256'],
            'boot_id': before['instance']['boot_id'], 'boot_started_at': before['instance']['boot_started_at'],
            'recorder_started_at': before['instance']['recorder_started_at'],
            'recorder_instance_sha256': instance_hash, 'measurement_started_at': began, 'observed_at': ended,
            'configured_views': descriptors, 'witnesses': witnesses, 'unknowns': unknowns,
            'claim': 'Source-device byte growth plus per-view connected flags only. Not independent per-stream bytes, recording, boot qualification, physical scene or cryptographic camera identity proof.'}


class ActualReader:
    """Fixed host-local readonly OS/API boundary; no configurable command target."""
    def __init__(self, policy):
        require(os.geteuid() == 0 and socket.gethostname() == 'bmesecurity-SER'
                and pwd.getpwnam('bmesecurity').pw_uid == 1000, 'wrong_actual_host_or_account')
        require(hashlib.sha256(bounded_read('/etc/machine-id', 128)).hexdigest() == policy['machine_sha256'],
                'machine_identity_drift')
        self.end = time.monotonic() + policy['maximum_seconds']
        # Empty enabled-schedule semantics were verified against this exact
        # installed build7190 assembly, not just its serialized version number.
        binary = ROOT / 'Agent'
        require(binary.is_file() and not binary.is_symlink(), 'recorder_binary_unverified')
        metadata = binary.stat()
        require(metadata.st_size <= 268435456, 'recorder_binary_size_limit')
        checksum = hashlib.sha256()
        with binary.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1048576), b''):
                require(time.monotonic() < self.end, 'presence_budget_exhausted')
                checksum.update(chunk)
        after = binary.stat()
        require(all(getattr(after, key) == getattr(metadata, key)
                    for key in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
                and checksum.hexdigest() == AGENT_SHA256, 'recorder_binary_drift')
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args):
                return None
        self.opener = urllib.request.build_opener(NoRedirect(), urllib.request.ProxyHandler({}))

    def command(self, argv):
        remaining = self.end - time.monotonic()
        require(remaining >= 1, 'presence_budget_exhausted')
        try:
            result = subprocess.run(argv, capture_output=True, text=True, timeout=min(3, remaining),
                                    env={'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C'})
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError('local_metadata_command_unavailable') from None
        require(result.returncode == 0 and len(result.stdout) <= 1048576, 'local_metadata_command_failed')
        return result.stdout

    def instance(self):
        info = dict(line.split('=', 1) for line in self.command(
            ['/usr/bin/systemctl', 'show', UNIT, '-p', 'MainPID', '-p', 'User', '-p', 'ActiveState']).splitlines())
        require(info.get('ActiveState') == 'active' and info.get('User') == 'root', 'recorder_unavailable')
        pid = int(info['MainPID'])
        require(pid > 1 and Path(f'/proc/{pid}').stat().st_uid == 0
                and Path(f'/proc/{pid}/exe').resolve() == ROOT / 'Agent', 'recorder_identity_changed')
        fields = bounded_read(f'/proc/{pid}/stat', 8192).decode().rsplit(')', 1)[1].split()
        ticks = int(fields[19])
        boot_id = bounded_read('/proc/sys/kernel/random/boot_id', 64).decode().strip()
        require(str(uuid.UUID(boot_id)) == boot_id, 'invalid_boot_identity')
        boot = next(int(line.split()[1]) for line in bounded_read('/proc/stat', 1048576).decode().splitlines()
                    if line.startswith('btime '))
        return {'boot_id': boot_id, 'boot_started_at': boot, 'recorder_pid': pid,
                'recorder_start_ticks': ticks, 'recorder_started_at': boot + ticks / os.sysconf('SC_CLK_TCK')}

    def owned_sockets(self, pid):
        found = set()
        with os.scandir(f'/proc/{pid}/fd') as entries:
            for number, entry in enumerate(entries):
                require(number < 8192, 'recorder_descriptor_limit')
                try:
                    target = os.readlink(entry.path)
                except FileNotFoundError:
                    continue
                match = re.fullmatch(r'socket:\[(\d+)\]', target)
                if match:
                    found.add(int(match[1]))
        return found

    def snapshot(self):
        started_at = time.time()
        before = self.instance()
        obj = json.loads(bounded_read(ROOT / 'Media/XML/objects.json', 8388608))
        configured = configuration(obj)
        # Status flags are actual build7190 keys, not inferred from recording.
        require(self.end - time.monotonic() >= 3, 'presence_budget_exhausted')
        with self.opener.open('http://127.0.0.1:8090/command/getObjects', timeout=3) as response:
            raw = response.read(262145)
        require(len(raw) <= 262144, 'status_size_limit')
        status = {}
        for row in json.loads(raw)['objectList']:
            if row.get('typeID') == 2:
                require(type(row.get('id')) is int and row['id'] not in status, 'ambiguous_runtime_view')
                status[row['id']] = {key: row.get('data', {}).get(key) for key in ('connected', 'connecting')}
        owners = self.owned_sockets(before['recorder_pid'])
        tcp = parse_tcp_info(self.command(['/usr/bin/ss', '-tinHe4', 'state', 'established']))
        owners &= self.owned_sockets(before['recorder_pid'])
        sources = {}
        for address in sorted({v['_address'] for v in configured['views'].values() if v['_address']}):
            routes = json.loads(self.command(['/usr/sbin/ip', '-j', 'route', 'get', address]))
            route = routes[0] if len(routes) == 1 else {}
            device = route.get('dev')
            on_link = (isinstance(device, str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,15}', device) is not None
                       and device != 'lo' and not route.get('gateway') and not route.get('via')
                       and route.get('dst') == address and route.get('type', 'unicast') == 'unicast')
            neighbors = (json.loads(self.command(['/usr/sbin/ip', '-j', 'neigh', 'show', 'to', address, 'dev', device]))
                         if on_link else [])
            macs = set()
            for row in neighbors:
                mac = row.get('lladdr', '').lower()
                # `ip neigh ... dev IFACE` omits `dev` on this iproute2 form;
                # the fixed command supplies the interface filter explicitly.
                if (row.get('dst') == address and row.get('dev', device) == device
                    and set(row.get('state', [])) & KNOWN_NEIGHBOR_STATES
                    and re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', mac)
                    and not int(mac[:2], 16) & 1 and mac != '00:00:00:00:00:00'):
                    macs.add(mac)
            sockets = {(r['inode'], r['cookie'], r['local'], r['remote']): r['received_bytes'] for r in tcp
                       if r['inode'] in owners and r['remote'][0] == address}
            sources[address] = {'on_link': bool(on_link), 'mac': next(iter(macs)) if len(macs) == 1 else None,
                                'sockets': sockets}
        final_instance = self.instance()
        require(configuration(json.loads(bounded_read(ROOT / 'Media/XML/objects.json', 8388608)))['sha256']
                == configured['sha256'] and final_instance == before, 'snapshot_identity_or_configuration_drift')
        return {'instance': before, 'configuration': configured, 'status': status,
                'sources': sources, 'started_at': started_at, 'observed_at': time.time()}


def collect_presence(policy, *, reader=None, clock=time.time, monotonic=time.monotonic, sleep=time.sleep):
    """Execute one explicit finite read-only comparison; no report authentication.

    The caller retains raw-policy approval and supplies storage/operational
    binding separately to a future trusted roster ingress. Nothing is installed.
    """
    require(set(policy) == set(DEFAULT_POLICY) and policy['mode'] == 'observe'
            and policy['policy_status'] == 'APPROVED' and policy['approval'] is True
            and policy['system'] == SYSTEM, 'passive_policy_inactive_or_unsupported')
    require(type(policy['window_seconds']) is int and 1 <= policy['window_seconds'] <= 30
            and policy['maximum_seconds'] == 75, 'passive_resource_policy')
    for name in ('configuration_sha256', 'machine_sha256', 'helper_sha256'):
        require(isinstance(policy[name], str) and re.fullmatch('[0-9a-f]{64}', policy[name]), 'passive_binding_missing')
    require(hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == policy['helper_sha256'], 'passive_source_drift')
    now = clock()
    require(type(policy['issued_at']) in (int, float) and type(policy['expires_at']) in (int, float)
            and 0 < policy['issued_at'] <= now < policy['expires_at']
            and policy['expires_at'] - policy['issued_at'] <= 90, 'passive_lease_expired_or_invalid')
    began = monotonic()
    runtime = reader if reader is not None else ActualReader(policy)
    before = runtime.snapshot()
    require(before['configuration']['sha256'] == policy['configuration_sha256'], 'passive_configuration_drift')
    require(clock() + policy['window_seconds'] < policy['expires_at'], 'passive_deadline_headroom')
    sleep(policy['window_seconds'])
    require(clock() < policy['expires_at'] and monotonic() - began < 75, 'passive_deadline_exhausted')
    after = runtime.snapshot()
    require(clock() < policy['expires_at'] and monotonic() - began < 75, 'passive_deadline_exhausted')
    require(after['configuration']['sha256'] == policy['configuration_sha256'], 'passive_configuration_drift')
    result = public_presence(before, after)
    result['elapsed_seconds'] = monotonic() - began
    return result
