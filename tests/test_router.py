import json, tempfile, time, unittest, io
from pathlib import Path
from unittest.mock import patch
import engine as e, gemini_api as g, quotas as q, research_tools as r
from storage_fixtures import isolated_storage

class RouterTest(unittest.TestCase):
    def test_router_preference_and_allowlist(self):
        a={'gemma-4-31b-it','gemini-4-hydrogen'}
        self.assertEqual(q.route('planning','balanced',a)[0],'gemma-4-31b-it')
        self.assertEqual(q.route('critical','balanced',a)[0],'gemini-4-hydrogen')
        self.assertEqual(q.route('engineering','balanced',{'gemma-4-31b-it'}),['gemma-4-31b-it'])
    def test_persistent_rate_budget(self):
        with tempfile.TemporaryDirectory() as d,isolated_storage(d):
            model='gemini-4-hydrogen'
            for i in range(5): q.reserve(model,100,'test',60)
            with self.assertRaises(q.QuotaError): q.reserve(model,100,'test',60)
            self.assertEqual(next(x for x in q.snapshot() if x['model']==model)['rpd'],5)
            with self.assertRaises(q.QuotaError): q.reserve('gemma-4-31b-it',100,'test',5)
    def test_fallback_only_authorized(self):
        with patch.object(g,'ENABLED',{'gemma-4-31b-it','gemini-4-hydrogen'}),patch.object(g,'generate',side_effect=[g.ModelUnavailable('503'),'answer']) as gen:
            answer,model,errors=g.routed('prompt','critical','balanced')
            self.assertEqual((answer,model),('answer','gemma-4-31b-it'));self.assertEqual(len(errors),1)
            self.assertEqual(gen.call_args_list[0].kwargs['model'],'gemini-4-hydrogen')
    def test_auth_no_fallback(self):
        with patch.object(g,'ENABLED',{'gemma-4-31b-it','gemini-4-hydrogen'}),patch.object(g,'generate',side_effect=RuntimeError('HTTP 403')) as gen:
            with self.assertRaisesRegex(RuntimeError,'403'):g.routed('prompt','critical','balanced')
            self.assertEqual(gen.call_count,1)
    def test_free_confirmation(self):
        with self.assertRaises(ValueError):g.configure('fake','gemma-4-31b-it',['gemma-4-31b-it'],False)
    def test_lab(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);params={'area_m2':100,'cp':.4,'altitudes_m':[0,1000],'wind_ms':[10,10]}
            self.assertIn('2 scenarii',r.wind(params,p));self.assertIn('assumed',(p/'wind.csv').read_text());self.assertTrue((p/'parameters.json').exists())
            with self.assertRaises(ValueError):r.wind({**params,'cp':.9},p)
    def test_crossref(self):
        fake={'message':{'items':[{'title':['Sample metadata'],'DOI':'10.0/test','URL':'https://doi.org/10.0/test','published':{'date-parts':[[2020]]}}]}}
        with tempfile.TemporaryDirectory() as d,patch.object(r,'urlopen',return_value=io.BytesIO(json.dumps(fake).encode())):
            p=Path(d); self.assertIn('nu text integral',r._literature_impl('wind',p)); self.assertEqual(json.loads((p/'sources.json').read_text())['records'][0]['doi'],'10.0/test')
    def test_review_revision_once(self):
        raw={'tasks':[dict(id='work',title='Work',prompt='Compute',provider='ollama',deps=[]),dict(id='review',title='Review',prompt='Review',provider='ollama',deps=['work'],kind='review')]}
        def wait(mid,states):
            for _ in range(500):
                m=e.get(mid)
                if m['status'] in states and mid not in e.ACTIVE:return m
                time.sleep(.02)
            self.fail('timeout')
        with patch.object(e,'ollama',side_effect=[json.dumps(raw),'initial','{"verdict":"revise","findings":"fix error"}','corrected','{"verdict":"pass","findings":"ok"}']) as llm:
            mid=e.create('Test review','live',[])['id'];self.assertEqual(wait(mid,{'approval','failed'})['status'],'approval');e.start(mid);m=wait(mid,{'done','failed'});self.assertEqual(m['status'],'done');self.assertEqual(llm.call_count,5);self.assertIn('fix error',llm.call_args_list[3].args[0]);self.assertEqual(m['tasks'][1]['revision_attempt'],1)
    def test_plan_advisor(self):
        raw={'tasks':[dict(id='one',title='One',prompt='p',provider='ollama',deps=[]),dict(id='two',title='Two',prompt='p',provider='ollama',deps=['one'])]}
        with tempfile.TemporaryDirectory() as td,isolated_storage(td),patch.object(g,'routed',return_value=('```json\n'+json.dumps(raw)+'\n```','gemma-4-31b-it',[])) as gen,patch.object(e,'log'):
            m={'id':'0123456789ab','mode':'live','goal':'test','providers':['gemini'],'advisor':True,'models':['gemma-4-31b-it'],'status':'planning','events':[],'tasks':[]}
            e.save(m,admit=True)
            self.assertEqual(len(e.make_plan(m)),2);self.assertEqual(gen.call_args.args[1],'planning')
