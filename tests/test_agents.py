import io,json,time,unittest
from unittest.mock import patch
from urllib.error import HTTPError
import tempfile
import engine as e
import gemini_api as g
from storage_fixtures import isolated_storage

class AgentTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(isolated_storage(self.enterContext(tempfile.TemporaryDirectory())))

    def test_api_retry_and_usage(self):
        fake={'candidates':[{'content':{'parts':[{'thought':True,'text':'hidden'},{'text':'CONNECTED'}]}}],'usageMetadata':{'promptTokenCount':4,'candidatesTokenCount':2,'totalTokenCount':8}}
        with patch.object(g,'FREE',True),patch.object(g,'ENABLED',{'gemini-4-hydrogen'}),patch.object(g,'VERIFIED',set()),patch.object(g,'KEY','fake-key'),patch.object(g,'MODEL','gemini-4-hydrogen'),patch.object(g,'TESTED',False),patch.object(g,'USAGE',dict.fromkeys(g.USAGE,0)),patch.object(g,'urlopen',return_value=io.BytesIO(json.dumps(fake).encode())) as u:
            self.assertEqual(g._generate_impl('test',True),'CONNECTED');self.assertEqual(u.call_count,1);self.assertEqual(g.status()['usage']['total_tokens'],8);self.assertTrue(g.status()['tested']);self.assertNotIn('fake-key',str(g.status()));self.assertNotIn('fake-key',u.call_args.args[0].full_url)
        with patch.object(g,'FREE',True),patch.object(g,'ENABLED',{'gemini-4-hydrogen'}),patch.object(g,'KEY','fake-key'),patch.object(g,'urlopen',side_effect=HTTPError('https://example.invalid',503,'busy',{},None)) as u:
            with self.assertRaises(g.ModelUnavailable):g._generate_impl('test')
            self.assertEqual(u.call_count,1)
    def test_quota_no_retry(self):
        with patch.object(g,'FREE',True),patch.object(g,'ENABLED',{'gemini-4-hydrogen'}),patch.object(g,'VERIFIED',set()),patch.object(g,'KEY','fake-key'),patch.object(g,'urlopen',side_effect=HTTPError('https://example.invalid',429,'quota',{},None)) as u:
            with self.assertRaisesRegex(RuntimeError,'429'): g._generate_impl('test')
            self.assertEqual(u.call_count,1)
    def test_manual_chain(self):
        def wait(mid,states):
            for _ in range(500):
                m=e.get(mid)
                if m['status'] in states and mid not in e.ACTIVE:return m
                time.sleep(.02)
            self.fail('timeout')
        raw={'tasks':[dict(id='think',title='Analiză GPT',prompt='Analizează',provider='chatgpt',deps=[]),dict(id='review',title='Verifică',prompt='Verifică',provider='gemini',deps=['think'])]}
        with patch.object(e,'ollama',return_value=json.dumps(raw)),patch.object(g,'status',return_value={'configured':True,'enabled':['gemini-4-hydrogen']}),patch.object(g,'routed',return_value=('Review mocked','gemini-4-hydrogen',[])) as review:
            mid=e.create('Test live','live',['chatgpt','gemini'])['id'];self.assertEqual(wait(mid,{'approval','failed'})['status'],'approval');e.start(mid);self.assertEqual(wait(mid,{'waiting','failed'})['status'],'waiting');self.assertIn('Analizează',e.manual_prompt(mid,'think'));self.assertFalse(review.called);e.submit_manual(mid,'think','GPT result');m=wait(mid,{'done','failed'});self.assertEqual(m['status'],'done');self.assertIn('GPT result',review.call_args.args[0]);self.assertIn('report.md',e.artifacts(mid))
