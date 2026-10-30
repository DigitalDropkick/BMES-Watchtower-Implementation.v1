"""Read-only Watchtower inbound TCP/22 filter projection; never a policy editor.

PacketFilterRules describes the receiving node's inbound filter. Reading the
same destination selectors from Argus does not establish an outbound denial.
Only Watchtower's delivered filter and the separately bounded TCP handshake
are relevant to the Argus -> Watchtower acceptance check.
"""
import hashlib
import ipaddress
import json
import os
import socket
import subprocess


SOURCES = {'argus': '100.69.40.117', 'sentry': '100.122.49.102'}
DESTINATION = '100.96.25.43'


def matches(selector, address):
    """True/False for known syntax, None for unrecognized delivered syntax."""
    address = ipaddress.ip_address(address)
    if selector == '*':
        return True
    if not isinstance(selector, str):
        return None
    try:
        return address in ipaddress.ip_network(selector, strict=False)
    except ValueError:
        if selector.count('-') == 1:
            try:
                first, last = map(ipaddress.ip_address, selector.split('-'))
                if first.version != last.version or int(first) > int(last):
                    return None
                return first.version == address.version and int(first) <= int(address) <= int(last)
            except ValueError:
                pass
    return None


def project(rules):
    if not isinstance(rules, list) or len(rules) > 10000:
        raise ValueError('unsupported_rules')
    selected, unknown = [], False
    allowed = {label: False for label in SOURCES}
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise ValueError('unsupported_rule')
        srcs, destinations = rule.get('SrcIPs', []), rule.get('DstPorts', [])
        if not isinstance(srcs, list) or not isinstance(destinations, list):
            raise ValueError('unsupported_selectors')
        sources = {}
        for label, address in SOURCES.items():
            results = [matches(source, address) for source in srcs]
            unknown = unknown or None in results
            sources[label] = True in results
        ranges = []
        for destination in destinations:
            if not isinstance(destination, dict):
                raise ValueError('unsupported_destination')
            result = matches(destination.get('IP'), DESTINATION)
            unknown = unknown or result is None
            ports = destination.get('Ports', {})
            if not isinstance(ports, dict) or not all(type(ports.get(k)) is int for k in ('First', 'Last')):
                raise ValueError('unsupported_ports')
            if not 0 <= ports['First'] <= ports['Last'] <= 65535:
                raise ValueError('unsupported_port_range')
            if result is True:
                ranges.append({'First': ports['First'], 'Last': ports['Last']})
        protocols = rule.get('IPProto')
        if protocols is not None and (not isinstance(protocols, list)
                or not all(type(value) is int and 0 <= value <= 255 for value in protocols)):
            raise ValueError('unsupported_protocols')
        # A missing IPProto means all protocols. An empty explicit list has
        # not been encountered in the retained implementation; don't guess.
        unknown = unknown or protocols == []
        if not ranges or not any(sources.values()):
            continue
        selected.append({'index': index, 'src_argus': sources['argus'], 'src_sentry': sources['sentry'],
                         'ip_protocols': protocols, 'destination_ports': ranges})
        if (protocols is None or 6 in protocols) and any(r['First'] <= 22 <= r['Last'] for r in ranges):
            for label in allowed:
                allowed[label] = allowed[label] or sources[label]
    return {'filter_scope': 'Watchtower inbound only; not Argus outbound policy',
        'rules_count': len(rules), 'rules': selected, 'unknown_selector_syntax': unknown,
        'argus_tcp22_allowed': allowed['argus'], 'sentry_tcp22_allowed': allowed['sentry'],
        'delivered_rules_sha256': hashlib.sha256(json.dumps(rules, sort_keys=True,
                                        separators=(',', ':')).encode()).hexdigest()}


def main():
    try:
        if os.geteuid() != 0 or socket.gethostname() != 'vps-vii-watchtower':
            raise ValueError('wrong_destination_host')
        result = subprocess.run(['/usr/bin/tailscale', 'debug', 'netmap'], capture_output=True,
                                timeout=5, env={'PATH': '/usr/bin:/bin', 'LANG': 'C'})
        if result.returncode or not 0 < len(result.stdout) <= 4194304:
            raise ValueError('network_map_unavailable')
        value = project(json.loads(result.stdout)['PacketFilterRules'])
        print(json.dumps(value, sort_keys=True))
        return 1 if value['unknown_selector_syntax'] else 0
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        print(json.dumps({'outcome': 'inbound_filter_audit_incomplete'}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
