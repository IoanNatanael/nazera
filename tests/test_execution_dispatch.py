"""End-to-end host admission tests with temporary data and synthetic effects."""
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import autonomous_engine as ae
import autonomous_tools as at
from security_control import SecurityControl, SecurityDenied
from storage_fixtures import isolated_storage

class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.root=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(isolated_storage(self.root))

    def pending(self):
        mid=ae.create('synthetic',mode='demo')['id']
        ae.claim(mid)
        m=ae.begin_decision(mid)
        a=ae.validate(m,{'kind':'calculate','reason':'synthetic','args':{'expression':'2+2','unit':'1'},'evidence':[]})
        m=ae.begin_action(mid,a,{})
        root=ae.workspace(mid)
        folder=root/'steps'/m['inflight']['id']
        folder.mkdir(parents=True)
        return m,a,root,folder

    def test_adapter_rejects_modified_arguments_and_replay(self):
        m,a,root,folder=self.pending()
        altered={**a,'args':{'expression':'9+9','unit':'1'}}
        with patch.object(at,'arithmetic',wraps=at.arithmetic) as effect:
            with self.assertRaises(SecurityDenied):
                at.execute(m,altered,root,folder)
            effect.assert_not_called()
            result=at.execute(m,a,root,folder)
            self.assertEqual(effect.call_count,1)
            with self.assertRaises(SecurityDenied):
                at.execute(m,a,root,folder)
            self.assertEqual(effect.call_count,1)
        ident=m['inflight']['id']
        sec=ae.get(m['id'])['inflight']['security_execution']
        with patch.object(ae,'save',side_effect=sqlite3.OperationalError('synthetic interruption')):
            with self.assertRaises(sqlite3.OperationalError):
                ae.finish_action(m['id'],ident,result)
        ledger=SecurityControl(ae.storage_paths.workspace_data()/'studio.sqlite')
        self.assertEqual(ledger.state(sec),'started')
        ae.finish_action(m['id'],ident,result)
        self.assertEqual(ledger.state(sec),'succeeded')
        self.assertEqual(len(ae.get(m['id'])['evidence']),1)

    def test_direct_model_without_checkpoint_denied(self):
        m=ae.create('synthetic')
        with patch.object(at,'urlopen') as effect:
            with self.assertRaises(SecurityDenied):
                at.invoke(m,'local','arbitrary',True)
            effect.assert_not_called()

    def test_missing_lease_cannot_finalize_success(self):
        m,a,root,folder=self.pending()
        with self.assertRaises(SecurityDenied):
            ae.finish_action(m['id'],m['inflight']['id'],{'summary':'forged','files':[],'usage':{},'review':None})
        self.assertEqual(ae.get(m['id'])['evidence'],[])

    def test_revocation_prevents_real_adapter_dispatch(self):
        m,a,root,folder=self.pending()
        ledger=SecurityControl(ae.storage_paths.workspace_data()/'studio.sqlite')
        ledger.revoke_mission(m['id'])
        with patch.object(at,'arithmetic') as effect:
            with self.assertRaises(SecurityDenied):
                at.execute(m,a,root,folder)
            effect.assert_not_called()
