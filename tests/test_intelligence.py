import json,tempfile,unittest,io
from pathlib import Path
from unittest.mock import patch
import engineering_suite as s, intelligence_lab as il, model_registry as registry, quotas, gemini_api as g
from storage_fixtures import isolated_storage

class Intelligence(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))
    def test_numeric_references(self):
        self.assertAlmostEqual(s.REFS['E02']['q_ls'],24**.5)
        self.assertAlmostEqual(s.REFS['E03']['energy_kwh'],(24.5+56+162+24)/60)
        self.assertAlmostEqual(s.REFS['E03']['capped_kwh'],(24.5-7/6+56-3.5+108+24)/60)
        self.assertAlmostEqual(s.REFS['E06']['usable_wh'],158.4)
        self.assertAlmostEqual(s.REFS['E06']['required_wh'],223.2)
        for tid,ref in s.REFS.items():self.assertEqual(il.evaluate(tid,json.dumps(ref))['automatic'],40 if tid=='E10' else s.RUBRICS[tid][0])
    def test_no_grade_no_overall_no_routing(self):
        m='gemini-4-hydrogen';r=il.store('gemini',m,'E07',json.dumps(s.REFS['E07']))
        self.assertIsNone(il.get(r['id'])['score']);self.assertEqual(il.approved(),[])
        self.assertIsNone(il.profiles()[0]['overall']);self.assertEqual(il.profiles()[0]['scores'],{})
        self.assertEqual(len(il.blind_packet()['items']),1);self.assertNotIn(m,json.dumps(il.blind_packet()))
        with self.assertRaises(ValueError):il.grade(r['id'],21,'Too many')
        result=il.grade(r['id'],19,'Reviewed timing and risks');self.assertEqual(result['score'],99)
        prof=il.profiles()[0];il.approve(prof['id']);self.assertIn(m,il.memory_prompt());self.assertTrue((il.storage()/'agent_memory.json').is_file());il.revoke(prof['model_key']);self.assertEqual(il.memory_prompt(),'')
    def test_approval_router(self):
        m='gemini-4-hydrogen';ts=[]
        for i,role in enumerate(['research','math','coding','economics','review']):ts.append(dict(id='t'+str(i),role=role,deps=[] if i<4 else ['t0','t1'],calls=1,deliverable='artifact'))
        r=il.store('gemini',m,'E08',json.dumps({'tasks':ts}));self.assertEqual(r['evaluation']['automatic'],50)
        il.grade(r['id'],45,'Review complete');allow={m,'gemma-4-31b-it'};self.assertEqual(quotas.route('planning','balanced',allow)[0],'gemma-4-31b-it');il.approve(il.profiles()[0]['id']);self.assertEqual(quotas.route('planning','balanced',allow)[0],m)
        self.assertEqual(quotas.route('planning','balanced',{'gemma-4-31b-it'}),['gemma-4-31b-it'])
    def test_dag_budget_cycles(self):
        t={'id':'a','role':'math','deps':['b'],'calls':9,'deliverable':'result'};u={'id':'b','role':'review','deps':['a'],'calls':1,'deliverable':'review'};checks=il.dag_checks({'tasks':[t,u]});self.assertFalse(checks['acyclic']);self.assertFalse(checks['budget'])
    def test_no_docker_no_host_execution(self):
        with patch.object(il.python_lab,'status',return_value={'ready':False,'reason':'No Docker'}),patch.object(il.python_lab,'run') as run:
            r=il.evaluate('E01','{"code":"raise Exception(123)"}');self.assertIsNone(r['automatic']);self.assertEqual(r['state'],'needs_lab');run.assert_not_called()
        self.assertEqual(il.oracle([(0,10),(2,10),(4,10),(5,8),(7,8),(8,8)]),[False,False,True,True,True,False])
    def test_error_separate_version_and_export(self):
        a=il.store('manual','Future Model','E02','',error='HTTP 503');self.assertIsNone(il.get(a['id'])['score']);self.assertEqual(il.profiles()[0]['errors'],1)
        for v in ['1','2']:il.store('manual','Future Model','E02',json.dumps(s.REFS['E02']),usage={'modelVersion':v})
        self.assertEqual(len(il.profiles()),3);self.assertEqual(len(json.loads(il.export('json'))['results']),3)
    def test_gemini_single_call_no_barem(self):
        from urllib.error import HTTPError
        m='gemini-4-hydrogen'
        with patch.object(g,'KEY','fake'),patch.object(g,'FREE',True),patch.object(g,'ENABLED',{m}),patch.object(g,'urlopen',side_effect=HTTPError('https://example.com',503,'',{},None)) as mock:
            r=il.run('gemini',m,'E02',authorized=True);self.assertEqual(mock.call_count,1);self.assertIsNotNone(r['error']);self.assertEqual(r['usage']['requests'],1);self.assertIsNone(r['evaluation']);sent=json.loads(mock.call_args.args[0].data);self.assertEqual(sent['contents'][0]['parts'][0]['text'],il.TESTS['E02']['prompt']);self.assertNotIn('588.6',str(sent))
    def test_api_ollama_mock(self):
        obj={'model':'qwen3:4b','message':{'content':json.dumps(s.REFS['E02'])},'prompt_eval_count':120,'eval_count':200,'done_reason':'stop'}
        with patch.object(il,'urlopen',return_value=io.BytesIO(json.dumps(obj).encode())) as u:
            r=il.run('ollama','qwen3:4b','E02',authorized=True);self.assertEqual(r['evaluation']['automatic'],85);self.assertEqual(r['usage']['promptTokenCount'],120);self.assertEqual(len(json.loads(u.call_args.args[0].data)['messages']),1)
