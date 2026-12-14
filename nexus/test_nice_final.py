"""NICE 1.2: local synthetic data, no external model or actions."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from nexus_adaptive import model_advice
from nexus_chat_quality import build_chat_messages, review_answer
from nexus_cognitive import profile_request
from nexus_orchestrator import OrchestratorStore


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = OrchestratorStore(self.tmp.name)
        self.addCleanup(lambda: self.store.close())
        self.mid = self.store.create_local_chat('chat', 'mock')
        self.other = self.store.create_local_chat('chat', 'mock')
        self.store.add_chat_msg(self.mid, 'user', 'Test synthetic')
        self.store.add_chat_msg(self.mid, 'assistant', 'A')
        self.seq = self.store.get_chat(self.mid)[-1]['seq']

    def save(self, rating='positive', note='corrected result'):
        self.store.set_chat_feedback(self.mid, self.seq, digest('A'), rating, note)

    def test_exact_message_and_isolation(self):
        self.save()
        rows = self.store.list_chat_feedback(self.mid)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['message_seq'], self.seq)
        self.assertEqual(rows[0]['answer_sha256'], digest('A'))
        self.assertEqual(self.store.list_chat_feedback(self.other), [])

    def test_feedback_persists_after_restart(self):
        self.save('negative','check again')
        self.store.close()
        self.store = OrchestratorStore(self.tmp.name)
        self.assertEqual(self.store.list_chat_feedback(self.mid)[0]['note'], 'check again')

    def test_update_and_remove(self):
        self.save(); self.save('negative','new')
        self.assertEqual(len(self.store.list_chat_feedback(self.mid)),1)
        self.assertEqual(self.store.list_chat_feedback(self.mid)[0]['rating'],'negative')
        self.assertTrue(self.store.delete_chat_feedback(self.mid,self.seq))
        self.assertFalse(self.store.delete_chat_feedback(self.mid,self.seq))
        self.assertEqual(len(self.store.get_chat(self.mid)),2)

    def test_wrong_hash_and_user_message_refused(self):
        for seq, h in ((self.seq,digest('B')), (self.seq-1,digest('Test synthetic'))):
            with self.assertRaises(ValueError):
                self.store.set_chat_feedback(self.mid,seq,h,'positive')
        self.assertEqual(self.store.list_chat_feedback(self.mid),[])

    def test_wrong_conversation_refused(self):
        with self.assertRaises(ValueError):
            self.store.set_chat_feedback(self.other,self.seq,digest('A'),'positive')
        with self.assertRaises(ValueError):
            self.store.list_chat_feedback('missing')

    def test_invalid_input_refused(self):
        for rating,note in (('pass',''),('positive','x'*1001),('negative',None)):
            with self.assertRaises(ValueError): self.save(rating,note)
        with self.assertRaises(ValueError):
            self.store.set_chat_feedback(self.mid,True,digest('A'),'positive')

    def test_feedback_not_in_model_context(self):
        self.save('negative','UNIQUE_PRIVATE_NOTE')
        messages=build_chat_messages(self.store.get_chat(self.mid),'Next',memory_rows=self.store.list_local_memory(self.mid))
        self.assertNotIn('UNIQUE_PRIVATE_NOTE',str(messages))
        self.assertEqual(self.store.list_local_memory(self.mid),[])

    def test_delete_conversation_removes_feedback(self):
        self.save()
        self.store.delete_mission(self.mid)
        self.assertEqual(self.store.db.execute('SELECT COUNT(*) FROM local_chat_feedback').fetchone()[0],0)

    def test_stale_content_refused(self):
        self.save()
        with self.store.db:
            self.store.db.execute('UPDATE mission_messages SET content=? WHERE seq=?', ('changed',self.seq))
        with self.assertRaises(ValueError): self.save()
        self.assertEqual(self.store.list_chat_feedback(self.mid),[])


class ModelAdviceTests(unittest.TestCase):
    def test_loaded_candidate_for_latency(self):
        rows=[{'name':'small','size_gb':1.5,'loaded':False},{'name':'warm','size_gb':3.5,'loaded':True}]
        text=model_advice(rows)
        self.assertIn('Candidat orientativ: warm',text)
        self.assertIn('nu de corectitudine',text)
        self.assertIn('nu a fost schimbat',text)

    def test_small_known_when_unloaded(self):
        rows=[{'name':'unknown'},{'name':'small','size_gb':2},{'name':'large','size_gb':4}]
        self.assertIn('Candidat orientativ: small',model_advice(rows))

    def test_vision_unknown_not_guessed_from_name(self):
        self.assertIn('nu confirmă',model_advice([{'name':'vision','size_gb':2}], 'vision'))

    def test_declared_vision_filtered(self):
        rows=[{'name':'text','size_gb':1,'loaded':True},{'name':'declared','capabilities':['vision'],'size_gb':3}]
        self.assertIn('Candidat orientativ: declared',model_advice(rows,'vision'))

    def test_complex_no_quality_prediction(self):
        self.assertIn('benchmarkul',model_advice([{'name':'large','size_gb':20}], 'complex'))

    def test_malformed_data(self):
        self.assertIn('Nu există',model_advice([None, {}, {'name':False}]))
        for x in (True, float('nan'), float('inf'), -1, 10**400):
            self.assertIn('necunoscută',model_advice([{'name':'x','size_gb':x}]))
        with self.assertRaises(ValueError): model_advice([], 'auto')


class HighReviewTests(unittest.TestCase):
    def test_one_missing_criterion_revision_not_confirmed(self):
        request='Explică.\n- Condiție importantă'
        profile=profile_request(request,reasoning='high')
        self.assertFalse(profile.recheck_revision)
        call=Mock(return_value='{"verdict":"revise","answer":"still incomplete","checks":[{"id":1,"status":"missing"}]}')
        self.assertEqual(review_answer(request,'draft',call,profile=profile),('still incomplete','uncertain'))
        self.assertEqual(call.call_count,1)

    def test_over_limit_count_not_confirmed(self):
        request='\n'.join(f'- Cerința {i}' for i in range(13))
        profile=profile_request(request,reasoning='high')
        self.assertTrue(profile.criteria_truncated)
        call=Mock()
        self.assertEqual(review_answer(request,'draft',call,profile=profile),('draft','not_reviewed'))
        call.assert_not_called()

    def test_over_limit_text_not_confirmed(self):
        request='- '+'x'*301
        profile=profile_request(request,reasoning='high')
        self.assertTrue(profile.criteria_truncated)
        call=Mock()
        self.assertEqual(review_answer(request,'draft',call,profile=profile),('draft','not_reviewed'))
        call.assert_not_called()

    def test_vision_criteria_checked(self):
        request='Analizează imaginea.\n- Identifică forma.\n- Identifică culoarea.'
        p=profile_request(request,images=True,reasoning='high')
        self.assertEqual(p.route,'vision')
        self.assertEqual(len(p.criteria),2)
        call=Mock(return_value='{"verdict":"pass","answer":"draft","checks":[{"id":1,"status":"met"},{"id":2,"status":"missing"}]}')
        self.assertEqual(review_answer(request,'draft',call,profile=p,images=['synthetic']),('draft','uncertain'))
        self.assertEqual(call.call_args.args[0][-1]['images'],['synthetic'])

    def test_no_truncation_at_limit(self):
        p=profile_request('\n'.join('- '+'x'*300 for _ in range(12)),reasoning='high')
        self.assertFalse(p.criteria_truncated)
        self.assertEqual(len(p.criteria),12)


os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
try:
    from PySide6.QtWidgets import QApplication, QPushButton
    from nexus_ui.backend import BackendAdapter
    from nexus_ui.agent_workspace import AgentWorkspacePage
    QT_AVAILABLE = True
except ImportError:
    QT_AVAILABLE = False


@unittest.skipUnless(QT_AVAILABLE,'PySide6 required for integration tests')
class FinalUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        self.backend=BackendAdapter(root/'handoff',root/'data',root/'aml',start_bridge=False)
        self.addCleanup(self.backend.close)
        self.mid=self.backend.store.create_local_chat('chat','mock')
        self.backend.store.add_chat_msg(self.mid,'assistant','synthetic response')
        self.seq=self.backend.store.get_chat(self.mid)[-1]['seq']
        with patch.object(self.backend,'refresh_models_async'):
            self.page=AgentWorkspacePage(self.backend)
        self.addCleanup(self.page.close)
        self.page.select_conversation(self.mid)

    def test_explicit_feedback_no_agent(self):
        button=QPushButton('Feedback')
        with patch('nexus_ui.agent_workspace.QInputDialog.getItem',return_value=('De corectat',True)), \
             patch('nexus_ui.agent_workspace.QInputDialog.getMultiLineText',return_value=('check again',True)), \
             patch.object(self.backend,'run_agent_chat_turn') as run:
            self.page._edit_feedback(self.mid,self.seq,digest('synthetic response'),button)
            run.assert_not_called()
        self.assertEqual(self.backend.store.list_chat_feedback(self.mid)[0]['rating'],'negative')
        self.assertIn('evaluat',button.text())

    def test_cancel_feedback_leaves_store_unchanged(self):
        with patch('nexus_ui.agent_workspace.QInputDialog.getItem',return_value=('Util',False)):
            self.page._edit_feedback(self.mid,self.seq,digest('synthetic response'),QPushButton('Feedback'))
        self.assertEqual(self.backend.store.list_chat_feedback(self.mid),[])

    def test_advice_never_selects_model(self):
        before=self.backend.chat_model()
        self.page._models_info=[{'name':'synthetic','loaded':True,'size_gb':2}]
        with patch('nexus_ui.agent_workspace.QMessageBox.information') as box, \
             patch.object(self.backend,'run_agent_chat_turn') as run:
            self.page._show_model_advice('quick')
            box.assert_called_once(); run.assert_not_called()
        self.assertEqual(self.backend.chat_model(),before)


if __name__ == '__main__': unittest.main()
