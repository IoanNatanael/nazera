"""Local synthetic UI regression checks; no network or mission execution."""
import importlib.util
import os
import unittest
from nexus_ui.feed_layout import scroll_delta, history_identity, visible_history
from nexus_ui.report_diagnostic import report_question, describe_reports

class PresentationTests(unittest.TestCase):
    def test_detent_is_fixed(self):
        self.assertEqual(scroll_delta(120),44)
        self.assertEqual(scroll_delta(-120),-44)
        self.assertEqual(scroll_delta(0,17),17)
        self.assertEqual(scroll_delta(60),22)
    def test_cutoff_keeps_live_and_new(self):
        self.assertFalse(visible_history({'key':'event:1','ts':1}, 2, {}))
        self.assertTrue(visible_history({'key':'event:2','ts':3}, 2, {}))
        self.assertTrue(visible_history({'key':'mission:M-1','ts':1,'pinned':True}, 2, {}))
        self.assertTrue(visible_history({'key':'report:R','ts':1}, 2, {}))
    def test_selective_hide_does_not_hide_other_or_future(self):
        a={'key':'event:1','ts':1,'mid':'M-1'}
        h={history_identity(a):2}
        self.assertFalse(visible_history(a,0,h))
        self.assertTrue(visible_history(dict(a,key='event:2'),0,h))
        self.assertTrue(visible_history(dict(a,ts=3),0,h))
    def test_conversation_identity_survives_reload(self):
        a={'key':'brain:2','role_kind':'operator','message':'Salut','mid':'','ts':1}
        self.assertEqual(history_identity(a),history_identity(dict(a,key='brain:99')))
    def test_report_command_gets_local_diagnosis(self):
        self.assertTrue(report_question('Trimite către Coordonator cele patru rapoarte amânate, individual.'))
        self.assertTrue(report_question('De ce nu ai trimis rapoartele?'))
        self.assertFalse(report_question('Spune-i coordonatorului să verifice raportul.'))
        self.assertFalse(report_question('Scrie un raport despre UI.'))
    def test_report_versions_and_unconfirmed(self):
        missions=[{'id':'M-1','state':'RESULT_READY','updated':20,'report_held':True}, {'id':'M-2','state':'RESULT_READY','updated':21}]
        reports=[{'ok':True,'report_id':'R','phase':'MESSAGE_OBSERVED','mission_ids':['M-1'],'result_versions':{'M-1':20},'deferred_reason':'timeout','next_action':'Verifică conversația.'}]
        text=describe_reports(missions,reports)
        for expected in ['2 rezultate','M-1','M-2','timeout','MESSAGE_OBSERVED','Verifică conversația','Livrare neconfirmată','Nu am retransmis']:
            self.assertIn(expected,text)
    def test_stale_report_is_not_receipt(self):
        text=describe_reports([{'id':'M-1','state':'RESULT_READY','updated':20}], [{'ok':True,'report_id':'R','phase':'RESPONSE_CONFIRMED','mission_ids':['M-1'],'result_versions':{'M-1':19}}])
        self.assertIn('versiunea curentă nu este confirmată',text)
    def test_empty(self):
        self.assertIn('Nu există',describe_reports([],[]))

@unittest.skipUnless(importlib.util.find_spec('PySide6') is not None, 'PySide6 unavailable')
class QtChecks(unittest.TestCase):
    def test_wheel_and_compact_card(self):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication,QListWidgetItem
        from PySide6.QtCore import QPointF,QPoint,QSize,Qt
        from PySide6.QtGui import QWheelEvent
        from nexus_ui.brain_stream import BrainFeed,BrainMessageCard
        app=QApplication.instance() or QApplication([])
        feed=BrainFeed(); feed.resize(900,300)
        from PySide6.QtWidgets import QAbstractItemView
        feed.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        for _ in range(20):
            it=QListWidgetItem('test');it.setSizeHint(QSize(500,90));feed.addItem(it)
        feed.show();app.processEvents()
        bar=feed.verticalScrollBar();bar.setValue(100)
        ev=QWheelEvent(QPointF(5,5),QPointF(5,5),QPoint(),QPoint(0,-120),Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier,Qt.ScrollPhase.NoScrollPhase,False)
        feed.wheelEvent(ev)
        self.assertEqual(bar.value(),144)
        card=BrainMessageCard({'key':'test','badge':'NEXUS','headline':'Test','message':'Text ' * 200}, [('inspect','Detalii')])
        self.assertLess(card.fit_width(900).height(),180)
        feed.close()

if __name__ == '__main__': unittest.main()
