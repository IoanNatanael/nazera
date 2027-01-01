"""Actual dual disposable fixtures, selected source digest + original calculator."""
from contextlib import contextmanager
from dataclasses import replace
import hashlib
import json
import time
import unittest
from unittest.mock import patch

import autonomous_ready as ready
import project_scope
import project_local_memory_context_packet as context
import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_local_turn_schema as schema
import project_selected_local_memory_turn as adapter
import security_state as host
import hybrid_director as hybrid
import adaptive_resource_budget as budget_policy
import test_project_local_memory_context_packet as ctx_prior
import test_selected_local_turn_execution as original
from test_adaptive_resource_budget import route


class Owner(adapter.MemoryTurnAuthority):
    def __init__(self,a):
        self.a=a
        self.spent=False
        self.n=0
        self.hook=None

    def approved_turn(self):
        return self.a

    def observe_turn(self):
        self.n+=1
        if self.hook:self.hook(self.n)
        return replace(self.a)

    def claim_turn(self,a):
        if self.spent or a is not self.a:return False
        self.spent=True
        return True


class Tests(unittest.TestCase):
    def setup_context(self):
        harness=ctx_prior.Tests('test_exact_local_combined_packet_real_scoped_stores')
        harness.setUp()
        self.addCleanup(harness.doCleanups)
        old_issue=harness.issue
        old_accepted=harness.accepted
        harness.issue=lambda o,**kw:old_issue(o,text=ready.LOCAL_TURN_GOAL,**kw)
        def accepted(db,scope,i,value,**changes):
            return old_accepted(db,scope,i,adapter.ARITHMETIC_NOTE if i==3 else value,**changes)
        harness.accepted=accepted
        return harness

    def bind_run(self,turn,source,context_limit=4800):
        r=hand.prepare_ready(turn.b,turn.o.a)
        self.assertEqual(r.status,'READY')
        pair,_,state=turn.snap()
        claim=mh.Claim(*state[1][0])
        assoc=mh.Association(*state[4][0])
        permit=turn.o.read(claim)
        ca=execution.LocalTurnApproval(turn.b,claim,assoc,permit,'e'*32,turn.o.observe_session(),
             time.monotonic_ns()+60_000_000_000,ready_pair=pair,
             anchor_sha256=hashlib.sha256(turn.f.marker.read_bytes()).hexdigest())
        turn.x=original.LocalOwner(ca)
        response=json.dumps({'model':'fixture-inert','done':True,'done_reason':'stop',
                    'message':{'role':'assistant','content':json.dumps(schema.RAW_ACTION)},
                    'prompt_eval_count':190,'eval_count':42}).encode()
        now=int(time.time())
        proof=replace(route('local'),as_of=now,expires=now+30)
        projected=json.loads(state[2][0][1]);projected['used'].update(steps=1,local=1)
        prompt_pin=mh.digest(schema.prompt(projected))
        tentative=execution.LocalRunApproval(execution.LocalTurnBinding(turn.x,ca),'f'*32,
                   time.monotonic_ns()+60_000_000_000,source,proof,context_limit,64,response,prompt_pin)
        turn.a=replace(ca,run_sha256=execution.local_run_digest(tentative))
        turn.x.a=turn.a
        turn.eb=execution.bind_local_turn(turn.x,turn.a)
        turn.ra=replace(tentative,binding=turn.eb)
        turn.ro=original.TurnOwner(turn.ra)

    @contextmanager
    def fixture(self,*,context_limit=4800,wrong_source=False):
        h=self.setup_context()
        with h.fixture() as o:
            ctx,args,expected,path,records=h.setup_packet(o)
            # Trusted synthetic provisioning only: two existing policy-specific
            # fixtures carry the same logical selected IDs, NOT the same DB.
            turn=original.SelectedLocalTests('test_01_actual_selected_local')
            try:
                with patch.object(project_scope,'_new_id',side_effect=(o.p,o.q,o.c,o.d)):
                    turn.setUp()
                self.assertEqual((o.p,o.c),(turn.p,turn.c))
                self.assertIs(o.f.latch,turn.f.latch)
                self.bind_run(turn,'0'*64 if wrong_source else ctx.approval.expected_prompt_sha256,context_limit)
                w=adapter.MemoryWitness(records[2].source_message_id,records[2].revision,
                                        ctx_prior.sha(ctx_prior.encode(records[2])))
                a=adapter.Approval(adapter.VERSION,'5'*32,
                    min(turn.ra.expires_ns,turn.a.expires_ns,turn.a.permit.expires_ns,turn.o.a.expires_ns),
                    ctx,ctx.approval,turn.ro,turn.ra,w)
                yield Owner(a),args,turn,o,path,records,expected
            finally:turn.doCleanups()

    def invoke(self,owner,args):
        return adapter.run_memory_turn(owner,owner.a,*args[2:])

    def test_exact_context_source_used_by_actual_selected_hybrid_and_calculator(self):
        with self.fixture() as (owner,args,turn,o,path,records,expected):
            before=path.read_bytes()
            ctx_state=o.state()
            with patch.object(context,'compose',wraps=context.compose) as compose,                  patch.object(hybrid,'select',wraps=hybrid.select) as select, patch.object(budget_policy,'evaluate',wraps=budget_policy.evaluate) as evaluate,                  patch.object(turn.ae.tools,'invoke',wraps=turn.ae.tools.invoke) as invoke,                  patch.object(turn.ae.tools,'execute',wraps=turn.ae.tools.execute) as calculate:
                result=self.invoke(owner,args)
                self.assertEqual(result.status,'SYNTHETIC_LOCAL_MEMORY_SOURCE_VERIFIED')
                self.assertEqual(result.execution,'PAUSED_NO_FURTHER_DISPATCH')
                self.assertEqual(result.source_sha256,ctx_prior.sha(expected.encode('ascii')))
                self.assertEqual(result.mission_id,turn.a.claim.mission_id)
                self.assertFalse(result.operational_authority)
                self.assertEqual(result.memory_transport,'NOT_SENT_FIXED_V1_PROMPT')
                self.assertEqual((compose.call_count,select.call_count,invoke.call_count,calculate.call_count),(1,1,1,1))
                route_proof=select.call_args.args[1][0]
                self.assertEqual(route_proof.source_sha256,result.source_sha256)
                self.assertGreaterEqual(evaluate.call_count,2)
                for call in evaluate.call_args_list:
                    proposal=call.args[1]
                    for proof in proposal.proofs:
                        self.assertEqual(proof.context_proof_sha256,mh.digest(result.source_sha256+proof.payload_sha256))
                actual_prompt=invoke.call_args.args[2]
                self.assertEqual(mh.digest(actual_prompt),turn.ra.prompt_sha256)
                self.assertNotIn('factual_memory',actual_prompt)
                self.assertEqual(self.invoke(owner,args),adapter.HOLD)
                self.assertEqual(calculate.call_count,1)
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(o.state(),ctx_state)
            with host.read_transaction(turn.f.path,fixture=turn.f.pin) as db:
                m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
                self.assertEqual((m['status'],m['used']),('paused',{'steps':1,'local':1,'cloud':0,'tool':1}))
                self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(json.loads((turn.folder/'steps'/m['evidence'][0]['id']/'result.txt').read_text())['value'],4.0)

    def test_wrong_source_and_witness_refuse_without_original_turn(self):
        with self.fixture(wrong_source=True) as (owner,args,turn,o,path,records,expected):
            with patch.object(execution,'run_local_turn') as run:
                self.assertEqual(self.invoke(owner,args),adapter.HOLD);run.assert_not_called()
            self.assertEqual(turn.ro.calls,0)
        with self.fixture() as (owner,args,turn,o,path,records,expected):
            owner.a=replace(owner.a,witness=replace(owner.a.witness,record_sha256='0'*64))
            with patch.object(execution,'run_local_turn') as run:
                self.assertEqual(self.invoke(owner,args),adapter.HOLD);run.assert_not_called()
            self.assertEqual(turn.ro.calls,0)

    def test_context_budget_and_stop_before_original_turn(self):
        with self.fixture(context_limit=1) as (owner,args,turn,o,path,records,expected):
            with patch.object(execution,'run_local_turn') as run:
                self.assertEqual(self.invoke(owner,args),adapter.HOLD);run.assert_not_called()
        with self.fixture() as (owner,args,turn,o,path,records,expected):
            o.f.latch.set()
            with patch.object(execution,'run_local_turn') as run:
                self.assertEqual(self.invoke(owner,args),adapter.HOLD);run.assert_not_called()

    def test_cross_selection_and_transport_stop_no_calculator(self):
        with self.fixture() as (owner,args,turn,o,path,records,expected):
            bad=list(args)
            bad[2]=replace(args[2],conversation_id=o.d)
            with patch.object(context,'compose') as compose:
                self.assertEqual(self.invoke(owner,bad),adapter.HOLD);compose.assert_not_called()
        with self.fixture() as (owner,args,turn,o,path,records,expected):
            import secure_http
            real=secure_http._LocalMemorySocket.sendall
            def stop(sock,data):
                real(sock,data)
                o.f.latch.set()
            with patch.object(secure_http._LocalMemorySocket,'sendall',stop), \
                 patch.object(turn.ae.tools,'execute',wraps=turn.ae.tools.execute) as calculate:
                self.assertEqual(self.invoke(owner,args),adapter.UNCERTAIN)
                calculate.assert_not_called()
            self.assertEqual(turn.ro.calls,1)
            self.assertFalse((turn.folder/'steps').exists())

    def test_final_source_drift_uncertain_no_replay(self):
        with self.fixture() as (owner,args,turn,o,path,records,expected):
            def drift(n):
                if n==3:
                    db=owner.a.context_approval.connection
                    db.execute('PRAGMA query_only=0')
                    from factual_store_fixture import put
                    changed=replace(records[2],revision=2,value='changed')
                    put(db,changed,scope=changed.scope,enabled=True,stop=False)
                    db.execute('PRAGMA query_only=1')
            owner.hook=drift
            result=self.invoke(owner,args)
            self.assertEqual(result,adapter.UNCERTAIN)
            self.assertEqual(turn.ro.calls,1)
            self.assertEqual(self.invoke(owner,args),adapter.HOLD)
            self.assertEqual(turn.ro.calls,1)


if __name__=='__main__':
    unittest.main()
