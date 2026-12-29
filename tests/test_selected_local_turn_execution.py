"""One real selected local turn via the exact memory-only transport."""
from dataclasses import replace
import hashlib,json,time,sys,unittest
from unittest.mock import patch
from contextlib import closing
import execution_authority as authority
import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_local_turn_schema as schema
import security_state as host
import security_control as sc
import test_project_mission_local_turn as base
LocalOwner=base.LocalOwner
from test_adaptive_resource_budget import route

class TurnOwner(execution.RunOwner):
    def __init__(self,a):self.a=a;self.calls=0
    def approved_run(self):return self.a
    def observe_run(self):return replace(self.a)
    def consume_run(self,a):
        self.calls+=1
        return execution.LocalRunSpent(a) if a is self.a and self.calls==1 else None

class SelectedLocalTests(unittest.TestCase):
    REAL_LOCAL_MODULES=True
    setUp=base.LocalClaimTests.setUp
    snap=base.LocalClaimTests.snap
    wire=base.LocalClaimTests.wire
    response=base.LocalClaimTests.response
    get=base.LocalClaimTests.get
    def ready_turn(self,raw=None,*,context=1900,stale=False,wrong_prompt=False):
        r=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual(r.status,'READY')
        pair,_,state=self.snap()
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0]);permit=self.o.read(c)
        ca=execution.LocalTurnApproval(self.b,c,a,permit,'e'*32,self.o.observe_session(),
            time.monotonic_ns()+60_000_000_000,ready_pair=pair,
            anchor_sha256=hashlib.sha256(self.f.marker.read_bytes()).hexdigest())
        self.x=LocalOwner(ca)
        if raw is None:raw=json.dumps({'model':'fixture-inert','done':True,'done_reason':'stop',
             'message':{'role':'assistant','content':json.dumps(schema.RAW_ACTION)},
             'prompt_eval_count':190,'eval_count':42}).encode()
        now=int(time.time())
        proof=replace(route('local'),as_of=now-60 if stale else now,expires=now-1 if stale else now+30)
        projected=json.loads(state[2][0][1]);projected['used'].update(steps=1,local=1)
        prompt_pin=mh.digest(schema.prompt(projected)) if not wrong_prompt else '1'*64
        tentative=execution.LocalRunApproval(execution.LocalTurnBinding(self.x,ca),'f'*32,
             time.monotonic_ns()+60_000_000_000,mh.digest('independent selected synthetic route/context observation'),
             proof,context,64,raw,prompt_pin)
        self.a=replace(ca,run_sha256=execution.local_run_digest(tentative));self.x.a=self.a
        self.eb=execution.bind_local_turn(self.x,self.a)
        self.ra=replace(tentative,binding=self.eb);self.ro=TurnOwner(self.ra)
        return r
    def run_turn(self):
        failures=[]
        def trace(frame,event,arg):
            if event=='exception' and arg[0] is not GeneratorExit and frame.f_code.co_filename.endswith(('project_mission_execution.py','security_state.py','project_mission_local_turn_schema.py','autonomous_engine.py','autonomous_tools.py','execution_authority.py','secure_http.py','project_mission_handoff.py')):
                et,ev,_=arg
                failures.append((frame.f_code.co_name,frame.f_lineno,et.__name__,str(ev)[:100]))
            return trace
        old=sys.gettrace();sys.settrace(trace)
        try:r=execution.run_local_turn(self.ro,self.ra)
        finally:sys.settrace(old)
        print('ACTUAL wrapper',r,'exceptions',failures[-12:],flush=True)
        return r
    def test_01_actual_selected_local(self):
        r=self.ready_turn();before=self.snap()
        receipt=self.run_turn()
        self.assertEqual((receipt.status,receipt.execution,receipt.mission_id),('SYNTHETIC_LOCAL_TURN_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',r.mission_id))
        after=self.snap();self.assertEqual(before[1],after[1]);self.assertEqual(before[2][4],after[2][4])
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['status'],m['used']),('paused',{'steps':1,'local':1,'cloud':0,'tool':1}))
            rows=db.execute('SELECT action,state,calls,tokens,observed_calls,observed_tokens,cleanup,transport_started FROM executions ORDER BY rowid').fetchall()
            self.assertEqual(rows,[('director','succeeded',1,32768,1,232,1,1),('calculate','succeeded',0,0,0,0,1,0)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT count(*) FROM execution_activity').fetchone(),(0,))
            self.assertEqual(db.execute('SELECT kind FROM agent_events ORDER BY seq').fetchall(),[(x,) for x in ('created','started','decision_started','decision_accepted','action_started','action_finished','paused')])
        print('ACTUAL final rows',rows,'pair',after[0],flush=True)
        self.assertEqual(json.loads((self.folder/'steps'/m['evidence'][0]['id']/'result.txt').read_text())['value'],4.0)
        self.assertNotEqual(execution.run_local_turn(self.ro,self.ra).status,'SYNTHETIC_LOCAL_TURN_VERIFIED')
        self.assertEqual(self.ro.calls,1);self.assertEqual(self.snap(),after)
    def test_02_invalid_model_response(self):
        raw=json.dumps({'model':'wrong','done':True,'done_reason':'stop','message':{'role':'assistant','content':json.dumps(schema.RAW_ACTION)},'prompt_eval_count':190,'eval_count':42}).encode()
        self.ready_turn(raw);self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state,calls,tokens,transport_started FROM executions').fetchall(),[('director','started',1,32768,1)])
        self.assertFalse((self.folder/'steps').exists())
    def test_03_stale_proof(self):
        self.ready_turn(stale=True);before=self.snap();self.assertEqual(self.run_turn(),execution.HOLD)
        self.assertEqual(self.ro.calls,0);self.assertEqual(self.snap(),before)
    def test_04_context_denial(self):
        self.ready_turn(context=1);self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
    def test_05_stop_after_first_byte(self):
        self.ready_turn()
        import secure_http
        original=secure_http._LocalMemorySocket.sendall
        def stop(s,data):
            original(s,data);authority.request_emergency_stop()
        with patch.object(secure_http._LocalMemorySocket,'sendall',stop):
            self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state,calls,tokens,transport_started FROM executions').fetchall(),[('director','started',1,32768,1)])
        self.assertFalse((self.folder/'steps').exists())

    def test_06_prompt_proof_mismatch(self):
        self.ready_turn(wrong_prompt=True);self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))

    def test_07_tamper_before_close(self):
        self.ready_turn()
        old=self.ae.finish_action
        def tamper(mid,aid,**kw):
            (self.folder/'steps'/aid/'result.txt').write_text('tampered')
            return old(mid,aid,**kw)
        with patch.object(self.ae,'finish_action',tamper):
            self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state FROM executions ORDER BY rowid').fetchall(),[('director','succeeded'),('calculate','started')])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
            self.assertEqual(db.execute('SELECT count(*) FROM execution_activity').fetchone(),(1,))

    def test_08_invalid_usage(self):
        raw=json.dumps({'model':'fixture-inert','done':True,'done_reason':'stop','message':{'role':'assistant','content':json.dumps(schema.RAW_ACTION)},'prompt_eval_count':True,'eval_count':42}).encode()
        self.ready_turn(raw);self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT action,state,calls,tokens,transport_started FROM executions').fetchall(),[('director','started',1,32768,1)])
        self.assertFalse((self.folder/'steps').exists())
