"""Offline operational qualification; no real browser, model, or mission execution."""
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from unittest.mock import patch
from aml.operational import evidence_snapshot, describe, issue_key, validate_recommendation, analyze, normalize_screen_signals
from nexus_aml_bridge import NexusAMLController
import nexus_ollama


def sample():
    return {'autopilot_enabled':True,'active_missions':[{'id':'M-045','agent':'ARHITECT_II','state':'UNCERTAIN','age_s':48,'attempts':1,'error':'private error'}, {'id':'M-046','agent':'WORKER_GPT_I','state':'DISPATCHED','age_s':5,'attempts':1,'prompt':'PRIVATE PROMPT'}],
            'tab_polls':{'ARHITECT_II':{'age_s':2,'mission_id':'M-099','screen_mission_id':'M-099','stage':'GENERATION_ACTIVE','screen_signals':{'hasCopy':True,'text':'private'}},'WORKER_GPT_I':{'age_s':2,'mission_id':'M-046','screen_mission_id':'M-046','stage':'GENERATION_ACTIVE','screen_signals':{'generating':True}}},
            'capture_telemetry':{'M-045':{'signals':{'hasCopy':False,'secret':'private'}}},'pending_report':{'id':'NUDGE-1','age_s':50,'text':'PRIVATE REPORT'}}


class BrainContractTests(unittest.TestCase):
    def test_metadata_only(self):
        e=evidence_snapshot(sample()); self.assertNotIn('private',json.dumps(e).lower()); self.assertFalse(e['learning'])
    def test_no_cross_mission_evidence(self):
        e=evidence_snapshot(sample()); a=e['missions'][0]; self.assertEqual(a['id'],'M-045'); self.assertEqual(a['tab_stage'],''); self.assertEqual(a['tab_signals'],{})
    def test_claimed_poll_is_not_mission_evidence(self):
        s=sample();s['tab_polls']['WORKER_GPT_I'].pop('screen_mission_id'); self.assertEqual(evidence_snapshot(s)['missions'][1]['tab_stage'],'')
    def test_real_generation_label(self):
        self.assertIn('generare activă',describe(evidence_snapshot(sample())['missions'][1]))
    def test_stale_generation(self):
        s=sample();s['tab_polls']['WORKER_GPT_I']['age_s']=80; self.assertNotIn('generare activă',describe(evidence_snapshot(s)['missions'][1]))
    def test_uncertain_not_stop(self):
        self.assertIn('nu dovedește',describe(evidence_snapshot(sample())['missions'][0]))
    def test_issue_signature(self):
        self.assertEqual(issue_key(evidence_snapshot(sample())),(('M-045','UNCERTAIN',1),))
    def test_exact_signal_types(self):
        self.assertEqual(normalize_screen_signals({'hasCopy':'true','generating':False,'active':1,'secret':True}),{'generating':False})
    def test_target_priority(self):
        self.assertEqual(evidence_snapshot(sample(),'M-046',limit=1)['missions'][0]['id'],'M-046')
    def test_unknown_target_rejected(self):
        with self.assertRaises(ValueError): validate_recommendation(json.dumps({'choice':'INSPECT','target':'M-100','summary':'x'}),evidence_snapshot(sample()))
    def test_execution_rejected(self):
        with self.assertRaises(ValueError): validate_recommendation(json.dumps({'choice':'SEND','target':'M-045','summary':'x'}),evidence_snapshot(sample()))
    def test_extra_action_rejected(self):
        with self.assertRaises(ValueError): validate_recommendation(json.dumps({'choice':'WAIT','target':'','summary':'x','tool':'shell'}),evidence_snapshot(sample()))
    def test_malformed_rejected(self):
        with self.assertRaises(ValueError): validate_recommendation('not json',evidence_snapshot(sample()))
    def test_no_inspect_without_target(self):
        with self.assertRaises(ValueError): validate_recommendation(json.dumps({'choice':'INSPECT','target':'','summary':'x'}),evidence_snapshot(sample()))
    def test_valid_local_advice(self):
        with tempfile.TemporaryDirectory() as d:
            aml=NexusAMLController(aml_root=Path(d)); e=evidence_snapshot(sample())
            def fake(model,messages,schema):
                self.assertEqual(model,nexus_ollama.DEFAULT_MODEL); self.assertNotIn('PRIVATE PROMPT',str(messages)); self.assertNotIn('SEND',schema['properties']['choice']['enum']); return '{"choice":"INSPECT","target":"M-045","summary":"Necesită verificare."}'
            r=aml.analyze_operations(e,'De ce?',infer=fake); self.assertTrue(r['advisory_only']); self.assertEqual(r['target'],'M-045')
    def test_one_local_inference_no_tools(self):
        with patch.object(nexus_ollama,'list_models_detailed',return_value=[{'name':'local-model','size_gb':3.0}]), patch.object(nexus_ollama,'_post_json',return_value={'message':{'content':'{}'}}) as post:
            self.assertEqual(nexus_ollama.operational_advice('local-model',[],{}),'{}');post.assert_called_once();args,kw=post.call_args; self.assertEqual(kw['base_url'],nexus_ollama.OLLAMA_URL);self.assertNotIn('tools',args[1]);self.assertEqual(args[1]['options']['num_predict'],768);self.assertIs(args[1]['think'],False)
    def test_empty_ollama_advice_is_rejected_without_recommendation(self):
        with patch.object(nexus_ollama,'list_models_detailed',return_value=[{'name':'local-model','size_gb':3.0}]), patch.object(nexus_ollama,'_post_json',return_value={'message':{'content':''}}):
            with self.assertRaisesRegex(RuntimeError,'nu a furnizat un răspuns text'):
                nexus_ollama.operational_advice('local-model',[],{})
    def test_cloud_model_rejected(self):
        with patch.object(nexus_ollama,'_post_json') as post:
            with self.assertRaises(RuntimeError): nexus_ollama.operational_advice('model:cloud',[],{})
            post.assert_not_called()
    def test_missing_model_no_inference(self):
        with patch.object(nexus_ollama,'list_models_detailed',return_value=[]), patch.object(nexus_ollama,'_post_json') as post:
            with self.assertRaises(RuntimeError): nexus_ollama.operational_advice('missing',[],{})
            post.assert_not_called()


class BridgeObservationTests(unittest.TestCase):
    def test_live_telemetry_does_not_dispatch_with_autopilot_off(self):
        from nexus_orchestrator import LocalBridgeServer, OrchestratorStore, AutopilotController
        from nexus_conversations import Desk
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); store=OrchestratorStore(root/'orch'); desk=Desk(root/'desk'); desk.register('COORDONATOR','https://chatgpt.com/c/coord'); ap=AutopilotController(store,background=False)
            bridge=LocalBridgeServer(store,desk=desk,port=0,autopilot=ap); bridge.start()
            try:
                # See bound server port from actual implementation.
                server = bridge.server if hasattr(bridge,'server') else bridge._server
                port=server.server_address[1]
                url=f'http://127.0.0.1:{port}/api/autopilot/poll?'+urlencode({'url':'https://chatgpt.com/c/coord','observe':1,'ui_diag':json.dumps({'generating':False,'hasCopy':True,'text':'private'})})
                with urlopen(url,timeout=3) as res: data=json.load(res)
                self.assertEqual(data['action'],'idle'); self.assertEqual(bridge.tab_polls['COORDONATOR']['screen_signals'],{'generating':False,'hasCopy':True}); self.assertEqual(store.list_missions(),[])
            finally: bridge.stop();ap.stop();store.close();desk.close()

if __name__=='__main__': unittest.main()
