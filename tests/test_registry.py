import io,json,tempfile,unittest
from unittest.mock import patch
import model_registry as r, quotas as q, gemini_api as g
from storage_fixtures import isolated_storage

def metadata(name,methods=('generateContent',),version='1'):
    return {'name':'models/'+name,'displayName':name,'supportedGenerationMethods':list(methods),'inputTokenLimit':32000,'outputTokenLimit':2000,'version':version}

class RegistryTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))
        self.enterContext(patch.object(q, 'DEFAULT_LIMITS', dict(q.DEFAULT_LIMITS)))
        self.enterContext(patch.object(q, 'LIMITS', dict(q.LIMITS)))
    def test_paginated_discovery_and_safety(self):
        first={'models':[metadata('gemini-3.7-flash'),metadata('gemini-image-test')],'nextPageToken':'p2'}
        second={'models':[metadata('gemini-flash-latest'),metadata('gemini-embedding-x',('embedContent',))]}
        with patch.object(g,'KEY','fake'),patch.object(g,'urlopen',side_effect=[io.BytesIO(json.dumps(first).encode()),io.BytesIO(json.dumps(second).encode())]) as u:
            g._discover_impl();self.assertEqual(u.call_count,2);self.assertIn('pageToken=p2',u.call_args.args[0].full_url)
        self.assertIn('gemini-3.7-flash',q.DEFAULT_LIMITS);self.assertNotIn('gemini-image-test',q.DEFAULT_LIMITS);self.assertNotIn('gemini-flash-latest',q.DEFAULT_LIMITS)
        self.assertEqual(q.configuration()['limits']['gemini-3.7-flash'],(0,0,0))
        with self.assertRaises(q.QuotaError):q.reserve('gemini-3.7-flash',10)
        rows={m:dict(rpm=a,tpm=b,rpd=c,external=0) for m,(a,b,c) in q.DEFAULT_LIMITS.items()};rows['gemini-3.7-flash'].update(rpm=5,tpm=1000,rpd=20);q.configure_limits(rows)
        self.assertIsInstance(q.reserve('gemini-3.7-flash',10),int)
    def test_measured_route_and_version(self):
        m='gemini-3.7-flash';r.replace_catalog([metadata(m),metadata('gemma-4-31b-it')]);q.refresh_catalog()
        r.set_profile(m,{'planning':9,'reasoning':9,'instruction':9},samples=3)
        self.assertEqual(q.route('planning','balanced',{m,'gemma-4-31b-it'})[0],m)
        self.assertEqual(q.route('planning','balanced',{'gemma-4-31b-it'}),['gemma-4-31b-it'])
        r.replace_catalog([metadata(m,version='2'),metadata('gemma-4-31b-it')]);self.assertEqual(q.route('planning','balanced',{m,'gemma-4-31b-it'})[0],'gemma-4-31b-it')
    def test_invalid_profiles_and_missing_dimensions(self):
        for invalid in [float('nan'),11,True,-1]:
            with self.assertRaises(ValueError):r.set_profile('a',{'planning':invalid})
        r.set_profile('a',{'planning':9});self.assertIsNone(r.score(r.load()['profiles']['a'],'planning'))
    def test_probe_persistent(self):
        def gen(*a,**kw):kw['metrics']['totalTokenCount']=42;return 'CONNECTED'
        with patch.object(g,'generate',side_effect=gen):out=g.probe('gemini-4-hydrogen')
        self.assertEqual(out['probe']['last_usage']['totalTokenCount'],42);self.assertEqual(r.load()['probes']['gemini-4-hydrogen']['success'],1)
    def test_removed_model_blocks_generation(self):
        m='gemini-4-hydrogen';r.replace_catalog([metadata(m)]);r.replace_catalog([metadata('gemini-3.7-flash')]);self.assertFalse(r.load()['catalog'][m]['present'])
        with patch.object(g,'KEY','fake'),patch.object(g,'FREE',True),patch.object(g,'ENABLED',{m}),patch.object(g,'urlopen') as u:
            with self.assertRaises(g.ModelUnavailable):g._generate_impl('x',model=m)
            u.assert_not_called()

    def test_benchmark_saved_and_explicit_model(self):
        def gen(*a,**kw):kw['metrics']['totalTokenCount']=100;return 'answer'
        with patch.object(g,'generate',side_effect=gen) as mock:
            out=g.benchmark('gemini-4-hydrogen','same test');self.assertEqual(mock.call_args.kwargs['model'],'gemini-4-hydrogen')
        self.assertEqual(out['answer'],'answer');self.assertEqual(out['usage']['totalTokenCount'],100)
        self.assertTrue((r.path().parent/'model_benchmarks'/'gemini-4-hydrogen'/(out['id']+'.json')).exists())
