import json, tempfile, unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import external_providers as xp, semantic_memory as sm, specialist_tools as st, data_engine as de, tool_ecosystem as te, quotas
from storage_fixtures import isolated_storage

class EcosystemTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))
        xp.SESSION.clear()
        self.addCleanup(xp.SESSION.clear)
    def test_migration_preserves_other_settings(self):
        with xp.db() as c:xp.write(c,'nvidia',{'models':{'a':{'limits':{'rpd':100}},'b':{'limits':{'rpd':50}}},'shared':{'rpd':100,'rpm':12},'confirmed':True,'account':'','updated':None,'encrypted_key':'old'})
        with xp.db() as c:x=xp.read(c,'nvidia')
        self.assertEqual(x['shared'],{'rpd':0,'rpm':12});self.assertEqual(x['models']['a']['limits']['rpd'],0);self.assertEqual(x['models']['b']['limits']['rpd'],50);self.assertEqual(x['encrypted_key'],'old');self.assertEqual(x['safety_calls'],300)
    def test_register_offline_and_authorization(self):
        with patch.object(xp,'request') as req: status=xp.register_nvidia();req.assert_not_called()
        self.assertEqual(len(status['models']),11);self.assertTrue(all(not v['enabled'] for v in status['models'].values()))
        with self.assertRaises(ValueError):xp.authorize_special('nvidia/nemotron-3.5-embed-1b',True)
    def test_shared_safety_across_chat_and_specialist(self):
        xp.configure('nvidia','test-key',confirmed=True);xp.register_nvidia();xp.set_nvidia_safety(1)
        m=xp.NVIDIA_CHAT[0];s='nvidia/nemotron-3.5-embed-1b';xp.authorize('nvidia',m,True,{});xp.authorize_special(s,True)
        xp.reserve('nvidia',m,'hello',10)
        with self.assertRaises(RuntimeError):xp.reserve('nvidia',s,'hello',10,special=True)
    def test_safety_does_not_authorize(self):
        x=xp.set_nvidia_safety(55);self.assertFalse(x['configured']);self.assertEqual(x['safety_calls'],55)
    def test_common_mission_budget(self):
        quotas.reserve_external_mission('mission',1)
        with self.assertRaises(quotas.QuotaError):quotas.reserve('gemini-4-hydrogen',10,'mission',1)
    def test_embed_payload(self):
        m='nvidia/nemotron-3.5-embed-1b';url,b,mime=st.build(m,{'texts':['one'],'input_type':'query'});self.assertTrue(url.endswith('/embeddings'));self.assertEqual(json.loads(b)['input_type'],'query')
        with self.assertRaises(ValueError):st.call(m,{'texts':['one']},False)
    def test_rerank_payload(self):
        u,b,_=st.build('nvidia/nemotron-3.5-rerank-8b',{'query':'pump','passages':['a','b']});self.assertTrue(u.endswith('/reranking'));self.assertEqual(json.loads(b)['query'],{'text':'pump'})
    def test_parse_payload(self):
        import base64
        image=base64.b64encode((Path(st.__file__).parent/'fixtures'/'engineering.png').read_bytes()).decode();u,b,mime=st.build('nvidia/nemotron-3.5-parse',{'image_base64':image});self.assertIn('multipart/form-data',mime);self.assertIn(b'name="document"',b);self.assertTrue(u.endswith('/parse'))
    def test_kumo_reject_external_reference(self):
        p=te.kumo_fixture('nvidia/kumo-tabular');p['context']['url']='https://example.com';
        with self.assertRaises(ValueError):st.build('nvidia/kumo-tabular',{'payload':p})
    def test_kumo_relational_hosted_fixture(self):
        model='nvidia/kumo-relational'
        _, body, _=st.build(model,{'payload':te.kumo_fixture(model)})
        obj=json.loads(body)
        target=obj['task']['target']
        self.assertEqual(target['classes'],['false','true'])
        self.assertEqual(target['positive_class'],'true')
        columns=obj['schema']['instance_table']['columns']
        self.assertEqual(columns['anchor_time']['dtype'],'timestamp[us]')
        self.assertFalse(columns['anchor_time']['nullable'])
        self.assertTrue(all(type(row[-1]) is bool for row in obj['context']['instance_table']['rows']))
    def test_memory_persistent_and_replace(self):
        def embed(xs):return [[1,0] if 'pump' in x else [0,1] for x in xs]
        sm.add('paper','pump pressure',embed=embed);sm.add('other','train',embed=embed)
        self.assertEqual(sm.search('pump',embed=embed)[0]['source'],'paper');sm.add('paper','new pump text',embed=embed)
        self.assertEqual(sm.status()['indexes'][0]['chunks'],2);self.assertEqual(sm.search('pump',embed=embed)[0]['text'],'new pump text');self.assertEqual(sm.delete('paper'),1)
    def test_memory_failure_does_not_overwrite(self):
        sm.add('paper','original',embed=lambda xs:[[1,0] for x in xs]);
        with self.assertRaises(ValueError):sm.add('paper','new',embed=lambda xs:[[0,0]])
        self.assertEqual(sm.search('q',embed=lambda xs:[[1,0]])[0]['text'],'original')
    def test_nasa_manifest_and_tamper(self):
        args={'latitude':45,'longitude':25,'start':'2024-01-01','end':'2024-01-01','parameters':['WS10M']};r=MagicMock();r.open.return_value.__enter__.return_value.read.return_value=json.dumps({'properties':{'parameter':{'WS10M':{'2024010100':4.2}}},'header':{'fill_value':-999}}).encode()
        with patch.object(de,'build_opener',return_value=r):m=de._fetch_impl(args)
        self.assertEqual(m['rows'],24);self.assertEqual(m['missing']['WS10M'],23);self.assertTrue(de.verify(m['id'])['integrity']);(de.root()/m['id']/'data.csv').write_text('tamper');self.assertFalse(de.verify(m['id'])['integrity'])
    def test_no_fetch_without_consent(self):
        with patch.object(de,'build_opener') as req:
            with self.assertRaises(ValueError):de.fetch({},False)
            req.assert_not_called()
    def test_specialist_benchmark_persists(self):
        with patch.object(st,'call',return_value={'rankings':[{'index':0},{'index':3},{'index':1},{'index':2}]}):r=te.benchmark('nvidia/nemotron-3.5-rerank-1b',True)
        self.assertEqual(r['score'],100);self.assertEqual(te.benchmarks()[0]['id'],r['id'])
    def test_route_uses_allowed_and_never_falls_back_after_uncertain_call(self):
        import engine
        from execution_authority import UncertainExecution
        rows=[{'provider':'groq','model':'a'},{'provider':'nvidia','model':'b'},{'provider':'cohere','model':'c'}]
        m={'id':'0123456789ab','mode':'live','goal':'synthetic','providers':['external_ai'],
           'external_routes':['groq:a','nvidia:b'],'status':'planning','events':[],'tasks':[],'budget':3}
        engine.save(m,admit=True)
        with patch.object(te,'route_preview',return_value=rows),patch.object(xp,'generate',side_effect=[RuntimeError('test error'),'done']) as req:
            with self.assertRaises(UncertainExecution):
                te.routed('q','general',['groq','nvidia'],m['id'],3,allowed=m['external_routes'])
            self.assertEqual(req.call_count,1)
        with patch.object(te,'route_preview',return_value=rows),patch.object(xp,'generate',return_value='done') as req:
            answer,model,errors=te.routed('new question','general',['groq','nvidia'],m['id'],3,allowed=['nvidia:b'])
        self.assertEqual((answer,model,errors),('done','nvidia:b',[]));self.assertEqual(req.call_count,1)
