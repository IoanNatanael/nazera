"""Actual NOT_SENT prepared request and independently issued synthetic bytes."""
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import project_mission_execution as execution
import project_mission_local_turn_schema as v1
import project_selected_local_context_request_v2 as request
import project_selected_local_context_response_v2 as response
import security_state as host
import test_project_selected_local_context_request_v2 as prior


def sha(raw):
    return sha256(raw).hexdigest()


def envelope(action=None,**change):
    obj={'model':'fixture-inert','done':True,'done_reason':'stop',
         'message':{'role':'assistant','content':json.dumps(v1.RAW_ACTION if action is None else action)},
         'prompt_eval_count':2000,'eval_count':42}
    obj.update(change)
    return json.dumps(obj).encode('utf-8')


class Owner(response.ResponseAuthority):
    def __init__(self,a):
        self.a=a
        self.spent=False
        self.n=0
        self.hook=None

    def approved_response(self):
        return self.a

    def observe_response(self):
        self.n+=1
        if self.hook:self.hook(self.n)
        return replace(self.a)

    def claim_response(self,a):
        if self.spent or a is not self.a:return False
        self.spent=True
        return True


class Tests(unittest.TestCase):
    @contextmanager
    def fixture(self,*,raw=None,verify=True):
        h=prior.Tests('test_exact_prepared_body_contains_actual_memory_and_proof_and_no_transport')
        try:
            with h.fixture() as (owner,args,turn,o,factual,path,evidence,wire,body):
                p=owner.a
                raw=envelope() if raw is None else raw
                sel=args[2]
                receipt=response.SyntheticReceipt('f0'*16,p.expected_request_sha256,p.expected_prompt_sha256,
                          p.context_approval.expected_packet_sha256,sel.project_id,sel.conversation_id,
                          sel.revision,sel.draft_sha256,raw,sha(raw),2000,42)
                a=response.ResponseApproval(response.VERSION,'e0'*16,p.expires_ns,owner,p,receipt,
                                            'director','local','LOCAL',True,True,False,verify)
                yield Owner(a),args,turn,o,factual,path,evidence,body
        finally:h.doCleanups()

    def invoke(self,owner,args,**kw):
        return response.validate_response(owner,owner.a,*args[2:],**kw)

    def test_exact_preparation_and_synthetic_response_and_pure_arithmetic(self):
        with self.fixture() as (a,args,turn,o,factual,path,evidence,body):
            before=(turn.snap(),o.state(),factual.read_bytes(),path.read_bytes())
            with patch.object(request,'prepare_request',wraps=request.prepare_request) as prepare, \
                 patch.object(execution,'run_local_turn') as run, \
                 patch.object(turn.ae.tools,'invoke') as model, \
                 patch.object(turn.ae.tools,'execute') as tool, \
                 patch.object(turn.ae.tools,'arithmetic',wraps=turn.ae.tools.arithmetic) as pure:
                result=self.invoke(a,args)
                self.assertIs(type(result),response.ValidatedResponse)
                self.assertEqual(result.status,'SYNTHETIC_RESPONSE_VALIDATED_NOT_SENT')
                self.assertEqual(result.request_sha256,sha(body))
                self.assertEqual(result.response_sha256,sha(a.a.receipt.raw))
                self.assertEqual(result.source_sha256,a.a.receipt.source_sha256)
                self.assertEqual(result.response_origin,response.ORIGIN)
                self.assertEqual((result.suggestion.kind,result.suggestion.expression,result.suggestion.unit),
                                 ('calculate','2+2','1'))
                self.assertEqual(result.arithmetic_result,4.0)
                self.assertEqual(result.arithmetic_verification,'PURE_ARITHMETIC_ONLY_NO_ACTION')
                self.assertEqual((result.fixture_prompt_tokens,result.fixture_output_tokens),(2000,42))
                self.assertEqual(result.actual_token_count,'UNKNOWN')
                self.assertFalse(result.operational_authority);self.assertFalse(result.transport_started)
                self.assertFalse(result.billing_inference)
                self.assertEqual(result.runtime_admission,'NOT_AUTHORIZED_NEW_PROTECTED_POLICY_REQUIRED')
                self.assertEqual(prepare.call_count,1)
                pure.assert_called_once_with('2+2')
                run.assert_not_called();model.assert_not_called();tool.assert_not_called()
                self.assertEqual(self.invoke(a,args),response.HOLD)
                self.assertEqual(prepare.call_count,1)
                self.assertEqual(pure.call_count,1)
            self.assertEqual((turn.snap(),o.state(),factual.read_bytes(),path.read_bytes()),before)
            self.assertEqual((turn.ro.calls,turn.x.calls),(0,0))
            with host.read_transaction(turn.f.path,fixture=turn.f.pin) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM grants').fetchone(),(0,))
                self.assertEqual(db.execute('SELECT COUNT(*) FROM executions').fetchone(),(0,))
            self.assertFalse((turn.folder/'steps').exists())

    def test_optional_pure_verification_is_separate_never_tool_action(self):
        with self.fixture(verify=False) as (a,args,turn,*_):
            with patch.object(turn.ae.tools,'arithmetic') as pure:
                r=self.invoke(a,args)
                self.assertIs(type(r),response.ValidatedResponse)
                self.assertIsNone(r.arithmetic_result)
                self.assertEqual(r.arithmetic_verification,'NOT_REQUESTED')
                pure.assert_not_called()
            self.assertEqual(turn.ro.calls,0)

    def test_strict_outer_and_inner_json_schema_and_allowlist(self):
        with self.fixture() as (a,args,turn,*_):
            original=a.a
            cases=(
                b'{"model":"fixture-inert","model":"fixture-inert"}',
                envelope(message={'role':'assistant','content':'{"kind":"calculate","kind":"calculate"}'}),
                envelope(done=1),envelope(prompt_eval_count=True),envelope(eval_count=43),
                envelope(model='other'),envelope(done_reason='length'),envelope(extra=True),
                envelope(message={'role':'user','content':json.dumps(v1.RAW_ACTION)}),
                envelope(action={**v1.RAW_ACTION,'kind':'delegate'}),
                envelope(action={**v1.RAW_ACTION,'reason':'other'}),
                envelope(action={**v1.RAW_ACTION,'args':{'expression':'2+3','unit':'1'}}),
                envelope(action={**v1.RAW_ACTION,'args':{'expression':'2+2','unit':'m'}}),
                envelope(action={**v1.RAW_ACTION,'evidence':['a'*32]}),
                envelope(action={**v1.RAW_ACTION,'route':'cloud'}),
                envelope(message={'role':'assistant','content':'{"a":NaN}'}),
                b'\xff',b'x'*(response.MAX_RESPONSE_BYTES+1),
            )
            for raw in cases:
                with self.subTest(length=len(raw)):
                    a.a=replace(original,receipt=replace(original.receipt,raw=raw,response_sha256=sha(raw)))
                    a.spent=False
                    with patch.object(request,'prepare_request') as prepare,patch.object(turn.ae.tools,'arithmetic') as pure:
                        self.assertEqual(self.invoke(a,args),response.HOLD)
                        prepare.assert_not_called();pure.assert_not_called()
            self.assertEqual(turn.ro.calls,0)

    def test_exact_request_scope_receipt_origin_and_consent(self):
        with self.fixture() as (a,args,turn,o,*_):
            original=a.a
            for field,value in (('request_sha256','0'*64),('prompt_sha256','0'*64),('source_sha256','0'*64),
                                ('conversation_id',o.d),('project_id',o.q),('revision',True),
                                ('origin','MODEL_RECEIVED'),('transport_started',True),
                                ('declared_prompt_tokens',4801),('declared_output_tokens',3001),
                                ('response_sha256','0'*64)):
                a.a=replace(original,receipt=replace(original.receipt,**{field:value}))
                with patch.object(request,'prepare_request') as prepare:
                    self.assertEqual(self.invoke(a,args),response.HOLD);prepare.assert_not_called()
            for change in ({'role':'delegate'},{'route':'cloud'},{'data_class':'PUBLIC'},
                           {'confirmed':False},{'stop':True},{'verify_arithmetic':1}):
                a.a=replace(original,**change)
                with patch.object(request,'prepare_request') as prepare:
                    self.assertEqual(self.invoke(a,args),response.HOLD);prepare.assert_not_called()
            a.a=original
            self.assertEqual(self.invoke(a,args,mode='C'),response.HOLD)
            self.assertEqual(turn.ro.calls,0)

    def test_no_prepared_request_no_adoption_or_fallback(self):
        with self.fixture() as (a,args,turn,*_):
            with patch.object(request,'prepare_request',return_value=request.HOLD), \
                 patch.object(turn.ae.tools,'arithmetic') as pure:
                self.assertEqual(self.invoke(a,args),response.HOLD)
                pure.assert_not_called()
            self.assertEqual(turn.ro.calls,0)

    def test_final_source_drift_or_stop_no_validated_response(self):
        for kind in ('proof','root','stop'):
            with self.subTest(kind=kind),self.fixture() as (a,args,turn,o,factual,path,evidence,body):
                def drift(n):
                    if n==4:
                        if kind=='proof':
                            import memory_proof_store_fixture as store
                            db=a.a.request_approval.context_approval.connection
                            db.execute('PRAGMA query_only=0')
                            e=replace(evidence[0],event_id='evidence-3',source='fixture-observation-3',
                                      checked=prior.prior.NOW-1,result='CONTRADICTED')
                            db.execute('INSERT INTO proof_events VALUES (?,?,?,?,?,?)',
                                       (e.event_id,e.account,e.project,e.proposition,e.source,store._encode(e)))
                            db.commit()
                            db.execute('PRAGMA query_only=1')
                        elif kind=='root':o.roots.missing=True
                        else:o.f.latch.set()
                a.hook=drift
                with patch.object(execution,'run_local_turn') as run:
                    self.assertEqual(self.invoke(a,args),response.HOLD);run.assert_not_called()
                self.assertEqual(a.n,4)
                self.assertEqual(turn.ro.calls,0)
                self.assertEqual(self.invoke(a,args),response.HOLD)


if __name__=='__main__':
    unittest.main()
