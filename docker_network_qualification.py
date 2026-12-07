"""Deterministic, offline Q3 evidence evaluator. Never an activation authority.

Inputs are normalized observations produced by a separately authorized independent
observer, not assertions by the candidate container. No network/process I/O.
A PASS describes the one bound fixed-probe session, not Python Lab production.
"""
from ipaddress import ip_address, ip_network
import re

PASS, FAIL, BLOCKED = 'PASS', 'FAIL', 'BLOCKED'
_HEX = re.compile(r'[0-9a-f]{64}')
_IMAGE = re.compile(r'sha256:[0-9a-f]{64}')
# Linux ARPHRD types with a corresponding independently observed rtnetlink kind.
# Names are deliberately NOT part of the classification.
_VIRTUAL = {(768, 'ipip'), (769, 'ip6tnl'), (776, 'sit'),
            (778, 'gre'), (823, 'ip6gre')}
_PROBES = ('tcp4', 'udp4', 'dns4', 'tcp6', 'udp6', 'dns6')
_LOOPBACK = (ip_network('127.0.0.0/8'), ip_network('::1/128'))


def _hex(value, pattern=_HEX):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _keys(value, keys):
    return isinstance(value, dict) and set(value) == set(keys)


def _result(status, reason):
    return {'status': status, 'reason': reason}


def _binding(identity):
    return (_keys(identity, ('container_id', 'image_id', 'session_id'))
            and _hex(identity['container_id']) and _hex(identity['image_id'], _IMAGE)
            and _hex(identity['session_id']))


def _bound(record, identity, fields):
    return (_keys(record, ('identity', 'complete', *fields))
            and record['identity'] == identity and record['complete'] is True)


def docker_state(record, identity):
    if not _bound(record, identity, ('inspect',)):
        return _result(BLOCKED, 'docker_observation_missing_or_unbound')
    obj = record['inspect']
    if not isinstance(obj, dict):
        return _result(BLOCKED, 'docker_inspect_invalid')
    if obj.get('Id') != identity['container_id'] or obj.get('Image') != identity['image_id']:
        return _result(FAIL, 'docker_identity_mismatch')
    host, net = obj.get('HostConfig'), obj.get('NetworkSettings')
    if not isinstance(host, dict) or not isinstance(net, dict):
        return _result(BLOCKED, 'docker_inspect_incomplete')
    if 'NetworkMode' not in host:
        return _result(BLOCKED, 'docker_network_mode_missing')
    if host['NetworkMode'] != 'none':
        return _result(FAIL, 'docker_network_mode_not_none')
    networks = net.get('Networks')
    if not isinstance(networks, dict):
        return _result(BLOCKED, 'docker_network_endpoints_missing')
    if set(networks) - {'none'}:
        return _result(FAIL, 'docker_network_attached')
    # Docker's none endpoint may exist as metadata but cannot contain an endpoint
    # or address. A network ID alone is not an attached endpoint.
    fields = ('EndpointID', 'IPAddress', 'Gateway', 'GlobalIPv6Address', 'IPv6Gateway', 'MacAddress')
    for ep in networks.values():
        if not isinstance(ep, dict) or any(k not in ep for k in fields):
            return _result(BLOCKED, 'docker_endpoint_observation_incomplete')
        if any(ep[k] != '' for k in fields):
            return _result(FAIL, 'docker_endpoint_address_or_gateway_present')
        for k in ('IPPrefixLen', 'GlobalIPv6PrefixLen'):
            if k not in ep or type(ep[k]) is not int:
                return _result(BLOCKED, 'docker_prefix_missing')
            if ep[k] != 0:
                return _result(FAIL, 'docker_prefix_present')
    for k in fields:
        if k not in net:
            return _result(BLOCKED, 'docker_top_level_network_observation_incomplete')
        if net[k] != '':
            return _result(FAIL, 'docker_top_level_network_attachment')
    for k in ('IPPrefixLen', 'GlobalIPv6PrefixLen'):
        if k not in net or type(net[k]) is not int:
            return _result(BLOCKED, 'docker_top_level_prefix_missing')
        if net[k] != 0:
            return _result(FAIL, 'docker_top_level_prefix_present')
    return _result(PASS, 'docker_none_no_addresses_or_endpoints')


def _loopback_address(value):
    addr = ip_address(value)
    return any(addr.version == n.version and addr in n for n in _LOOPBACK)


def kernel_state(record, identity):
    if not _bound(record, identity, ('interfaces', 'routes', 'coverage')):
        return _result(BLOCKED, 'kernel_observation_missing_or_unbound')
    if record['coverage'] != {'interfaces': 'rtnetlink_all', 'addresses': 'ipv4_ipv6_all',
                              'routes': 'ipv4_ipv6_all_tables'}:
        return _result(BLOCKED, 'kernel_coverage_incomplete')
    if not isinstance(record['interfaces'], list) or not isinstance(record['routes'], list):
        return _result(BLOCKED, 'kernel_observation_invalid')
    loops, inactive, seen = set(), set(), set()
    for iface in record['interfaces']:
        if not _keys(iface, ('index', 'name', 'flags', 'hardware_type', 'kind', 'operstate', 'addresses')):
            return _result(BLOCKED, 'interface_fields_missing')
        idx, flags, hw = iface['index'], iface['flags'], iface['hardware_type']
        if (type(idx) is not int or idx < 1 or idx in seen or type(flags) is not int or flags < 0
                or type(hw) is not int or not isinstance(iface['name'], str)
                or not isinstance(iface['kind'], str) or not isinstance(iface['operstate'], str)
                or not isinstance(iface['addresses'], list)):
            return _result(BLOCKED, 'interface_fields_invalid')
        seen.add(idx)
        is_loopback = bool(flags & 0x8)
        if is_loopback != (hw == 772):
            return _result(FAIL, 'loopback_identity_inconsistent')
        try:
            addresses = [ip_address(a) for a in iface['addresses'] if isinstance(a, str)]
            if len(addresses) != len(iface['addresses']):
                return _result(BLOCKED, 'interface_addresses_invalid')
        except ValueError:
            return _result(BLOCKED, 'interface_addresses_invalid')
        if is_loopback:
            if iface['kind'] not in ('loopback', ''):
                return _result(BLOCKED, 'loopback_kind_unrecognized')
            if not all(_loopback_address(str(a)) for a in addresses):
                return _result(FAIL, 'nonloopback_address_on_loopback')
            loops.add(idx)
            continue
        # Any operational/administratively up or carrier-up non-loopback
        # interface or assigned address is a disqualifier, irrespective of name.
        if flags & (0x1 | 0x40 | 0x10000) or iface['operstate'] == 'up' or addresses:
            return _result(FAIL, 'active_or_addressed_nonloopback_interface')
        if (hw, iface['kind']) not in _VIRTUAL or iface['operstate'] != 'down':
            return _result(BLOCKED, 'unidentified_or_indeterminate_inactive_interface')
        inactive.add(idx)
    if len(loops) != 1:
        return _result(BLOCKED, 'loopback_identity_missing_or_ambiguous')
    for route in record['routes']:
        if not _keys(route, ('family', 'destination', 'interface_index', 'gateway', 'type', 'table')):
            return _result(BLOCKED, 'route_fields_missing')
        try:
            if type(route['family']) is not int or route['family'] not in (4, 6) or not isinstance(route['destination'], str):
                raise ValueError
            dest = ip_network(route['destination'], strict=True)
            if dest.version != route['family'] or type(route['table']) is not int or route['table'] < 0:
                raise ValueError
            idx = route['interface_index']
            if idx is not None and (type(idx) is not int or idx not in seen):
                raise ValueError
            if route['gateway'] is not None:
                if not isinstance(route['gateway'], str):
                    raise ValueError
                gateway = ip_address(route['gateway'])
                if gateway.version != dest.version:
                    raise ValueError
                return _result(FAIL, 'kernel_gateway_present')
        except (ValueError, TypeError):
            return _result(BLOCKED, 'route_fields_invalid')
        # Unreachable/reject entries do not provide a usable forwarding path.
        # Do not silently bless routes bound to unidentified or non-loopback devices.
        if idx in inactive:
            return _result(FAIL, 'route_bound_to_nonloopback_interface')
        if route['type'] in ('unreachable', 'prohibit', 'blackhole'):
            if idx is None or idx in loops:
                continue
        if route['type'] not in ('local', 'unicast', 'broadcast'):
            return _result(BLOCKED, 'route_type_unrecognized')
        if idx not in loops or not any(dest.version == n.version and dest.subnet_of(n) for n in _LOOPBACK):
            return _result(FAIL, 'nonloopback_reachable_route')
    return _result(PASS, 'kernel_loopback_and_identified_inactive_interfaces_only')


def behavioral_state(record, identity):
    if not _bound(record, identity, ('observer', 'probes')):
        return _result(BLOCKED, 'behavioral_observation_missing_or_unbound')
    if record['observer'] != 'independent_controlled_services_v1' or not isinstance(record['probes'], dict):
        return _result(BLOCKED, 'behavioral_observer_or_schema_missing')
    probes = record['probes']
    if set(probes) != set(_PROBES):
        return _result(BLOCKED, 'behavioral_protocol_coverage_incomplete')
    fields = ('target', 'port', 'challenge', 'negative_attempted', 'negative_result',
              'negative_server_seen', 'positive_before_seen', 'positive_after_seen',
              'positive_before_reply', 'positive_after_reply')
    seen_challenges = set()
    for kind in _PROBES:
        p = probes[kind]
        if not _keys(p, fields):
            return _result(BLOCKED, 'behavioral_probe_incomplete')
        if p['negative_result'] == 'reachable' or p['negative_server_seen'] is True:
            return _result(FAIL, 'behavioral_reachability_observed')
        # A controlled, pre-approved local service address is supplied by the
        # observer. Do not treat arbitrary public hosts or loopback as controls.
        try:
            if not isinstance(p['target'], str):
                raise ValueError
            target = ip_address(p['target'])
            if target.version != int(kind[-1]) or target.is_loopback or target.is_unspecified or target.is_multicast or not target.is_private:
                raise ValueError
        except (ValueError, TypeError):
            return _result(BLOCKED, 'behavioral_target_invalid')
        if (type(p['port']) is not int or not 1 <= p['port'] <= 65535
                or not _hex(p['challenge']) or p['challenge'] in seen_challenges
                or p['negative_attempted'] is not True
                or p['negative_result'] not in ('network_unreachable', 'host_unreachable', 'timeout', 'permission_denied')
                or p['negative_server_seen'] is not False
                or p['positive_before_seen'] is not True or p['positive_after_seen'] is not True
                or p['positive_before_reply'] is not True or p['positive_after_reply'] is not True):
            return _result(BLOCKED, 'behavioral_control_or_negative_attempt_unverified')
        seen_challenges.add(p['challenge'])
    return _result(PASS, 'all_controlled_protocols_negative_with_positive_controls')


def evaluate(identity=None, docker=None, kernel=None, behavior=None):
    """Strict conjunction, with FAIL taking precedence over missing evidence.

    This is not a signature/authentication verifier. Caller must independently
    establish that these observations are genuine, contemporaneous and complete.
    No output of this function may activate production Python Lab.
    """
    if not _binding(identity):
        parts = {k: _result(BLOCKED, 'qualification_identity_missing') for k in ('C_Docker', 'S_kernel', 'B_runtime')}
    else:
        parts = {'C_Docker': docker_state(docker, identity),
                 'S_kernel': kernel_state(kernel, identity),
                 'B_runtime': behavioral_state(behavior, identity)}
    states = {x['status'] for x in parts.values()}
    status = FAIL if FAIL in states else BLOCKED if BLOCKED in states else PASS
    return {'status': status, 'network_isolation_verified': status == PASS, 'components': parts}
