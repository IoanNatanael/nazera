"""PREPARED: exact checkout/local synthetic profile only; no SHADOW/ACTIVE.
Run separately from detached component tests. Never use a personal profile.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import sqlite3
import threading
import time
import unittest
from unittest.mock import patch
import test_learning_host_integration as original
import learning_host as host
import execution_authority as authority
from security_control import SecurityDenied,LAUNCH_GATE

class LocalHostReconciliationTests(unittest.TestCase):
    setUp=original.HostIntegrationTests.setUp
    configure=original.HostIntegrationTests.configure
    mission=original.HostIntegrationTests.mission
    def test_committed_receipt_recovery_after_restart(self):
        self.configure();self.mission();rid='a'*32
        report=host.observe(request_id=rid)
        spent=host.audit_summary()['budget']['charged']['learning']
        authority.startup_recover()
        with patch.object(host,'_guarded_core',side_effect=AssertionError('replayed committed effect')):
            self.assertEqual(host.observe(request_id=rid),report)
        self.assertEqual(host.audit_summary()['budget']['charged']['learning'],spent)
        with self.assertRaises(SecurityDenied):host.observe(request_id=rid,limit=1)
    def test_deterministic_pre_effect_failure_no_uncertain(self):
        self.configure()
        with self.assertRaises(SecurityDenied):host.backup(request_id='b'*32)
        audit=host.audit_summary()
        self.assertEqual(audit['operations'].get('CANCELLED'),1)
        self.assertFalse(audit['reconciliation_required'])
        self.assertEqual(audit['budget']['charged']['learning']['actions'],1)
        self.assertFalse(self.db.exists())
    def test_status_belongs_to_actual_failed_operation(self):
        self.configure();self.mission();good=host.observe(request_id='a'*32)
        with patch.object(host,'_profile',side_effect=SecurityDenied('synthetic pre-effect denial')):
            with self.assertRaises(SecurityDenied):host.observe(request_id='b'*32)
        s=host.status()
        self.assertEqual(s['last_result']['operation'],s['last_operation'])
        self.assertNotEqual(s['last_operation'],good['operation'])
        self.assertEqual(s['last_result']['state'],'CANCELLED')
    def test_contention_gate_no_late_admission(self):
        self.configure();ready=threading.Event();release=threading.Event()
        def holder():
            with LAUNCH_GATE:ready.set();release.wait(15)
        t=threading.Thread(target=holder);t.start()
        try:
            self.assertTrue(ready.wait(2));start=time.monotonic()
            with self.assertRaises(SecurityDenied):host.observe(duration_ms=host.MIN_DURATION,request_id='c'*32)
            print('HOST-II-04 gate wait seconds:',time.monotonic()-start)
        finally:release.set();t.join(16)
        self.assertFalse(t.is_alive())
        self.assertEqual(host.audit_summary()['budget']['charged']['learning']['actions'],0)
    def test_expiry_before_core_effect(self):
        self.configure();real=host._profile
        def delay(session,**kw):
            time.sleep(max(0,session.deadline_mono-time.monotonic())+.05)
            return real(session,**kw)
        with patch.object(host,'_profile',side_effect=delay):
            with self.assertRaises(SecurityDenied):host.observe(duration_ms=host.MIN_DURATION,request_id='d'*32)
        self.assertFalse(self.db.exists())
        self.assertEqual(host.audit_summary()['operations'].get('CANCELLED'),1)
    def test_emergency_stop_signal_and_persistence_latency(self):
        self.configure();self.mission();entered=threading.Event();release=threading.Event()
        import experience_journal
        real=experience_journal.ExperienceReader.read_after
        def pause(reader,*a,**kw):
            value=real(reader,*a,**kw);entered.set();release.wait(5);return value
        with patch.object(experience_journal.ExperienceReader,'read_after',pause),ThreadPoolExecutor(max_workers=2) as pool:
            observation=pool.submit(host.observe,request_id='e'*32)
            try:
                self.assertTrue(entered.wait(5));start=time.monotonic()
                stopping=pool.submit(authority.emergency_stop)
                deadline=start+5
                while not authority.is_stopped() and time.monotonic()<deadline:time.sleep(.005)
                self.assertTrue(authority.is_stopped());signal_elapsed=time.monotonic()-start
            finally:release.set()
            result=stopping.result(timeout=30)
            print('HOST-II-04 stop latency seconds:',json.dumps({'signal':signal_elapsed,'persistence_return':time.monotonic()-start}))
            self.assertTrue(result['stopped']);self.assertTrue(result['persisted'])
            with self.assertRaises(Exception):observation.result(timeout=30)
        if self.db.exists():
            with closing(sqlite3.connect(self.db)) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM experience').fetchone()[0],0)
        self.assertTrue(authority.is_stopped())
