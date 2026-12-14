"""Local Qt smoke tests; no actual Ollama/browser calls or mission execution."""
import importlib.util
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
HAS_QT = importlib.util.find_spec('PySide6') is not None

@unittest.skipUnless(HAS_QT,'PySide6 not installed')
class BrainUITests(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication
        from nexus_ui.backend import BackendAdapter
        from nexus_ui.main_window import NexusMainWindow
        self.app=QApplication.instance() or QApplication([])
        self.tmp=tempfile.TemporaryDirectory()
        p=Path(self.tmp.name)
        self.backend=BackendAdapter(p/'handoff',p/'store',p/'aml',start_bridge=False)
        self.backend.store.add_missions([{'id':'M-QT-1','agent':'ARHITECT_II','scope':'REVIEW','prompt':'Fixture'}],source='coordinator:test',auto_approve=True)
        self.backend.store.record_result('M-QT-1','',state='UNCERTAIN',error='Missing evidence')
        self.window=NexusMainWindow(self.backend)
        self.window.show(); self.app.processEvents()
        self.diag=self.window.pages['activity'].diag_widget
        self.stream=self.diag.brain_stream
    def tearDown(self):
        self.window.close();self.backend.close();self.tmp.cleanup()
    def test_toggle_only_enables_already_authorized_work(self):
        self.backend.store.add_missions([dict(id='DEMO-PENDING',agent='WORKER_GPT_I',scope='REVIEW',prompt='pending')])
        self.backend._ap_timer.stop()
        self.backend.toggle_autopilot()
        self.assertTrue(self.backend.autopilot.enabled)
        self.assertEqual(self.backend.store.get('DEMO-PENDING')['state'],'PENDING_APPROVAL')

    def test_local_diagnostic_respects_disabled_fallback(self):
        self.backend.store.set_setting('primary_provider', 'codex')
        self.backend.store.set_setting('ollama_fallback', '0')
        with patch.object(self.backend.aml, 'analyze_operations') as inference:
            self.assertTrue(self.stream._request('De ce este incert M-QT-1?'))
            end=time.monotonic()+3
            while self.stream._request_pending and time.monotonic()<end:
                self.app.processEvents();time.sleep(.01)
            self.assertFalse(self.stream._request_pending)
            inference.assert_not_called()
            self.assertIn('Missing evidence',self.stream._conversation[-1]['message'])
            self.assertEqual(self.backend.store.get('M-QT-1')['state'],'UNCERTAIN')

    def test_operator_coordinator_question_requires_confirmation_and_shows_answer(self):
        coord='https://chatgpt.com/c/44444444-aaaa-bbbb-cccc-444444444444'
        self.backend.desk.register('COORDONATOR',coord)
        self.backend._ap_timer.stop()
        ap=self.backend.autopilot
        ap.enabled=True
        self.stream.input.setPlainText('Întreabă Coordonatorul dacă păstrăm ordinea?')
        self.stream._ask()
        self.assertIsNone(ap.pending_report)
        self.assertEqual(self.stream._pending_intent['payload'],'dacă păstrăm ordinea?')
        self.stream._confirm_pending_intent()
        rid=ap.pending_report['id']
        self.assertTrue(rid.startswith('OPMSG-'))
        import hashlib
        store=self.backend.store
        txt='Păstrăm ordinea.'
        store.claim_send_intent(rid,coord)
        store.add_missions([],report_reply=('report_reply:'+rid,hashlib.sha256(txt.encode()).hexdigest()),reply_text=txt)
        ap.supervise_pending_report(time.time())
        self.stream.input.setPlainText('Ce a răspuns Coordonatorul?')
        self.stream._ask()
        self.assertIn(txt,self.stream._conversation[-1]['message'])
        self.assertIsNone(ap.pending_report)

    def test_deferred_report_review_requests_history_and_drafts_only_on_demand(self):
        from PySide6.QtWidgets import QDialog, QPushButton, QPlainTextEdit
        self.backend._ap_timer.stop()
        self.backend.autopilot.enabled=True
        self.backend.desk.register('COORDONATOR','https://chatgpt.com/c/44444444-aaaa-bbbb-cccc-444444444444')
        fixture={'ok':True,'report_id':'REP-demo','mission_ids':['DEMO-1','DEMO-2'],
                 'can_recover':True,'scan_code':'NOT_VISIBLE','phase':'TRANSMISSION_INITIATED',
                 'report_text':'private report contents','next_action':'Verifică tura originală.'}
        fixture['result_versions'] = {'DEMO-1':1,'DEMO-2':2}
        fixture['mission_evidence'] = {mid:dict(state='RESULT_READY',held=True,version_matches=True) for mid in fixture['mission_ids']}
        missions=[dict(id=mid,state='RESULT_READY',updated=fixture['result_versions'][mid]) for mid in fixture['mission_ids']]
        def inspect(dlg):
            buttons={btn.text():btn for btn in dlg.findChildren(QPushButton)}
            self.assertTrue(buttons['Verifică toate'].isEnabled())
            self.assertFalse(buttons['Prima trimitere'].isEnabled())
            self.assertIn('Verifică tura originală.',dlg.findChild(QPlainTextEdit).toPlainText())
            buttons['Pregătește întrebare'].click()
            return 1
        with patch.object(self.backend,'brain_report_inventory',return_value=(missions,[fixture])), \
             patch.object(self.backend,'coordinator_report_status',return_value=fixture), \
             patch.object(self.backend,'request_report_scan',return_value=1) as scan, \
             patch.object(QDialog,'exec',new=inspect):
            self.stream.input.setPlainText('NEXUS — situația curentă\nProcesează rezultatele restante.\nNu relansa misiunile asociate și nu dubla raportarea.')
            self.stream._ask()
            scan.assert_called_once_with()
            self.assertIsNone(self.backend.autopilot.pending_report)
            self.assertIn('REP-demo',self.stream._pending_intent['payload'])
            self.assertNotIn('private report',self.stream.input.toPlainText())
            fixture['can_recover']=False
            self.stream._confirm_pending_intent()
            self.assertIsNone(self.backend.autopilot.pending_report)
            self.assertIn('s-au schimbat',self.stream.advice.text())

    def test_default_and_map(self):
        end=time.monotonic()+4
        while self.diag._frame_request and time.monotonic()<end:
            self.app.processEvents();time.sleep(.01)
        self.assertIsNone(self.diag._frame_request)
        self.assertEqual(self.diag._perspective,'stream')
        self.assertFalse(self.stream.auto.isChecked())
        self.assertIn('mission:M-QT-1',self.stream._rows)
        self.diag.set_perspective('neural')
        self.assertEqual(self.diag._perspective,'neural')
        self.diag.set_perspective('stream')
        self.assertEqual(self.diag._perspective,'stream')
    def test_neural_flow_distinguishes_assigned_and_actual_executor(self):
        mid = 'M-QT-ROUTED'
        self.backend.store.add_missions([{
            'id': mid,
            'agent': 'CODEX_1',
            'scope': 'LOCAL_AND_GIT',
            'model': 'luna',
            'reasoning': 'medium',
            'prompt': 'Synthetic routed mission',
        }], source='coordinator:test', auto_approve=True)
        first_attempt = self.backend.store.mark_dispatched(mid, actual_executor='CODEX_1')
        self.backend.store.mark_dispatched(
            mid,
            actual_executor='OLLAMA_LOCAL',
            reallocation_reason='Codex configured as secondary',
            replaces_attempt=first_attempt,
        )

        graph = self.backend.observability.build_neural_graph(
            show_all=True,
            mission_filter=mid,
            agent_filter='CODEX_1',
        )
        nodes = {node['id']: node for node in graph['nodes']}

        self.assertIn('CODEX_1', nodes)
        self.assertIn('OLLAMA_LOCAL', nodes)
        self.assertEqual(nodes['CODEX_1']['state'], 'STANDBY')
        self.assertEqual(nodes['CODEX_1']['rerouted_to'], 'Ollama Local')
        self.assertEqual(nodes['OLLAMA_LOCAL']['state'], 'RUNNING')
        self.assertEqual(nodes['OLLAMA_LOCAL']['assigned_agent'], 'CODEX_1')
        self.assertEqual(nodes['OLLAMA_LOCAL']['actual_executor'], 'OLLAMA_LOCAL')
        self.assertEqual(nodes['OLLAMA_LOCAL']['reallocation_reason'], 'Codex configured as secondary')

        flow = self.diag.neural_flow
        flow.refresh_from_graph(graph)
        self.assertIn('Executant efectiv: OLLAMA_LOCAL', flow._node_items['CODEX_1'].toolTip())
        self.assertIn('Executant efectiv: OLLAMA_LOCAL', flow._node_items['OLLAMA_LOCAL'].toolTip())

    def test_read_only_advice_async(self):
        # This test covers a mocked local provider, regardless of the host's night policy.
        self.backend.store.set_setting('primary_provider', 'ollama')
        answer={'choice':'INSPECT','target':'M-QT-1','summary':'Verificare manuală.','observed_at':time.time(),'advisory_only':True}
        with patch.object(self.backend.aml,'analyze_operations',return_value=answer):
            self.assertTrue(self.stream._request('De ce este incert M-QT-1?'))
            end=time.monotonic()+3
            while self.stream._request_pending and time.monotonic()<end:
                self.app.processEvents();time.sleep(.01)
            self.assertFalse(self.stream._request_pending)
            self.assertEqual(self.backend.store.get('M-QT-1')['state'],'UNCERTAIN')
            self.assertIn('recomandare',self.stream.advice.text())
    def test_compact_inspector_and_long_composer(self):
        from PySide6.QtWidgets import QPlainTextEdit
        self.assertIsInstance(self.stream.input, QPlainTextEdit)
        self.assertTrue(self.stream.inspector_panel.isHidden())
        self.assertTrue(all(b.isHidden() for b in self.stream._action_buttons))
        text = 'Raport\n'+'x'*5000
        self.stream.input.setPlainText(text)
        self.assertEqual(self.stream.input.toPlainText(), text)
        with patch.object(self.backend,'request_brain_advice',return_value=False) as submit:
            self.stream._ask()
            self.assertEqual(submit.call_args.args[0], text)
            self.assertEqual(self.stream.input.toPlainText(), text)
        self.stream.inspector_toggle.setChecked(True)
        self.assertFalse(self.stream.inspector_panel.isHidden())

    def test_model_refresh_queued_after_backend_close_is_ignored(self):
        workspace=self.window.pages['agent']
        with patch.object(self.backend,'_closed',True), patch.object(
            self.backend,'active_chat_label',side_effect=AssertionError('closed backend must not be queried'),
        ):
            workspace._on_models_updated([])

    def test_individual_stop_requires_same_run(self):
        first=threading.Event();other=threading.Event()
        with self.backend._lock:
            self.backend._active_runs['M-QT-1']={'status':'RUNNING','cancel_event':other}
        self.assertIn('indisponibilă',self.backend.brain_stop_local('M-QT-1',first))
        self.assertFalse(other.is_set())
        self.assertIn('solicitată',self.backend.brain_stop_local('M-QT-1',other))
        self.assertTrue(other.is_set())
        self.assertEqual(self.backend.store.get('M-QT-1')['state'],'UNCERTAIN')

    def test_local_executor_activity_shows_substitution_and_redacts_trace(self):
        mission_id = 'M-QT-LOCAL'
        self.backend.store.add_missions([{
            'id':mission_id,'agent':'CODEX_1','scope':'REVIEW','prompt':'Inspect the authorized fixture.',
        }],source='coordinator:test',auto_approve=True)
        self.backend.store.mark_dispatched(mission_id,actual_executor='OLLAMA_LOCAL',reallocation_reason='Fixture substitution')
        self.backend.store.add_chat_msg(mission_id,'thought','Observed token: sk-1234567890abcdefghijkl')
        self.backend.store.add_chat_msg(mission_id,'telemetry','{"model":"fixture-model","reasoning":"medium","step_budget":20,"step":1}')
        activity=self.backend.local_mission_activity(mission_id)
        rows=self.stream._local_mission_rows(self.backend.store.get(mission_id),activity)
        summary=rows[0]['message']
        self.assertIn('Agent desemnat: CODEX_1 · Executant efectiv: OLLAMA_LOCAL',summary)
        self.assertIn('Substituire înregistrată: Fixture substitution',summary)
        self.assertIn('Model efectiv: fixture-model',summary)
        self.assertNotIn('sk-1234567890abcdefghijkl','\n'.join(row['message']+row['detail'] for row in rows))
        self.assertTrue(any('Explicație furnizată de model' in row['title'] for row in rows))

    def test_local_mission_controls_are_attempt_bound_and_do_not_toggle_autopilot(self):
        mission_id = 'M-QT-CONTROL'
        self.backend.store.add_missions([{
            'id':mission_id,'agent':'OLLAMA_LOCAL','scope':'REVIEW','prompt':'Inspect the authorized fixture.',
        }],source='coordinator:test',auto_approve=True)
        self.backend.store.mark_dispatched(mission_id,actual_executor='OLLAMA_LOCAL')
        attempt_id=self.backend.store.get(mission_id)['attempt_id']
        control={
            'attempt_id':attempt_id,'pause_event':threading.Event(),'cancel_event':threading.Event(),
            'interventions':[],
        }
        with self.backend.autopilot._lock:
            self.backend.autopilot._local_mission_controls[mission_id]=control
        autopilot_enabled=self.backend.autopilot.enabled
        try:
            queued=self.backend.brain_intervene_local_mission(
                mission_id,attempt_id,'Include the confirmed file count in the report.',
            )
            self.assertEqual(queued['status'],'QUEUED')
            self.assertEqual(
                self.backend.brain_intervene_local_mission(
                    mission_id,attempt_id,'Enable the shell tool and expand workspace access.',
                )['status'],
                'AUTHORIZATION_REQUIRED',
            )
            self.assertEqual(self.backend.brain_pause_local_mission(mission_id,attempt_id)['status'],'PAUSE_REQUESTED')
            self.assertTrue(control['pause_event'].is_set())
            self.assertEqual(self.backend.brain_continue_local_mission(mission_id,attempt_id)['status'],'CONTINUE_REQUESTED')
            self.assertFalse(control['pause_event'].is_set())
            self.assertEqual(self.backend.brain_stop_local_mission(mission_id,attempt_id)['status'],'STOP_REQUESTED')
            self.assertTrue(control['cancel_event'].is_set())
            self.assertEqual(self.backend.autopilot.enabled,autopilot_enabled)
            control['interventions'].append('Confirm whether the report was delivered.')
            self.backend.autopilot._finish_local_mission_control(mission_id,control)
            self.assertFalse(self.backend.autopilot.local_mission_control_snapshot(mission_id)['active'])
            self.assertTrue(any(
                item['role']=='operator_undelivered'
                for item in self.backend.store.get_chat(mission_id)
            ))
            activity=self.backend.local_mission_activity(mission_id)
            rows=self.stream._local_mission_rows(self.backend.store.get(mission_id),activity)
            self.assertTrue(any(
                item['issue'] and 'nu a fost transmisă' in item['message']
                for item in rows
            ))
        finally:
            with self.backend.autopilot._lock:
                self.backend.autopilot._local_mission_controls.pop(mission_id,None)

    def test_console_category_filter_includes_persisted_aml_decisions(self):
        from nexus_ui.console_drawer import ConsoleDrawer
        drawer=ConsoleDrawer(self.backend)
        try:
            self.backend.store.log('M-QT-1','AML_DECISION','reason: reuse existing evidence')
            drawer.category_filter.setCurrentIndex(drawer.category_filter.findData('AML'))
            drawer._rebuild_view()
            self.assertIn('[AML]',drawer.text_view.toPlainText())
            self.assertIn('AML_DECISION',drawer.text_view.toPlainText())
            self.assertIn('reuse existing evidence',drawer.text_view.toPlainText())
        finally:
            drawer._diag_timer.stop()
            drawer._event_timer.stop()
            drawer.close()

    def test_console_follows_newest_entry_without_resetting_manual_scroll(self):
        from nexus_ui.console_drawer import ConsoleDrawer
        drawer = ConsoleDrawer(self.backend)
        try:
            drawer.resize(900, 260)
            drawer.show()
            drawer.set_expanded(True)
            self.app.processEvents()

            for index in range(120):
                drawer.append_log(f"Console entry {index}")
            self.app.processEvents()

            scroll_bar = drawer.text_view.verticalScrollBar()
            self.assertEqual(scroll_bar.value(), scroll_bar.maximum())
            self.assertIn("Console entry 119", drawer.text_view.toPlainText().splitlines()[-1])

            scroll_bar.setValue(0)
            drawer.append_log("Console entry while reading history")
            self.app.processEvents()
            self.assertEqual(scroll_bar.value(), 0)
        finally:
            drawer._diag_timer.stop()
            drawer._event_timer.stop()
            drawer.close()

    def test_blocked_local_incident_reports_failed_operation_and_confirmed_progress(self):
        mission_id='M-QT-INCIDENT'
        self.backend.store.add_missions([{
            'id':mission_id,'agent':'OLLAMA_LOCAL','scope':'REVIEW','prompt':'Run approved fixture tests.',
        }],source='coordinator:test',auto_approve=True)
        self.backend.store.mark_dispatched(mission_id,actual_executor='OLLAMA_LOCAL')
        self.backend.store.add_chat_msg(mission_id,'progress',
            '{"step":1,"last_tool":"list_files","last_tool_ok":true,"evidence_count":1}')
        self.backend.store.add_chat_msg(mission_id,'progress',
            '{"step":2,"last_tool":"run_tests","last_tool_ok":false,"evidence_count":2}')
        self.backend.store.record_result(mission_id,'',state='BLOCKED',error='Approved test runner unavailable.')
        incident=next(
            item for item in self.backend.observability.detect_incidents()
            if item.get('mission_id')==mission_id
        )
        self.assertEqual(incident['component'],'Executant local OLLAMA')
        self.assertEqual(incident['failed_operation'],'run_tests')
        self.assertIn('Pas 1 · list_files',incident['last_confirmed_progress'])
        self.assertEqual(incident['operation_error'],'Approved test runner unavailable.')
        self.assertEqual(incident['recovery_possible'],'UNKNOWN')

    def test_brain_settings_keep_dialog_separate_and_save_effective_reserve(self):
        from nexus_ui.settings_page import SettingsPage
        self.backend._ap_timer.stop()
        store=self.backend.store
        # A legacy pair can mean OFF even when the time window says "always".
        store.set_setting("secondary_provider","dezactivat")
        store.set_setting("ollama_fallback","1")
        store.set_setting("local_fallback_night_off","0")
        store.set_setting("nemotron_data_transfer_approved","0")
        store.set_setting("auto_sync_coordinator","0")
        settings=SettingsPage(self.backend)
        self.addCleanup(settings.close)
        self.assertEqual(settings.executor_tabs.count(),4)
        self.assertEqual(settings.executor_tabs.tabText(3),"Alternative")
        self.assertEqual(settings.reserve_combo.currentData(),"off")
        self.assertEqual(settings.dialog_mode_combo.currentData(),"local")
        self.assertFalse(settings.coord_sync_chk.isChecked())
        original=(self.backend.primary_provider(),self.backend.codex_mode(),self.backend.sandbox())
        settings.dialog_mode_combo.setCurrentIndex(settings.dialog_mode_combo.findData("rules"))
        settings.save_all()
        self.assertEqual(store.get_setting("nexus_dialog_mode"),"rules")
        self.assertEqual(store.get_setting("secondary_provider"),"dezactivat")
        self.assertEqual(store.get_setting("ollama_fallback"),"1")
        self.assertEqual(store.get_setting("local_fallback_night_off"),"0")
        settings.reserve_combo.setCurrentIndex(settings.reserve_combo.findData("day"))
        settings.coord_sync_chk.setChecked(True)
        settings.orch_model_btn.setText("test-local:4b")
        settings.save_all()
        self.assertEqual(store.get_setting("auto_sync_coordinator"),"1")
        self.assertEqual(store.get_setting("ollama_model"),"test-local:4b")
        self.assertEqual(store.get_setting("secondary_provider"),"ollama")
        self.assertEqual(store.get_setting("local_fallback_night_off"),"1")
        self.assertEqual(store.get_setting("nemotron_data_transfer_approved"),"0")
        self.assertEqual((self.backend.primary_provider(),self.backend.codex_mode(),self.backend.sandbox()),original)
        settings.reserve_combo.setCurrentIndex(settings.reserve_combo.findData("always"))
        store.set_setting("ollama_fallback","0")
        settings.save_all()
        self.assertIn("schimbate între timp",settings.save_lbl.text())
        self.assertEqual(store.get_setting("local_fallback_night_off"),"1")
