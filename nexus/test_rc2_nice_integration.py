"""Cross-branch regression: synthetic inputs, no live model or external execution."""
import hashlib
import tempfile
import threading
import unittest
from unittest.mock import patch

import nexus_ollama as ollama
from nexus_orchestrator import OrchestratorStore
from aml.operation_actions import operator_hold, is_held


class CombinedIntegration(unittest.TestCase):
    def test_existing_database_upgrade_preserves_mission_and_intent(self):
        with tempfile.TemporaryDirectory() as path:
            store = OrchestratorStore(path)
            try:
                store.add_missions([{'id':'M-T','agent':'ARHITECT_II','scope':'REVIEW','prompt':'Synthetic review'}], auto_approve=True)
                self.assertTrue(operator_hold(store,'M-T',store.get('M-T')['created'],True))
                self.assertTrue(store.claim_send_intent('test-delivery','https://chatgpt.com/c/test'))
                mid=store.create_local_chat('chat','mock')
                store.add_chat_msg(mid,'assistant','synthetic answer')
                # Simulate the old RC1 schema: no NICE tables yet.
                with store.db:
                    store.db.execute('DROP TABLE local_chat_feedback')
                    store.db.execute('DROP TABLE local_chat_memory')
            finally:
                store.close()
            store=OrchestratorStore(path)
            try:
                self.assertTrue(is_held(store,store.get('M-T')))
                self.assertFalse(store.claim_send_intent('test-delivery'))
                seq=store.get_chat(mid)[-1]['seq']
                store.set_chat_feedback(mid,seq,hashlib.sha256(b'synthetic answer').hexdigest(),'positive')
                store.set_local_memory(mid,'project','synthetic')
                self.assertEqual(len(store.list_chat_feedback(mid)),1)
                self.assertEqual(store.list_local_memory(mid)[0]['value'],'synthetic')
                self.assertEqual(store.get('M-T')['state'],'APPROVED')
            finally:
                store.close()

    def test_local_memory_is_not_operational_mission(self):
        with tempfile.TemporaryDirectory() as path:
            store=OrchestratorStore(path)
            try:
                mid=store.create_local_chat('chat','mock')
                store.set_local_memory(mid,'project','synthetic')
                self.assertEqual(store.list_missions(include_local_chat=False),[])
                self.assertFalse(operator_hold(store,mid,store.get(mid)['created'],True))
                self.assertIsNone(store.next_for_agent('OLLAMA_LOCAL',claim=True))
            finally:
                store.close()

    def test_brain_and_chat_share_one_inference_lock(self):
        started=threading.Event(); release=threading.Event()
        def holder():
            with ollama.LOCAL_INFERENCE_LOCK:
                started.set(); release.wait(5)
        t=threading.Thread(target=holder); t.start()
        try:
            self.assertTrue(started.wait(2))
            with patch.object(ollama,'_post_json',side_effect=AssertionError('No model call permitted')):
                with self.assertRaises(RuntimeError):
                    ollama.operational_advice('local-model',[],{})
                result=ollama.chat_only_reply([{'role':'user','content':'Explain a synthetic topic.'}],model='local-model')
                self.assertFalse(result['ok'])
                self.assertIn('ocupat',result['error'])
        finally:
            release.set(); t.join(5)

    def test_coordinator_parser_not_downgraded_by_nice(self):
        result=ollama.try_parse_json_missions('ROADMAP_COMPLET')
        self.assertEqual(result['decision']['outcome'],'ROADMAP_COMPLET')
        self.assertEqual(result['missions'],[])


if __name__=='__main__': unittest.main()
