"""Synthetic regression tests for the v0.11.2 stabilization delta.
No external service, browser or real mission execution is used.
"""
from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path

from aml.brain_intent import (confirmation_is_current, model_intent_candidate,
    propose_natural_intent, summarize_action_outcomes, validate_model_intent)
from nexus_observability import DiagnosticFilters, build_brain_feed, narrate_event
from nexus_orchestrator import (OrchestratorStore, browser_delivery_prompt,
    operational_delivery_prompt)
from nexus_ui.ops_helpers import plan_protected_settings


class TelemetryTests(unittest.TestCase):
    def test_ack_rejected(self):
        x = narrate_event({'kind':'REPORT_ACK','detail':'REP-1 -> ok=False'})
        self.assertIn('respinsă', x['headline'])
        self.assertEqual(x['role_kind'],'issue')
    def test_ack_unknown(self):
        x = narrate_event({'kind':'REPORT_ACK','detail':'REP-1'})
        self.assertIn('fără confirmare', x['headline'])
        self.assertEqual(x['role_kind'],'issue')
    def test_ack_positive_is_local_not_technical_acceptance(self):
        x = narrate_event({'kind':'REPORT_ACK','detail':'REP-1 -> ok=True'})
        self.assertIn('local', x['headline'])
        self.assertIn('nu dovedește', x['body'])
    def test_reported_registry_is_not_receipt(self):
        x = narrate_event({'kind':'REPORTED'})
        self.assertIn('registru',x['headline'])
        self.assertNotIn('confirmat de Coordonator',x['headline'])
    def test_dispatch_is_not_sent(self):
        for k in ('BRIDGE_DISPATCH','DISPATCHED'):
            x = narrate_event({'kind':k,'agent':'WORKER_GPT_I','mission_id':'M-1'})
            self.assertIn('Pregătită', x['headline'])
            self.assertIn('nu este confirmată',x['body'])
    def test_cancelled_registry_not_completed_or_reported(self):
        x = narrate_event({'kind':'CANCELLED','mission_id':'M-1'})
        self.assertIn('anulată', x['headline'])
        items = build_brain_feed({'recent_completed':[{'id':'M-1','state':'CANCELLED','agent':'OLLAMA_LOCAL'}]}, [], [], DiagnosticFilters())
        item = next(i for i in items if i['key']=='completed:M-1')
        self.assertIn('anulată',item['headline'])
        self.assertNotIn('COORDONATOR',item['badge'])


class IntentTests(unittest.TestCase):
    def setUp(self):
        self.ev = {'missions':[{'id':'M-1','state':'RUNNING','agent':'OLLAMA_LOCAL','revision':[1,2,'M-1-ATT-1','RUNNING','OLLAMA_LOCAL']},
                               {'id':'M-2','state':'APPROVED','agent':'WORKER_GPT_I','revision':[1,2,None,'APPROVED','WORKER_GPT_I']}]}
        self.question = 'Ține M-1 pe loc momentan'
        self.response = json.dumps({'kind':'PAUSE_MISSION','target':'M-1'})
    def test_model_proposal_validated_and_not_executed(self):
        p = validate_model_intent(self.response,self.question,self.ev)
        self.assertEqual(p['kind'],'PAUSE_MISSION')
        self.assertIn('neexecutată',p['summary'])
        self.assertEqual(p['payload'],'')
    def test_model_cannot_redirect_or_change_provider_or_permissions(self):
        for kind in ('INTERVENE_LOCAL','SWITCH_EXECUTOR','MESSAGE_COORDINATOR','EXECUTE','STOP_AND_MESSAGE_COORDINATOR'):
            self.assertIsNone(validate_model_intent(json.dumps({'kind':kind,'target':'M-1'}), self.question,self.ev))
    def test_model_cannot_invent_target_or_payload(self):
        for r in ('{"kind":"PAUSE_MISSION","target":"M-2"}', '{"kind":"PAUSE_MISSION","target":"M-9"}', '{"kind":"PAUSE_MISSION","target":"M-1","payload":"extra"}', 'invalid', '[]'):
            self.assertIsNone(validate_model_intent(r,self.question,self.ev))
    def test_negated_question_ambiguous_or_unknown_not_candidates(self):
        for q in ('Nu opri M-1', 'Ce face M-1?', 'M-1 și M-2', 'M-1 și M-999', 'Ține misiunea curentă', 'M-999'):
            self.assertFalse(model_intent_candidate(q,self.ev),q)
            self.assertIsNone(validate_model_intent(self.response,q,self.ev),q)
    def test_unknown_explicit_id_is_not_replaced_by_single_active(self):
        self.assertIsNone(propose_natural_intent('Oprește M-999',{'missions':[self.ev['missions'][0]]}))
    def test_stale_confirmation_does_not_match(self):
        old = {'revision':[1,2,'ATT-1','RUNNING','OLLAMA_LOCAL'],'local_attempt':'ATT-1','sandbox':'read-only'}
        self.assertTrue(confirmation_is_current('x','x',old,dict(old),100,110))
        self.assertFalse(confirmation_is_current('x','x',old,dict(old,local_attempt='ATT-2'),100,110))
        self.assertFalse(confirmation_is_current('x','y',old,old,100,110))
        self.assertFalse(confirmation_is_current('x','x',old,old,100,161))
        self.assertFalse(confirmation_is_current('x','x',old,dict(old,sandbox='workspace-write'),100,110))
    def test_partial_outcomes_are_distinct(self):
        status, text = summarize_action_outcomes([('A',True,'în coadă'),('B',False,'refuzată')])
        self.assertEqual(status,'PARTIAL_SUCCESS')
        self.assertIn('A: ACCEPTATĂ', text)
        self.assertIn('B: NEACCEPTATĂ', text)
        self.assertIn('nu confirmă efectul final',text)
        self.assertEqual(summarize_action_outcomes([('A',True,'x')])[0],'PASS')
        self.assertEqual(summarize_action_outcomes([('A',False,'x')])[0],'FAIL')


class SettingsTests(unittest.TestCase):
    def plan(self, **kw):
        vals=dict(current_pair=('codex','secondary'),original_pair=('codex','secondary'),preset_key='codex',executor_dirty=False,
                  current_sandbox='read-only',original_sandbox='read-only',selected_sandbox='full-pc',sandbox_dirty=False,
                  widget_values={'aml_cloud_allowed':'0','codex_workspace':'X'},initial_values={'aml_cloud_allowed':'0','codex_workspace':'X'},
                  stored_values={'aml_cloud_allowed':'0','codex_workspace':'X'},original_stored={'aml_cloud_allowed':'0','codex_workspace':'X'})
        vals.update(kw)
        return plan_protected_settings(**vals)
    def test_untouched_legacy_provider_and_permission_not_written(self):
        self.assertEqual(self.plan(),{})
    def test_explicit_executor_change_only(self):
        self.assertEqual(self.plan(executor_dirty=True,preset_key='ollama'),{'primary_provider':'ollama','codex_mode':'secondary'})
    def test_external_change_during_edit_is_rejected(self):
        self.assertIsNone(self.plan(executor_dirty=True,current_pair=('ollama','secondary')))
        self.assertIsNone(self.plan(sandbox_dirty=True,current_sandbox='workspace-write'))
        self.assertIsNone(self.plan(widget_values={'aml_cloud_allowed':'1','codex_workspace':'X'},stored_values={'aml_cloud_allowed':'1','codex_workspace':'X'}))
    def test_external_change_when_field_untouched_not_overwritten(self):
        self.assertEqual(self.plan(current_pair=('ollama','secondary'),current_sandbox='workspace-write',stored_values={'aml_cloud_allowed':'1','codex_workspace':'X'}),{})
    def test_invalid_preset_or_permission_rejected(self):
        self.assertIsNone(self.plan(executor_dirty=True,preset_key='unknown'))
        self.assertIsNone(self.plan(sandbox_dirty=True,selected_sandbox='unknown'))


class DeliveryPolicyTests(unittest.TestCase):
    def test_new_attempt_uses_policy_old_attempt_preserves_exact_text(self):
        with tempfile.TemporaryDirectory() as d:
            s=OrchestratorStore(Path(d))
            try:
                s.add_missions([{'id':'M-1','agent':'WORKER_GPT_I','scope':'GITHUB_ONLY','prompt':'Synthetic review'}],auto_approve=True)
                original=s.get('M-1')
                legacy=browser_delivery_prompt(original)
                aid=s.mark_dispatched('M-1')
                self.assertIsNotNone(aid)
                current=s.get('M-1')
                self.assertEqual(current['prompt'],'Synthetic review')
                text=browser_delivery_prompt(current,s)
                self.assertIn('[NEXUS GITHUB DELIVERY RULE]',text)
                self.assertIn('BLOCKED_ARTIFACT_DELIVERY',text)
                self.assertIn('read-only',text)
                self.assertEqual(operational_delivery_prompt(current,s),text)
                self.assertEqual(browser_delivery_prompt(dict(current,attempt_id='old-attempt'),s),legacy)
                self.assertEqual(browser_delivery_prompt(current,s),text)
            finally:
                s.close()

if __name__ == '__main__':
    unittest.main()
