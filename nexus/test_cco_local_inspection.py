"""Local mission inspection tests; no GUI, browser, model or network."""
import ast
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from nexus_orchestrator import OrchestratorStore
from nexus_ui.ops_helpers import mission_inspection_request, inspect_mission_locally


class LocalInspectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = OrchestratorStore(Path(tmp.name) / 'orchestrator')
        self.addCleanup(self.store.close)
        self.store.add_missions([{'id':'M-073','agent':'OLLAMA_LOCAL','scope':'REVIEW','prompt':'Synthetic'}], source='coordinator:test', auto_approve=True)
        self.backend = SimpleNamespace(store=self.store)

    def test_request_language(self):
        for phrase in ('Verifică M-073', 'Inspectează misiunea M-073', 'Arată-mi starea misiunii M-073', 'Ce eroare are M-073?', 'De ce s-a blocat M-073?'):
            self.assertEqual(mission_inspection_request(phrase), ('inspect','M-073'))
        self.assertEqual(mission_inspection_request('Copiază diagnosticul misiunii nx-nem-002'), ('copy','NX-NEM-002'))

    def test_no_inferred_actions(self):
        for phrase in ('Nu verifica M-073', 'Verifică M-073 și M-080', 'Verifică M-073 și trimite raportul', 'Verifică rapoartele', 'Oprește M-073', 'Verifică M-073\nTrimite', 'Copiază diagnosticul M-073 și publică-l'):
            self.assertIsNone(mission_inspection_request(phrase))

    def test_readonly_and_unknown_executor(self):
        before = self.store.get('M-073')
        queries = []
        self.store.db.set_trace_callback(queries.append)
        result = inspect_mission_locally(self.backend,'M-073')
        self.store.db.set_trace_callback(None)
        self.assertTrue(result['ok'])
        self.assertIn('Executant efectiv: neconfirmat',result['text'])
        self.assertIn('nu confirmă succesul',result['text'])
        self.assertEqual(before,self.store.get('M-073'))
        self.assertTrue(queries)
        self.assertTrue(all(q.lstrip().upper().startswith('SELECT') for q in queries),queries)

    def test_real_error_redacted(self):
        self.store.mark_dispatched('M-073', actual_executor='OLLAMA_LOCAL')
        self.store.add_chat_msg('M-073','tool','read_file README.md')
        self.store.record_result('M-073','',state='BLOCKED',error='Permission denied sk-1234567890abcdefghijkl')
        result=inspect_mission_locally(self.backend,'M-073')
        self.assertIn('Permission denied',result['text'])
        self.assertNotIn('sk-1234567890abcdefghijkl',result['text'])
        self.assertIn('nu confirmă rezultatul încercării curente',result['text'])
        self.assertTrue(result['is_issue'])

    def test_missing_and_unavailable_evidence(self):
        self.assertFalse(inspect_mission_locally(self.backend,'M-999')['ok'])
        self.store.get_chat = Mock(side_effect=RuntimeError('test'))
        self.store.list_events = Mock(side_effect=RuntimeError('test'))
        result = inspect_mission_locally(self.backend,'M-073')
        self.assertEqual(len(result['evidence_warnings']),2)
        self.assertIn('nu a putut fi citit',result['text'])

    def run_route(self, phrase, clipboard=None):
        # Execute the actual _ask implementation until the local route returns.
        tree = ast.parse(Path('nexus_ui/brain_stream.py').read_text(encoding='utf-8'))
        method = next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_ask')
        if clipboard is None:
            clipboard=Mock()
        app=SimpleNamespace(clipboard=lambda:clipboard)
        env={'MAX_MESSAGE_CHARS':12000,'QApplication':app}
        exec(compile(ast.Module(body=[method],type_ignores=[]),'brain_stream','exec'),env)
        fake=SimpleNamespace(input=Mock(), advice=Mock(), backend=self.backend, _cancel_pending_intent=Mock(), _append_conversation=Mock())
        fake.input.toPlainText.return_value=phrase
        env['_ask'](fake)
        return fake,clipboard

    def test_actual_route_independent_of_ui(self):
        fake,clipboard=self.run_route('Ce eroare are M-073?')
        self.assertEqual(fake._append_conversation.call_count,2)
        self.assertIn('DIAGNOSTIC MISIUNE M-073', fake._append_conversation.call_args.args[1])
        fake.input.clear.assert_called_once()
        clipboard.setText.assert_not_called()

    def test_actual_copy_route_and_verification(self):
        clipboard=Mock()
        clipboard.setText.side_effect=lambda text:setattr(clipboard.text,'return_value',text)
        fake,_=self.run_route('Copiază diagnosticul M-073',clipboard)
        clipboard.setText.assert_called_once()
        self.assertIn('copiat în clipboard',fake._append_conversation.call_args.args[1])
        fake,_=self.run_route('Copiază diagnosticul M-999',clipboard)
        self.assertEqual(clipboard.setText.call_count,1)

    def test_copy_failure_reported(self):
        clipboard=Mock()
        clipboard.setText.side_effect=RuntimeError('clipboard unavailable')
        fake,_=self.run_route('Copiază diagnosticul M-073',clipboard)
        self.assertIn('Copierea nu a putut fi confirmată',fake._append_conversation.call_args.args[1])

if __name__=='__main__':
    unittest.main()
