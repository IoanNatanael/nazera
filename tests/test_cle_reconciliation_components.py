"""Detached SQL/component checks; not full Core or SecurityControl qualification."""
from contextlib import closing
import sqlite3
import threading
import time
import unittest
from unittest.mock import patch
import test_cle_host_components as f
import cle_budget as b
import learning_host as host
from security_control import SecurityDenied

class ReconciliationComponents(unittest.TestCase):
    setUp=f.ComponentTests.setUp
    tx=f.ComponentTests.tx
    activate=f.ComponentTests.activate
    grant=f.ComponentTests.grant
    req=f.ComponentTests.req
    def operation(self,db):
        self.activate(db);self.grant(db,f.OWNER,'shadow')
        ident=b.operation(db,f.OWNER,'observe',f.BIND,b.vector(actions=1,milliseconds=1000),self.now)
        b.bind_request(db,f.E,ident)
        db.execute("UPDATE cle_operation SET state='ADMITTED' WHERE id=?",(ident,))
        return ident
    def test_receipt_recovery_no_second_charge(self):
        with self.tx() as db:
            ident=self.operation(db)
            result={'operation':ident,'request_id':f.E,'mode':'OFF','imported':2}
            b.commit_request(db,ident,result)
        with self.tx() as db:
            b.recover(db)
            self.assertEqual(b.request_record(db,f.E,'observe',f.BIND),result)
            self.assertEqual(b.usage(db)['charged']['learning']['actions'],1)
    def test_receipt_conflicting_request_and_corrupt_result_denied(self):
        with self.tx() as db:
            ident=self.operation(db);b.commit_request(db,ident,{'operation':ident,'request_id':f.E})
            with self.assertRaises(SecurityDenied):b.request_record(db,f.E,'backup',f.BIND)
            with self.assertRaises(SecurityDenied):b.request_record(db,f.E,'observe','9'*64)
            db.execute("UPDATE cle_request SET result_json='{}'")
            with self.assertRaises(SecurityDenied):b.request_record(db,f.E,'observe',f.BIND)
    def test_uncertain_never_replayed_after_restart(self):
        with self.tx() as db:self.operation(db)
        with self.tx() as db:
            b.recover(db)
            with self.assertRaisesRegex(SecurityDenied,'uncertain'):b.request_record(db,f.E,'observe',f.BIND)
            self.assertTrue(b.unresolved(db))
            self.assertEqual(b.usage(db)['charged']['learning']['actions'],1)
    def test_cancelled_receipt_is_not_replayed_or_refunded(self):
        with self.tx() as db:
            ident=self.operation(db);db.execute("UPDATE cle_operation SET state='CANCELLED' WHERE id=?",(ident,))
        with self.tx() as db:
            with self.assertRaisesRegex(SecurityDenied,'cancelled'):b.request_record(db,f.E,'observe',f.BIND)
            self.assertFalse(b.unresolved(db));self.assertEqual(b.usage(db)['charged']['learning']['actions'],1)
    def test_execution_deadline_rebased_at_dispatch_not_double_charged(self):
        with self.tx() as db:
            self.activate(db);self.grant(db)
            b.reserve_execution(db,f.CALC,self.req(seconds=1),self.now)
            b.check_execution(db,f.CALC,self.req(seconds=1),self.now+2)
            b.check_running_execution(db,f.CALC,f.M,self.now+2.9)
            with self.assertRaises(SecurityDenied):b.check_running_execution(db,f.CALC,f.M,self.now+3)
            self.assertEqual(b.usage(db)['charged']['execution']['milliseconds'],1000)
    def test_revocation_tombstone_survives_reopen_without_learning_db(self):
        with self.tx() as db:
            self.activate(db);self.grant(db)
            db.execute('INSERT INTO cle_observation(handle,proof,mission,scope,request,claim,material) VALUES(?,?,?,?,?,?,?)',('obs-ref:'+f.BIND,f.BIND,f.M,'{}','{}','{}','{}'))
            b.revoke(db,f.M)
        with self.tx() as db:
            b.recover(db)
            self.assertEqual(db.execute('SELECT revoked,propagation_pending FROM cle_observation').fetchone(),(1,1))
            self.assertEqual(b.usage(db)['charged']['learning']['checks'],0)
        self.assertFalse((self.root/'learning').exists())
    def test_status_ignores_stale_operation_updates(self):
        with patch.object(host,'_STATUS',{'last_operation':'current','last_result':{'operation':'current','state':'ADMITTED'}}):
            host._status_for('prior',last_result={'operation':'prior','state':'COMMITTED'})
            self.assertEqual(host.status()['last_result']['operation'],'current')
            host._status_for('current',last_result={'operation':'current','state':'CANCELLED'})
            self.assertEqual(host.status()['last_result']['state'],'CANCELLED')
    def test_gate_contention_deadline_no_entry(self):
        gate=threading.RLock();ready=threading.Event();release=threading.Event()
        def holder():
            with gate:ready.set();release.wait(2)
        thread=threading.Thread(target=holder);thread.start()
        try:
            self.assertTrue(ready.wait(1))
            with self.assertRaises(SecurityDenied):
                with host._bounded_gate(gate,time.monotonic()+.03):self.fail('late admission')
        finally:release.set();thread.join(2)
        self.assertFalse(thread.is_alive())
