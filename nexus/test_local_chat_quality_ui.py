"""Qt integration checks. Run with QT_QPA_PLATFORM=offscreen; no real inference."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PySide6.QtWidgets import QApplication
    from nexus_ui.backend import BackendAdapter
    from nexus_ui.agent_workspace import AgentWorkspacePage
    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False


@unittest.skipUnless(QT_AVAILABLE, 'PySide6 required for integration tests')
class ChatQualityUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.backend = BackendAdapter(self.root/'handoff', self.root/'data', self.root/'aml', start_bridge=False)
        self.addCleanup(self.backend.close)
        self.backend.store.set_setting('aml_enabled','0')
        self.mid = self.backend.store.create_local_chat('agent','mock',workspace=str(self.root),sandbox='read-only')

    def wait_worker(self):
        for worker in list(self.backend._workers):
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())

    def test_trace_summary_and_error_only_one_terminal_message(self):
        def agent(prompt, **kwargs):
            kwargs['on_trace']('tool','Pas 1: read_file dummy')
            kwargs['on_trace']('obs','missing')
            kwargs['on_trace']('assistant','Lipsesc dovezile')
            kwargs['on_trace']('err','Lipsesc dovezile')
            return {'ok':False,'response':'Lipsesc dovezile','error':'Lipsesc dovezile'}
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent',side_effect=agent):
            self.backend.run_agent_chat_turn(self.mid,'test',mode='read-only',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
        msgs=self.backend.store.get_chat(self.mid)
        terminals=[r for r in msgs if r['role'] in ('assistant','system','err')]
        self.assertEqual(len(terminals),1)
        self.assertEqual(terminals[0]['content'].count('Lipsesc dovezile'),1)

    def test_image_readonly_uses_tool_free_route(self):
        hist=[{'role':'user','content':'Old project task'}]
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent, \
             patch('nexus_ui.backend.nexus_ollama.chat_only_reply',return_value={'ok':True,'response':'Mock vision'}) as chat:
            self.backend.run_agent_chat_turn(self.mid,'Ce vezi? [metadata]',mode='read-only',model='mock',workspace=str(self.root),history_msgs=hist,
                                            images=['aW1n'], user_request='Ce vezi?',reasoning='high')
            self.wait_worker()
            agent.assert_not_called()
            msgs=chat.call_args.args[0]
            self.assertEqual(msgs[-1],{'role':'user','content':'Ce vezi?','images':['aW1n']})
            self.assertEqual(len(msgs),2)
        self.assertEqual(self.backend.store.get_chat(self.mid)[-1]['content'],'Mock vision')

    def test_document_attachments_use_tool_free_route(self):
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent,              patch('nexus_ui.backend.nexus_ollama.chat_only_reply',return_value={'ok':True,'response':'Observed'}) as chat:
            self.backend.run_agent_chat_turn(self.mid,'Read metadata',mode='full-pc',model='mock',workspace=str(self.root),history_msgs=[{'role':'user','content':'old task'}],documents=[('sample.txt',b'Answer: 42')],user_request='Read answer',reasoning='high')
            self.wait_worker()
            agent.assert_not_called()
            self.assertTrue(chat.call_args.kwargs['document_mode'])
            self.assertIn('Answer: 42',chat.call_args.args[0][1]['content'])
            self.assertEqual(chat.call_args.args[0][-1]['content'],'Read answer')
        self.assertIn('Acoperire documentară',self.backend.store.get_chat(self.mid)[-1]['content'])
        self.assertIsNone(self.backend.controlled_files.get(self.mid))

    def test_inventory_without_inference(self):
        (self.root/'sample.txt').write_text('123')
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent,              patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as chat:
            self.backend.run_agent_chat_turn(self.mid,'/inventar',mode='read-only',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
            agent.assert_not_called(); chat.assert_not_called()
        self.assertIn('sample.txt',self.backend.store.get_chat(self.mid)[-1]['content'])

    def test_readonly_exact_math_does_not_invoke_agent_or_model(self):
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent,              patch('nexus_ollama._post_chat_with_reasoning') as inference:
            self.backend.run_agent_chat_turn(self.mid,'12*15',mode='read-only',model='mock',workspace=str(self.root),history_msgs=[],reasoning='high')
            self.wait_worker()
            agent.assert_not_called()
            inference.assert_not_called()
        messages=self.backend.store.get_chat(self.mid)
        self.assertEqual(len(messages),1)
        self.assertIn('180',messages[0]['content'])

    def test_unconfirmed_chat_saved_as_uncertain_once(self):
        # This test mocks the local provider; select it explicitly under Codex-first defaults.
        self.backend.store.set_setting('chat_provider_override', 'ollama')
        with patch('nexus_ui.backend.nexus_ollama.chat_only_reply',return_value={'ok':True,'response':'Draft','quality_route':'structured','review_status':'uncertain'}):
            self.backend.run_agent_chat_turn(self.mid,'Describe',mode='chat',model='mock',workspace=str(self.root),history_msgs=[],reasoning='high')
            self.wait_worker()
        self.assertEqual(self.backend.store.get(self.mid)['state'],'UNCERTAIN')
        messages=self.backend.store.get_chat(self.mid)
        self.assertEqual(len(messages),1)
        self.assertIn('incertitudini',messages[0]['content'])

    def test_memory_commands_are_local_and_do_not_invoke_inference(self):
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent,              patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as chat:
            self.backend.run_agent_chat_turn(self.mid,'/memorie x = 42',mode='read-only',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
            agent.assert_not_called(); chat.assert_not_called()
        self.assertEqual(self.backend.store.list_local_memory(self.mid)[0]['value'],'42')

    def test_adaptive_json_check_uses_no_agent_or_inference(self):
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent, patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as chat:
            self.backend.run_agent_chat_turn(self.mid,'/verifica-json {"x":1}',mode='read-only',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
            agent.assert_not_called(); chat.assert_not_called()
        self.assertIn('JSON valid sintactic',self.backend.store.get_chat(self.mid)[-1]['content'])
    def test_model_profile_is_metadata_only(self):
        from nexus_adaptive import ModelProfile
        with patch('nexus_ui.backend.nexus_ollama.get_model_profile',return_value=ModelProfile('mock')) as prof, patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent, patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as chat:
            self.backend.run_agent_chat_turn(self.mid,'/profil-model',mode='read-only',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
            prof.assert_called_once_with('mock'); agent.assert_not_called(); chat.assert_not_called()
        self.assertIn('Model selectat: mock',self.backend.store.get_chat(self.mid)[-1]['content'])

    def test_legacy_full_pc_selection_is_protected_in_interactive_chat(self):
        def agent(prompt, **kwargs):
            self.assertTrue(kwargs['protected_review'])
            self.assertEqual(kwargs['sandbox'],'read-only')
            self.assertTrue(kwargs['preview_allowed'])
            return {'ok':True,'response':'Observed only'}
        self.backend.store.set_setting('codex_sandbox','full-pc')
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent',side_effect=agent) as mocked:
            self.backend.run_agent_chat_turn(self.mid,'inspect sample',mode='full-pc',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
            mocked.assert_called_once()
        self.assertEqual(self.backend.store.get_chat(self.mid)[-1]['content'],'Observed only')

    def test_wrong_workspace_blocks_agent_before_model_call(self):
        other = self.root/'other'; other.mkdir()
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent:
            self.backend.run_agent_chat_turn(self.mid,'inspect sample',mode='read-only',model='mock',workspace=str(other),history_msgs=[])
            self.wait_worker()
            agent.assert_not_called()
        self.assertIn('Workspace-ul conversației este diferit',self.backend.store.get_chat(self.mid)[-1]['content'])

    def test_reviewed_proposal_needs_explicit_human_apply_and_restore(self):
        from nexus_local_agent import run_ollama_local_agent as actual_agent
        from test_interactive_budget_update import FakeOllama
        ws=self.root/'workspace';ws.mkdir()
        file=ws/'note.txt';file.write_bytes(b'old\n')
        self.backend.store.set_setting('codex_workspace',str(ws))
        self.backend.store.set_setting('codex_sandbox','workspace-write')
        mid=self.backend.store.create_local_chat('agent','mock',workspace=str(ws),sandbox='workspace-write')
        self.backend.store.set_mission_meta(mid,chat_mode='workspace-write')
        fake=FakeOllama([{'tool':'preview_file_change','path':'note.txt','content':'new\n'},
                        {'tool':'done','summary':'Proposed','status':'BLOCKED'},
                        {'verdict':'pass','answer':'ok'}])
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent',side_effect=lambda p,**kw:actual_agent(p,opener=fake,**kw)):
            self.backend.run_agent_chat_turn(mid,'Propune modificare',mode='workspace-write',model='mock',workspace=str(ws),history_msgs=[],reasoning='high')
            self.wait_worker()
        proposal=self.backend.controlled_files.get(mid)
        self.assertIsNotNone(proposal)
        self.assertEqual(file.read_bytes(),b'old\n')
        with self.assertRaises(ValueError):self.backend.apply_file_proposal(mid,proposal['id'])
        self.backend.store.set_setting('codex_sandbox','read-only')
        with self.assertRaises(ValueError):self.backend.apply_file_proposal(mid,proposal['id'],confirmed=True)
        self.backend.store.set_setting('codex_sandbox','workspace-write')
        self.backend.store.set_mission_meta(mid,chat_mode='read-only')
        with self.assertRaises(ValueError):self.backend.apply_file_proposal(mid,proposal['id'],confirmed=True)
        self.backend.store.set_mission_meta(mid,chat_mode='workspace-write')
        with patch.object(self.backend,'refresh_models_async'):
            page=AgentWorkspacePage(self.backend)
        self.addCleanup(page.close)
        page.select_conversation(mid)
        self.assertFalse(page.btn_file_review.isHidden())
        r=self.backend.apply_file_proposal(mid,proposal['id'],confirmed=True)
        self.assertEqual(r['state'],'APPLIED');self.assertEqual(file.read_bytes(),b'new\n')
        r=self.backend.restore_file_backup(mid,r['id'],confirmed=True)
        self.assertEqual(r['state'],'RESTORED');self.assertEqual(file.read_bytes(),b'old\n')

    def test_reviewed_batch_needs_approval_and_restores(self):
        from nexus_local_agent import run_ollama_local_agent as actual_agent
        from test_interactive_budget_update import FakeOllama
        ws=self.root/'batch_workspace';ws.mkdir()
        a=ws/'a.txt';a.write_bytes(b'old')
        b=ws/'b.txt'
        self.backend.store.set_setting('codex_workspace',str(ws))
        self.backend.store.set_setting('codex_sandbox','workspace-write')
        mid=self.backend.store.create_local_chat('agent','mock',workspace=str(ws),sandbox='workspace-write')
        self.backend.store.set_mission_meta(mid,chat_mode='workspace-write')
        fake=FakeOllama([{'tool':'preview_file_change','path':'a.txt','content':'new'},
                        {'tool':'preview_file_change','path':'b.txt','content':'created'},
                        {'tool':'done','summary':'Proposed','status':'BLOCKED'},
                        {'verdict':'pass','answer':'ok'}])
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent',side_effect=lambda p,**kw:actual_agent(p,opener=fake,**kw)):
            self.backend.run_agent_chat_turn(mid,'Propune modificare',mode='workspace-write',model='mock',workspace=str(ws),history_msgs=[],reasoning='high')
            self.wait_worker()
        proposal=self.backend.controlled_files.get(mid)
        self.assertEqual(len(proposal['files']),2)
        self.assertEqual(a.read_bytes(),b'old'); self.assertFalse(b.exists())
        with self.assertRaises(ValueError): self.backend.apply_file_proposal(mid,proposal['id'])
        with patch.object(self.backend,'refresh_models_async'):
            page=AgentWorkspacePage(self.backend)
        self.addCleanup(page.close);page.select_conversation(mid)
        self.assertFalse(page.btn_file_review.isHidden())
        self.assertEqual(self.backend.apply_file_proposal(mid,proposal['id'],confirmed=True)['state'],'APPLIED')
        self.assertEqual(a.read_bytes(),b'new'); self.assertEqual(b.read_bytes(),b'created')
        self.assertEqual(self.backend.restore_file_backup(mid,proposal['id'],confirmed=True)['state'],'RESTORED')
        self.assertEqual(a.read_bytes(),b'old'); self.assertFalse(b.exists())

    def test_pending_attachments_do_not_cross_conversations(self):
        with patch.object(self.backend,'refresh_models_async'):
            page=AgentWorkspacePage(self.backend)
        self.addCleanup(page.close)
        page.select_conversation(self.mid)
        page._attachments=[{'name':'synthetic.png','size':1,'data':b'x'}]
        second=page.create_new_conversation()
        self.assertNotEqual(second,self.mid)
        self.assertEqual(page._attachments,[])
        page.select_conversation(self.mid)
        self.assertEqual(page._attachments[0]['name'],'synthetic.png')

    def test_advisory_plan_never_stages_or_dispatches(self):
        from test_nice_planning import raw, REQUEST
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent, patch('nexus_ui.backend.nexus_ollama.chat_only_reply',return_value={'ok':True,'response':raw(),'review_status':'reviewed'}) as chat:
            self.backend.run_agent_chat_turn(self.mid,'/planifica '+REQUEST,mode='full-pc',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
            agent.assert_not_called(); chat.assert_called_once()
            self.assertTrue(chat.call_args.kwargs['json_output'])
            self.assertEqual(chat.call_args.kwargs['reasoning'],'high')
        self.assertIsNone(self.backend.controlled_files.get(self.mid))
        self.assertIn('Plan consultativ NICE',self.backend.store.get_chat(self.mid)[-1]['content'])

    def test_generic_resume_after_plan_never_invokes_tools(self):
        self.backend.store.add_chat_msg(self.mid,'user','/planifica un document')
        self.backend.store.add_chat_msg(self.mid,'assistant','Plan consultativ')
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent, patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as chat:
            self.backend.run_agent_chat_turn(self.mid,'continuă',mode='read-only',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
            agent.assert_not_called();chat.assert_not_called()
        self.assertIn('nu lansez pașii automat',self.backend.store.get_chat(self.mid)[-1]['content'])

    def test_desktop_route_has_no_workspace_tools(self):
        from test_nice_desktop_interaction import TWO, REQ, report, fake_result
        prompt='/desktop-verifica '+REQ
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent, patch('nexus_ui.backend.nexus_ollama.chat_only_reply',return_value=fake_result(report(True))) as chat:
            self.backend.run_agent_chat_turn(self.mid,prompt+'\n[Atașamente:]\n- png',mode='full-pc',model='mock',workspace=str(self.root),history_msgs=[{'role':'user','content':'old task'}],images=TWO,user_request=prompt,reasoning='low')
            self.wait_worker()
            agent.assert_not_called(); chat.assert_called_once()
            self.assertEqual(chat.call_args.args[0][-1]['images'],TWO)
            self.assertEqual(chat.call_args.kwargs['reasoning'],'high')
        self.assertIsNone(self.backend.controlled_files.get(self.mid))
        self.assertIn('Acțiuni desktop efectuate de NEXUS: 0',self.backend.store.get_chat(self.mid)[-1]['content'])

    def test_desktop_resume_without_new_capture_never_runs_tools(self):
        self.backend.store.add_chat_msg(self.mid,'user','/desktop vezi ecranul\n[Atașamente:]\n- png')
        self.backend.store.add_chat_msg(self.mid,'assistant','Advisory report')
        with patch('nexus_ui.backend.nexus_local_agent.run_ollama_local_agent') as agent, patch('nexus_ui.backend.nexus_ollama.chat_only_reply') as chat:
            self.backend.run_agent_chat_turn(self.mid,'continuă',mode='read-only',model='mock',workspace=str(self.root),history_msgs=[])
            self.wait_worker()
            agent.assert_not_called();chat.assert_not_called()
        self.assertIn('nu reutilizez automat',self.backend.store.get_chat(self.mid)[-1]['content'])

    def test_desktop_menu_keeps_draft_and_invalid_count_refused(self):
        from test_nice_desktop_interaction import png
        with patch.object(self.backend,'refresh_models_async'):
            page=AgentWorkspacePage(self.backend)
        self.addCleanup(page.close);page.select_conversation(self.mid)
        page.composer_edit.setPlainText('Obiectiv')
        page._prepare_desktop_request('/desktop-verifica')
        self.assertEqual(page.composer_edit.toPlainText(),'/desktop-verifica Obiectiv')
        data=png((0,0,255)); page._attachments=[{'name':'one.png','data':data,'size':len(data)}]
        with patch.object(self.backend,'run_agent_chat_turn') as run, patch.object(self.backend.store.artifacts,'save_artifact') as save:
            page._on_send(); run.assert_not_called();save.assert_not_called()
        self.assertEqual(len(page._attachments),1)
        self.assertIn('exact',page.step_lbl.text())

    def test_desktop_png_artifact_is_exact_sent_snapshot(self):
        import base64, hashlib
        from test_nice_desktop_interaction import png
        with patch.object(self.backend,'refresh_models_async'):
            page=AgentWorkspacePage(self.backend)
        self.addCleanup(page.close);page.select_conversation(self.mid)
        data=png((0,0,255));page._attachments=[{'name':'one.png','data':data,'size':len(data)}]
        page.composer_edit.setPlainText('/desktop verifică imaginea')
        with patch.object(self.backend,'run_agent_chat_turn') as run, patch.object(self.backend.store.artifacts,'save_artifact',wraps=self.backend.store.artifacts.save_artifact) as save:
            page._on_send();run.assert_called_once();save.assert_called_once()
            sent=base64.b64decode(run.call_args.kwargs['images'][0])
            self.assertEqual(save.call_args.kwargs['content'],sent)
            self.assertIn(hashlib.sha256(sent).hexdigest(),run.call_args.args[1])
        self.assertEqual(page._attachments,[])

if __name__ == '__main__': unittest.main()
