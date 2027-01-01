import http.client
import io
import json
import tempfile
import threading
import time
import unittest
from urllib.parse import quote
from unittest.mock import patch
import autonomous_engine as ae
import autonomous_tools as at
import engine
from storage_fixtures import isolated_storage

def action(kind,args,evidence=None):
    return {'kind':kind,'reason':'synthetic decision','args':args,'evidence':evidence or []}

def route(provider,model,score=None):
    return {'provider':provider,'model':model,'approved_score':score,'remaining_rpd':20}

class AutonomousTests(unittest.TestCase):
    def setUp(self):
        directory=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(directory))

    def captured_action(self, mid, raw):
        state=ae.begin_decision(mid)
        validated=ae.validate(state,raw)
        pending=ae.begin_action(mid,validated,{})
        ident=pending['inflight']['id']
        root=ae.workspace(mid)
        folder=root/'steps'/ident
        with ae.safe.capture_result(root,mid,ident) as capture:
            ae.safe.write_text(root,'steps/'+ident+'/action.json',
                               ae.dump(ae.journal.action_summary(validated)),exclusive=True)
            result=at.execute(pending,validated,root,folder)
        self.assertTrue(capture.closed)
        ae.finish_action(mid,ident,result,capture=capture)
        return ident,result

    def test_creation_does_not_infer(self):
        with patch.object(at,'invoke') as call:
            m=ae.create('Calculate a synthetic engineering quantity')
        call.assert_not_called()
        self.assertEqual(m['status'],'ready')
        self.assertEqual(m['used'],{'steps':0,'local':0,'cloud':0,'tool':0})
        self.assertEqual((ae.workspace(m['id'])/'mission.md').read_text(encoding='utf-8'),m['goal'])
        self.assertEqual(len(ae.detail(m['id'])['events']),1)

    def test_demo_recovers_after_failure_and_finishes(self):
        m=ae.create('',mode='demo')
        with patch.object(at,'invoke') as model,patch.object(at.data_engine,'fetch') as data,patch.object(at.research_tools,'literature') as research:
            ae.claim(m['id']);ae.run_loop(m['id'])
        model.assert_not_called();data.assert_not_called();research.assert_not_called()
        m=ae.detail(m['id'])
        self.assertEqual(m['status'],'completed_unreviewed')
        self.assertEqual(m['used'],{'steps':3,'local':0,'cloud':0,'tool':2})
        self.assertEqual(len(m['evidence']),1)
        self.assertEqual(m['evidence'][0]['kind'],'isa')
        # Internal journal records the actual lifecycle; public detail exposes
        # only historical placeholders for terminal events, not receipt claims.
        with ae.db() as c:
            kinds=[kind for kind, in c.execute('SELECT kind FROM agent_events WHERE mission=? ORDER BY seq',(m['id'],))]
        self.assertIn('action_failed',kinds)
        self.assertIn('action_finished',kinds)
        self.assertIn('completed_unreviewed',kinds)
        public=[e['kind'] for e in m['events']]
        self.assertNotIn('action_failed',public)
        self.assertNotIn('action_finished',public)
        self.assertNotIn('completed_unreviewed',public)
        self.assertEqual(public.count('historical_unconfirmed'),4)
        report=ae.download(m['id'],m['report']['path']).decode()
        self.assertIn('UNCONFIRMED. Fără verdict pass eligibil.',report)
        self.assertIsNone(m['report']['review_id'])
        self.assertEqual(m['reviews'],[])
        self.assertIn('nu sunt măsurători',report)
        self.assertEqual(engine.all_missions(),[])

    def test_arithmetic_restricted(self):
        self.assertAlmostEqual(at.arithmetic('sqrt(9)+2**3/4'),5)
        for expression in ('__import__("os")','(1).__class__','[1][0]','True','1e309','2**1000','[x for x in []]'):
            with self.subTest(expression=expression):
                with self.assertRaises((ValueError,OverflowError,SyntaxError)):
                    at.arithmetic(expression)
        with self.assertRaises(ZeroDivisionError):at.arithmetic('1/0')

    def test_cloud_and_network_permissions(self):
        with self.assertRaises(ValueError):ae.create('goal',limits={'cloud':1})
        with self.assertRaises(ValueError):ae.create('goal',routes=['groq:a'],cloud_confirmed=True)
        with self.assertRaises(ValueError):ae.create('goal',require_review=True)
        with self.assertRaises(ValueError):ae.create('goal',limits={'steps':True})
        with self.assertRaises(ValueError):ae.create('x'*5001)
        m=ae.create('goal')
        for raw in (action('shell',{'command':'whoami'}),action('research',{'query':'public'}),action('data',{}),action('lab',{'code':'pass','tests':'pass'}),action('delegate',{'task':'test','role':'general','route':'groq:a'})):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):ae.validate(m,raw)

    def test_local_identity_and_response_truncation(self):
        with patch.object(engine,'MODEL','qwen3:4b'):
            m=ae.create('goal')
        ae.claim(m['id']);m=ae.begin_decision(m['id'])
        obj={'model':'qwen3:4b','done':True,'message':{'role':'assistant','content':'{"kind":"stop"}'},'done_reason':'length'}
        with patch.object(engine,'MODEL','other:latest'),patch.object(at,'urlopen',return_value=io.BytesIO(json.dumps(obj).encode())) as u:
            with self.assertRaises(RuntimeError):at.invoke(m,'local',ae.decision_prompt(m),True)
        body=json.loads(u.call_args.args[0].data)
        self.assertEqual(body['model'],'qwen3:4b')
        self.assertEqual(body['format'],'json')

    def test_auto_director_uses_approved_only(self):
        rows=[route('groq','a'),route('nvidia','b',80)]
        with patch.object(at,'available_routes',return_value=rows):
            m=ae.create('goal',limits={'cloud':4},routes=['groq:a','nvidia:b'],director='auto',cloud_confirmed=True)
            self.assertEqual(m['director'],'nvidia:b')
        with patch.object(at,'available_routes',return_value=[route('groq','a')]):
            m=ae.create('goal',limits={'cloud':4},routes=['groq:a'],director='auto',cloud_confirmed=True)
            self.assertEqual(m['director'],'local')

    def test_decision_budget_bounded(self):
        m=ae.create('goal',limits={'steps':4,'local':4,'tool':10})
        def director(state):
            return action('calculate',{'expression':str(state['used']['steps'])+'+1','unit':'1'}),{}
        with patch.object(ae,'decide',side_effect=director) as model:
            ae.claim(m['id']);ae.run_loop(m['id'])
        result=ae.get(m['id'])
        self.assertEqual(model.call_count,4)
        self.assertEqual(result['status'],'budget_exhausted')
        self.assertEqual(result['used'],{'steps':4,'local':4,'cloud':0,'tool':4})

    def test_pause_between_decision_and_tool(self):
        m=ae.create('goal')
        def director(state):
            ae.pause(state['id'])
            return action('calculate',{'expression':'2+2','unit':'1'}),{}
        with patch.object(ae,'decide',side_effect=director),patch.object(at,'execute') as tool:
            ae.claim(m['id']);ae.run_loop(m['id'])
        tool.assert_not_called()
        result=ae.get(m['id'])
        self.assertEqual(result['status'],'paused')
        self.assertEqual(result['used']['local'],1)
        self.assertEqual(result['used']['tool'],0)
        self.assertIsNone(result['inflight'])

    def test_invalid_decision_streak_stops(self):
        m=ae.create('goal')
        with patch.object(ae,'decide',return_value=('not json',{'requests':1})) as model:
            ae.claim(m['id']);ae.run_loop(m['id'])
        result=ae.detail(m['id'])
        self.assertEqual(model.call_count,3)
        self.assertEqual(result['status'],'inconclusive')
        self.assertEqual(result['used']['local'],3)
        self.assertEqual(result['used']['tool'],0)
        self.assertEqual(len([e for e in result['events'] if e['kind']=='decision_rejected']),3)

    def test_restart_uncertain_action_not_replayed(self):
        m=ae.create('goal')
        mid=m['id'];ae.claim(mid)
        m=ae.begin_decision(mid)
        raw=action('calculate',{'expression':'2+2','unit':'1'})
        a=ae.validate(m,raw)
        m=ae.begin_action(mid,a,{})
        self.assertEqual(m['used']['tool'],1)
        inflight=m['inflight']
        self.assertEqual(inflight['phase'],'action')
        ae.recover()
        ae.recover()
        visible=ae.detail(mid)
        m=ae.get(mid)
        self.assertEqual(visible['status'],'interrupted')
        self.assertEqual(visible['attempts'],{})
        self.assertEqual(visible['uncertain'],[{'provenance':'UNCONFIRMED'}])
        self.assertEqual(visible['observations'],[])
        self.assertIsNone(visible['inflight'])
        self.assertEqual(m['status'],'interrupted')
        self.assertEqual(m['attempts'][a['fingerprint']],['uncertain'])
        self.assertIsNone(m['inflight'])
        self.assertEqual(m['evidence'],[])
        self.assertEqual(m['uncertain'],[{
            'phase':'action','step':1,'kind':'calculate','route':None,'outcome':'unknown',
            'cause':'interruption','reason':'Proces întrerupt','id':inflight['id'],
            'fingerprint':a['fingerprint'],'evidence':[],'started_event_seq':inflight['started_event_seq'],
        }])
        started=next(e for e in visible['events'] if e['seq']==inflight['started_event_seq'])
        self.assertEqual(started['kind'],'action_started')
        self.assertEqual(started['detail'],{'provenance':'HISTORICAL_UNCONFIRMED'})
        self.assertNotIn('action',started['detail'])
        with ae.db() as c:
            row=c.execute('SELECT payload FROM agent_events WHERE seq=?',(started['seq'],)).fetchone()
            self.assertEqual(json.loads(row[0])['action'],{
                'kind':'calculate','route':None,'args':{'expression':'2+2'},
                'omitted_args':['unit'],'evidence':[],'fingerprint':a['fingerprint'],
            })
        with self.assertRaises(ValueError):ae.claim(mid)
        ae.claim(mid,True)
        with self.assertRaisesRegex(ValueError,'incertă'):ae.validate(ae.get(mid),raw)
        with patch.object(at,'invoke',side_effect=AssertionError('offline test')),patch.object(
            ae,'decide',return_value=(action('stop',{'message':'Reviewed checkpoint.'}),{}),
        ):
            ae.run_loop(mid)
        resumed=ae.get(mid)
        self.assertEqual(resumed['status'],'inconclusive')
        self.assertEqual(resumed['used']['tool'],1)
        self.assertEqual(resumed['uncertain'],m['uncertain'])

    def test_legacy_action_checkpoint_recovers_start_event_and_route(self):
        mid=ae.create('Legacy checkpoint')['id']
        ae.claim(mid)
        m=ae.begin_decision(mid)
        a=ae.validate(m,action('delegate',{'task':'Synthetic task','role':'general','route':'local'}))
        inflight=ae.begin_action(mid,a,{})['inflight']
        ae.change(mid,lambda c,m:m['inflight'].pop('started_event_seq'))
        ae.recover()
        unknown=ae.get(mid)['uncertain'][0]
        self.assertEqual(unknown['route'],'local')
        self.assertEqual(unknown['started_event_seq'],inflight['started_event_seq'])
        self.assertEqual(unknown['fingerprint'],a['fingerprint'])

    def test_recover_decision_reservation(self):
        m=ae.create('goal')
        ae.claim(m['id']);pending=ae.begin_decision(m['id'])['inflight']
        ae.recover();m=ae.get(m['id'])
        self.assertEqual(m['status'],'interrupted')
        self.assertEqual(m['used']['local'],1)
        self.assertEqual(m['uncertain'][0]['kind'],'decision')
        self.assertEqual(m['uncertain'][0]['route'],'local')
        self.assertEqual(m['uncertain'][0]['started_event_seq'],pending['started_event_seq'])

    def test_one_worker_and_deadline(self):
        a=ae.create('A');b=ae.create('B')
        ae.claim(a['id'])
        with self.assertRaises(ValueError):ae.claim(b['id'])
        ae.interrupt(a['id'])
        ae.claim(b['id'])
        ae.change(b['id'],lambda c,m:m.update(deadline=0))
        result=ae.begin_decision(b['id'])
        self.assertEqual(result['status'],'budget_exhausted')
        self.assertEqual(result['used']['steps'],0)

    def test_integrity_guard(self):
        m=ae.create('',mode='demo');ae.claim(m['id']);ae.run_loop(m['id'])
        m=ae.get(m['id']);row=m['evidence'][0]['files'][0]
        self.assertTrue(ae.download(m['id'],row['path']))
        p=ae.workspace(m['id'])/row['path'];p.write_bytes(b'changed')
        with self.assertRaises(ValueError):ae.download(m['id'],row['path'])
        with self.assertRaises(ValueError):at.evidence_context(m,[m['evidence'][0]['id']],ae.workspace(m['id']))
        with self.assertRaises(ValueError):at.safe_path(ae.workspace(m['id']),'../secret.txt')
        with self.assertRaises(ValueError):ae.download(m['id'],'mission.md')

    def test_live_loop_mixed_evidence_review_is_ineligible_and_bounded(self):
        rows=[route('groq','openai/gpt-oss-120b',88),route('nvidia','openai/gpt-oss-20b',91)]
        with patch.object(at,'available_routes',return_value=rows):
            m=ae.create('Evaluate a calculation.',limits={'local':5,'cloud':2},routes=['groq:openai/gpt-oss-120b','nvidia:openai/gpt-oss-20b'],cloud_confirmed=True,require_review=True)
            mid=m['id']
            def director(state):
                step=state['used']['steps']
                if step==1:return action('calculate',{'expression':'2*3','unit':'W'}),{}
                ids=[x['id'] for x in state['evidence']]
                if step==2:return action('delegate',{'task':'Check numeric inputs','role':'engineering','route':'groq:openai/gpt-oss-120b'},ids),{}
                if step==3:return action('review',{'claim':'Synthetic product is 6 W.','route':'auto'},ids),{}
                return action('finish',{'claim':'Synthetic product is 6 W.'},ids),{}
            def invoke(state,chosen,prompt,structured=False):
                if chosen=='groq:openai/gpt-oss-120b':
                    return 'Synthetic result: 6 W.',{'requests':1}
                self.assertEqual(chosen,'nvidia:openai/gpt-oss-20b')
                self.assertTrue(structured)
                return '{"verdict":"pass","findings":"Arithmetic only; assumptions not verified."}',{'requests':1}
            with patch.object(ae,'decide',side_effect=director),patch.object(at,'invoke',side_effect=invoke) as cloud:
                ae.claim(mid);ae.run_loop(mid)
        m=ae.get(mid)
        self.assertEqual([call.args[1] for call in cloud.call_args_list],
                         ['groq:openai/gpt-oss-120b', 'nvidia:openai/gpt-oss-20b'])
        first, second = m['evidence']
        self.assertEqual([first['kind'], second['kind']], ['calculate', 'delegate'])
        self.assertEqual(first['evidence_metadata']['provenance_status'], 'observed')
        self.assertEqual(second['evidence_metadata']['provenance_status'], 'incomplete')
        self.assertEqual(second['evidence_metadata']['dependency_evidence_ids'], [first['id']])
        review, = m['reviews']
        self.assertEqual(review['route'], 'nvidia:openai/gpt-oss-20b')
        self.assertEqual(ae.journal.public_route(review['route']), review['route'])
        self.assertNotEqual(at.family(review['route']), at.family(second['route']))
        self.assertEqual(review['verdict'], 'pass')
        ids = [first['id'], second['id']]
        self.assertEqual(review['evidence'], ids)
        # A distinct reviewer and recorded pass over all references are necessary,
        # but mixed delegated claims are not qualified calculation evidence.
        self.assertIsNone(ae.matching_review(m, 'Synthetic product is 6 W.', ids))
        self.assertEqual(ae.detail(mid)['reviews'][0]['coverage_status'], 'UNCONFIRMED')
        self.assertIsNone(m['report'])
        self.assertEqual(m['status'], 'budget_exhausted')
        self.assertEqual(m['used'], {'steps':5, 'local':5, 'cloud':2, 'tool':1})
        self.assertEqual(m['used']['local'], m['limits']['local'])
        self.assertEqual(m['used']['cloud'], m['limits']['cloud'])
        events = [event['kind'] for event in ae.detail(mid)['events']]
        self.assertEqual(events.count('decision_rejected'), 2)
        self.assertEqual(events[-1], 'budget_exhausted')

    def test_review_excludes_transitive_known_families(self):
        producer='groq:openai/gpt-oss-120b'
        alias='cloudflare:@cf/openai/gpt-oss-120b'
        distinct='nvidia:openai/gpt-oss-20b'
        rows=[route('groq','openai/gpt-oss-120b'),route('cloudflare','@cf/openai/gpt-oss-120b'),route('nvidia','openai/gpt-oss-20b')]
        self.assertEqual(at.family(producer),at.family(alias))
        self.assertNotEqual(at.family(producer),at.family(distinct))
        with patch.object(at,'available_routes',return_value=rows):
            m=ae.create('goal',limits={'cloud':5},routes=[at.route_id(x) for x in rows],cloud_confirmed=True,require_review=True)
            mid=m['id'];ae.claim(mid)
            # Forged ancestry has no live receipt; rejection is necessary.
            fake={**ae.get(mid),'evidence':[{'id':'one','route':producer,'evidence':[]}]}
            with self.assertRaises(ValueError):
                ae.validate(fake,action('review',{'claim':'Claim','route':'auto'},['one']))
            with patch.object(at,'invoke',return_value=('Synthetic model observation',{'requests':1})) as model:
                first,_=self.captured_action(mid,action('delegate',{'task':'Fixture only','role':'general','route':producer}))
                model.assert_called_once()
            second,_=self.captured_action(mid,action('calculate',{'expression':'2+2','unit':'1'},[first]))
            m=ae.get(mid)
            self.assertEqual(m['evidence'][1]['evidence'],[first])
            self.assertIsNone(m['evidence'][1]['route'])
            raw=action('review',{'claim':'Claim','route':'auto'},[second])
            self.assertEqual(ae.validate(m,raw)['route'],distinct)
            with self.assertRaises(ValueError):ae.validate(m,action('review',{'claim':'Claim','route':alias},[second]))
            with self.assertRaises(ValueError):ae.validate(m,action('finish',{'claim':'Claim'},[second]))
            ae.interrupt(mid)

    def test_live_director_observes_failure_and_inspects_evidence(self):
        m=ae.create('Correct a failed calculation and read its artifact.')
        def director(state):
            step=state['used']['steps']
            if step==1:return action('calculate',{'expression':'1/0','unit':'1'}),{}
            if step==2:
                self.assertEqual(state['observations'][-1]['kind'],'action_failed')
                return action('calculate',{'expression':'sqrt(16)','unit':'1'}),{}
            if step==3:
                item=state['evidence'][0]
                path=next(r['path'] for r in item['files'] if r['path'].endswith('/result.txt'))
                return action('inspect',{'path':path,'offset':0,'count':1200},[item['id']]),{}
            self.assertEqual(state['evidence'][-1]['kind'],'inspect')
            return action('finish',{'claim':'Synthetic correction returned 4.'},[state['evidence'][-1]['id']]),{}
        with patch.object(ae,'decide',side_effect=director):
            ae.claim(m['id']);ae.run_loop(m['id'])
        m=ae.get(m['id'])
        self.assertEqual(m['status'],'completed_unreviewed')
        self.assertEqual(m['used']['steps'],4)
        self.assertEqual(m['used']['tool'],3)
        self.assertEqual([x['kind'] for x in m['evidence']],['calculate','inspect'])
        self.assertEqual(m['evidence'][1]['evidence'],[m['evidence'][0]['id']])

    def test_external_failure_reserved_and_no_identical_replay(self):
        rows=[route('groq','a')]
        with patch.object(at,'available_routes',return_value=rows):
            m=ae.create('goal',limits={'cloud':2},routes=['groq:a'],cloud_confirmed=True)
            raw=action('delegate',{'task':'Test','role':'general','route':'groq:a'})
            def decide(state):
                if state['used']['steps']==1:return raw,{}
                return action('stop',{'message':'No verified response'}),{}
            with patch.object(ae,'decide',side_effect=decide),patch.object(at,'invoke',side_effect=TimeoutError) as invoked:
                ae.claim(m['id']);ae.run_loop(m['id'])
            invoked.assert_called_once()
        mid=m['id']
        visible=ae.detail(mid)
        m=ae.get(mid)
        self.assertEqual(visible['status'],'inconclusive')
        self.assertEqual(visible['uncertain'],[{'provenance':'UNCONFIRMED'}])
        self.assertEqual(visible['observations'],[{'kind':'history','provenance':'UNCONFIRMED'}])
        self.assertEqual(m['status'],'inconclusive')
        self.assertEqual(m['used']['cloud'],1)
        self.assertEqual(len(m['uncertain']),1)
        self.assertEqual(m['uncertain'][0]['outcome'],'unknown')
        self.assertEqual(m['uncertain'][0]['cause'],'execution_error')
        self.assertEqual(m['uncertain'][0]['route'],'groq:a')
        self.assertIn('action_uncertain',[o['kind'] for o in m['observations']])
        with ae.db() as c:
            kinds=[kind for kind, in c.execute('SELECT kind FROM agent_events WHERE mission=? ORDER BY seq',(mid,))]
        self.assertNotIn('action_failed',kinds)
        self.assertEqual(kinds.count('uncertain'),1)
        self.assertEqual(m['uncertain'][0]['fingerprint'] in m['attempts'],True)
        self.assertEqual(m['attempts'][m['uncertain'][0]['fingerprint']],['uncertain'])
        self.assertEqual(m['evidence'],[])


    def test_http_agent_routes_csrf_and_demo(self):
        import app
        with app.LocalServer(('127.0.0.1',0),app.Handler) as server:
            port=server.server_address[1]
            with patch.object(app,'PORT',port),patch.object(engine,'ACTIVE',set()),patch.object(at,'invoke') as model:
                worker=threading.Thread(target=server.serve_forever,daemon=True)
                worker.start()
                def call(method,path,body=None,authorized=False):
                    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=10)
                    headers={'Content-Type':'application/json'}
                    if authorized:headers['X-Studio-Token']=app.TOKEN
                    try:
                        conn.request(method,path,body=json.dumps(body).encode() if body is not None else None,headers=headers)
                        response=conn.getresponse();return response.status,response.read()
                    finally:conn.close()
                try:
                    code,_=call('POST','/api/autonomous',{'mode':'demo','goal':''})
                    self.assertEqual(code,403)
                    self.assertEqual(ae.list_missions(),[])
                    code,raw=call('POST','/api/autonomous',{'mode':'demo','goal':''},True)
                    self.assertEqual(code,201)
                    m=json.loads(raw);mid=m['id']
                    self.assertEqual(m['status'],'ready')
                    code,_=call('POST','/api/autonomous/'+mid+'/start',{},True)
                    self.assertEqual(code,200)
                    deadline=time.monotonic()+10
                    while time.monotonic()<deadline:
                        code,raw=call('GET','/api/autonomous/'+mid,authorized=True)
                        self.assertEqual(code,200)
                        m=json.loads(raw)
                        if m['status']!='running' and mid not in ae.ACTIVE:break
                        time.sleep(.025)
                    self.assertEqual(m['status'],'completed_unreviewed')
                    code,report=call('GET','/api/autonomous/'+mid+'/files/'+quote(m['report']['path'],safe=''),authorized=True)
                    self.assertEqual(code,200)
                    self.assertIn(b'SHA-256',report)
                    code,_=call('GET','/api/autonomous/'+mid+'/files/'+quote('../secret.txt',safe=''),authorized=True)
                    self.assertEqual(code,400)
                    model.assert_not_called()
                finally:
                    server.shutdown();worker.join()

    def test_lab_only_receives_verified_evidence_files(self):
        # Production lab remains blocked. Only the pre-existing mock adapter
        # qualification fixture is exercised; absolutely no native execution.
        self.assertFalse(at.python_lab.status()['ready'])
        with self.assertRaises(ValueError):
            ae.create('Run a synthetic isolated calculation.',lab=True)
        self.enterContext(patch.object(at.python_lab,'status',return_value={'ready':True}))
        m=ae.create('Run a synthetic isolated calculation.',lab=True)
        mid=m['id'];ae.claim(mid)
        ident,_=self.captured_action(mid,action('isa',{'altitudes_m':[0,1000],'wind_ms':None}))
        root=ae.workspace(mid)
        def fake(program,inputs,target):
            self.assertEqual(program['code'],'print(123)')
            self.assertEqual({name.split('-',1)[1] for name,_ in inputs},{'wind.csv','parameters.json'})
            self.assertTrue(all(isinstance(raw,bytes) and raw for _,raw in inputs))
            ae.safe.write_text(root,(target/'output'/'result.json').relative_to(root).as_posix(),'{"value":123}',exclusive=True)
            return {'success':True,'files':['result.json']}
        with patch.object(at.python_lab,'run',side_effect=fake) as lab:
            _,result=self.captured_action(mid,action('lab',{'code':'print(123)','tests':'assert True'},[ident]))
        self.assertEqual(lab.call_count,1)
        self.assertIn('NU validare independentă',result['summary'])
        ae.interrupt(mid)
