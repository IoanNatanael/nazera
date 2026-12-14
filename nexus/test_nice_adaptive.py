import io
import json
import threading
import unittest
from unittest.mock import patch
from nexus_adaptive import (parse_model_profile, ModelProfile, inference_policy,
                            strict_json, check_json_command, json_command)
from nexus_chat_quality import build_chat_messages, review_answer
from nexus_ollama import chat_only_reply
from nexus_nice_benchmark import CASES, grade, run_campaign
from test_local_chat_quality import FakeOllama

class MetadataFake(FakeOllama):
    def __init__(self, replies, metadata):
        super().__init__(replies)
        self.metadata=metadata
    def open(self, request, timeout=0):
        if request.full_url.endswith('/api/show'):
            self.requests.append((request.full_url,json.loads(request.data)))
            return io.BytesIO(json.dumps(self.metadata).encode())
        return super().open(request,timeout)

def metadata(ctx=4096,caps=('completion',)):
    return {'capabilities':list(caps),'model_info':{'general.architecture':'example','example.context_length':ctx,'vision.context_length':99999},'details':{'parameter_size':'4B','quantization_level':'Q4'}}

class AdaptiveTests(unittest.TestCase):
    def test_profile_declared_not_guessed(self):
        p=parse_model_profile('x',metadata())
        self.assertEqual(p.context,4096); self.assertFalse(p.supports('thinking'))
        self.assertIn('4B',p.report()); self.assertIn('nu benchmark',p.report())
    def test_unknown_or_malformed_metadata(self):
        for data in ({},None,{'capabilities':[1],'model_info':[]},metadata(True),metadata(-1)):
            p=parse_model_profile('x',data)
            self.assertEqual(p.context,8192)
        self.assertIsNone(parse_model_profile('x',{}).supports('vision'))
    def test_context_never_expanded(self):
        self.assertEqual(parse_model_profile('x',metadata(100000)).context,8192)
    def test_policy_bounded_and_no_mutation(self):
        msgs=build_chat_messages([], 'Salut')
        old=json.dumps(msgs)
        p=inference_policy(ModelProfile('x'),msgs,'high',simple=True)
        self.assertEqual(p.thinking,'instant');self.assertLessEqual(p.output_limit,512)
        self.assertEqual(json.dumps(msgs),old)
    def test_high_review_even_without_native_thinking(self):
        fake=MetadataFake(['answer',{'verdict':'pass','answer':'answer'}],metadata())
        r=chat_only_reply(build_chat_messages([], 'Explică situația.'),model='selected',reasoning='high',opener=fake)
        self.assertEqual(r['review_status'],'reviewed');self.assertEqual(len(fake.chats),2)
        self.assertEqual(r['context_limit'],4096)
        for q in fake.chats:
            self.assertNotIn('think',q);self.assertNotIn('tools',q);self.assertEqual(q['model'],'selected')
            self.assertEqual(q['options']['num_ctx'],4096);self.assertGreater(q['options']['num_predict'],0)
    def test_native_reasoning_supported(self):
        fake=MetadataFake(['answer'],metadata(caps=('completion','thinking')))
        r=chat_only_reply(build_chat_messages([], 'Explică situația.'),reasoning='medium',opener=fake)
        self.assertTrue(r['ok']);self.assertEqual(fake.chats[0]['think'],'medium')
    def test_context_preflight_no_silent_cut(self):
        fake=MetadataFake([],metadata(512))
        r=chat_only_reply(build_chat_messages([], 'x'*2000),reasoning='high',opener=fake)
        self.assertFalse(r['ok']);self.assertIn('Context estimat',r['error']);self.assertEqual(fake.chats,[])
    def test_context_saturation_uses_actual_limit(self):
        fake=MetadataFake([{'message':{'content':'answer'},'prompt_eval_count':4010}],metadata())
        r=chat_only_reply(build_chat_messages([], 'Explică situația.'),reasoning='high',opener=fake)
        self.assertFalse(r['ok']);self.assertEqual(len(fake.chats),1)
    def test_review_budget_can_fail_without_false_success(self):
        fake=MetadataFake(['x'*9000],metadata(2048))
        r=chat_only_reply(build_chat_messages([], 'Explică situația.'),reasoning='high',opener=fake)
        self.assertEqual(r['review_status'],'not_reviewed');self.assertEqual(len(fake.chats),1)
    def test_cancellation_after_metadata(self):
        ev=threading.Event()
        class CancelFake(MetadataFake):
            def open(self,req,timeout=0):
                r=super().open(req,timeout);ev.set();return r
        fake=CancelFake([],metadata())
        r=chat_only_reply(build_chat_messages([], 'Explică situația.'),opener=fake,cancel_event=ev)
        self.assertTrue(r['cancelled']);self.assertEqual(fake.chats,[])
    def test_explicit_incomplete_draft_never_published_as_success(self):
        fake=MetadataFake([{'message':{'content':'unfinished'},'done':False}],metadata())
        r=chat_only_reply(build_chat_messages([], 'Explică situația.'),reasoning='high',opener=fake)
        self.assertFalse(r['ok']);self.assertEqual(len(fake.chats),1)
    def test_explicit_incomplete_review_not_accepted(self):
        fake=MetadataFake(['draft',{'message':{'content':'{"verdict":"pass","answer":"draft"}'},'done':False}],metadata())
        r=chat_only_reply(build_chat_messages([], 'Explică situația.'),reasoning='high',opener=fake)
        self.assertEqual(r['review_status'],'not_reviewed')
    def test_strict_json(self):
        self.assertEqual(strict_json('{"a":[1,true]}'),{'a':[1,True]})
        for text in ['{"x":1,"x":2}', '{"x":NaN}', '[Infinity]', '[1e999]', '{} {}','```json\n{}\n```','['*2000+'0'+']'*2000]:
            with self.subTest(text=text[:40]), self.assertRaises(ValueError): strict_json(text)
    def test_json_command_explicit_only(self):
        self.assertIsNone(json_command('explică /verifica-json'))
        self.assertTrue(check_json_command('/verifica-json {"x":1}')['ok'])
        self.assertFalse(check_json_command('/verifica-json {"x":1,"x":2}')['ok'])
    def test_duplicate_review_cannot_claim_pass(self):
        raw='{"verdict":"uncertain","verdict":"pass","answer":"answer"}'
        self.assertEqual(review_answer('q','draft',lambda _:raw),('draft','not_reviewed'))
    def test_benchmark_oracle(self):
        from nexus_cognitive import exact_arithmetic
        self.assertTrue(grade(CASES[0],exact_arithmetic(CASES[0].prompt).answer()))
        self.assertTrue(grade(CASES[0],'180'));self.assertFalse(grade(CASES[0],'180 or 190'))
        self.assertFalse(grade(CASES[4],'DA'));self.assertTrue(grade(CASES[4],'nu'))
    def test_benchmark_does_not_grade_uncertain(self):
        case=CASES[0]
        res=run_campaign(lambda _: {'ok':True,'response':'180'},lambda _: {'ok':True,'response':'180','review_status':'uncertain'},cases=[case])
        self.assertEqual(res['totals']['baseline']['correct'],1);self.assertEqual(res['totals']['assisted']['correct'],0)
        self.assertEqual(res['totals']['assisted']['errors'],1)

if __name__=='__main__': unittest.main()
