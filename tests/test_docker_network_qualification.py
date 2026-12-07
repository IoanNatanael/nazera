"""Synthetic Q3-NET-01--04 and mutation controls, no Docker/network I/O."""
import unittest
from docker_network_qualification import evaluate, PASS, FAIL, BLOCKED


def fixture(virtual=False):
    identity = {'container_id': 'a'*64, 'image_id': 'sha256:'+'b'*64, 'session_id': 'c'*64}
    ep = dict(EndpointID='', IPAddress='', Gateway='', GlobalIPv6Address='', IPv6Gateway='',
              MacAddress='', IPPrefixLen=0, GlobalIPv6PrefixLen=0)
    def bound(**fields):
        return {'identity': dict(identity), 'complete': True, **fields}
    docker = bound(inspect={'Id': identity['container_id'], 'Image': identity['image_id'],
        'HostConfig': {'NetworkMode': 'none'}, 'NetworkSettings': {**ep, 'Networks': {'none': dict(ep)}}})
    interfaces = [dict(index=1, name='lo', flags=0x10049, hardware_type=772, kind='loopback',
                       operstate='unknown', addresses=['127.0.0.1', '::1'])]
    if virtual:
        interfaces.append(dict(index=2, name='arbitrary-label', flags=0x80,
            hardware_type=776, kind='sit', operstate='down', addresses=[]))
    routes = [dict(family=4, destination='127.0.0.0/8', interface_index=1,
                   gateway=None, type='local', table=255),
              dict(family=6, destination='::1/128', interface_index=1,
                   gateway=None, type='local', table=255),
              dict(family=6, destination='::/0', interface_index=1,
                   gateway=None, type='unreachable', table=255)]
    kernel = bound(interfaces=interfaces, routes=routes, coverage={'interfaces': 'rtnetlink_all',
                   'addresses': 'ipv4_ipv6_all', 'routes': 'ipv4_ipv6_all_tables'})
    behavior = bound(observer='independent_controlled_services_v1', probes={
        k: dict(target='192.168.77.2' if k[-1]=='4' else 'fd00:77::2', port=41000+i,
                challenge=format(i+1, '064x'), negative_attempted=True,
                negative_result='network_unreachable', negative_server_seen=False,
                positive_before_seen=True, positive_after_seen=True,
                positive_before_reply=True, positive_after_reply=True)
        for i,k in enumerate(('tcp4','udp4','dns4','tcp6','udp6','dns6'))})
    return identity, docker, kernel, behavior


class Q3NetworkTests(unittest.TestCase):
    def assertVerdict(self, fields, status):
        r = evaluate(*fields)
        self.assertEqual(r['status'], status, r)
        self.assertIs(r['network_isolation_verified'], status == PASS)
        return r

    def test_q3_net_01_loopback_all_three_independent_evidence_classes(self):
        r = self.assertVerdict(fixture(), PASS)
        self.assertEqual({v['status'] for v in r['components'].values()}, {PASS})

    def test_q3_net_02_identified_inactive_virtual_interface_not_by_name(self):
        fields = fixture(True)
        self.assertVerdict(fields, PASS)
        fields[2]['interfaces'][1]['name'] = 'eth0'
        self.assertVerdict(fields, PASS)
        fields[2]['interfaces'][1]['kind'] = 'unknown'
        self.assertVerdict(fields, BLOCKED)
        fields[2]['interfaces'][1]['name'] = 'sit0'
        self.assertVerdict(fields, BLOCKED)

    def test_q3_net_03_external_network_route_or_interface_fail(self):
        for mutation in ('bridge', 'endpoint', 'address', 'up', 'route4', 'route6', 'gateway', 'reachable', 'packet'):
            with self.subTest(mutation=mutation):
                f = fixture(True)
                if mutation == 'bridge': f[1]['inspect']['HostConfig']['NetworkMode'] = 'bridge'
                elif mutation == 'endpoint': f[1]['inspect']['NetworkSettings']['Networks']['none']['EndpointID'] = 'not-empty'
                elif mutation == 'address': f[2]['interfaces'][1]['addresses'] = ['192.168.0.7']
                elif mutation == 'up': f[2]['interfaces'][1]['flags'] |= 1
                elif mutation in ('route4','route6'):
                    f[2]['routes'].append(dict(family=4 if mutation=='route4' else 6,
                        destination='0.0.0.0/0' if mutation=='route4' else '::/0', interface_index=1,
                        gateway=None, type='unicast', table=254))
                elif mutation == 'gateway': f[2]['routes'][0]['gateway'] = '192.168.0.1'
                elif mutation == 'reachable': f[3]['probes']['tcp4']['negative_result'] = 'reachable'
                else: f[3]['probes']['dns6']['negative_server_seen'] = True
                self.assertVerdict(f, FAIL)

    def test_q3_net_04_missing_unknown_or_unbound_never_pass(self):
        for i in range(4):
            with self.subTest(missing_component=i):
                f = list(fixture());f[i] = None
                self.assertVerdict(f, BLOCKED)
        mutations = [
            (1, lambda x: x['inspect']['NetworkSettings'].pop('IPAddress')),
            (2, lambda x: x['coverage'].update(routes='ipv4_only')),
            (2, lambda x: x['interfaces'][0].pop('flags')),
            (2, lambda x: x['interfaces'].clear()),
            (3, lambda x: x['probes'].pop('dns6')),
            (3, lambda x: x['probes']['udp4'].update(positive_before_seen=False)),
            (3, lambda x: x['probes']['tcp4'].update(negative_attempted=1)),
            (3, lambda x: x['probes']['tcp4'].update(target='127.0.0.1')),
            (3, lambda x: x['probes']['tcp4'].update(target=123)),
            (3, lambda x: x['probes']['tcp4'].update(negative_result='connection_refused')),
            (3, lambda x: x.update(complete=1)),
            (3, lambda x: x['probes']['tcp4'].update(negative_server_seen=None)),
            (3, lambda x: x.update(observer='candidate_self_report')),
            (3, lambda x: x['identity'].update(session_id='d'*64)),
            (3, lambda x: x['probes']['tcp4'].update(challenge=x['probes']['udp4']['challenge'])),
        ]
        for i, mutate in mutations:
            with self.subTest(component=i, mutation=mutate):
                f = fixture();mutate(f[i]);self.assertVerdict(f, BLOCKED)

    def test_confirmed_failure_takes_precedence_over_missing_other_evidence(self):
        f = list(fixture());f[1]['inspect']['HostConfig']['NetworkMode']='host';f[3]=None
        self.assertVerdict(f, FAIL)

    def test_legacy_observation_does_not_establish_network(self):
        self.assertVerdict((None, None, None, None), BLOCKED)

    def test_each_behavior_control_is_required(self):
        for protocol in ('tcp4','udp4','dns4','tcp6','udp6','dns6'):
            for field in ('negative_attempted','positive_before_seen','positive_after_seen','positive_before_reply','positive_after_reply'):
                with self.subTest(protocol=protocol, field=field):
                    f=fixture();f[3]['probes'][protocol][field]=False
                    self.assertVerdict(f, BLOCKED)

    def test_evaluator_mutations_killed(self):
        # Execute deliberately weakened source in an isolated module namespace.
        # The controls must detect an actual false-positive, not merely a changed hash.
        import docker_network_qualification as q
        from pathlib import Path
        source=Path(q.__file__).read_text(encoding='utf-8')
        cases=[
            ("status = FAIL if FAIL in states else BLOCKED if BLOCKED in states else PASS", "status = PASS", (None,None,None,None)),
            ("if host['NetworkMode'] != 'none':", "if False:", self._bridge()),
            ("if (hw, iface['kind']) not in _VIRTUAL or iface['operstate'] != 'down':", "if False:", self._unidentified()),
            ("if flags & (0x1 | 0x40 | 0x10000) or iface['operstate'] == 'up' or addresses:", "if False:", self._addressed()),
            ("or p['positive_before_seen'] is not True or p['positive_after_seen'] is not True", "or False", self._dead_control()),
        ]
        for old,new,fields in cases:
            with self.subTest(old=old):
                self.assertEqual(source.count(old),1)
                ns={};exec(compile(source.replace(old,new),'<synthetic-mutant>','exec'),ns)
                self.assertFalse(evaluate(*fields)['network_isolation_verified'])
                self.assertTrue(ns['evaluate'](*fields)['network_isolation_verified'])

    @staticmethod
    def _bridge():
        f=fixture();f[1]['inspect']['HostConfig']['NetworkMode']='bridge';return f
    @staticmethod
    def _unidentified():
        f=fixture(True);f[2]['interfaces'][1]['kind']='unknown';return f
    @staticmethod
    def _addressed():
        f=fixture(True);f[2]['interfaces'][1]['addresses']=['192.168.0.7'];return f
    @staticmethod
    def _dead_control():
        f=fixture();f[3]['probes']['udp4']['positive_before_seen']=False;return f

if __name__ == '__main__': unittest.main()
