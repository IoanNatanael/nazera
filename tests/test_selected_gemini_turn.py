"""Fresh separate full selected Gemini synthetic approval, no network."""
import hashlib,json,sys,time,unittest,uuid,sqlite3
from dataclasses import replace
from contextlib import closing
from unittest.mock import patch
import project_mission_execution as execution
import project_mission_gemini_turn_schema as schema
import project_mission_handoff_schema as mh
import scoped_cloud_budget as quota
import security_state as host
import security_control as sc
import execution_authority as authority
import storage_paths
import test_project_mission_gemini_turn as base
from test_selected_gemini_quota import RunOwner,SelectedGeminiQuotaTests

class FullOwner(RunOwner):
    def consume_run(self,a):
        self.calls+=1
        return execution.FullGeminiSpent(a) if a is self.a and self.calls==1 else None

def response(model='gemini-4-hydrogen',usage=None,action=None):
    return json.dumps({'modelVersion':model,'usageMetadata':usage if usage is not None else {
        'promptTokenCount':190,'candidatesTokenCount':42,'totalTokenCount':232},
        'candidates':[{'finishReason':'STOP','content':{'role':'model','parts':[{'text':json.dumps(action if action is not None else schema.RAW_ACTION)}]}}]}).encode()

class SelectedGeminiTurnTests(unittest.TestCase):
    REAL_QUOTA_MODULES=True
    REAL_GEMINI_MODULES=True
    setUp=base.GeminiClaimTests.setUp
    snap=base.GeminiClaimTests.snap
    wire=base.GeminiClaimTests.wire
    response=base.GeminiClaimTests.response
    get=base.GeminiClaimTests.get
    rows=SelectedGeminiQuotaTests.rows

    def prepare_run(self,raw=None):
        r=base.GeminiClaimTests.prepared(self,bind=False)
        with patch.object(storage_paths,'workspace_data',return_value=self.f.workspace):
            with self.ae.tools.quotas.connection() as db:
                self.assertEqual(db.execute('SELECT count(*) FROM calls').fetchone(),(0,))
        self.qpath=self.f.workspace/'quota.sqlite'
        def pin(path):
            st=path.lstat();return st.st_dev,st.st_ino,st.st_uid
        qi=quota.Identity(str(self.f.workspace),str(self.qpath),pin(self.f.workspace),pin(self.qpath))
        state=self.snap()[2];m=json.loads(state[2][0][1]);m['used'].update(steps=1,cloud=1)
        raw=response() if raw is None else raw
        tmp=execution.FullGeminiApproval(execution.GeminiTurnBinding(self.x,self.a),uuid.uuid4().hex,
            time.monotonic_ns()+60_000_000_000,mh.digest(schema.prompt(m)),1800,64,
            qi,hashlib.sha256(host._anchor_bytes(self.qpath)).hexdigest(),raw,hashlib.sha256(raw).hexdigest())
        self.a=replace(self.a,run_sha256=execution.gemini_run_digest(tmp));self.x.a=self.a
        self.eb=execution.bind_gemini_turn(self.x,self.a)
        self.ra=replace(tmp,binding=self.eb);self.ro=FullOwner(self,self.ra)
        self.assertIsNotNone(self.eb)
        return r

    def run_turn(self):
        exceptions=[]
        def trace(frame,event,arg):
            if event=='exception' and arg[0] is not GeneratorExit and frame.f_code.co_filename.endswith(('project_mission_execution.py','security_state.py','project_mission_gemini_turn_schema.py','autonomous_engine.py','execution_authority.py','scoped_cloud_budget.py','autonomous_tools.py','gemini_api.py','secure_http.py','safe_artifacts.py')):
                et,ev,_=arg;exceptions.append((frame.f_code.co_name,frame.f_lineno,et.__name__,str(ev)[:120]))
            return trace
        old=sys.gettrace();sys.settrace(trace)
        try:r=execution.run_full_gemini(self.ro,self.ra)
        finally:sys.settrace(old)
        print('ACTUAL wrapper',r,'exceptions',exceptions[-20:],flush=True)
        return r

    def assert_charged(self,mid,*,transport=1):
        ledger,calls,links=self.rows()
        d=next(x for x in ledger if x[1]=='director')
        self.assertEqual(d[-1],transport);self.assertEqual(d[2:5],(self.a.route,1,32768))
        self.assertEqual(calls,[(1,self.a.model,1800,mid)])
        self.assertEqual(len(links),1)
        tag=json.loads(links[0][1].split(':',1)[1])
        self.assertEqual((tag['project'],tag['mission'],tag['execution'],tag['input_upper'],tag['total_upper']),(self.p,mid,d[0],1800,5896))
        self.assertEqual(quota.verify_reservation(self.ro.scope.binding,d[0],1).reference,d[-2])
        return ledger,calls,links

    def test_01_actual_full_turn(self):
        r=self.prepare_run();before=self.snap()
        self.assertEqual(execution.run_gemini_prewire(self.ro,self.ra),execution.HOLD)
        self.assertEqual(self.ro.calls,0)
        import secure_http
        actual=secure_http._GeminiMemorySocket.sendall
        seen=[]
        def checked(port,data):
            run=port.run
            self.assertEqual(run.phase,'transport')
            with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
                row=db.execute('SELECT id,quota_receipt,transport_started,state FROM executions').fetchone()
                self.assertEqual(row,(run.eid,run.witness.reference,1,'started'))
            self.assertEqual(quota.verify_reservation(self.ro.scope.binding,run.eid,1),run.witness)
            self.assertEqual(json.loads(data),{'contents':[{'parts':[{'text':run.prompt}]}],
                'generationConfig':{'maxOutputTokens':4096,'temperature':.2}})
            seen.append((run.eid,run.witness.anchor_sha256,run.witness.reference))
            return actual(port,data)
        with patch.object(secure_http._GeminiMemorySocket,'sendall',checked):
            receipt=self.run_turn()
        self.assertEqual(len(seen),1)
        self.assertEqual((receipt.status,receipt.execution,receipt.mission_id,receipt.operational_authority),('SYNTHETIC_GEMINI_TURN_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',r.mission_id,False))
        ledger,calls,links=self.assert_charged(r.mission_id)
        self.assertEqual(len(ledger),2)
        self.assertEqual(hashlib.sha256(host._anchor_bytes(self.qpath)).hexdigest(),seen[0][1])
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            rows=db.execute('SELECT action,state,calls,tokens,observed_calls,observed_tokens,cleanup,transport_started FROM executions ORDER BY action').fetchall()
            self.assertEqual(rows,[('calculate','succeeded',0,0,0,0,1,0),('director','succeeded',1,32768,1,232,1,1)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT count(*) FROM execution_activity').fetchone(),(0,))
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['status'],m['used']),('paused',{'steps':1,'cloud':1,'local':0,'tool':1}))
            self.assertEqual(db.execute('SELECT count(*) FROM agent_events').fetchone(),(7,))
            item=m['evidence'][0]
            checked=sc.SecurityControl.in_transaction(db).result_receipt(r.mission_id,item['execution_id'],item['id'],'evidence')
            self.assertEqual(checked['terminal_state'],'succeeded')
        after=self.snap();self.assertEqual(before[1],after[1]);self.assertEqual(before[2][4],after[2][4])
        self.assertEqual(json.loads((self.folder/m['evidence'][0]['files'][1]['path']).read_bytes())['value'],4.0)
        self.assertIn(execution.run_full_gemini(self.ro,self.ra),(execution.HOLD,execution.UNCERTAIN))
        self.assertEqual(self.ro.calls,1)
        self.assertEqual(self.rows(),(ledger,calls,links));self.assertEqual(self.snap(),after)
        self.assertEqual((self.folder/'mission.md').read_bytes(),base.GEMINI_TURN_GOAL.encode())
        print('ACTUAL closed',r.mission_id,'EID',seen[0][0],after[0],'quota',seen[0][1],'receipt',seen[0][2], 'artifact SHA256',[x['sha256'] for x in item['files']],flush=True)

    def test_02_wrong_model(self):
        r=self.prepare_run(response(model='wrong'))
        self.assertEqual(self.run_turn(),execution.UNCERTAIN);self.assertEqual(len(self.assert_charged(r.mission_id)[0]),1)
        self.assertFalse((self.folder/'steps').exists())

    def test_03_bad_usage(self):
        r=self.prepare_run(response(usage={'promptTokenCount':True,'candidatesTokenCount':42,'totalTokenCount':43}))
        self.assertEqual(self.run_turn(),execution.UNCERTAIN);self.assertEqual(len(self.assert_charged(r.mission_id)[0]),1)

    def test_04_wrong_action(self):
        r=self.prepare_run(response(action={**schema.RAW_ACTION,'args':{'expression':'3+3','unit':'1'}}))
        self.assertEqual(self.run_turn(),execution.UNCERTAIN);self.assertEqual(len(self.assert_charged(r.mission_id)[0]),1)

    def test_05_stop_before_send(self):
        import secure_http
        r=self.prepare_run()
        actual=secure_http._gemini_memory_response
        def stop(*a,**kw):
            authority.request_emergency_stop()
            return actual(*a,**kw)
        with patch.object(secure_http,'_gemini_memory_response',stop):self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        ledger,calls,links=self.rows();self.assertEqual(len(ledger),1);self.assertEqual(ledger[0][-1],0)
        self.assertEqual((len(calls),len(links)),(1,1))

    def test_06_loss_after_send(self):
        import secure_http
        r=self.prepare_run()
        with patch.object(secure_http._LocalMemoryReply,'read1',side_effect=OSError('synthetic response loss')):
            self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        self.assertEqual(len(self.assert_charged(r.mission_id)[0]),1)
        self.assertFalse((self.folder/'steps').exists())

    def test_07_tamper_quota_before_send(self):
        import secure_http
        self.prepare_run()
        actual=secure_http._gemini_memory_response
        def tamper(*a,**kw):
            with closing(sqlite3.connect(self.qpath)) as db,db:db.execute('UPDATE calls SET tokens=tokens+1')
            return actual(*a,**kw)
        with patch.object(secure_http,'_gemini_memory_response',tamper):self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:self.assertEqual(db.execute('SELECT transport_started FROM executions').fetchall(),[(0,)])
        with self.assertRaises(sc.SecurityDenied):
            with host.read_transaction(self.qpath):pass

    def test_08_wrong_response_digest(self):
        self.prepare_run();self.ra=replace(self.ra,response_sha256='0'*64);self.ro.a=self.ra
        self.assertEqual(self.run_turn(),execution.HOLD);self.assertEqual(self.ro.calls,0);self.assertEqual(self.rows(),([],[],[]))
