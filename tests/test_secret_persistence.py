import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import engine
import autonomous_engine as ae
import export_guard as g
import semantic_memory as sm
import model_registry as registry
import execution_authority as auth
from storage_fixtures import isolated_storage

class PersistenceSecretTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(isolated_storage(self.root))
        self.marker='fixture-only-private-value'
        self.enterContext(patch.object(g,'known_secrets',return_value={self.marker}))

    def test_goal_rejected_before_disk_or_checkpoint(self):
        for create in (lambda goal:engine.create(goal,'demo',[]),lambda goal:ae.create(goal)):
            with self.assertRaises(PermissionError):create(self.marker)
        self.assertFalse((self.root/'workspaces').exists())
        self.assertFalse((self.root/'autonomous').exists())
        m=ae.create('ordinary synthetic goal')
        self.assertEqual(ae.get(m['id'])['goal'],'ordinary synthetic goal')

    def test_persistence_guard_rejects_unsanitized_mission_state(self):
        m={'id':'0123456789ab','status':'failed','events':[],'tasks':[{'error':self.marker}]}
        with self.assertRaises(PermissionError):engine.save(m)
        m['tasks'][0]['error']=g.diagnostic(self.marker)
        engine.save(m)
        self.assertNotIn(self.marker,engine.get(m['id'])['tasks'][0]['error'])
        self.assertNotIn(self.marker.encode(),(self.root/'studio.sqlite').read_bytes())

    def test_memory_and_registry_do_not_persist_known_secret(self):
        with patch.object(sm,'embed_local') as network:
            with self.assertRaises(PermissionError):sm.add('fixture',self.marker,embed=lambda x:network(x))
            network.assert_not_called()
        with self.assertRaises(PermissionError):registry.set_profile('fixture',{'math':3},self.marker)
        self.assertFalse(registry.path().exists())
        self.assertEqual(registry.set_profile('fixture',{'math':3},'safe note')['notes'],'safe note')

    def test_registry_unavailable_fails_closed_before_writes(self):
        with patch.object(g,'known_secrets',side_effect=RuntimeError('synthetic')):
            with self.assertRaises(PermissionError):ae.create('ordinary')
            with self.assertRaises(PermissionError):registry.set_profile('fixture',{'math':3},'safe note')
            self.assertEqual(g.diagnostic(self.marker),'[diagnostic withheld]')
        self.assertFalse(registry.path().exists())

    def test_native_log_and_artifact_known_secret_withheld(self):
        import engineering_execution as ex
        import engineering_runtime as rt
        import sys,time
        scratch=self.root/'scratch';scratch.mkdir()
        output=self.root/'output';output.mkdir()
        runner=rt.Runner(scratch,output/'logs',time.monotonic()+30)
        with self.assertRaises(rt.EngineeringFailure):
            runner._call_impl(Path(sys.executable),['-c','print('+repr(self.marker)+')'],scratch,'rejected')
        self.assertFalse((output/'logs'/'rejected.log').exists())
        self.assertIn('synthetic ordinary',runner._call_impl(Path(sys.executable),['-c',"print('synthetic ordinary')"],scratch,'accepted'))
        self.assertIn(b'synthetic ordinary',(output/'logs'/'accepted.log').read_bytes())
        artifact=scratch/'result.txt';artifact.write_text(self.marker,encoding='utf-8')
        with self.assertRaises(rt.EngineeringFailure):ex.publish([artifact],scratch,output)
        self.assertFalse((output/'artifacts').exists())
        artifact.write_text('ordinary synthetic artifact',encoding='utf-8')
        self.assertEqual(len(ex.publish([artifact],scratch,output)),1)
