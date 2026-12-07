import json, tempfile, time, unittest
import http.client
from unittest.mock import patch
import capacity as c, external_providers as xp, engineering_suite as s, intelligence_lab as il
from storage_fixtures import isolated_storage

def row(provider,model,limits=None,shared=None,usage=None,shared_usage=None,neurons=0,reason='',telemetry=None):
    return dict(provider=provider,model=model,limits=limits or {},shared=shared or {},usage=usage or {},shared_usage=shared_usage or {},neurons=neurons,reason=reason,context=None,telemetry=telemetry or {})

class CapacityTests(unittest.TestCase):
    def test_inventory_incomplete_http_body_is_discarded(self):
        interrupted=http.client.IncompleteRead(b'{"models":[{"name":"partial"}',20)
        with patch.object(c.xp,'all_status',return_value={}),patch.object(c.g,'status',return_value={'configured':False}),\
             patch.object(c,'local_inventory',side_effect=interrupted),patch.object(c.shutil,'which',return_value=None):
            self.assertEqual(c.inventory(),[])

    def test_inventory_complete_local_response_is_preserved(self):
        payload={'models':[{'name':'synthetic-model'}]}
        with patch.object(c.xp,'all_status',return_value={}),patch.object(c.g,'status',return_value={'configured':False}),\
             patch.object(c,'local_inventory',return_value=payload),patch.object(c.shutil,'which',return_value=None):
            rows=c.inventory()
        self.assertEqual([row['model'] for row in rows],['synthetic-model'])

    def test_suite_and_boolean(self):
        self.assertEqual(len(s.public()),12);self.assertEqual(sum(x['weight'] for x in s.public()),100)
        self.assertEqual(il.evaluate('E12',json.dumps(s.REFS['E12']))['automatic'],40)
        self.assertFalse(il.equal(0,False));self.assertTrue(il.equal(False,False))
        self.assertEqual(s.REFS['E09']['area1_mm2'],185);self.assertEqual(s.REFS['E09']['area2_mm2'],50)
    def test_shared_fair_rounds(self):
        rows=[row('openrouter',f'x/{i}:free',shared={'rpd':50,'rpm':20}) for i in range(10)]
        f=c.forecast(rows,headroom=10,completed=set());self.assertEqual(f['planned'],45);self.assertEqual(f['pending'],120)
        self.assertEqual(sorted(r['planned'] for r in f['rows']),[4]*5+[5]*5)
    def test_shared_remaining_not_duplicated(self):
        rows=[row('cohere',f'm{i}',shared={'monthly':1000},shared_usage={'monthly':997}) for i in range(2)]
        f=c.forecast(rows,headroom=0,completed=set());self.assertEqual(f['planned'],3);self.assertEqual([r['planned'] for r in f['rows']],[2,1])
    def test_tpm_and_tpd(self):
        a=row('groq','openai/gpt-oss-120b',limits={'rpm':30,'tpm':8000,'rpd':1000,'tpd':200000})
        f=c.forecast([a],headroom=0,completed=set());self.assertEqual(f['planned'],12);self.assertEqual(f['rows'][0]['max_calls_per_minute'],1);self.assertLess(f['rows'][0]['max_calls_budget'],50)
        a['limits']['tpm']=3000;self.assertEqual(c.forecast([a],completed=set())['planned'],0)
    def test_cloudflare_token_dependent_shared(self):
        rows=[row('cloudflare',m,shared={'neurons':10000},neurons=100) for m in ['@cf/qwen/qwen3.8-27b','@cf/openai/gpt-oss-120b']]
        f=c.forecast(rows,headroom=0,completed=set());self.assertLessEqual(sum(j['cost']['neurons'] for j in f['jobs']),10000);self.assertGreater(f['rows'][0]['neurons_reserved'],f['rows'][1]['neurons_reserved'])
    def test_resume_and_duplicates(self):
        rows=[row('groq','openai/gpt-oss-120b',limits={'rpd':20}),row('cloudflare','@cf/openai/gpt-oss-120b',shared={'neurons':10000},neurons=100)]
        f=c.forecast(rows,tests=['E02','E03'],headroom=0,completed={('groq','openai/gpt-oss-120b','E02')});self.assertEqual(f['planned'],3);self.assertEqual(len(f['groups']['GPT-OSS 120B']),2);self.assertEqual(f['rows'][0]['done'],1)
    def test_specialized_unknown_and_observed_quota(self):
        rows=[row('groq','canopylabs/orpheus-v1-english',limits={'rpd':100},reason='specializat'),row('nvidia','unknown'),row('groq','x',limits={'rpd':100},telemetry={'rpd':{'remaining':0}})]
        f=c.forecast(rows,headroom=0,completed=set());self.assertEqual(f['planned'],0)
    def test_header_tracking(self):
        with tempfile.TemporaryDirectory() as d,isolated_storage(d):
            h={'x-ratelimit-limit-requests':'1000','x-ratelimit-remaining-requests':'2','x-ratelimit-reset-requests':'1h2m3s','x-ratelimit-limit-tokens':'8000','x-ratelimit-remaining-tokens':'7500','x-ratelimit-reset-tokens':'12.5s'}
            xp.record_rate_headers('groq','m',h);self.assertEqual(xp.reset_seconds('2m59.56s'),179.56)
            with xp.db() as db:
                live=xp.live_limits(db,'groq','m',time.time());self.assertEqual(live['rpd']['remaining'],2);self.assertEqual(live['tpm']['remaining'],7500)
                db.execute('INSERT INTO usage VALUES (?,?,?,?,?)',('groq','m',time.time(),10,0));self.assertEqual(xp.live_limits(db,'groq','m',time.time())['rpd']['remaining'],1)
    def test_groq_defaults_do_not_raise_user_caps(self):
        self.assertEqual(xp.model_limits('groq','openai/gpt-oss-120b',{'rpd':12})['rpd'],12)
        self.assertEqual(xp.model_limits('groq','openai/gpt-oss-120b',{'rpd':3000})['rpd'],1000)
    def test_cloudflare_settles_reported_usage(self):
        p='cloudflare';m='@cf/openai/gpt-oss-120b'
        with tempfile.TemporaryDirectory() as d,isolated_storage(d):
            try:
                xp.configure(p,'fake-key',account='a'*32,confirmed=True)
                with patch.object(xp,'request',return_value={'success':True,'result':[{'name':m,'task':{'name':'Text Generation'}}]}):xp._discover_impl(p)
                xp.authorize(p,m,True,{},1)
                with patch.object(xp,'request',return_value={'choices':[{'message':{'content':'ok'}}],'usage':{'prompt_tokens':100,'completion_tokens':200,'total_tokens':300}}):xp._generate_impl(p,m,'test',{}, {'max_output_tokens':4096})
                used=xp.status(p)['usage'];self.assertEqual(used['tpd'],300);self.assertEqual(used['neurons'],xp.neuron_budget(m,100,200,1))
            finally:xp.SESSION.pop(p,None)
    def test_execute_exact_endpoint_and_stop_on_failure(self):
        rows=[row('groq','a',limits={'rpd':20}),row('groq','b',limits={'rpd':20})]
        plan=c.forecast(rows,tests=['E02','E03'],headroom=0,completed=set())
        with patch.object(c,'forecast',return_value=plan),patch.object(c,'inventory',return_value=rows),patch.object(c.il,'run',side_effect=[{'error':'HTTP 503'},{'error':None},{'error':None}]) as run,patch('builtins.print'):
            self.assertEqual(c.execute(4,0),3)
            self.assertEqual([x.args for x in run.call_args_list],[('groq','a','E02'),('groq','b','E02'),('groq','b','E03')])
