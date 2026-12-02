import io
import json
import tempfile
import unittest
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
        kinds=[e['kind'] for e in m['events']]
        self.assertIn('action_failed',kinds)
        self.assertIn('action_finished',kinds)
        self.assertIn('completed_unreviewed',kinds)
        report=ae.download(m['id'],m['report']['path']).decode()
        self.assertIn('Fără review independent',report)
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
        obj={'model':'qwen3:4b','message':{'content':'{"kind":"stop"}'},'done_reason':'length'}
        with patch.object(engine,'MODEL','other:latest'),patch.object(at,'urlopen',return_value=io.BytesIO(json.dumps(obj).encode())) as u:
            with self.assertRaises(RuntimeError):at.invoke(m,'local','short',True)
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
        self.assertEqual(m['inflight']['phase'],'action')
        ae.recover()
        m=ae.get(mid)
        self.assertEqual(m['status'],'interrupted')
        self.assertEqual(m['attempts'][a['fingerprint']],['uncertain'])
        self.assertIsNone(m['inflight'])
        with self.assertRaises(ValueError):ae.claim(mid)
        ae.claim(mid,True)
        with self.assertRaisesRegex(ValueError,'incertă'):ae.validate(ae.get(mid),raw)
        self.assertEqual(ae.get(mid)['used']['tool'],1)
        ae.interrupt(mid)

    def test_recover_decision_reservation(self):
        m=ae.create('goal')
        ae.claim(m['id']);ae.begin_decision(m['id'])
        ae.recover();m=ae.get(m['id'])
        self.assertEqual(m['status'],'interrupted')
        self.assertEqual(m['used']['local'],1)
        self.assertEqual(m['uncertain'][0]['kind'],'decision')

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

    def test_live_loop_delegates_review_and_finishes(self):
        rows=[route('groq','openai/gpt-oss-120b',88),route('nvidia','reviewer',91)]
        with patch.object(at,'available_routes',return_value=rows):
            m=ae.create('Evaluate a calculation.',limits={'local':5,'cloud':2},routes=['groq:openai/gpt-oss-120b','nvidia:reviewer'],cloud_confirmed=True,require_review=True)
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
                self.assertEqual(chosen,'nvidia:reviewer')
                self.assertTrue(structured)
                return '{"verdict":"pass","findings":"Arithmetic only; assumptions not verified."}',{'requests':1}
            with patch.object(ae,'decide',side_effect=director),patch.object(at,'invoke',side_effect=invoke) as cloud:
                ae.claim(mid);ae.run_loop(mid)
        m=ae.get(mid)
        self.assertEqual(cloud.call_count,2)
        self.assertEqual(m['status'],'completed')
        self.assertEqual(m['used']['cloud'],2)
        self.assertEqual(len(m['reviews']),1)
        self.assertEqual(m['reviews'][0]['route'],'nvidia:reviewer')
        self.assertIn('review ai',ae.download(mid,m['report']['path']).decode().lower())

    def test_review_excludes_transitive_known_families(self):
        rows=[route('groq','openai/gpt-oss-120b'),route('cloudflare','@cf/openai/gpt-oss-120b'),route('nvidia','independent')]
        with patch.object(at,'available_routes',return_value=rows):
            m=ae.create('goal',limits={'cloud':5},routes=[at.route_id(x) for x in rows],cloud_confirmed=True,require_review=True)
            m['evidence']=[{'id':'one','route':'groq:openai/gpt-oss-120b','evidence':[]},{'id':'two','route':None,'evidence':['one']}]
            raw=action('review',{'claim':'Claim','route':'auto'},['two'])
            self.assertEqual(ae.validate(m,raw)['route'],'nvidia:independent')
            with self.assertRaises(ValueError):ae.validate(m,action('review',{'claim':'Claim','route':'cloudflare:@cf/openai/gpt-oss-120b'},['two']))
            with self.assertRaises(ValueError):ae.validate(m,action('finish',{'claim':'Claim'},['two']))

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
            with patch.object(ae,'decide',side_effect=decide),patch.object(at,'invoke',side_effect=TimeoutError):
                ae.claim(m['id']);ae.run_loop(m['id'])
        m=ae.get(m['id'])
        self.assertEqual(m['status'],'inconclusive')
        self.assertEqual(m['used']['cloud'],1)
        self.assertEqual(len(m['uncertain']),1)
        self.assertEqual(m['evidence'],[])
