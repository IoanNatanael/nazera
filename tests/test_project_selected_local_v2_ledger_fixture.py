"""Actual V2 request/response plus isolated atomic SecurityControl accounting."""
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import project_selected_local_v2_ledger_fixture as ledger
import project_selected_local_context_response_v2 as response
import project_selected_local_context_request_v2 as request
import project_mission_execution as execution
from security_control import SecurityControl
import test_project_selected_local_context_response_v2 as prior


def canonical(obj):
    return json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')


class Owner(ledger.LedgerAuthority):
    def __init__(self,a):
        self.a=a
        self.spent=False
        self.n=0
        self.hook=None

    def approved_ledger(self):
        return self.a

    def observe_ledger(self):
        self.n+=1
        if self.hook:self.hook(self.n)
        return replace(self.a)

    def claim_ledger(self,a):
        if self.spent or a is not self.a:return False
        self.spent=True
        return True


class Tests(unittest.TestCase):
    @contextmanager
    def fixture(self,*,uncertain=False,verify=True):
        h=prior.Tests('test_exact_preparation_and_synthetic_response_and_pure_arithmetic')
        try:
            with h.fixture(verify=verify) as (resp,args,turn,o,factual,path,evidence,body):
                db=sqlite3.connect(':memory:')
                self.addCleanup(db.close)
                bound=ledger.initialize_fixture(db)
                p=resp.a
                r=p.receipt
                data={'version':ledger.VERSION,'mission_id':'c0'*16,'approval_id':'b0'*16,
                      'request_approval_id':p.request_approval.approval_id,'response_approval_id':p.approval_id,
                      'synthetic_receipt_id':r.receipt_id,'project':r.project_id,'conversation':r.conversation_id,
                      'revision':r.revision,'draft_sha256':r.draft_sha256,'request_sha256':r.request_sha256,
                      'prompt_sha256':r.prompt_sha256,'source_sha256':r.source_sha256,'response_sha256':r.response_sha256,
                      'fixture_declared_usage':[1,r.declared_prompt_tokens+r.declared_output_tokens],
                      'pure_witness':{'expression':'2+2','unit':'1','result':4.0},
                      'fixture_now':1000000,'limits':[2,1,32768,60],'simulate_uncertain':uncertain}
                binding=sha256(canonical(data)).hexdigest()
                a=ledger.LedgerApproval(ledger.VERSION,'b0'*16,p.expires_ns,resp,p,bound,'c0'*16,
                                        1000000,binding,True,True,False,uncertain)
                yield Owner(a),args,turn,o,factual,path,db,data
        finally:h.doCleanups()

    def invoke(self,a,args,**kw):
        return ledger.run_ledger(a,a.a,*args[2:],**kw)

    def test_actual_lifecycle_atomic_receipt_and_original_ready_unchanged(self):
        with self.fixture() as (a,args,turn,o,factual,path,db,data):
            before=(turn.snap(),o.state(),factual.read_bytes(),path.read_bytes())
            with patch.object(response,'validate_response',wraps=response.validate_response) as validate,                  patch.object(request,'prepare_request',wraps=request.prepare_request) as prepare,                  patch.object(SecurityControl,'reserve',autospec=True,side_effect=SecurityControl.reserve) as reserve,                  patch.object(SecurityControl,'dispatch',autospec=True,side_effect=SecurityControl.dispatch) as dispatch,                  patch.object(SecurityControl,'finalize',autospec=True,side_effect=SecurityControl.finalize) as finalize,                  patch.object(execution,'run_local_turn') as live,                  patch.object(turn.ae.tools,'execute') as tool:
                result=self.invoke(a,args)
                self.assertEqual(result.status,'SYNTHETIC_LEDGER_VERIFIED')
                self.assertEqual(result.arithmetic_result,4.0)
                self.assertEqual((result.synthetic_reserved_calls,result.synthetic_reserved_tokens),(1,32768))
                self.assertFalse(result.transport_started);self.assertFalse(result.operational_authority)
                self.assertFalse(result.billing_inference)
                self.assertEqual((validate.call_count,prepare.call_count,reserve.call_count,
                                  dispatch.call_count,finalize.call_count),(1,1,2,2,2))
                self.assertEqual(self.invoke(a,args),ledger.HOLD)
                self.assertEqual(reserve.call_count,2)
                live.assert_not_called();tool.assert_not_called()
            self.assertEqual((turn.snap(),o.state(),factual.read_bytes(),path.read_bytes()),before)
            self.assertEqual((turn.ro.calls,turn.x.calls),(0,0))
            rows=db.execute('SELECT action,state,calls,tokens,transport_started,observed_calls,observed_tokens FROM executions ORDER BY rowid').fetchall()
            self.assertEqual(rows,[('director','succeeded',1,32768,0,1,2042),('calculate','succeeded',0,0,0,0,0)])
            self.assertEqual(db.execute('SELECT revoked,routes,cloud_data FROM grants').fetchall(),[(1,'["local"]','[]')])
            stored=db.execute('SELECT binding_sha256,receipt_sha256,canonical FROM v2_fixture_receipt').fetchone()
            self.assertEqual(stored[:2],(result.binding_sha256,result.receipt_sha256))
            self.assertEqual(sha256(stored[2].encode()).hexdigest(),result.receipt_sha256)
            receipt=json.loads(stored[2])
            self.assertEqual(receipt['binding'],data)
            self.assertEqual(receipt['binding_sha256'],sha256(canonical(data)).hexdigest())
            self.assertTrue(receipt['synthetic_only']);self.assertFalse(receipt['transport_started'])
            self.assertEqual([x['state'] for x in receipt['executions']],['succeeded','succeeded'])
            self.assertFalse((turn.folder/'steps').exists())

    def test_uncertain_synthetic_accounting_keeps_reserve_and_no_calculate(self):
        with self.fixture(uncertain=True) as (a,args,turn,o,factual,path,db,data):
            result=self.invoke(a,args)
            self.assertEqual(result.status,'UNCERTAIN_SYNTHETIC_ACCOUNTING')
            self.assertIsNone(result.arithmetic_result)
            self.assertEqual((result.synthetic_reserved_calls,result.synthetic_reserved_tokens),(1,32768))
            self.assertEqual(db.execute('SELECT action,state,cleanup,calls,tokens,transport_started FROM executions').fetchall(),
                             [('director','uncertain',0,1,32768,0)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(self.invoke(a,args),ledger.HOLD)

    def test_stop_after_dispatch_proves_atomic_rollback_no_replay(self):
        with self.fixture() as (a,args,turn,o,factual,path,db,data):
            before=ledger._snapshot(a.a.ledger,False)
            real=SecurityControl.dispatch
            def stop(control,lease,req):
                result=real(control,lease,req)
                o.f.latch.set()
                return result
            with patch.object(SecurityControl,'dispatch',autospec=True,side_effect=stop) as dispatch:
                self.assertEqual(self.invoke(a,args),ledger.ROLLED_BACK)
                self.assertEqual(dispatch.call_count,1)
                self.assertEqual(self.invoke(a,args),ledger.HOLD)
                self.assertEqual(dispatch.call_count,1)
            self.assertEqual(ledger._snapshot(a.a.ledger,False),before)
            self.assertEqual(turn.ro.calls,0)

    def test_control_drift_in_transaction_rolls_back(self):
        with self.fixture() as (a,args,turn,o,factual,path,db,data):
            before=ledger._snapshot(a.a.ledger,False)
            def drift(n):
                if db.in_transaction:
                    db.execute('UPDATE control SET stopped=1')
            a.hook=drift
            self.assertEqual(self.invoke(a,args),ledger.ROLLED_BACK)
            self.assertEqual(ledger._snapshot(a.a.ledger,False),before)
            self.assertEqual(self.invoke(a,args),ledger.HOLD)

    def test_premature_commit_is_uncertain_not_false_rollback_or_replay(self):
        with self.fixture() as (a,args,turn,o,factual,path,db,data):
            def drift(n):
                if db.in_transaction and db.execute("SELECT COUNT(*) FROM executions WHERE state='started'").fetchone()==(1,):
                    db.commit()
            a.hook=drift
            self.assertEqual(self.invoke(a,args),ledger.UNCERTAIN)
            self.assertEqual(db.execute('SELECT action,state,transport_started FROM executions').fetchall(),
                             [('director','started',0)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM v2_fixture_receipt').fetchone(),(0,))
            self.assertEqual(self.invoke(a,args),ledger.HOLD)
            self.assertEqual(turn.ro.calls,0)

    def test_wrong_binding_and_no_arithmetic_approval_fail_before_ledger(self):
        with self.fixture() as (a,args,turn,o,factual,path,db,data):
            a.a=replace(a.a,expected_binding_sha256='0'*64)
            with patch.object(response,'validate_response') as validate:
                self.assertEqual(self.invoke(a,args),ledger.HOLD);validate.assert_not_called()
            self.assertTrue(ledger._empty(ledger._snapshot(a.a.ledger,False)))
        with self.fixture(verify=False) as (a,args,turn,o,factual,path,db,data):
            self.assertEqual(self.invoke(a,args),ledger.HOLD)
            self.assertTrue(ledger._empty(ledger._snapshot(a.a.ledger,False)))

    def test_receipt_mismatch_and_budget_failure_rollback(self):
        for kind in ('receipt','reserve'):
            with self.subTest(kind=kind),self.fixture() as (a,args,turn,o,factual,path,db,data):
                before=ledger._snapshot(a.a.ledger,False)
                if kind=='receipt':
                    with patch.object(ledger,'_receipt',return_value=('{}','0'*64)):
                        self.assertEqual(self.invoke(a,args),ledger.ROLLED_BACK)
                else:
                    from security_control import SecurityDenied
                    with patch.object(SecurityControl,'reserve',side_effect=SecurityDenied('budget_exhausted')):
                        self.assertEqual(self.invoke(a,args),ledger.ROLLED_BACK)
                self.assertEqual(ledger._snapshot(a.a.ledger,False),before)

    def test_file_backed_or_nonempty_ledger_refused(self):
        with tempfile.TemporaryDirectory() as name:
            db=sqlite3.connect(name+'/forbidden.sqlite')
            self.addCleanup(db.close)
            with self.assertRaises(Exception):ledger.initialize_fixture(db)
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE other(x)')
        with self.assertRaises(Exception):ledger.initialize_fixture(db)


if __name__=='__main__':
    unittest.main()
