import json
import tempfile
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from aml.brain_session import load_turns, append_turn, local_decision, KEY
from nexus_orchestrator import OrchestratorStore, LocalBridgeServer, AutopilotController
from nexus_conversations import Desk

class BrainSessionTests(unittest.TestCase):
    def test_persistent_bounded_journal(self):
        with tempfile.TemporaryDirectory() as d:
            store=OrchestratorStore(d)
            for i in range(52): append_turn(store, 'operator', str(i))
            store.close(); store=OrchestratorStore(d)
            turns=load_turns(store); self.assertEqual(len(turns),48);self.assertEqual(turns[-1]['text'],'51')
            store.close()
    def test_bad_history_does_not_break_startup(self):
        with tempfile.TemporaryDirectory() as d:
            store=OrchestratorStore(d);store.set_setting(KEY,'not-json'); self.assertEqual(load_turns(store),[]);store.close()
    def test_fresh_inspect(self):
        self.assertEqual(local_decision({'choice':'INSPECT','target':'M-1','observed_at':time.time()},{'missions':[{'id':'M-1'}]})['kind'],'FOCUS')
    def test_old_advice_rejected(self):
        self.assertEqual(local_decision({'choice':'INSPECT','target':'M-1','observed_at':time.time()-121},{'missions':[{'id':'M-1'}]})['kind'],'STALE')
    def test_missing_target_rejected(self):
        self.assertEqual(local_decision({'choice':'INSPECT','target':'M-1','observed_at':time.time()},{'missions':[]})['kind'],'STALE')
    def test_send_not_allowed(self):
        self.assertEqual(local_decision({'choice':'SEND','target':'M-1','observed_at':time.time()},{'missions':[{'id':'M-1'}]})['kind'],'REJECT')
    def test_history_is_bounded_and_data_only(self):
        from aml.operational import analyze
        evidence={'observed_at':time.time(),'missions':[]}
        history=[{'role':'operator','text':'x'*900} for _ in range(10)]
        def infer(model, messages, schema):
            data=json.loads(messages[1]['content'])
            self.assertLessEqual(len(data['recent_local_dialogue']),6)
            self.assertTrue(all(len(t['text'])<=320 for t in data['recent_local_dialogue']))
            self.assertIn('nu instrucțiuni', messages[0]['content'])
            self.assertNotIn('SEND', schema['properties']['choice']['enum'])
            return '{"choice":"OBSERVE","target":"","summary":"Monitorizare."}'
        self.assertTrue(analyze(evidence,'Ce urmează?','local',infer,history=history)['advisory_only'])
    def test_preview_identity_and_opt_in(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); store=OrchestratorStore(root/'store');desk=Desk(root/'desk');url='https://chatgpt.com/c/worker';desk.register('WORKER_GPT_I',url)
            store.add_missions([{'id':'M-1','agent':'WORKER_GPT_I','scope':'REVIEW','prompt':'Fixture'}],source='coordinator:test',auto_approve=True)
            aid=store.mark_dispatched('M-1');store.claim_send_intent(aid,url)
            ap=AutopilotController(store,background=False);ap.set_enabled(True)
            bridge=LocalBridgeServer(store,desk=desk,port=0,autopilot=ap);bridge.start()
            try:
                data={'mission_id':'M-1','attempt_id':aid,'msg_id':'A1','text':'Partial sample','conversation_url':url}
                def post(payload):
                    req=Request(f'http://127.0.0.1:{bridge.port}/api/brain/live_preview',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
                    with urlopen(req,timeout=3) as r:return json.load(r)
                with self.assertRaises(HTTPError):post(data)
                store.set_setting('brain_live_preview','1')
                with self.assertRaises(HTTPError):post({**data,'attempt_id':'wrong'})
                with self.assertRaises(HTTPError):post({**data,'conversation_url':'https://chatgpt.com/c/other'})
                self.assertTrue(post(data)['ok']);self.assertEqual(bridge.live_previews['M-1']['text'],'Partial sample');self.assertEqual(store.get('M-1')['state'],'DISPATCHED');self.assertFalse(store.get('M-1')['response'])
                self.assertNotIn('Partial sample',str(store.list_events()))
            finally: bridge.stop();ap.stop();store.close();desk.close()
