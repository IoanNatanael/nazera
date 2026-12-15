"""Offline status-only regression fixtures for the latest local RC."""
import ast
import copy
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from aml.continuity_status import assess, request_kind
from nexus_ui.agent_presentation import nemotron_display, plain_reply_headline, visible_missions
from test_cco_continuity import fixture


class F12StatusTests(unittest.TestCase):
    def status(self, **updates):
        value = dict(state='WAITING', configured=True, connected=False, available=True,
                     authorization_error=None)
        value.update(updates)
        return value

    def test_idle_configured_nemotron_not_available_or_relevant(self):
        raw = self.status()
        before = copy.deepcopy(raw)
        row = nemotron_display(raw, None)
        self.assertEqual(row['state'], 'STANDBY')
        self.assertFalse(row['connected'])
        self.assertFalse(row['available'])
        self.assertFalse(row['relevant'])
        self.assertEqual(row['availability_label'], 'Disponibilitate neconfirmată')
        self.assertEqual(raw, before)

    def test_idle_ready_gateway_hidden_without_hiding_configuration(self):
        row = nemotron_display(self.status(state='READY', connected=True), None)
        self.assertEqual(row['state'], 'STANDBY')
        self.assertTrue(row['available'])
        self.assertFalse(row['relevant'])
        self.assertIn('Gateway conectat', row['activity'])

    def test_blocked_and_real_mission_remain_visible(self):
        row = nemotron_display(self.status(state='BLOCKED', authorization_error='fixture'), None)
        self.assertEqual(row['state'], 'BLOCKED')
        self.assertFalse(row['available'])
        self.assertTrue(row['relevant'])
        for state in ('RUNNING', 'FAILED', 'UNCERTAIN', 'RESULT_READY'):
            with self.subTest(state=state):
                row = nemotron_display(self.status(), {'id':'TEST-1', 'state':state})
                self.assertEqual(row['state'], state)
                self.assertFalse(row['available'])
                self.assertTrue(row['relevant'])
                self.assertIn('TEST-1', row['activity'])

    def test_actual_executor_not_requested_executor(self):
        rows = [dict(id='A', agent='CODEX_1', actual_executor='OPENCODE', state='RUNNING'),
                dict(id='B', agent='CODEX_1', actual_executor='OLLAMA_LOCAL', state='RUNNING'),
                dict(id='C', agent='CODEX_1', actual_executor='', state='APPROVED'),
                dict(id='D', agent='CODEX_1', actual_executor='CODEX_1', state='BLOCKED'),
                dict(id='E', agent='CODEX_1', actual_executor='CODEX_1', state='RUNNING')]
        before = copy.deepcopy(rows)
        self.assertEqual([r['id'] for r in visible_missions(rows, 'CODEX_1')], ['E','D','C'])
        self.assertEqual([r['id'] for r in visible_missions(rows, 'OPENCODE')], ['A'])
        self.assertEqual([r['id'] for r in visible_missions(rows, 'OLLAMA_LOCAL')], ['B'])
        self.assertFalse(visible_missions(rows, 'NEMOTRON'))
        self.assertEqual(rows,before)

    def test_plain_reply_is_not_completion(self):
        for outcome in ('REPLY_RECEIVED', 'NO_NEW_MISSIONS'):
            snap = fixture(receipt={'outcome':outcome})
            before = copy.deepcopy(snap)
            result = assess(snap)
            self.assertEqual(result['phase'], 'CLARIFICATION_REQUIRED')
            self.assertIn('fără mandate noi', result['draft'])
            self.assertIn('confirmarea operatorului', result['text'])
            self.assertEqual(snap,before)

    def test_clarification_does_not_override_stop_existing_work_or_disconnection(self):
        for extra, phase, no_draft in [({'enabled':False}, 'STOPPED', True),
              ({'counts':{'RUNNING':1}}, 'WORK_PENDING', True),
              ({'pending':{'id':'TEST-R', 'phase':'PREPARED'}}, 'CHANNEL_PENDING', True),
              ({'counts':{'RESULT_READY':1}}, 'RECONCILE', False),
              ({'coordinator_state':'neconfirmat'}, 'CLARIFICATION_REQUIRED', True),
              ({'dialog_enabled':False}, 'CLARIFICATION_REQUIRED', True)]:
            with self.subTest(extra=extra):
                out = assess(fixture(receipt={'outcome':'REPLY_RECEIVED'}, **extra))
                self.assertEqual(out['phase'],phase)
                self.assertEqual(not bool(out['draft']),no_draft)

    def test_new_quick_action_is_a_draft_not_a_send(self):
        for phrase in ('Clarifică starea Coordonatorului', 'Pregătește o clarificare pentru Coordonator'):
            self.assertEqual(request_kind(phrase),'draft')
        self.assertEqual(request_kind('Ce face Coordonatorul?'),'status')
        self.assertFalse(request_kind('Trimite fără confirmare'))
        text = Path('nexus_ui/brain_stream.py').read_text(encoding='utf-8')
        self.assertIn('("Clarifică starea", "pregătește o clarificare pentru Coordonator")', text)
        self.assertIn("continuity_token=result['token']",text)
        self.assertIn("current_status.get('token') != prop['continuity_token']",text)

    def test_headline_respects_existing_work_stop_and_pending(self):
        base = dict(coordinator_last_receipt={'outcome':'REPLY_RECEIVED'}, active_missions=[], pending_report=None)
        self.assertIn('finalizare neconfirmată',plain_reply_headline(base,True))
        self.assertFalse(plain_reply_headline(base,False))
        self.assertFalse(plain_reply_headline(dict(base,last_decision='Eroare tehnică recentă'),True))
        self.assertIn('finalizare neconfirmată',plain_reply_headline(dict(base,last_decision='Răspuns primit · conversație fără mandat nou'),True))
        for extra in ({'active_missions':[{'id':'TEST'}]}, {'pending_report':{'id':'R'}}, {'roadmap_completed':True},
                      {'coordinator_last_receipt':{'outcome':'BLOCKED'}}):
            self.assertFalse(plain_reply_headline(dict(base,**extra),True))

    def test_backend_uses_read_only_presentation_helpers(self):
        src = Path('nexus_ui/backend.py').read_text(encoding='utf-8')
        cls = next(n for n in ast.parse(src).body if isinstance(n,ast.ClassDef) and n.name=='BackendAdapter')
        method = next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='agent_status_snapshot')
        body = ast.unparse(method)
        self.assertIn("visible_missions(missions, 'OPENCODE')",body)
        self.assertIn("nemotron_display(nemo_status, nemo_mission)",body)
        self.assertIn("visible_missions(missions, cx)",body)


if __name__ == '__main__':
    unittest.main()
