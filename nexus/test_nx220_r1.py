"""NX-220-R1. Loopback and synthetic observations only."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from nexus_guard_r1 import CAPS, VERSION, DomainGuard
from nexus_orchestrator import OrchestratorStore, manual_codex_allowed
import test_nx212_delivery_reliability as delivery
import nx220_fixture

A, B, C = ['https://chatgpt.com/c/' + x for x in ('aa','bb','cc')]


class Domains(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.now = 100
        self.open()

    def open(self):
        self.store = OrchestratorStore(self.root)
        self.addCleanup(self.store.close)
        self.g = DomainGuard(self.store, lambda: self.now)
        for url in (A, B, C):
            self.g.bind(url, 'D2' if url == C else 'D1')
        self.g.observer = self.positive

    def positive(self, url, domain):
        return dict(url=url, domain=domain, available=True, at=self.now)

    def packet(self, url, **kw):
        base = dict(bridge_version=VERSION, caps=CAPS, schema='reasoning_guard_v1', reasoning='instant',
                    confidence='UI_ONLY', ui='yes', checked=self.now*1000,
                    origin=url, model='instant', reason='OK', quota='NO_VISIBLE_LIMIT')
        return dict(base, **kw)

    def read(self, url, **kw):
        return self.g.check(url, self.packet(url, **kw))

    def test_domain_restart_and_rotation(self):
        self.assertEqual(self.read(A, quota='EXHAUSTED')['reason'], 'EXHAUSTED')
        self.assertFalse(self.read(B)['allowed'])
        self.assertTrue(self.read(C)['allowed'])
        self.assertFalse(self.read('unknown')['allowed'])
        self.store.close()
        self.open()
        self.assertEqual(self.read(B)['reason'], 'BACKOFF')
        self.assertFalse(self.g.check(C, self.packet(C), rotation_origin=A)['allowed'])
        with self.assertRaises(ValueError):
            self.g.bind(A, 'D2')

    def test_concurrent_and_control_fences(self):
        def arm(url):
            p = self.packet(url, epoch=epoch[url], target=url[-1])
            return self.g.check(url, p, attempt=url[-1])['allowed']
        epoch = {url:self.read(url)['epoch'] for url in (A,B)}
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(arm, (A,B))), 1)
        self.now += 6
        for status in ('STOP','PAUSE','CONTINUE'):
            self.store.set_setting('coordinator_last_receipt',json.dumps({'control_status':status}))
            self.assertFalse(arm(A))
        self.assertTrue(self.read(A)['allowed'])

    def test_recovery_requires_positive_fresh_bound_evidence(self):
        self.read(A, quota='CREDITS')
        for change in (None, dict(at=0), dict(domain='D2'), dict(url=B), dict(available=False)):
            self.now += 310
            self.g.observer = lambda u,d: None if change is None else dict(self.positive(u,d), **change)
            self.assertFalse(self.read(A)['allowed'])
            self.assertEqual(self.read(A)['reason'],'BACKOFF')
        self.now += 310
        self.g.observer = self.positive
        self.assertTrue(self.read(B)['allowed'])
        self.assertFalse(self.read(A, checked=1)['allowed'])

    def test_six_hours_restart_controls_audit(self):
        admitted = 0
        for sec in range(0,21600,3):
            self.now = 100+sec
            if sec in (3600,10800):
                self.read(A, quota='EXHAUSTED')
                self.read(C, quota='TEMPORARY')
            if sec in (3603,10803):
                self.store.close()
                self.open()
            if sec in (3606,10806,3900,11100):
                status = {3606:'STOP',10806:'PAUSE'}.get(sec,'CONTINUE')
                self.store.set_setting('coordinator_last_receipt',json.dumps(dict(control_status=status)))
            mode = 'unknown' if 14400 <= sec < 14520 else 'instant'
            result = self.read(B, model=mode)
            expected = not (3600<=sec<3900 or 10800<=sec<11100 or 14400<=sec<14520)
            self.assertEqual(result['allowed'],expected,sec)
            admitted += int(result['allowed'])
        self.assertEqual(admitted,6960)
        self.store.close()
        self.open()
        events = list(self.store.db.execute("SELECT event,detail FROM events WHERE event LIKE 'GUARD_%'"))
        details = ' '.join(x[1] for x in events)
        for item in ('standby_s=300','EXHAUSTED','CONTROL','unknown',VERSION):
            self.assertIn(item, details)
        self.assertNotIn('chatgpt.com',details)

    def test_bad_evidence_and_replay(self):
        for change in (dict(confidence='INSUFFICIENT'), dict(reasoning='high'), dict(ui='no'),
                       dict(schema='old'), dict(origin=B), dict(checked=1)):
            self.assertFalse(self.read(A, **change)['allowed'])
        epoch = self.read(A)['epoch']
        self.read(B, quota='LOCKED')
        self.now += 30
        packet = self.packet(A, target='x', epoch=epoch)
        self.assertFalse(self.g.check(A, packet, attempt='x')['allowed'])
        self.g.observer = None
        self.assertFalse(self.read(A)['allowed'])
        self.assertFalse(self.read(B)['allowed'])

    def test_policy_restart(self):
        self.store.set_setting('manual_codex_policy', 'ALLOW')
        self.assertTrue(manual_codex_allowed(self.store))
        self.store.close()
        with patch.dict(os.environ, NEXUS_PRIMARY_CODEX_MANUAL='DENY'):
            self.open()
            self.assertFalse(manual_codex_allowed(self.store))
            self.store.close()
        self.open()
        self.assertFalse(manual_codex_allowed(self.store))


class Control(unittest.TestCase):
    setUp = delivery.NX212DeliveryReliabilityTests.setUp
    _cleanup_runtime = delivery.NX212DeliveryReliabilityTests._cleanup_runtime
    post = delivery.NX212DeliveryReliabilityTests._http_post
    poll = delivery.NX212DeliveryReliabilityTests._http_poll

    def test_standby_control_without_intent(self):
        url = delivery.COORD_URL
        self.ap._queue_report('REP-HOLD','synthetic',[])
        rep = dict(self.ap.pending_report)
        old = self.poll(url, caps='', bridge_version='0.9.22.9')
        self.assertEqual(old['action'], 'watch_coordinator')
        self.assertNotIn('text', old)
        for status in ('STOP','PAUSE','CONTINUE'):
            self.assertEqual(self.poll(url,guard_hold=1,observe=1)['action'],'guard_standby')
            _, response = self.post('/api/coordinator/ingest',dict(conversation_url=url,
                structured_only=True,dedup=True,text=json.dumps(dict(status=status,missions=[]))))
            self.assertTrue(response['ok'])
            receipt = json.loads(self.store.get_setting('coordinator_last_receipt'))
            self.assertEqual(receipt['control_status'],status)
            self.assertFalse(self.store.get_setting('delivery_intent:REP-HOLD'))
            self.assertEqual(rep, self.ap.pending_report)

    def test_old_bridge_no_claim_no_arm(self):
        url = delivery.WORKER_URL
        self.store.add_missions([dict(id='NX-X',agent='WORKER_GPT_I',scope='REVIEW',
                                      prompt='test')],auto_approve=True)
        for params in (dict(bridge_version='0.9.22.9'), dict(caps='')):
            self.assertNotEqual(self.poll(url, **params)['action'],'send_prompt')
        req = self.poll(url)
        aid = req['attempt_id']
        _, result = self.post('/api/autopilot/send_intent',dict(delivery_id=aid,mission_id='NX-X',
                              conversation_url=url,guard=dict(caps='legacy')))
        self.assertFalse(result.get('granted'))
        self.assertFalse(self.store.get_setting('delivery_intent:'+aid))
