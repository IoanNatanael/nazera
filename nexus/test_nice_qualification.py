"""NICE 1.0 qualification harness tests, no network or live inference."""
import base64
import contextlib
import io
import json
import random
import unittest
import urllib.request
from unittest.mock import patch

from nexus_adaptive import ModelProfile
from nexus_cognitive import exact_arithmetic
from nexus_nice_qualification import (
    Case, ENDPOINT, MeteredLocalOpener, assisted_reply, baseline_reply,
    case_digest, classify, grade, make_cases, messages_for, run_campaign, sample_resources, main,
)


class Transport:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []
    def open(self, request, timeout=0):
        self.requests.append((request.full_url,json.loads(request.data or b'{}')))
        if not self.replies:
            raise AssertionError('Unexpected inference')
        return io.BytesIO(json.dumps(self.replies.pop(0)).encode())


def reply(text, **extra):
    return {'done':True,'done_reason':'stop','message':{'content':text},'prompt_eval_count':100,'eval_count':12,**extra}


def request(path='/api/chat', model='demo', **extra):
    return urllib.request.Request(ENDPOINT+path, data=json.dumps({'model':model,'stream':False,'messages':[{'role':'user','content':'test'}],**extra}).encode(),method='POST')


class QualificationTests(unittest.TestCase):
    def test_sizes_and_domains(self):
        self.assertEqual(len(make_cases()),32)
        self.assertEqual(len(make_cases(vision=True)),36)
        self.assertEqual(len(make_cases(preset='smoke')),8)
        self.assertEqual(len(make_cases(preset='smoke',vision=True)),9)
        self.assertEqual(len({c.domain for c in make_cases()}),8)
        self.assertEqual(len({c.id for c in make_cases(vision=True)}),36)
    def test_seed_reproducibility(self):
        self.assertEqual(make_cases(2,vision=True),make_cases(2,vision=True))
        self.assertNotEqual(case_digest(make_cases(2)),case_digest(make_cases(3)))
        self.assertEqual(case_digest(make_cases(2)),case_digest(make_cases(2)))
    def test_bounds(self):
        for seed in (-1,2**32,True,'2'):
            with self.assertRaises(ValueError): make_cases(seed)
        with self.assertRaises(ValueError): make_cases(preset='all')
        with self.assertRaises(ValueError): run_campaign([],None,None)
        with self.assertRaises(ValueError): run_campaign(make_cases(),None,None,repeat=4)
        c=make_cases()[0]
        with self.assertRaises(ValueError): run_campaign([c,c],None,None)
    def test_exact_oracle_uses_expected_not_engine(self):
        c=Case('M','math','2+2','5','number')
        self.assertFalse(grade(c,exact_arithmetic(c.prompt).answer()))
        self.assertFalse(grade(c,'4'))
        self.assertTrue(grade(c,'5'))
    def test_generated_math_fixtures(self):
        for seed in range(50):
            for c in make_cases(seed)[:4]:
                self.assertTrue(grade(c,exact_arithmetic(c.prompt).answer()),c.prompt)
    def test_strict_grading(self):
        c=Case('X','math','1/2','1/2','number')
        for good in ('0,5','0.5','1/2','2/4'):
            self.assertTrue(grade(c,good))
        for bad in ('0.5 or 2','answer: 0.5','0.5\n2','1/0','nan','5e-1','1' * 10000,None):
            self.assertFalse(grade(c,bad))
        self.assertFalse(grade(Case('Y','logic','question','NU'),'DA sau NU'))
    def test_document_arms_share_exact_evidence(self):
        c=next(x for x in make_cases() if x.document)
        self.assertEqual(messages_for(c,'baseline'),messages_for(c,'assisted'))
        self.assertIn(c.expected,messages_for(c,'assisted')[1]['content'])
        self.assertEqual(messages_for(c,'assisted')[-1]['content'],c.prompt)
    def test_context_and_current_request(self):
        c=next(x for x in make_cases() if x.history)
        for arm in ('baseline','assisted'):
            m=messages_for(c,arm)
            self.assertEqual(m[-1],{'role':'user','content':c.prompt})
            self.assertEqual([(x['role'],x['content']) for x in m[1:-1]],list(c.history))
    def test_older_context_fixture_recovers_relevant_exchange(self):
        c=next(x for x in make_cases() if x.id=='C4')
        msgs=messages_for(c,'assisted')
        self.assertIn(c.history[0][1],[m['content'] for m in msgs])
        self.assertEqual(msgs[-1]['content'],c.prompt)
    def test_image_order_and_no_tools(self):
        c=make_cases(vision=True)[-1]
        for arm in ('baseline','assisted'):
            msgs=messages_for(c,arm)
            self.assertEqual(msgs[-1]['images'],list(c.images))
            self.assertNotEqual(c.images[0],c.images[1])
            self.assertEqual(base64.b64decode(c.images[0])[:8],b'\x89PNG\r\n\x1a\n')
            self.assertNotIn('tools',msgs[-1])
    def test_classification_no_false_high_success(self):
        c=Case('X','logic','q','NU')
        for status in ('uncertain','not_reviewed',None,'not_requested','deterministic'):
            self.assertEqual(classify(c,'assisted',{'ok':True,'response':'NU','review_status':status}),'UNCONFIRMED')
        self.assertEqual(classify(c,'assisted',{'ok':True,'response':'NU','review_status':'reviewed'}),'CORRECT')
        self.assertEqual(classify(c,'baseline',{'ok':True,'response':'DA'}),'INCORRECT')
        self.assertEqual(classify(c,'assisted',{'ok':False,'response':'NU','review_status':'reviewed'}),'ERROR')
        self.assertEqual(classify(c,'assisted',{'ok':True,'cancelled':True}),'CANCELLED')
    def test_campaign_paired_delta_and_order(self):
        cases=make_cases(preset='smoke')[:2]
        seen=[]
        def b(c):
            seen.append(('b',c.id));return {'ok':True,'response':c.expected}
        def a(c):
            seen.append(('a',c.id));return {'ok':True,'response':'wrong','review_status':'reviewed'}
        r=run_campaign(cases,b,a,repeat=2)
        self.assertEqual(seen[:4],[('b',cases[0].id),('a',cases[0].id),('a',cases[1].id),('b',cases[1].id)])
        self.assertEqual(seen[4:6],[('a',cases[0].id),('b',cases[0].id)])
        self.assertEqual(r['paired']['baseline_only'],4)
        self.assertEqual(r['paired']['delta_percentage_points'],-100)
        self.assertEqual(r['totals']['assisted']['accuracy'],0)
        self.assertEqual(r['totals']['baseline']['accuracy'],1)
    def test_errors_and_invalid_results_are_counted(self):
        def broken(_): raise RuntimeError('synthetic')
        r=run_campaign(make_cases()[:1],broken,lambda _:None)
        self.assertEqual(r['totals']['baseline']['error'],1)
        self.assertEqual(r['totals']['assisted']['error'],1)
        self.assertEqual(r['paired']['neither_correct'],1)
    def test_unknown_vision_is_skipped_not_zero(self):
        c=make_cases(vision=True)[-1]
        def never(_): self.fail('unexpected inference')
        for support in (False,None):
            r=run_campaign([c],never,never,vision_supported=support)
            self.assertEqual(r['totals']['assisted']['skipped'],1)
            self.assertIsNone(r['totals']['assisted']['accuracy'])
            self.assertEqual(r['paired']['incomplete'],1)
    def test_interrupt_stops_campaign(self):
        def stop(_): raise KeyboardInterrupt()
        def never(_): self.fail('continued after interruption')
        r=run_campaign(make_cases()[:2],stop,never)
        self.assertTrue(r['interrupted'])
        self.assertEqual([x['status'] for x in r['rows']],['CANCELLED','SKIPPED','SKIPPED','SKIPPED'])
    def test_meter_counts_tokens_and_attempts(self):
        t=Transport([reply('A'),{'done':True,'message':{'content':'B'}}])
        m=MeteredLocalOpener('demo',t)
        m.open(request());m.open(request())
        self.assertEqual(m.stats['chat_attempts'],2)
        self.assertEqual(m.stats['chat_responses'],2)
        self.assertEqual(m.stats['generated_tokens_observed'],12)
        self.assertEqual(m.stats['prompt_tokens_observed'],100)
        self.assertEqual(m.stats['responses_with_token_counts'],1)
        m.reset();self.assertEqual(m.stats['chat_attempts'],0)
    def test_meter_rejects_nonlocal_and_unapproved_requests(self):
        t=Transport([]);m=MeteredLocalOpener('demo',t)
        for req in (urllib.request.Request('https://example.com/api/chat'),request('/api/pull'),request(model='other'),request(tools=[]),request(stream=True),request(messages=[])):
            with self.assertRaises(ValueError): m.open(req)
        self.assertEqual(t.requests,[])
    def test_meter_refuses_missing_completion(self):
        m=MeteredLocalOpener('demo',Transport([{'message':{'content':'A'}}]))
        with self.assertRaises(ValueError): m.open(request())
        self.assertEqual(m.stats['chat_responses'],1)
    def test_baseline_truncation_not_accepted(self):
        m=MeteredLocalOpener('demo',Transport([reply('180',done_reason='length')]))
        r=baseline_reply(make_cases()[0],'demo',ModelProfile('demo'),m)
        self.assertFalse(r['ok'])
    def test_assisted_arithmetic_has_no_model_calls(self):
        c=make_cases()[0];t=Transport([]);m=MeteredLocalOpener('demo',t)
        r=assisted_reply(c,'demo',m)
        self.assertEqual(classify(c,'assisted',r),'CORRECT')
        self.assertEqual(m.stats['chat_attempts'],0)
        self.assertEqual(t.requests,[])
    def test_assisted_review_tokens_are_counted(self):
        c=next(x for x in make_cases() if x.id=='L1')
        t=Transport([{'capabilities':['completion'],'model_info':{'general.architecture':'x','x.context_length':8192}},reply('NU'),reply('{"verdict":"pass","answer":"NU"}')])
        m=MeteredLocalOpener('demo',t)
        r=assisted_reply(c,'demo',m)
        self.assertEqual(classify(c,'assisted',r),'CORRECT')
        self.assertEqual(m.stats['chat_attempts'],2)
        self.assertEqual(m.stats['generated_tokens_observed'],24)
        self.assertEqual(m.stats['metadata_requests'],1)
        self.assertTrue(all('tools' not in body for _,body in t.requests))
    def test_optional_resource_snapshot_metadata(self):
        t=Transport([{'models':[{'name':'demo','size':1000,'size_vram':800}]}])
        m=MeteredLocalOpener('demo',t)
        result=sample_resources('demo',m)
        self.assertTrue(result['model_loaded'])
        self.assertEqual(result['ollama_reported_vram_bytes'],800)
        self.assertEqual(result['ollama_reported_model_bytes'],1000)
        self.assertEqual(m.stats['chat_attempts'],0)
    def test_resource_snapshot_unavailable_not_zero(self):
        m=MeteredLocalOpener('demo',Transport([{'models':[]}]))
        result=sample_resources('demo',m)
        self.assertFalse(result['model_loaded'])
        self.assertIsNone(result['ollama_reported_vram_bytes'])
        result=sample_resources('demo',m)
        self.assertIsNone(result['model_loaded'])
        self.assertTrue(result['errors'])
    def test_resource_sampling_separate_from_inference_metrics(self):
        c=make_cases()[0]
        meter=MeteredLocalOpener('demo',Transport([{'models':[]}]*4))
        def fn(case):
            return {'ok':True,'response':case.expected,'review_status':'deterministic'}
        r=run_campaign([c],fn,fn,meter=meter,resource_sampler=lambda:sample_resources('demo',meter))
        self.assertEqual(r['totals']['assisted']['metadata_requests'],0)
        self.assertFalse(r['rows'][0]['resource_before']['model_loaded'])
        self.assertFalse(r['rows'][0]['resource_after']['model_loaded'])
        self.assertEqual(len(meter.transport.requests),4)
    def test_live_cli_requires_explicit_permission(self):
        with patch('nexus_nice_qualification.MeteredLocalOpener') as op, patch('sys.stderr',io.StringIO()):
            with self.assertRaises(SystemExit): main(['--model','demo'])
            op.assert_not_called()
    def test_complete_fake_cli_campaign_exports_identity_and_results(self):
        cases=make_cases(preset='smoke')
        profile={'capabilities':['completion'],'model_info':{'general.architecture':'x','x.context_length':8192}}
        scripted=[{'models':[{'name':'demo','digest':'synthetic-digest','size':1000}]},profile]
        for i,c in enumerate(cases):
            arms=('baseline','assisted') if i%2==0 else ('assisted','baseline')
            for arm in arms:
                if arm=='baseline':
                    scripted.append(reply(c.expected))
                elif c.domain!='math':
                    scripted.extend([profile,reply(c.expected),reply(json.dumps({'verdict':'pass','answer':c.expected}))])
        transport=Transport(scripted)
        meter=MeteredLocalOpener('demo',transport)
        buf=io.StringIO()
        with patch('nexus_nice_qualification.MeteredLocalOpener',return_value=meter), contextlib.redirect_stdout(buf):
            self.assertEqual(main(['--model','demo','--run']),0)
        report=json.loads(buf.getvalue())
        self.assertEqual(report['model_identity']['digest'],'synthetic-digest')
        self.assertEqual(report['totals']['assisted']['correct'],8)
        self.assertEqual(report['totals']['baseline']['correct'],8)
        self.assertEqual(report['totals']['assisted']['chat_attempts'],14)
        self.assertEqual(report['autonomous_pc_qualification'],'NOT_RUN')
        self.assertEqual(transport.replies,[])
        self.assertEqual(report['case_sha256'],case_digest(cases))
    def test_cli_no_model_download_when_missing(self):
        with patch('nexus_nice_qualification.ollama.list_models',return_value=[]), patch('sys.stderr',io.StringIO()):
            with self.assertRaises(SystemExit): main(['--model','demo','--run'])


if __name__ == '__main__':
    unittest.main()
