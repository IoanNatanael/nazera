import tempfile, time, unittest
from pathlib import Path
import engine as e
from wind_demo import simulate,verify
from storage_fixtures import isolated_storage

class EngineTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(isolated_storage(self.data))

    def wait(self,mid,states):
        for _ in range(300):
            m=e.get(mid)
            if m['status'] in states and mid not in e.ACTIVE:return m
            time.sleep(.02)
        self.fail('timeout')
    def test_demo_end_to_end(self):
        m=e.create('Test AWE','demo',[]); mid=m['id']; m=self.wait(mid,{'approval','failed'}); self.assertEqual(m['status'],'approval'); e.start(mid); m=self.wait(mid,{'done','failed'}); self.assertEqual(m['status'],'done'); self.assertEqual(len([t for t in m['tasks'] if t['status']=='done']),4); self.assertIn('wind.csv',e.artifacts(mid)); self.assertIn('final_report.md',e.artifacts(mid)); self.assertIn('7/7',verify(e.workspace(mid)/'wind.csv'))
    def test_validation(self):
        a={'id':'one','title':'t','prompt':'p','provider':'ollama','deps':[]}; b={**a,'id':'two','deps':['one']}; self.assertEqual(len(e.validate_plan({'tasks':[a,b]},[])),2)
        for bad in [{**b,'deps':['two']},{**b,'provider':'codex'},{**b,'id':'../foo'},{**b,'id':'one'}]:
            with self.assertRaises(ValueError):e.validate_plan({'tasks':[a,bad]},[])
    def test_wind(self):
        rows=simulate(self.data/'test.csv');self.assertEqual(len(rows),7);self.assertAlmostEqual(rows[0]['density_kg_m3'],1.2133,places=3);self.assertIn('7/7',verify(self.data/'test.csv'))
    def test_invalid_workspace(self):
        with self.assertRaises(ValueError):e.workspace('../secret')
    def test_invalid_goal(self):
        with self.assertRaises(ValueError):e.create('','demo',[])
if __name__=='__main__': unittest.main()
