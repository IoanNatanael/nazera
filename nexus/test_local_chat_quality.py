"""Offline regression tests: all inference requests use deterministic fake Ollama."""
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from nexus_chat_quality import build_chat_messages, review_answer, terminal_chat_message
from nexus_ollama import chat_only_reply
from nexus_local_agent import run_ollama_local_agent


class FakeOllama:
    def __init__(self, replies, capabilities=None):
        self.replies = iter(replies)
        self.capabilities = capabilities
        self.requests = []

    def open(self, request, timeout=0):
        p = json.loads(request.data)
        self.requests.append((request.full_url, p))
        if request.full_url.endswith('/api/show'):
            data = {'capabilities': self.capabilities} if self.capabilities is not None else {}
        else:
            reply = next(self.replies)
            if isinstance(reply, Exception):
                raise reply
            data = reply if isinstance(reply, dict) and 'message' in reply else {'message': {'content': reply if isinstance(reply, str) else json.dumps(reply)}}
        return io.BytesIO(json.dumps(data).encode())

    @property
    def chats(self):
        return [p for u,p in self.requests if u.endswith('/api/chat')]


class QualityTests(unittest.TestCase):
    def test_latest_question_only_once_and_history_kept(self):
        history = [{'role':'user','content':'Numele este Ana.'},{'role':'assistant','content':'În regulă.'},
                   {'role':'diagnostic','content':'secret log'},{'role':'user','content':'Cum mă numesc?'}]
        msgs = build_chat_messages(history, 'Cum mă numesc?')
        self.assertEqual(sum(m['content']=='Cum mă numesc?' for m in msgs), 1)
        self.assertIn('Ana', msgs[1]['content'])
        self.assertNotIn('secret log', json.dumps(msgs))

    def test_vision_does_not_inherit_unrelated_project_task(self):
        msgs = build_chat_messages([{'role':'user','content':'PROJECT_STATUS.md'}], 'Ce vezi?', images=['aW1n'], isolated=True, reasoning='high')
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[-1]['images'], ['aW1n'])
        self.assertNotIn('PROJECT_STATUS', json.dumps(msgs))

    def test_context_limit_keeps_current_request(self):
        msgs = build_chat_messages([{'role':'user','content':'x'*20000}], 'noua cerere')
        self.assertEqual(msgs[-1]['content'], 'noua cerere')
        self.assertEqual(len(msgs), 2)
        with self.assertRaises(ValueError):
            build_chat_messages([], 'x'*18001)

    def test_nonvision_model_rejected_before_chat(self):
        fake = FakeOllama([], ['completion','thinking'])
        res = chat_only_reply(build_chat_messages([], 'Ce vezi?', images=['aW1n']), model='text-only', opener=fake)
        self.assertFalse(res['ok'])
        self.assertIn('nu declară suport vision',res['error'])
        self.assertEqual(fake.chats, [])

    def test_unknown_capability_still_attempts_with_image(self):
        fake = FakeOllama(['Imagine'], None)
        res = chat_only_reply(build_chat_messages([], 'Ce vezi?', images=['aW1n']), opener=fake)
        self.assertTrue(res['ok'])
        self.assertEqual(fake.chats[0]['messages'][-1]['images'], ['aW1n'])
        self.assertEqual(len(fake.chats),1)

    def test_high_vision_review_sees_same_image_and_question(self):
        fake = FakeOllama(['Albastru', {'verdict':'revise','answer':'Roșu'}], ['vision','completion'])
        res = chat_only_reply(build_chat_messages([], 'Ce culoare?', images=['aW1n'], reasoning='high'), reasoning='high', opener=fake)
        self.assertEqual(res['response'],'Roșu')
        self.assertEqual(res['review_status'],'revised')
        self.assertEqual(len(fake.chats),2)
        for p in fake.chats:
            self.assertEqual(p['messages'][-1]['images'], ['aW1n'])
            self.assertNotIn('tools',p)
        self.assertIn('Ce culoare?',fake.chats[1]['messages'][-1]['content'])
        self.assertIn('Albastru',fake.chats[1]['messages'][-1]['content'])

    def test_high_review_compares_expected_answer_but_pass_preserves_draft(self):
        fake = FakeOllama(['2 + 2 = 4', {'verdict':'pass','answer':'invented replacement'}])
        prompt = 'Explică de ce 2+2 are acest rezultat; mă aștept la 5, verifică independent.'
        res = chat_only_reply(build_chat_messages([],prompt,reasoning='high'),reasoning='high',opener=fake)
        self.assertEqual(res['response'],'2 + 2 = 4')
        self.assertIn('mă aștept la 5', json.loads(fake.chats[1]['messages'][-1]['content'])['cerere'])
        self.assertEqual(res['review_status'],'reviewed')

    def test_invalid_review_is_disclosed_not_silent(self):
        fake = FakeOllama(['Draft', 'not json'])
        res = chat_only_reply(build_chat_messages([], 'test'),reasoning='high',opener=fake)
        self.assertEqual(res['response'],'Draft')
        self.assertEqual(res['review_status'],'not_reviewed')
        self.assertIn('nu a putut fi finalizată',terminal_chat_message(res)[1])
        self.assertEqual(len(fake.chats),2)

    def test_cancel_during_review_does_not_publish_success(self):
        cancel = threading.Event()
        fake = FakeOllama(['draft'])
        res = chat_only_reply(build_chat_messages([], 'test'),reasoning='high',opener=fake,
                              cancel_event=cancel,on_review=cancel.set)
        self.assertTrue(res['cancelled'])
        self.assertEqual(len(fake.chats),1)

    def test_truncated_draft_does_not_become_success(self):
        fake=FakeOllama([{'message':{'content':'incomplete'},'done_reason':'length'}])
        res=chat_only_reply(build_chat_messages([], 'test'),reasoning='high',opener=fake)
        self.assertFalse(res['ok'])
        self.assertEqual(len(fake.chats),1)
        self.assertIn('trunchiat',res['error'])

    def test_blocked_summary_not_repeated_as_error(self):
        role,text=terminal_chat_message({'ok':False,'response':'No evidence','error':'No evidence'})
        self.assertEqual(role,'assistant')
        self.assertEqual(text.count('No evidence'),1)

    def test_distinct_error_kept_in_same_message(self):
        role,text=terminal_chat_message({'ok':False,'response':'Observed X','error':'Missing Y'})
        self.assertEqual(role,'assistant')
        self.assertIn('Observed X',text)
        self.assertIn('Missing Y',text)

    def test_tool_high_review_does_not_execute_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,'source.txt').write_text('red')
            fake=FakeOllama([{'tool':'read_file','path':'source.txt'},
                             {'tool':'done','summary':'blue','status':'COMPLETED'},
                             {'verdict':'revise','answer':'red'}])
            res=run_ollama_local_agent('Read source.txt',workspace=tmp,sandbox='read-only',reasoning='high',
                                       max_steps=4,opener=fake,review_final=True,require_evidence=True)
            self.assertTrue(res['ok'],res)
            self.assertEqual(res['response'],'red')
            self.assertEqual(len(res['completed_steps']),1)
            self.assertEqual(fake.chats[-1]['format'],'json')
            self.assertNotIn('tools',fake.chats[-1])
            self.assertIn('red',fake.chats[-1]['messages'][-1]['content'])

    def test_tool_uncertain_review_does_not_confirm_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake=FakeOllama([{'tool':'done','summary':'complete','status':'COMPLETED'},
                             {'verdict':'uncertain','answer':'No confirmation'}])
            res=run_ollama_local_agent('Report',workspace=tmp,sandbox='read-only',reasoning='high',
                                       max_steps=3,opener=fake,review_final=True)
            self.assertFalse(res['ok'])
            self.assertEqual(res['state'],'BLOCKED')
            self.assertEqual(res['review_status'],'uncertain')

    def test_tool_review_failure_keeps_task_unconfirmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake=FakeOllama([{'tool':'done','summary':'draft','status':'COMPLETED'}, 'invalid JSON'])
            res=run_ollama_local_agent('Report',workspace=tmp,sandbox='read-only',reasoning='high',
                                       max_steps=3,opener=fake,review_final=True)
            self.assertFalse(res['ok'])
            self.assertEqual(res['state'],'BLOCKED')
            self.assertEqual(res['review_status'],'not_reviewed')

    def test_review_budget_and_cancel_guard(self):
        def forbidden(_):
            self.fail('Should not call reviewer')
        self.assertEqual(review_answer('x'*19000,'draft',forbidden),('draft','not_reviewed'))
        ev=threading.Event();ev.set()
        self.assertEqual(review_answer('q','draft',forbidden,cancel_event=ev),('draft','cancelled'))


if __name__ == '__main__': unittest.main()
