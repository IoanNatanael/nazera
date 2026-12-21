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

    def test_poll_time_does_not_supersede_real_limit(self):
        start = self.now
        self.read(A, quota='EXHAUSTED')
        self.now += 5
        self.g.observer = None
        self.assertEqual(self.read(B)['reason'], 'NO_EVIDENCE')
        state = json.loads(self.store.get_setting('guard_r1:D1'))
        self.assertEqual((state['last_limit_at'], state['no_evidence_at']), (start, start+5))
        self.now += 5
        self.g.observer = lambda u,d: dict(self.positive(u,d), at=start+4)
        self.assertTrue(self.read(A)['allowed'])
        after = json.loads(self.store.get_setting('guard_r1:D1'))
        self.assertGreater(after['revision'], state['revision'])
        for stamp in (start+3, start, start-1, start+4):
            self.g.observer = lambda u,d: dict(self.positive(u,d), at=stamp)
            self.assertFalse(self.read(B)['allowed'])
            self.now += 310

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

    def test_reject_stale_uncertain_unmapped_and_replayed_turns(self):
        url = delivery.COORD_URL
        api = '/api/coordinator/'
        request = dict(conversation_url=url, user_msg_id='user1', phase='pending_user')
        body = dict(request, text=json.dumps(dict(status='STOP', missions=[])), msg_id='reply1',
                    completion='copy', structured_only=True)
        self.assertFalse(self.post(api+'ingest', body)[1]['ok'])
        body['witness'] = self.post(api+'turn', request)[1]['witness']
        for change in (dict(completion='stable30'), dict(source_delivery='UNCERTAIN'),
                       dict(conversation_url=url+'other'), dict(msg_id=''), dict(user_msg_id='old')):
            self.assertFalse(self.post(api+'ingest', dict(body, **change))[1]['ok'])
        prior = json.loads(self.store.get_setting('control_turn'))
        prior['at'] -= 301
        self.store.set_setting('control_turn', json.dumps(prior))
        self.assertFalse(self.post(api+'ingest', body)[1]['ok'])
        self.assertFalse(self.post(api+'turn', request)[1]['ok'])
        request['user_msg_id'] = 'user2'
        body.update(user_msg_id='user2', witness=self.post(api+'turn', request)[1]['witness'])
        self.assertTrue(self.post(api+'ingest', body)[1]['ok'])
        replay = self.post(api+'ingest', body)[1]
        self.assertTrue(replay['ok'] and replay['deduplicated'])
        self.assertFalse(self.post(api+'ingest', dict(body, text='different'))[1]['ok'])
        request['user_msg_id'] = 'user3'
        body.update(user_msg_id='user3', witness=self.post(api+'turn', request)[1]['witness'])
        self.assertFalse(self.post(api+'ingest', body)[1]['ok'])

    def test_atomic_control_race_rollback_and_refresh(self):
        import threading
        from unittest.mock import patch
        api = '/api/coordinator/'
        def turn(name, status):
            req = dict(conversation_url=delivery.COORD_URL, user_msg_id=name, phase='pending_user')
            token = self.post(api+'turn', req)[1]['witness']
            return dict(req, witness=token, msg_id='a'+name, completion='copy',
                        text=json.dumps(dict(status=status, missions=[])))
        transactions = []
        self.store.db.set_trace_callback(transactions.append)
        self.addCleanup(self.store.db.set_trace_callback, None)
        old = turn('first', 'CONTINUE')
        entered, release = threading.Event(), threading.Event()
        original = self.store.add_missions
        def delayed(*args, **kwargs):
            if kwargs.get('reply_text') == old['text']:
                entered.set()
                release.wait(4)
            return original(*args, **kwargs)
        with patch.object(self.store, 'add_missions', delayed), ThreadPoolExecutor(1) as pool:
            future = pool.submit(self.post, api+'ingest', old)
            self.assertTrue(entered.wait(2))
            stop = turn('second', 'STOP')
            self.assertTrue(self.post(api+'ingest', stop)[1]['ok'])
            release.set()
            self.assertFalse(future.result()[1]['ok'])
        self.assertEqual(json.loads(self.store.get_setting('coordinator_last_receipt'))['control_status'], 'STOP')
        fresh = turn('third', 'PAUSE')
        self.store.db.execute("CREATE TRIGGER fail_commit BEFORE INSERT ON settings WHEN NEW.key LIKE 'control_commit:%' BEGIN SELECT RAISE(ABORT,'crash'); END")
        self.assertFalse(self.post(api+'ingest', fresh)[1]['ok'])
        self.store.db.execute('DROP TRIGGER fail_commit')
        self.assertEqual(json.loads(self.store.get_setting('coordinator_last_receipt'))['control_status'], 'STOP')
        transactions.clear()
        self.assertTrue(self.post(api+'ingest', fresh)[1]['ok'])
        commit = next(i for i, sql in enumerate(transactions)
                      if sql.startswith('INSERT') and 'control_commit:' in sql)
        begin = max(i for i, sql in enumerate(transactions[:commit]) if sql == 'BEGIN IMMEDIATE')
        batch = transactions[begin:commit]
        self.assertFalse(any(sql in ('COMMIT','ROLLBACK') for sql in batch))
        for key in ('control_turn', 'coordinator_last_receipt'):
            self.assertTrue(any(sql.startswith('SELECT') and key in sql for sql in batch))
            self.assertTrue(any(sql.startswith('INSERT') and key in sql for sql in batch))
        self.assertIn('COMMIT', transactions[commit:])
        self.assertTrue(self.post(api+'ingest', json.loads(json.dumps(fresh)))[1]['deduplicated'])
        self.assertFalse(self.post(api+'local_hold', dict(status='CONTINUE', confirm='VERIFICAT'))[1]['ok'])
        self.assertTrue(self.post(api+'local_hold', dict(status='STOP', confirm='VERIFICAT'))[1]['ok'])

    def test_lost_turn_response_and_local_hold_fences(self):
        api = '/api/coordinator/'
        req = dict(conversation_url=delivery.COORD_URL, user_msg_id='reload',
                   request_id='same-request', phase='pending_user')
        witness = self.post(api+'turn', req)[1]['witness']
        self.assertEqual(self.post(api+'turn', req)[1]['witness'], witness)
        self.assertFalse(self.post(api+'turn', dict(req, request_id='other'))[1]['ok'])
        self.store.add_missions([dict(id=i, agent='WORKER_GPT_I', scope='REVIEW',
                                      prompt='test '+i) for i in ('NX-A','NX-B')], auto_approve=True)
        self.assertTrue(self.store.mark_dispatched('NX-A'))
        self.store.set_setting('delivery_authority:REP-R2', json.dumps(dict(
            origin=delivery.COORD_URL, seq=0, hash='')))
        for status in ('STOP','PAUSE'):
            self.assertTrue(self.post(api+'local_hold', dict(status=status, confirm='VERIFICAT'))[1]['ok'])
        self.assertEqual(self.store.get('NX-A')['state'], 'DISPATCHED')
        self.assertFalse(self.store.mark_dispatched('NX-B'))
        self.assertFalse(self.post(api+'turn', req)[1]['ok'])
        import hashlib
        reply = '{"status":"CONTINUE","missions":[]}'
        digest = hashlib.sha256(reply.encode()).hexdigest()
        for rid in ('REP-R2','SYNC-MISSING'):
            with self.assertRaisesRegex(ValueError, 'authority'):
                self.store.add_missions([], report_reply=('report_reply:'+rid, digest),
                    decision=dict(structured=True,status='CONTINUE'), decision_digest=digest,
                    decision_origin=delivery.COORD_URL, reply_text=reply)
            self.assertFalse(self.store.get_setting('report_reply:'+rid))
        self.assertEqual(json.loads(self.store.get_setting('coordinator_last_receipt'))['control_status'], 'STOP')

    def test_deferred_resume_cannot_replace_new_hold(self):
        import hashlib
        rid = 'SYNC-R2'
        report = dict(id=rid, mission_ids=[])
        reply = '{"status":"CONTINUE","missions":[]}'
        digest = hashlib.sha256(reply.encode()).hexdigest()
        self.store.set_setting('deferred_report:'+rid, json.dumps(report))
        self.store.set_setting('deferred_reply:'+rid+':'+digest, reply)
        self.store.set_setting('delivery_authority:'+rid, json.dumps(dict(
            origin=delivery.COORD_URL, seq=0, hash='')))
        self.assertTrue(self.post('/api/coordinator/local_hold',
                                  dict(status='STOP', confirm='VERIFICAT'))[1]['ok'])
        with self.assertRaisesRegex(ValueError, 'Autoritatea'):
            self.store.add_missions([], report_reply=('report_reply:'+rid, digest),
                verified_deferred=report, decision=dict(structured=True,status='CONTINUE'),
                decision_digest=digest, decision_origin=delivery.COORD_URL, reply_text=reply)
        self.assertFalse(self.store.get_setting('report_reply:'+rid))
        self.assertEqual(json.loads(self.store.get_setting('coordinator_last_receipt'))['control_status'], 'STOP')

    def test_http_origin_rejected_before_body(self):
        from urllib.request import Request, urlopen
        from urllib.error import HTTPError
        for path in ('coordinator/turn', 'coordinator/ingest', 'coordinator/reconcile_deferred',
                     'worker/recover_result'):
            for origin in ('null', 'https://untrusted.invalid', 'chrome-extension://'+'z'*32):
                req = Request(f'http://127.0.0.1:{self.bridge.port}/api/'+path, data=b'bad',
                              headers={'Origin': origin})
                with self.assertRaises(HTTPError) as err:
                    urlopen(req, timeout=3)
                self.assertEqual(err.exception.code, 403)
                err.exception.close()

    def test_standby_control_without_intent(self):
        url = delivery.COORD_URL
        self.ap._queue_report('REP-HOLD','synthetic',[])
        rep = dict(self.ap.pending_report)
        old = self.poll(url, caps='', bridge_version='0.9.22.9')
        self.assertEqual(old['action'], 'watch_coordinator')
        self.assertNotIn('text', old)
        for status in ('STOP','PAUSE','CONTINUE'):
            self.assertEqual(self.poll(url,guard_hold=1,observe=1)['action'],'guard_standby')
            _, turn = self.post('/api/coordinator/turn', dict(conversation_url=url,
                phase='pending_user', user_msg_id='u'+status))
            _, response = self.post('/api/coordinator/ingest',dict(conversation_url=url,
                user_msg_id='u'+status, msg_id='a'+status, completion='copy', witness=turn['witness'],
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
