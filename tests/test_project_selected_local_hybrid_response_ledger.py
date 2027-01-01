"""V3 hybrid actual NOT_SENT bytes -> independent synthetic response and SQLite receipt."""
from contextlib import contextmanager
from dataclasses import fields,replace
import hashlib
import json
import sqlite3
import unittest
from unittest.mock import patch

import project_mission_execution as execution
import project_selected_local_context_request_v2 as request
import project_selected_local_context_response_v2 as response
import project_selected_local_v2_ledger_fixture as ledger
import memory_proof_store_fixture as proofs
from factual_store_fixture import put
from security_control import SecurityControl
import security_state as host
import test_project_selected_local_hybrid_request as prior
import test_project_selected_local_context_response_v2 as response_prior
import test_project_selected_local_v2_ledger_fixture as ledger_prior


def sha(raw):return hashlib.sha256(raw).hexdigest()


def canonical(obj):return json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')


class Tests(unittest.TestCase):
    @contextmanager
    def fixture(self,*,uncertain=False,verify=True,raw=None):
        h=prior.Tests('test_exact_v3_bytes_with_real_ranked_analogies_and_reused_proof_no_transport')
        try:
            with h.fixture() as (owner,args,turn,o,factual,path,evidence,records,source,body):
                p=owner.a;sel=args[2]
                raw=response_prior.envelope() if raw is None else raw
                source_data=json.loads(source)
                projection_sha=sha(canonical({'factual_memory':source_data['context']['factual_memory'],
                                              'proof_advisory':source_data['proof_advisory']}))
                r=response.HybridSyntheticReceipt('f0'*16,p.expected_request_sha256,p.expected_prompt_sha256,
                    p.context_approval.expected_packet_sha256,sel.project_id,sel.conversation_id,sel.revision,
                    sel.draft_sha256,raw,sha(raw),2000,42,query_sha256=sha(args[3].encode('utf-8')),
                    memory_prompt_sha256=p.context_approval.context_approval.expected_prompt_sha256,
                    proof_packet_sha256=sha(source),selection_projection_sha256=projection_sha)
                a=response.HybridResponseApproval('project_selected_local_context_response_v3_hybrid','e0'*16,
                    p.expires_ns,owner,p,r,'director','local','LOCAL',True,True,False,verify)
                resp=response_prior.Owner(a)
                db=sqlite3.connect(':memory:');self.addCleanup(db.close)
                bound=ledger.initialize_hybrid_fixture(db)
                # Independently calculated exact V3 receipt binding, not the implementation helper.
                data={'version':'project_selected_local_v3_hybrid_ledger_fixture_v1',
                      'mission_id':'c0'*16,'approval_id':'b0'*16,'request_approval_id':p.approval_id,
                      'response_approval_id':a.approval_id,'synthetic_receipt_id':r.receipt_id,
                      'project':sel.project_id,'conversation':sel.conversation_id,'revision':sel.revision,
                      'draft_sha256':sel.draft_sha256,'request_sha256':sha(body),'prompt_sha256':p.expected_prompt_sha256,
                      'source_sha256':sha(source),'response_sha256':sha(raw),'fixture_declared_usage':[1,2042],
                      'pure_witness':{'expression':'2+2','unit':'1','result':4.0},
                      'fixture_now':1000000,'limits':[2,1,32768,60],'simulate_uncertain':uncertain,
                      'query_sha256':sha(args[3].encode('utf-8')),'memory_prompt_sha256':r.memory_prompt_sha256,
                      'proof_packet_sha256':sha(source),'selection_projection_sha256':projection_sha,'request_version':'project_selected_local_context_request_v3_hybrid',
                      'response_version':'project_selected_local_context_response_v3_hybrid'}
                l=ledger.HybridLedgerApproval('project_selected_local_v3_hybrid_ledger_fixture_v1','b0'*16,
                    p.expires_ns,resp,a,bound,'c0'*16,1000000,sha(canonical(data)),True,True,False,uncertain)
                yield ledger_prior.Owner(l),resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data
        finally:h.doCleanups()

    def invoke(self,a,args):return ledger.run_hybrid_ledger(a,a.a,*args[2:])

    def test_actual_full_hybrid_request_response_atomic_accounting(self):
        with self.fixture() as (a,resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data):
            before=(turn.snap(),o.state(),factual.read_bytes(),path.read_bytes())
            prepared=[]
            real=request.prepare_hybrid_request
            def capture(*args,**kw):
                obj=real(*args,**kw);prepared.append(obj);return obj
            with patch.object(request,'prepare_hybrid_request',side_effect=capture) as prepare, \
                 patch.object(response,'validate_hybrid_response',wraps=response.validate_hybrid_response) as validate, \
                 patch.object(SecurityControl,'reserve',autospec=True,side_effect=SecurityControl.reserve) as reserve, \
                 patch.object(SecurityControl,'dispatch',autospec=True,side_effect=SecurityControl.dispatch) as dispatch, \
                 patch.object(SecurityControl,'finalize',autospec=True,side_effect=SecurityControl.finalize) as finalize, \
                 patch.object(execution,'run_local_turn') as run,patch.object(turn.ae.tools,'invoke') as model, \
                 patch.object(turn.ae.tools,'execute') as tool, \
                 patch.object(turn.ae.tools,'arithmetic',wraps=turn.ae.tools.arithmetic) as pure:
                result=self.invoke(a,args)
                self.assertIs(type(result),ledger.HybridSyntheticLedgerResult)
                self.assertEqual((result.version,result.status,result.arithmetic_result),
                                 (ledger.VERSION_HYBRID,'SYNTHETIC_LEDGER_VERIFIED',4.0))
                self.assertEqual((result.synthetic_reserved_calls,result.synthetic_reserved_tokens),(1,32768))
                self.assertFalse(any((result.transport_started,result.operational_authority,result.billing_inference)))
                self.assertEqual(result.actual_token_count,'UNKNOWN');self.assertTrue(result.synthetic_only)
                self.assertEqual(result.runtime_requirements,request.RUNTIME_REQUIREMENTS_HYBRID)
                self.assertEqual((prepare.call_count,validate.call_count,reserve.call_count,dispatch.call_count,finalize.call_count),
                                 (1,1,2,2,2));pure.assert_called_once_with('2+2')
                self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD)
                self.assertEqual(reserve.call_count,2);run.assert_not_called();model.assert_not_called();tool.assert_not_called()
            self.assertIs(type(prepared[0]),request.PreparedHybridContextRequest)
            self.assertEqual(prepared[0].request_body,body)
            actual=json.loads(json.loads(body)['messages'][0]['content'][len(prior.FRAME):])
            self.assertEqual(actual['context']['factual_memory']['accepted']['records'][-1]['value'],records[1].value)
            self.assertEqual(actual['context']['factual_memory']['accepted']['records'][0]['value'],records[2].value)
            self.assertEqual(actual['proof_advisory']['state'],'REUSE_FACT')
            self.assertEqual((turn.snap(),o.state(),factual.read_bytes(),path.read_bytes()),before)
            self.assertEqual((turn.ro.calls,turn.x.calls),(0,0));self.assertFalse((turn.folder/'steps').exists())
            with host.read_transaction(turn.f.path,fixture=turn.f.pin) as realdb:
                self.assertEqual(realdb.execute('SELECT COUNT(*) FROM grants').fetchone(),(0,))
                self.assertEqual(realdb.execute('SELECT COUNT(*) FROM executions').fetchone(),(0,))
            rows=db.execute('SELECT action,state,calls,tokens,transport_started,observed_calls,observed_tokens FROM executions ORDER BY rowid').fetchall()
            self.assertEqual(rows,[('director','succeeded',1,32768,0,1,2042),('calculate','succeeded',0,0,0,0,0)])
            self.assertEqual(db.execute('SELECT revoked,routes,cloud_data FROM grants').fetchall(),[(1,'["local"]','[]')])
            self.assertEqual(db.execute("SELECT name FROM sqlite_schema WHERE name='v2_fixture_receipt'").fetchall(),[])
            binding,digest,raw=db.execute('SELECT binding_sha256,receipt_sha256,canonical FROM v3_hybrid_fixture_receipt').fetchone()
            self.assertEqual((binding,digest),(result.binding_sha256,result.receipt_sha256));self.assertEqual(sha(raw.encode()),digest)
            stored=json.loads(raw);self.assertEqual(stored['binding'],data);self.assertEqual(binding,sha(canonical(data)))
            self.assertTrue(stored['synthetic_only']);self.assertFalse(stored['transport_started'])
            self.assertEqual([x['state'] for x in stored['executions']],['succeeded','succeeded'])
            for private in (records[1].value,records[2].value,'factual_memory','proof_advisory'):
                self.assertNotIn(private,raw);self.assertNotIn(private,repr(result))

    def test_hybrid_response_alone_has_no_accounting_or_action(self):
        with self.fixture(verify=False) as (a,resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data):
            before=ledger._snapshot(a.a.ledger,False,hybrid=True)
            with patch.object(turn.ae.tools,'arithmetic') as pure:
                result=response.validate_hybrid_response(resp,resp.a,*args[2:])
                self.assertIs(type(result),response.ValidatedHybridResponse)
                self.assertEqual(result.status,'SYNTHETIC_RESPONSE_VALIDATED_NOT_SENT')
                self.assertEqual((result.query_sha256,result.memory_prompt_sha256,result.proof_packet_sha256,result.selection_projection_sha256),
                                 (data['query_sha256'],data['memory_prompt_sha256'],data['proof_packet_sha256'],data['selection_projection_sha256']))
                self.assertIsNone(result.arithmetic_result);self.assertEqual(result.arithmetic_verification,'NOT_REQUESTED')
                pure.assert_not_called()
            self.assertFalse(a.spent);self.assertEqual(ledger._snapshot(a.a.ledger,False,hybrid=True),before)
            self.assertEqual(response.validate_hybrid_response(resp,resp.a,*args[2:]),response.HOLD)

    def test_wrong_version_receipt_and_scope_denied_without_acquisition(self):
        with self.fixture() as (a,resp,owner,args,turn,o,*_):
            old=resp.a
            with patch.object(request,'prepare_hybrid_request') as prepare,patch.object(SecurityControl,'reserve') as reserve:
                self.assertEqual(response.validate_response(resp,old,*args[2:]),response.HOLD)
                self.assertEqual(ledger.run_ledger(a,a.a,*args[2:]),ledger.HOLD)
                for field,value in (('query_sha256','0'*64),('memory_prompt_sha256','0'*64),('proof_packet_sha256','0'*64),
                                    ('request_sha256','0'*64),('response_sha256','0'*64),('project_id',o.q),
                                    ('conversation_id',o.d),('declared_prompt_tokens',4801),('declared_output_tokens',3001),
                                    ('origin','MODEL_RECEIVED'),('transport_started',True)):
                    resp.a=replace(old,receipt=replace(old.receipt,**{field:value}))
                    self.assertEqual(response.validate_hybrid_response(resp,resp.a,*args[2:]),response.HOLD)
                wrong={f.name:getattr(old.receipt,f.name) for f in fields(response.SyntheticReceipt)}
                resp.a=replace(old,receipt=response.SyntheticReceipt(**wrong))
                self.assertEqual(response.validate_hybrid_response(resp,resp.a,*args[2:]),response.HOLD)
                resp.a=old
                bad=list(args);bad[2]=replace(args[2],conversation_id=o.d)
                self.assertEqual(self.invoke(a,bad),ledger.HYBRID_HOLD)
                bad=list(args);bad[3]='other query'
                self.assertEqual(self.invoke(a,bad),ledger.HYBRID_HOLD)
                prepare.assert_not_called();reserve.assert_not_called()
            self.assertFalse(resp.spent);self.assertFalse(a.spent);self.assertFalse(owner.spent)
            self.assertEqual(turn.ro.calls,0)

    def test_strict_duplicate_keys_and_nonfixed_action_are_not_prepared(self):
        with self.fixture() as (a,resp,owner,args,turn,*_):
            old=resp.a
            for raw in (b'{"model":"fixture-inert","model":"fixture-inert"}',
                        response_prior.envelope(message={'role':'assistant','content':'{"kind":"calculate","kind":"calculate"}'}),
                        response_prior.envelope(action={'kind':'calculate','reason':'Synthetic bounded arithmetic',
                                                       'args':{'expression':'2+3','unit':'1'},'evidence':[]}),
                        response_prior.envelope(eval_count=True),response_prior.envelope(model='other')):
                resp.a=replace(old,receipt=replace(old.receipt,raw=raw,response_sha256=sha(raw)))
                resp.spent=False
                with patch.object(request,'prepare_hybrid_request') as prepare,patch.object(turn.ae.tools,'arithmetic') as pure:
                    self.assertEqual(response.validate_hybrid_response(resp,resp.a,*args[2:]),response.HOLD)
                    prepare.assert_not_called();pure.assert_not_called()
            self.assertEqual(turn.ro.calls,0)

    def test_uncertain_synthetic_director_has_no_calculate_or_replay(self):
        with self.fixture(uncertain=True) as (a,resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data):
            result=self.invoke(a,args)
            self.assertEqual(result.status,'UNCERTAIN_SYNTHETIC_ACCOUNTING');self.assertIsNone(result.arithmetic_result)
            self.assertEqual((result.synthetic_reserved_calls,result.synthetic_reserved_tokens),(1,32768))
            self.assertEqual(db.execute('SELECT action,state,cleanup,calls,tokens,transport_started FROM executions').fetchall(),
                             [('director','uncertain',0,1,32768,0)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD)

    def test_stop_after_dispatch_proves_atomic_rollback_and_no_replay(self):
        with self.fixture() as (a,resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data):
            before=ledger._snapshot(a.a.ledger,False,hybrid=True);real=SecurityControl.dispatch
            def stop(control,lease,req):
                result=real(control,lease,req);o.f.latch.set();return result
            with patch.object(SecurityControl,'dispatch',autospec=True,side_effect=stop) as dispatch:
                self.assertEqual(self.invoke(a,args),ledger.HYBRID_ROLLED_BACK)
                self.assertEqual(dispatch.call_count,1)
                self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD)
                self.assertEqual(dispatch.call_count,1)
            self.assertEqual(ledger._snapshot(a.a.ledger,False,hybrid=True),before)
            self.assertEqual(turn.ro.calls,0)

    def test_premature_commit_is_uncertain_not_false_rollback(self):
        with self.fixture() as (a,resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data):
            def drift(n):
                if db.in_transaction and db.execute("SELECT COUNT(*) FROM executions WHERE state='started'").fetchone()==(1,):db.commit()
            a.hook=drift
            self.assertEqual(self.invoke(a,args),ledger.HYBRID_UNCERTAIN)
            self.assertEqual(db.execute('SELECT action,state,transport_started FROM executions').fetchall(),[('director','started',0)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM v3_hybrid_fixture_receipt').fetchone(),(0,))
            self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD)

    def test_stale_source_or_proof_before_accounting_refuses(self):
        for kind in ('factual','proof'):
            with self.subTest(kind=kind),self.fixture() as (a,resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data):
                before=ledger._snapshot(a.a.ledger,False,hybrid=True)
                def drift(n):
                    if n!=3:return
                    if kind=='factual':
                        c=owner.a.context_approval.context_approval.connection;c.execute('PRAGMA query_only=0')
                        changed=replace(records[1],revision=2,value='mașină albastră')
                        put(c,changed,scope=changed.scope,enabled=True,stop=False);c.execute('PRAGMA query_only=1')
                    else:
                        c=owner.a.context_approval.connection;c.execute('PRAGMA query_only=0')
                        changed=replace(evidence[0],event_id='evidence-3',source='fixture-observation-3',
                                        checked=prior.proof_prior.NOW-1,result='CONTRADICTED')
                        c.execute('INSERT INTO proof_events VALUES (?,?,?,?,?,?)',
                                  (changed.event_id,changed.account,changed.project,changed.proposition,changed.source,proofs._encode(changed)))
                        c.commit();c.execute('PRAGMA query_only=1')
                resp.hook=drift
                with patch.object(SecurityControl,'reserve') as reserve:
                    self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD);reserve.assert_not_called()
                self.assertEqual(ledger._snapshot(a.a.ledger,False,hybrid=True),before)

    def test_proof_drift_between_validated_response_and_ledger_baseline_is_denied(self):
        with self.fixture() as (a,resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data):
            before=ledger._snapshot(a.a.ledger,False,hybrid=True)
            real=response.validate_hybrid_response
            def change(*args,**kw):
                result=real(*args,**kw)
                self.assertIs(type(result),response.ValidatedHybridResponse)
                c=owner.a.context_approval.connection;c.execute('PRAGMA query_only=0')
                changed=replace(evidence[0],event_id='evidence-3',source='fixture-observation-3',
                                checked=prior.proof_prior.NOW-1,result='CONTRADICTED')
                c.execute('INSERT INTO proof_events VALUES (?,?,?,?,?,?)',
                          (changed.event_id,changed.account,changed.project,changed.proposition,changed.source,proofs._encode(changed)))
                c.commit();c.execute('PRAGMA query_only=1')
                return result
            with patch.object(response,'validate_hybrid_response',side_effect=change),patch.object(SecurityControl,'reserve') as reserve:
                self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD);reserve.assert_not_called()
            self.assertEqual(ledger._snapshot(a.a.ledger,False,hybrid=True),before)
            self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD)

    def test_wrong_projection_pin_refuses_after_actual_request_before_arithmetic(self):
        with self.fixture() as (a,resp,owner,args,turn,*_):
            resp.a=replace(resp.a,receipt=replace(resp.a.receipt,selection_projection_sha256='0'*64))
            with patch.object(request,'prepare_hybrid_request',wraps=request.prepare_hybrid_request) as prepare,                  patch.object(turn.ae.tools,'arithmetic') as pure:
                self.assertEqual(response.validate_hybrid_response(resp,resp.a,*args[2:]),response.HOLD)
                prepare.assert_called_once();pure.assert_not_called()

    def test_stop_or_missing_pure_consent_prevents_any_synthetic_reserve(self):
        for stopped in (False,True):
            with self.subTest(stopped=stopped),self.fixture(verify=stopped) as (a,resp,owner,args,turn,o,*_):
                before=ledger._snapshot(a.a.ledger,False,hybrid=True)
                if stopped:o.f.latch.set()
                with patch.object(response,'validate_hybrid_response') as validate,patch.object(SecurityControl,'reserve') as reserve:
                    self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD)
                    validate.assert_not_called();reserve.assert_not_called()
                self.assertFalse(a.spent);self.assertFalse(resp.spent);self.assertFalse(owner.spent)
                self.assertEqual(ledger._snapshot(a.a.ledger,False,hybrid=True),before)

    def test_dedicated_v3_store_and_v2_store_never_cross_accept(self):
        with self.fixture() as (a,resp,owner,args,turn,o,factual,path,evidence,records,source,body,db,data):
            old=sqlite3.connect(':memory:');self.addCleanup(old.close)
            oldbound=ledger.initialize_fixture(old)
            with self.assertRaises(ValueError):ledger._snapshot(a.a.ledger,False)
            with self.assertRaises(ValueError):ledger._snapshot(oldbound,False,hybrid=True)
            with self.assertRaises(ValueError):ledger.initialize_hybrid_fixture(old)
            with self.assertRaises(ValueError):ledger.initialize_fixture(db)
            a.a=replace(a.a,ledger=oldbound)
            self.assertEqual(self.invoke(a,args),ledger.HYBRID_HOLD)
            self.assertFalse(a.spent);self.assertFalse(resp.spent);self.assertFalse(owner.spent)
            self.assertTrue(ledger._empty(ledger._snapshot(oldbound,False)))


if __name__=='__main__':unittest.main()
