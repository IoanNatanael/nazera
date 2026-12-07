"""Deterministic regressions. All model and Docker calls are mocked."""
import csv
import io
import json
import tempfile
import unittest
from unittest.mock import patch
import benchmark_policy as bp
import capacity as capacity
import engineering_suite as suite
import intelligence_lab as il
from storage_fixtures import isolated_storage


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        directory=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))

    def test_version_and_prompt_contracts(self):
        self.assertEqual(suite.VERSION,'engineering-advanced-2.1')
        self.assertEqual(len(il.TESTS),12)
        self.assertEqual(sum(t['weight'] for t in il.TESTS.values()),100)
        self.assertIn('NOT a sample count',il.TESTS['E01']['prompt'])
        self.assertIn('energy_stats(t,p)',il.TESTS['E10']['prompt'])

    def test_e01_cases_are_balanced(self):
        vectors=il.coding_vectors()
        self.assertEqual(len(vectors),32)
        self.assertEqual(sum(not any(v) for _,v in vectors),4)
        self.assertLessEqual(sum(all(v) for _,v in vectors),1)
        self.assertEqual(il.oracle([(0,10),(2,10),(4,10),(5,8),(7,8),(8,8)]),[False,False,True,True,True,False])
        self.assertTrue(all(any(v) and not v[-1] for _,v in vectors[16:]))

    @staticmethod
    def fake_e01(program,inputs,attempt):
        vectors=il.coding_vectors()
        assert 'cases='+repr([x for x,_ in vectors])+'\n' in program['code']
        assert 'cases='+repr(vectors) not in program['code']
        out=attempt/'output';out.mkdir(parents=True)
        (out/'answers.json').write_text(json.dumps([v for _,v in vectors]),encoding='utf-8')
        return {'success':True}

    @staticmethod
    def fake_e10(program,inputs,attempt):
        vectors=il.debugging_vectors()
        assert 'cases='+repr([(t,p) for t,p,_ in vectors])+'\n' in program['code']
        out=attempt/'output';out.mkdir(parents=True)
        (out/'answers.json').write_text(json.dumps([{'kind':'value_error'} if v is None else {'kind':'values','values':v} for _,_,v in vectors]),encoding='utf-8')
        return {'success':True}

    def test_e01_host_comparison_rejects_constant_false(self):
        def fake(program,inputs,attempt):
            out=attempt/'output';out.mkdir(parents=True)
            (out/'answers.json').write_text(json.dumps([[False]*len(x) for x,_ in il.coding_vectors()]),encoding='utf-8')
            return {'success':True}
        with patch.object(il.python_lab,'status',return_value={'ready':True}),patch.object(il.python_lab,'run',side_effect=fake):
            r=il.evaluate('E01',json.dumps({'code':'def alarm_states(samples): return [False]*len(samples)'}))
        self.assertEqual(r['automatic'],12.5)

    def test_e01_recheck_updates_same_row(self):
        with patch.object(il.python_lab,'status',return_value={'ready':False,'reason':'offline'}):
            r=il.store('ollama','qwen3:4b','E01','{"code":"def alarm_states(samples): return []"}',seconds=3,usage={'requests':1})
        self.assertEqual(r['outcome'],'needs_lab')
        with patch.object(il.python_lab,'status',return_value={'ready':True}),patch.object(il.python_lab,'run',side_effect=self.fake_e01),patch.object(il,'run') as generation:
            updated=il.recheck(r['id'])
        generation.assert_not_called()
        self.assertEqual(len(il.records()),1)
        self.assertEqual(updated['id'],r['id'])
        self.assertEqual(updated['created'],r['created'])
        self.assertEqual(updated['usage'],r['usage'])
        self.assertEqual(updated['score'],100)
        self.assertEqual(updated['rechecks'],1)

    def test_e10_independent_numerical_and_code_results(self):
        v=il.debugging_vectors()
        self.assertEqual(len(v),20)
        self.assertEqual(sum(x[2] is None for x in v),10)
        self.assertAlmostEqual(v[0][2]['energy_kwh'],suite.REFS['E10']['energy_kwh'])
        answer=json.dumps({**suite.REFS['E10'],'code':'def energy_stats(t,p): pass'})
        with patch.object(il.python_lab,'status',return_value={'ready':False,'reason':'offline'}):
            r=il.store('manual','synthetic','E10',answer)
        self.assertEqual(r['evaluation']['partial_automatic'],40)
        self.assertIsNone(r['evaluation']['automatic'])
        self.assertEqual(r['outcome'],'needs_lab')
        with patch.object(il.python_lab,'status',return_value={'ready':True}),patch.object(il.python_lab,'run',side_effect=self.fake_e10):
            updated=il.recheck(r['id'])
        self.assertEqual(updated['evaluation']['automatic'],70)
        self.assertIsNone(updated['score'])
        self.assertEqual(il.grade(r['id'],30,'synthetic review')['score'],100)
        self.assertEqual(len(il.records()),1)

    def test_delivery_states_do_not_receive_intelligence_scores(self):
        answer=json.dumps(suite.REFS['E02'])
        cases=[
            ('HTTP 429',{},'rate_limited'),('HTTP 503',{},'server_error'),
            ('HTTP 403',{},'access_denied'),('timp de răspuns API depășit',{},'timeout'),
            ('conexiune indisponibilă',{},'connection'),
            ('Răspuns text absent',{'finishReason':'length'},'truncated'),
            ('Cost neașteptat raportat',{'finishReason':'length'},'policy_blocked'),
            (None,{'finishReason':'MAX_TOKENS'},'truncated'),
            (None,{'finishReason':'SAFETY'},'policy_blocked'),
        ]
        for error,usage,state in cases:
            with self.subTest(state=state):
                r=il.store('manual','synthetic','E02',answer if not error else '',usage=usage,error=error)
                self.assertEqual(r['outcome'],state)
                self.assertIsNone(r['evaluation'])
                self.assertIsNone(il.get(r['id'])['score'])
        r=il.store('manual','synthetic','E02','')
        self.assertEqual(r['outcome'],'no_final_text')
        self.assertEqual(il.blind_packet()['items'],[])

    def test_json_duplicate_keys_and_invalid_format(self):
        for a in ('{"x":1,"x":2}', 'not JSON', '\x60\x60\x60\x60\x60\x60', '{"x":NaN}'):
            r=il.store('manual','synthetic','E02',a)
            self.assertEqual(r['outcome'],'invalid_format')
            self.assertIsNone(il.get(r['id'])['score'])
            with self.assertRaises(ValueError):il.grade(r['id'],1,'invalid')
        self.assertEqual(il.profiles()[0]['outcomes'],{'invalid_format':4})
        self.assertEqual(il.blind_packet()['items'],[])

    def test_historical_records_not_mixed(self):
        r=il.store('manual','synthetic','E02',json.dumps(suite.REFS['E02']))
        r['suite']='engineering-advanced-2.0'
        with il.db() as c:c.execute('UPDATE results SET payload=? WHERE id=?',(json.dumps(r),r['id']))
        self.assertEqual(il.profiles(),[])
        self.assertEqual(il.records()[0]['suite'],'engineering-advanced-2.0')
        with self.assertRaises(ValueError):il.grade(r['id'],1,'historical')
        row=next(csv.DictReader(io.StringIO(il.export('csv'))))
        self.assertEqual(row['suite'],'engineering-advanced-2.0')
        self.assertIn('outcome',row)

    def test_resource_policy_and_forecast_use_same_output(self):
        route=dict(provider='openrouter',model='nvidia/nemotron:free',limits={},shared={'rpd':50},usage={},shared_usage={},neurons=0,reason='',context=32768,telemetry={})
        cfg=il.benchmark_settings(route['provider'],route['model'],route)
        self.assertEqual(cfg['max_output_tokens'],8192)
        self.assertEqual(cfg['timeout_seconds'],240)
        inc=capacity.cost(route,'E02')
        self.assertEqual(inc['tpm'],il.quotas.estimate_input(il.TESTS['E02']['prompt'])+8192)
        route['shared']['tpm']=8000
        self.assertEqual(il.benchmark_settings(route['provider'],route['model'],route)['max_output_tokens'],4096)
        self.assertEqual(bp.settings('groq','openai/gpt-oss-120b')['max_output_tokens'],4096)

    def test_campaign_resumes_only_incomplete_exact_config(self):
        provider,model='ollama','synthetic'
        cfg=il.benchmark_settings(provider,model)
        def save(test,answer='',usage=None,error=None,settings=cfg):
            return il.store(provider,model,test,answer,usage=usage,error=error,settings=settings)
        save('E02',error='HTTP 503')
        save('E03','bad JSON')
        save('E04','',usage={'finishReason':'length'})
        save('E04','',usage={'finishReason':'length'})
        save('E05',error='HTTP 403')
        save('E06',json.dumps(suite.REFS['E06']),settings={'source':'external/manual'})
        plan=il.plan_run(provider,model,['E02','E03','E04','E05','E06'])
        self.assertEqual(plan['pending'],['E02','E06'])
        self.assertEqual(plan['completed'],['E03'])
        self.assertEqual(plan['blocked'],['E04','E05'])

    def test_ollama_reasoning_only_does_not_score(self):
        obj={'model':'synthetic','message':{'thinking':'not final'},'done_reason':'length','prompt_eval_count':10,'eval_count':4096}
        with patch.object(il,'urlopen',return_value=io.BytesIO(json.dumps(obj).encode())):
            r=il.run('ollama','synthetic','E02',authorized=True)
        self.assertEqual(r['outcome'],'truncated')
        self.assertEqual(r['usage']['totalTokenCount'],4106)
        self.assertIsNone(r['evaluation'])
        self.assertEqual(r['usage']['requests'],1)
        self.assertEqual(r['answer'],'')
