import json, tempfile, unittest
from unittest.mock import patch
import external_providers as xp
import intelligence_lab as il
from identity import USER_AGENT
from storage_fixtures import isolated_storage

class ExternalTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))
        xp.SESSION.clear()
        self.addCleanup(xp.SESSION.clear)
    def setup_model(self,p='groq',model='openai/gpt-oss-120b',shared=None):
        xp.configure(p,'test-secret',confirmed=True,shared=shared)
        row={'id':model,'architecture':{'input_modalities':['text'],'output_modalities':['text']},'pricing':{'prompt':'0','completion':'0','request':'0'}}
        with patch.object(xp,'request',return_value={'data':[row]}):xp._discover_impl(p)
    def test_secret_not_in_status_or_db(self):
        self.setup_model();self.assertNotIn('test-secret',json.dumps(xp.status('groq')));self.assertNotIn(b'test-secret',(xp.root()/'providers.sqlite').read_bytes())
    def test_no_generation_before_authorization(self):
        self.setup_model()
        with self.assertRaises(ValueError):xp._generate_impl('groq','openai/gpt-oss-120b','x',{}, {'max_output_tokens':10})
    def test_generate_and_limit(self):
        self.setup_model();m='openai/gpt-oss-120b';xp.authorize('groq',m,True,{'rpd':1});metrics={}
        with patch.object(xp,'request',return_value={'choices':[{'message':{'content':'CONNECTED'},'finish_reason':'stop'}],'model':m,'usage':{'prompt_tokens':5,'completion_tokens':1,'total_tokens':6}}) as req:
            self.assertEqual(xp._generate_impl('groq',m,'x',metrics,{'max_output_tokens':10}),'CONNECTED');self.assertEqual(metrics['totalTokenCount'],6);self.assertEqual(req.call_args.args[3]['max_completion_tokens'],10)
            with self.assertRaises(RuntimeError):xp._generate_impl('groq',m,'x',{}, {'max_output_tokens':10})
        self.assertEqual(xp.status('groq')['usage']['rpd'],1)
    def test_shared_quota(self):
        self.setup_model('openrouter','test/model:free',{'rpm':1,'rpd':1});p='openrouter';m='test/model:free';xp.authorize(p,m,True,{})
        xp.reserve(p,m,'x',10)
        with self.assertRaises(RuntimeError):xp.reserve(p,m,'x',10)
    def test_price_blocks_and_refresh_disables(self):
        p='openrouter';m='test/model:free';self.setup_model(p,m);xp.authorize(p,m,True,{})
        with patch.object(xp,'request',return_value={'data':[{'id':m,'architecture':{'input_modalities':['text'],'output_modalities':['text']},'pricing':{'prompt':'1','completion':'0'}}]}):
            with self.assertRaises(ValueError):xp._generate_impl(p,m,'x',{}, {'max_output_tokens':10})
        self.assertFalse(xp.status(p)['models'][m]['enabled']);self.assertEqual(xp.status(p)['usage']['rpd'],0)
    def test_openrouter_cost_guard_applies_to_empty_answers(self):
        provider='openrouter'
        model='test/model:free'
        self.setup_model(provider,model)
        xp.authorize(provider,model,True,{})
        response={
            'model':model,
            'choices':[{'message':{'content':''},'finish_reason':'length'}],
            'usage':{'cost':0.01,'prompt_tokens':8,'completion_tokens':2,'total_tokens':10},
        }
        metrics={}
        with patch.object(xp,'_discover_impl'),patch.object(xp,'request',return_value=response):
            with self.assertRaisesRegex(RuntimeError,'Cost neașteptat'):
                xp._generate_impl(provider,model,'x',metrics,{'max_output_tokens':10})
        self.assertFalse(xp.status(provider)['configured'])
        self.assertEqual(metrics['finishReason'],'length')
        self.assertEqual(metrics['totalTokenCount'],10)
    def test_unknown_limits_require_finite_budget(self):
        p='nvidia';m='test/model';self.setup_model(p,m)
        xp.authorize(p,m,True,{});self.assertEqual(xp.status(p)['safety_calls'],300)
    def test_cohere_pagination(self):
        xp.configure('cohere','test-secret',confirmed=True)
        with patch.object(xp,'request',side_effect=[{'models':[{'name':'a','endpoints':['chat']}],'next_page_token':'next'},{'models':[{'name':'b','endpoints':['embed']}]}]):r=xp._discover_impl('cohere')
        self.assertTrue(r['models']['a']['candidate']);self.assertFalse(r['models']['b']['candidate'])
    def test_cloudflare_requires_account_and_neurons(self):
        with self.assertRaises(ValueError):xp.configure('cloudflare','test-secret',confirmed=True)
        xp.configure('cloudflare','test-secret',account='a'*32,confirmed=True)
        m='@cf/example/model';p='cloudflare'
        with patch.object(xp,'request',return_value={'success':True,'result':[{'name':m,'task':{'name':'Text Generation'}}]}):xp._discover_impl(p)
        with self.assertRaises(ValueError):xp.authorize(p,m,True,{})
        xp.authorize(p,m,True,{},10000);xp.reserve(p,m,'x',10)
        with self.assertRaises(RuntimeError):xp.reserve(p,m,'x',10)
        self.assertEqual(il.model_id(p,m),p+':'+m)
    def test_intelligence_records_external(self):
        with patch.object(xp,'generate',return_value='{}'):
            r=il.run('groq','test/model','E02',authorized=True);self.assertEqual(r['provider'],'groq');self.assertIsNone(r['error']);self.assertEqual(il.get(r['id'])['model'],'test/model')
    def test_bulk_does_not_authorize_unknown(self):
        self.setup_model();p='groq';m='openai/gpt-oss-120b';self.assertEqual(xp.bulk_authorize(p)['authorized'],1);self.assertTrue(xp.status(p)['models'][m]['enabled'])
    def test_key_rotation_revokes(self):
        self.setup_model();xp.bulk_authorize('groq');xp.configure('groq','new-key',confirmed=True);self.assertFalse(xp.status('groq')['models']['openai/gpt-oss-120b']['enabled'])

    def test_request_identifies_app_and_exact_groq_endpoint(self):
        from unittest.mock import MagicMock
        xp.configure('groq','test-secret',confirmed=True)
        with xp.db() as c:x=xp.read(c,'groq')
        opener=MagicMock()
        opener.open.return_value.__enter__.return_value.read.return_value=b'{"data":[]}'
        with patch.object(xp,'build_opener',return_value=opener):
            self.assertEqual(xp._request_impl('groq',x,'/models'),{'data':[]})
        req=opener.open.call_args.args[0]
        self.assertEqual(req.full_url,'https://api.groq.com/openai/v1/models')
        self.assertEqual(req.get_header('User-agent'),USER_AGENT)
        self.assertEqual(req.get_header('Authorization'),'Bearer test-secret')

    def test_inference_deadline_expires_with_incomplete_chunks(self):
        provider='openrouter'
        self.setup_model(provider,'test/model:free')
        with xp.db() as conn:
            config=xp.read(conn,provider)
        with patch.object(xp,'build_opener') as opener,patch.object(xp.time,'monotonic',side_effect=[0,5,121]):
            response=opener.return_value.open.return_value.__enter__.return_value
            response.read1.return_value=b' '
            with self.assertRaisesRegex(RuntimeError,'timp de răspuns API depășit'):
                xp._request_impl(provider,config,'/chat/completions',{'model':'test/model:free'})
            response.read1.assert_called_once()

    def test_http_error_diagnostic_redacts_credentials(self):
        from io import BytesIO
        from urllib.error import HTTPError
        xp.configure('groq','test-secret',confirmed=True)
        with xp.db() as c:x=xp.read(c,'groq')
        body=b'{"error":{"code":"model_permission_blocked_org","message":"Denied test-secret Bearer gsk_dummy"}}'
        e=HTTPError('https://api.groq.com/openai/v1/models',403,'Forbidden',{},BytesIO(body))
        with patch.object(xp,'build_opener') as opener:
            opener.return_value.open.side_effect=e
            with self.assertRaises(RuntimeError) as err:xp._request_impl('groq',x,'/models')
        msg=str(err.exception)
        self.assertIn('model_permission_blocked_org',msg)
        self.assertNotIn('test-secret',msg);self.assertNotIn('gsk_dummy',msg)
        self.assertEqual(opener.return_value.open.call_count,1)

    def test_cloudflare_1010_diagnostic(self):
        from io import BytesIO
        from urllib.error import HTTPError
        e=HTTPError('https://api.groq.com/openai/v1/models',403,'Forbidden',{},BytesIO(b'error code: 1010'))
        self.assertIn('Cloudflare 1010',xp.http_error_detail(e,'test-secret'))

    def test_validation_diagnostic_reports_message_without_input(self):
        from io import BytesIO
        validator_error=b'{"detail":[{"type":"string_type","msg":"Expected string","input":"private value"}]}'
        self.assertEqual(xp.http_error_detail(BytesIO(validator_error),''),'string_type — Expected string')
        problem=b'{"detail":"Invalid API credential nvapi-example"}'
        self.assertEqual(xp.http_error_detail(BytesIO(problem),''),'Invalid API credential [redacted]')

    def test_free_filter_and_bulk_selection(self):
        p='openrouter';xp.configure(p,'test-secret',confirmed=True)
        arch={'input_modalities':['text'],'output_modalities':['text']}
        rows=[{'id':i,'architecture':arch,'pricing':{'prompt':a,'completion':'0'}} for i,a in [('test/model:free','0'),('test/other:free','0'),('test/model','1'),('test/zero-alias','0'),('test/embed:free','0')]]
        with patch.object(xp,'request',return_value={'data':rows}):xp._discover_impl(p)
        status=xp.status(p);self.assertEqual(status['models']['test/model:free']['eligibility'],'free');self.assertEqual(status['models']['test/model']['eligibility'],'paid')
        self.assertFalse(status['models']['test/embed:free']['candidate'])
        with patch.object(xp,'request') as req:
            result=xp.bulk_authorize(p,['test/model:free','test/model','test/zero-alias','test/embed:free'])
            self.assertEqual(result['authorized'],1);req.assert_not_called()
        self.assertFalse(xp.status(p)['models']['test/other:free']['enabled'])
        self.assertEqual(xp.status(p)['usage']['rpd'],0)

    def test_unknown_provider_group_requires_selected_and_budget(self):
        p='nvidia';m='test/model';self.setup_model(p,m)
        self.assertEqual(xp.status(p)['models'][m]['eligibility'],'unknown')
        with self.assertRaises(ValueError):xp.bulk_authorize(p)
        self.assertEqual(xp.bulk_authorize(p,[m])['authorized'],1)
        xp.configure(p,confirmed=True,shared={'rpd':5});self.assertEqual(xp.bulk_authorize(p,[m])['authorized'],0)
        self.assertEqual(xp.status(p)['models'][m]['eligibility'],'free')

    def test_cloudflare_bulk_requires_reserve(self):
        p='cloudflare';m='@cf/example/model';xp.configure(p,'test-secret',account='a'*32,confirmed=True)
        with patch.object(xp,'request',return_value={'success':True,'result':[{'name':m,'task':{'name':'Text Generation'}}]}):xp._discover_impl(p)
        self.assertEqual(xp.bulk_authorize(p,[m])['skipped'],[m]);self.assertEqual(xp.bulk_authorize(p,[m],100)['authorized'],1)
        self.assertEqual(xp.status(p)['models'][m]['neuron_reserve'],100)
