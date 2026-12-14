"""Offline watchdog tests; no actual browser, processes, or network."""
import unittest
from unittest.mock import MagicMock, Mock, patch
from nexus_self_heal import SelfHeal, Probe, KEY, local_service_absent
from aml.operational import evidence_snapshot, issue_key

class Store:
    def __init__(self):
        self.settings = {}
        self.events = []
    def get_setting(self,k,d=None):
        return self.settings.get(k,d)
    def set_setting(self,k,v):
        self.settings[k]=v
    def log(self,mid,kind,detail):
        self.events.append((kind,detail))

class ProcessDetectionTests(unittest.TestCase):
    def check_absence(self, processes, tasklist_output=None):
        sock = MagicMock()
        sock.connect_ex.return_value = 10061
        sock.__enter__.return_value = sock
        with patch('nexus_self_heal.socket.socket', return_value=sock), \
             patch('psutil.process_iter', return_value=iter(processes)), \
             patch('nexus_self_heal.subprocess.run') as tasklist:
            if tasklist_output is not None:
                tasklist.return_value.stdout = tasklist_output
            result = local_service_absent()
        return result, tasklist

    def test_protected_process_name_resolved_by_windows(self):
        proc = Mock(pid=236, info={'name': ''})
        absent, tasklist = self.check_absence([proc], '"Secure System","236","Services","0","1 K"\n')
        self.assertTrue(absent)
        tasklist.assert_called_once()

    def test_ollama_and_unresolved_names_prevent_duplicate(self):
        for output in ('"ollama.exe","236","Console","1","1 K"\n',
                       'INFO: No tasks are running which match the specified criteria.\n'):
            with self.subTest(output=output):
                self.assertFalse(self.check_absence([Mock(pid=236, info={'name': None})], output)[0])
        self.assertFalse(self.check_absence([Mock(pid=42, info={'name': 'ollama.exe'})])[0])

    def test_access_denied_name_can_be_resolved(self):
        import psutil
        proc = Mock(pid=236)
        proc.info.get.side_effect = psutil.AccessDenied(236)
        self.assertTrue(self.check_absence([proc], '"Secure System","236","Services","0","1 K"\n')[0])

    def test_tasklist_error_fails_closed(self):
        proc = Mock(pid=236, info={'name': ''})
        sock = MagicMock()
        sock.__enter__.return_value = sock
        sock.connect_ex.return_value = 10061
        with patch('nexus_self_heal.socket.socket', return_value=sock), \
             patch('psutil.process_iter', return_value=iter([proc])), \
             patch('nexus_self_heal.subprocess.run', side_effect=OSError):
            self.assertFalse(local_service_absent())

class SelfHealTests(unittest.TestCase):
    def setUp(self):
        self.now=1000
        self.store=Store()
        self.watch=SelfHeal(self.store,clock=lambda:self.now)
        self.repair=Mock()
    def test_tab_grace_and_dedup(self):
        self.watch.tabs(['COORDONATOR'],{})
        self.assertEqual(self.store.events,[])
        self.now+=91
        self.watch.tabs(['COORDONATOR'],{})
        self.watch.tabs(['COORDONATOR'],{})
        self.assertEqual(len(self.store.events),1)
        self.assertEqual(self.watch.snapshot()['tab:COORDONATOR'],'WARNING')
        self.watch.tabs(['COORDONATOR'],{'COORDONATOR':{'ts':self.now,'stage':'GENERATION_ACTIVE'}})
        self.assertEqual(self.watch.snapshot()['tab:COORDONATOR'],'RECOVERED')
        self.assertIn('Nu confirm finalizarea',self.store.events[-1][1])
    def test_paused_no_tab_warnings(self):
        self.now+=120
        self.watch.tabs(['COORDONATOR'],{},active=False)
        self.assertEqual(self.store.events,[])
    def test_service_first_failure_no_repair(self):
        self.watch.service(lambda:Probe(False,True),self.repair,allow_repair=True)
        self.repair.assert_not_called()
    def test_unknown_service_never_repair(self):
        for _ in range(10):
            self.watch.service(lambda:Probe(False,False),self.repair,allow_repair=True)
        self.repair.assert_not_called()
        self.assertEqual(len(self.store.events),1)
    def test_no_permission_no_repair(self):
        for _ in range(2):
            self.watch.service(lambda:Probe(False,True),self.repair,allow_repair=False)
        self.repair.assert_not_called()
    def test_fresh_permission_required(self):
        self.watch.service(lambda:Probe(False,True),self.repair,allow_repair=True)
        check=Mock(side_effect=[True,False])
        self.watch.service(lambda:Probe(False,True),self.repair,allow_repair=True,verify_allowed=check)
        self.repair.assert_not_called()
    def test_fresh_probe_prevents_unnecessary_repair(self):
        self.watch.service(lambda:Probe(False,True),self.repair,allow_repair=True)
        probe=Mock(side_effect=[Probe(False,True),Probe(True)])
        self.watch.service(probe,self.repair,allow_repair=True)
        self.repair.assert_not_called()
        self.assertEqual(self.watch.snapshot()['ollama'],'RECOVERED')
    def test_verify_effect_after_repair(self):
        self.watch.service(lambda:Probe(False,True),self.repair,allow_repair=True)
        probe=Mock(side_effect=[Probe(False,True),Probe(False,True),Probe(True)])
        self.watch.service(probe,self.repair,allow_repair=True)
        self.repair.assert_called_once()
        self.assertEqual(probe.call_count,3)
        self.assertEqual(self.watch.snapshot()['ollama'],'RECOVERED')
    def test_budget_survives_restart(self):
        probe=lambda:Probe(False,True)
        for _ in range(3): self.watch.service(probe,self.repair,allow_repair=True)
        self.assertEqual(self.repair.call_count,1)
        self.now+=61
        self.watch.service(probe,self.repair,allow_repair=True)
        self.assertEqual(self.repair.call_count,2)
        self.now+=61
        other=SelfHeal(self.store,clock=lambda:self.now)
        for _ in range(3): other.service(probe,self.repair,allow_repair=True)
        self.assertEqual(self.repair.call_count,2)
        self.assertEqual(other.snapshot()['ollama'],'EXHAUSTED')
    def test_exhausted_waits_for_real_recovery(self):
        probe=lambda:Probe(False,True)
        self.watch.service(probe,self.repair,allow_repair=True)
        self.watch.service(probe,self.repair,allow_repair=True)
        self.now+=61
        self.watch.service(probe,self.repair,allow_repair=True)
        self.now+=61
        self.watch.service(probe,self.repair,allow_repair=True)
        self.assertEqual(self.watch.snapshot()['ollama'],'EXHAUSTED')
        self.now+=1000
        self.watch.service(probe,self.repair,allow_repair=True)
        self.assertEqual(self.repair.call_count,2)
        self.watch.service(lambda:Probe(True),self.repair,allow_repair=True)
        self.assertEqual(self.watch.snapshot()['ollama'],'RECOVERED')
        self.watch.service(probe,self.repair,allow_repair=True)
        self.watch.service(probe,self.repair,allow_repair=True)
        self.assertEqual(self.repair.call_count,3)
    def test_sqlite_persistence_without_mission_changes(self):
        from nexus_orchestrator import OrchestratorStore
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            store=OrchestratorStore(tmp)
            try:
                watch=SelfHeal(store,clock=lambda:self.now)
                self.now+=91
                watch.tabs(['COORDONATOR'],{})
                self.assertEqual(store.list_missions(),[])
                self.assertEqual(SelfHeal(store,clock=lambda:self.now).snapshot()['tab:COORDONATOR'],'WARNING')
            finally:
                store.close()
    def test_watchdog_data_is_typed(self):
        snap={'autopilot_enabled':True,'tab_polls':{'COORDONATOR':{'age_s':None}},
              'self_heal':{'tab:COORDONATOR':'WARNING','ollama':'RECOVERED','secret':'private'}}
        ev=evidence_snapshot(snap)
        self.assertNotIn('secret',str(ev))
        self.assertEqual(issue_key(ev),(('COORDONATOR','HEARTBEAT_STALE',0),))
    def test_no_repair_if_second_probe_is_ambiguous(self):
        self.watch.service(lambda:Probe(False,True),self.repair,allow_repair=True)
        self.watch.service(Mock(side_effect=[Probe(False,True),Probe(False,False)]),self.repair,allow_repair=True)
        self.repair.assert_not_called()

class FinalRecoveryTests(unittest.TestCase):
    def test_persistent_cap_even_if_checks_stop_for_hours(self):
        now = [1000]
        store = Store()
        repair = Mock(return_value=True)
        probe = lambda: Probe(False, True)
        first = SelfHeal(store, clock=lambda: now[0])
        for _ in range(2): first.service(probe, repair, allow_repair=True)
        now[0] += 3600
        second = SelfHeal(store, clock=lambda: now[0])
        for _ in range(2): second.service(probe, repair, allow_repair=True)
        self.assertEqual(second.snapshot()['ollama'], 'EXHAUSTED')
        now[0] += 3600
        third = SelfHeal(store, clock=lambda: now[0])
        for _ in range(2): third.service(probe, repair, allow_repair=True)
        self.assertEqual(repair.call_count, 2)
        third.service(lambda: Probe(True), repair, allow_repair=True)
        for _ in range(2): third.service(probe, repair, allow_repair=True)
        self.assertEqual(repair.call_count, 3)

    def test_rolling_limit_across_recovered_incidents(self):
        now = [1000]
        watch = SelfHeal(Store(), clock=lambda: now[0])
        repair = Mock()
        bad = lambda: Probe(False, True)
        for _ in range(2): watch.service(bad, repair, allow_repair=True)
        watch.service(lambda: Probe(True), repair, allow_repair=True)
        now[0] += 61
        for _ in range(2): watch.service(bad, repair, allow_repair=True)
        watch.service(lambda: Probe(True), repair, allow_repair=True)
        now[0] += 61
        for _ in range(2): watch.service(bad, repair, allow_repair=True)
        self.assertEqual(repair.call_count, 2)
        now[0] += 600
        watch.service(bad, repair, allow_repair=True)
        self.assertEqual(repair.call_count, 3)

    def test_read_only_command_and_stale_generation(self):
        from aml.operator_commands import parse_command
        from nexus_self_heal import status_text
        self.assertEqual(parse_command('Stare auto-reparare?'), ('SELF_HEAL_STATUS', ''))
        self.assertIsNone(parse_command('reîncarcă taburile'))
        self.assertEqual(parse_command('întreabă coordonatorul'), ('ASK_COORDINATOR', ''))
        msg = status_text({'autopilot_enabled':False, 'tab_polls':{'ARHITECT_II':{'age_s':100,'stage':'GENERATION_ACTIVE'}}})
        self.assertIn('Autopilot este oprit',msg)
        self.assertIn('starea curentă necunoscută',msg)
        self.assertIn('generare/raționament',msg)
        self.assertIn('nu se retrimit misiuni',msg)

if __name__=='__main__':
    unittest.main()
