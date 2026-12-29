"""Fresh actual Gate B plus independent read-only PUMP historical boundary."""
from contextlib import contextmanager, closing
from dataclasses import replace
import hashlib,json,os,sqlite3,time,sys,importlib.util,uuid
from pathlib import Path
from unittest.mock import patch
import project_mission_execution as execution
import project_mission_handoff_schema as mh
import project_mission_pump_schema as sw_schema
import security_state as host
import security_control as sc
import execution_authority as authority
import pump_delivery_fixture as recipe
from project_scope import ScopeError
from test_selected_pump_delivery import SelectedPumpTests

NAMES=('curve.csv','curve.svg','report.md','verification.json')
# Independent observed publication oracle, tests only; never used by product.
GOLD={
25000:{
'action.json':(210,'b560c66046c9e029ce499d86e0294eaf2738539e16eed693340fb62d2ca379a2'),
'curve.csv':(446,'8c6ee101773be01f6442927eeec1761c8de50d892086b807392bad5017bc1e3f'),
'curve.svg':(4549,'7c6c16c7626d28f92316d3b440e84bc4d7713f95a22dd3c095da2e25077c0df4'),
'report.md':(3856,'99b3f532116b982f460d507b5fb1c366d58d385404e22f543e2cd9dda505d8ad'),
'verification.json':(1507,'744f4e88b79e41ac582c1bd7e9744d450fa8ff2e1cfe94db2ed8bc35f4b3d5fa')},
32000:{
'action.json':(210,'bc5cd23074b965cd89c69a802a6959114cf297dd5e312ca07e66798abac79736'),
'curve.csv':(455,'04abb65bf358d04b9640a9b26c119b10141a3897d0bc99f0cecaa33253f610b3'),
'curve.svg':(4548,'bf5f1e5838aa5c327c6544115620e7462de7f8f8c87f105368f117ea1c838e05'),
'report.md':(3865,'fddacd79a9281c68a2fa5a6bb5c7993fedca0a6d17cf8c44362b53dba2964b3c'),
'verification.json':(1510,'6185203167b639937ada7960552abdf0fa886cb8fda7aaaeb4eda34118b4988e')}}
RESULT=(66,'11e1fa93b9ab4e5ee838aac8865440339c84cc4de3908421acd62a6a2785fc3a')

class ReadOwner(execution.PumpArtifactReadOwner):
    def __init__(self,p):self.p=p;self.observations=0
    def approved_artifacts(self):return self.p
    def observe_artifacts(self):
        self.observations+=1
        return replace(self.p)

class PumpHistoricalTests(SelectedPumpTests):
    def fresh_closed(self):
        ready=self.fresh_run()
        parser=self.stack.enter_context(patch.object(recipe,'verify_pure',wraps=recipe.verify_pure))
        self.parser=parser
        before=self.snap();mission=self.folder/'mission.md';mission_pin=(mission.read_bytes(),mission.stat().st_ino)
        self.assertEqual(execution.run_pump(self.ro,self.ra).status,'PUMP_ARTIFACTS_VERIFIED')
        self.assertEqual(parser.call_count,1)
        self.assertEqual((self.snap()[1],self.snap()[2][4]),(before[1],before[2][4]))
        self.assertEqual((mission.read_bytes(),mission.stat().st_ino),mission_pin)
        # Actual export guard; only discovery of real credentials is replaced
        # by a private synthetic set in this deliberately isolated fixture.
        path=Path(__file__).resolve().parents[1]/'export_guard.py'
        spec=importlib.util.spec_from_file_location('export_guard',path)
        guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
        self.guard=guard
        self.secrets=set()
        self.stack.enter_context(patch.object(guard,'known_secrets',lambda:set(self.secrets)))
        self.stack.enter_context(patch.dict(sys.modules,{'export_guard':guard}))
        self.stack.enter_context(patch.object(self.ae,'export_guard',guard))
        self.addCleanup(lambda:self.assertEqual(parser.call_count,1))
        self.stack.enter_context(patch.object(recipe,'_module',side_effect=AssertionError('producer import in C')))
        self.assertNotIn(self.f.pin,execution._RUNS)
        self.mid=ready.mission_id;pair,_,state=self.snap()
        # Independent fixture operator observes exact actual terminal state
        # and grants a distinct selected read, not an execution credential.
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0])
        self.assertEqual(sw_schema.phase(state),'closed')
        self.original=self.o.read(c)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            eid,raw=db.execute('SELECT id,result_binding FROM executions').fetchone()
            rec=json.loads(raw)
        self.receipt=rec;self.aid=rec['action_id'];self.artifacts=self.folder/'steps'/self.aid
        files=tuple(Path(__file__).resolve().parents[1]/name for name in [r[0] for r in recipe.PINS])
        def signature(p):
            x=p.lstat();return x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns
        self.rp=execution.PumpArtifactReadPermit(self.b,self.original,self.f.pin,a,pair,
            hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),state[6][0][4],eid,self.aid,
            rec['record_sha256'],tuple(signature(p) for p in files),((self.folder/'steps').stat().st_dev,(self.folder/'steps').stat().st_ino),self.f.pin._pump_result_witness,self.eb,uuid.uuid4().hex,time.monotonic_ns()+60_000_000_000)
        self.reader=ReadOwner(self.rp)
        self.initial=self.snapshot()
    def snapshot(self):
        pair,rows,state=self.snap()
        return (pair,rows,state,self.f.marker.read_bytes(),self.f.path.read_bytes(),
                tuple((name,(self.artifacts/name).stat().st_ino,(self.artifacts/name).read_bytes())
                      for name in sorted(p.name for p in self.artifacts.iterdir())),
                (self.folder/'mission.md').read_bytes(),(self.folder/'mission.md').stat().st_ino)
    def terminal(self,p=None,owner=None,project=None,conversation=None,mid=None):
        return execution.pump_terminal(owner or self.reader,self.b,p or self.rp,
            self.p if project is None else project,self.c if conversation is None else conversation,self.mid if mid is None else mid)
    def download(self,name,p=None,owner=None,project=None,conversation=None,mid=None):
        return execution.pump_download(owner or self.reader,self.b,p or self.rp,
            self.p if project is None else project,self.c if conversation is None else conversation,self.mid if mid is None else mid,name)
    def unchanged(self):
        self.assertEqual(self.snapshot(),self.initial)
        self.assertNotIn(self.f.pin,execution._RUNS)
        self.assertNotIn(self.f.pin,execution._HISTORICAL_PUMP)
        self.assertEqual((self.ro.calls,self.x.calls),(1,1))
    def test_h01_actual_four_returns(self):
        self.fresh_closed()
        proof=self.terminal()
        self.assertIs(type(proof),execution.PumpTerminalProof)
        self.assertEqual((proof.status,proof.execution,proof.used,proof.events,proof.receipts,proof.artifacts,proof.captured_files,proof.operational_authority),
            ('PUMP_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',(1,1,0,0),7,1,4,6,False))
        self.unchanged()
        captured={}
        for name in NAMES:
            raw=self.download(name)
            self.assertIs(type(raw),bytes)
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),GOLD[self.diameter][name])
            self.assertEqual(raw,(self.artifacts/name).read_bytes())
            captured[name]=raw;self.unchanged()
        v=json.loads(captured['verification.json'])
        expected=(10.2849896312,55.9410871032,86.063210928) if self.diameter==25000 else (8.69162028856,47.2745919115,72.7301414023)
        for actual,want in zip((proof.head_m,proof.hydraulic_w,proof.shaft_w),expected,strict=True):
            self.assertAlmostEqual(actual,want,places=9)
        self.assertEqual((v['status'],v['measured'],proof.evidence_status,proof.measured),
            ('MODEL_ASSUMPTIONS_NOT_MEASURED',False,'MODEL_ASSUMPTIONS_NOT_MEASURED',False))
        for name,value in dict(GOLD[self.diameter],**{'result.txt':RESULT}).items():
            raw=(self.artifacts/name).read_bytes()
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),value)
        self.assertEqual(sum(map(len,captured.values())),10358 if self.diameter==25000 else 10378)
        self.assertFalse(self.guard.downloadable('curve.svg',captured['curve.svg']))
        # Export only actual API return bytes to a fixed private qualification
        # folder, never execute or import the specimens.
        out=Path(os.environ['TMPDIR']).parent/'captured'
        out.mkdir(mode=0o700)
        for name,raw in captured.items():
            with (out/name).open('xb') as f:f.write(raw)
        print('ACTUAL historical',self.mid,self.rp.execution_id,self.rp.action_id,self.rp.record_sha256,
              self.rp.terminal_pair,[(n,len(b),hashlib.sha256(b).hexdigest()) for n,b in captured.items()])
    def test_h02_wrong_scope_before_owner_io(self):
        self.fresh_closed()
        with patch.object(self.reader,'approved_artifacts',side_effect=AssertionError('owner consulted')) as owner, \
             patch.object(self.store,'_transaction',side_effect=AssertionError('DB read')) as db, \
             patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root, \
             patch.object(execution.hand,'_directory',side_effect=AssertionError('file touched')) as file:
            for kw in ({'project':self.q},{'conversation':self.d},{'mid':'a'*32}):
                self.assertIsNone(self.terminal(**kw));self.assertIsNone(self.download('curve.csv',**kw))
            for name in ('action.json','result.txt','../curve.csv','steps/'+self.aid+'/curve.csv','REPORT.MD','x.json',None):
                self.assertIsNone(self.download(name))
            # A coherently forged foreign permit cannot move the actual
            # independently selected binding to another project or conversation.
            forged=replace(self.rp,original=replace(self.original,claim=replace(self.original.claim,project_id=self.q,conversation_id=self.d)))
            self.assertIsNone(self.terminal(forged,project=self.q,conversation=self.d))
            self.assertIsNone(self.download('curve.csv',forged,project=self.q,conversation=self.d))
            for bad in (replace(self.rp,source_identities=()),
                        replace(self.rp,original=replace(self.original,session=None)),
                        replace(self.rp,association=replace(self.rp.association,created_seq=True)),
                        replace(self.rp,steps_identity=(True,1))):
                self.assertIsNone(self.terminal(bad));self.assertIsNone(self.download('curve.csv',bad))
            owner.assert_not_called();db.assert_not_called();root.assert_not_called();file.assert_not_called()
        self.unchanged()
    def test_h03_wrong_independent_proof(self):
        self.fresh_closed()
        for bad in (replace(self.rp,expires_ns=0),replace(self.rp,source_identities=()),
                    replace(self.rp,execution_claim_sha256='0'*64),replace(self.rp,record_sha256='0'*64),
                    replace(self.rp,execution_id='a'*32),replace(self.rp,action_id='b'*32),
                    replace(self.rp,anchor_sha256='0'*64),replace(self.rp,association=replace(self.rp.association,file_identity='0:0:0'))):
            self.reader.p=bad
            self.assertIsNone(self.terminal(bad));self.assertIsNone(self.download('curve.csv',bad))
        self.reader.p=self.rp
        self.assertIsNone(self.terminal(owner=self.ro))
        self.unchanged()
    def test_h04_read_scope_cannot_execute(self):
        self.fresh_closed()
        actual=sc.SecurityControl.result_receipt
        calls=[]
        def checked(control,mid,eid,aid,role):
            scope=execution._HISTORICAL_PUMP.get(self.f.pin)
            self.assertIs(type(scope),execution._HistoricalPump)
            self.assertNotIn(self.f.pin,execution._RUNS)
            if not calls:
                calls.append(1)
                req=sc.ExecutionRequest.create(mid,'pump_publish_v1',{})
                for fn,args in ((control.reserve,(req,)),(control.dispatch,(None,req)),(control.activity,()),
                                (control.revoke_mission,(mid,)),(control.begin_transport,(eid,mid,'',False)),
                                (control.seal_autonomous_result,(mid,eid,aid,'pump_publish_v1','succeeded','evidence',{},[],(1,1),{})),
                                (actual,(control,mid,'a'*32,aid,'evidence'))):
                    with self.assertRaises((ScopeError,sc.SecurityDenied)):fn(*args)
                with self.assertRaises((ScopeError,sc.SecurityDenied)):
                    execution._run_current(scope)
                with self.assertRaises((ScopeError,sc.SecurityDenied)):
                    execution._run_connect(scope,self.f.path,'pump_dispatch',self.f.pin)
                with self.assertRaises((ScopeError,sc.SecurityDenied)):
                    self.ae.begin_decision(mid,_run=scope)
            return actual(control,mid,eid,aid,role)
        with patch.object(sc.SecurityControl,'result_receipt',checked):
            self.assertEqual(self.download('curve.csv'),(self.artifacts/'curve.csv').read_bytes())
        self.assertEqual(calls,[1]);self.unchanged()
    def test_h05_other_member_tamper(self):
        self.fresh_closed()
        target=self.artifacts/'result.txt';raw=target.read_bytes();target.write_bytes(b'X'+raw[1:])
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('curve.csv'))
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_h06_extra_inventory(self):
        self.fresh_closed()
        (self.artifacts/'extra.txt').write_bytes(b'extra')
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('report.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_h07_replaced_inode_same_bytes(self):
        self.fresh_closed()
        target=self.artifacts/'action.json';raw=target.read_bytes();inode=target.stat().st_ino
        other=self.artifacts/'tmp-old';target.rename(other);target.write_bytes(raw)
        self.assertNotEqual(target.stat().st_ino,inode);other.unlink()
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('verification.json'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_h08_stop_during_export(self):
        self.fresh_closed();actual=self.ae.export_guard.checked_bytes
        def stop(raw):
            checked=actual(raw);authority._STOP.set();return checked
        with patch.object(self.ae.export_guard,'checked_bytes',stop):
            self.assertIsNone(self.download('curve.csv'))
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3]);self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertNotIn(self.f.pin,execution._HISTORICAL_PUMP)
    def test_h09_owner_drift_during_export(self):
        self.fresh_closed();actual=self.ae.export_guard.checked_bytes
        def drift(raw):
            checked=actual(raw);self.reader.p=replace(self.rp);return checked
        with patch.object(self.ae.export_guard,'checked_bytes',drift):
            self.assertIsNone(self.download('report.md'))
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3]);self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_h10_read_exit_loss(self):
        self.fresh_closed();actual=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with actual(*a,**kw) as db:yield db
            raise OSError('synthetic checked read exit loss')
        with patch.object(host,'read_transaction',lost):
            self.assertIsNone(self.download('curve.csv'))
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3]);self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertNotIn(self.f.pin,execution._HISTORICAL_PUMP)
    def test_h11_anchor_drift_during_export(self):
        self.fresh_closed();actual=self.ae.export_guard.checked_bytes
        def drift(raw):
            checked=actual(raw);self.f.marker.write_bytes(b'changed');return checked
        with patch.object(self.ae.export_guard,'checked_bytes',drift):
            self.assertIsNone(self.download('curve.csv'))
        self.assertEqual(self.f.marker.read_bytes(),b'changed');self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_h12_missing_witness_and_mixed(self):
        self.fresh_closed()
        forged=replace(self.rp,witness=replace(self.rp.witness))
        self.reader.p=forged
        with patch.object(self.reader,'approved_artifacts',side_effect=AssertionError('owner consulted')) as owner:
            self.assertIsNone(self.terminal(forged))
            owner.assert_not_called()
        self.reader.p=self.rp
        for attr in ('_project_mission_research_http_fixture','_project_mission_software_http_read_permit',
                     '_project_mission_execution_http_fixture','_adaptive_budget_preview_fixture',
                     '_project_mission_handoff_read_permit','_project_register_fixture'):
            setattr(self.server,attr,None)
            with patch.object(self.reader,'approved_artifacts',side_effect=AssertionError('owner consulted')) as owner, \
                 patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root:
                self.assertIsNone(self.download('curve.csv'));owner.assert_not_called();root.assert_not_called()
            delattr(self.server,attr)
        self.unchanged()

    def test_h13_export_denied(self):
        self.fresh_closed()
        self.secrets.add('q_m3_h')
        self.assertIsNone(self.download('curve.csv'))
        self.secrets.clear();self.secrets.add('PUMP_ARTIFACTS_VERIFIED')
        self.assertIsNone(self.terminal())
        self.unchanged()

    def test_h14_original_read_permit_drift(self):
        self.fresh_closed();before=self.f.marker.read_bytes()
        self.o.read(self.original.claim)  # independently observed old read replaced
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('curve.csv'))
        self.assertEqual(self.f.marker.read_bytes(),before)
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])

    def test_h15_foreign_registered_pin(self):
        self.fresh_closed()
        from test_software_policy_bootstrap import Owner as BootstrapOwner
        other=BootstrapOwner(self)
        other_receipt=host.bootstrap_software(other,other.a)
        bad=replace(self.rp,pin=other_receipt.pin)
        self.reader.p=bad
        with patch.object(self.reader,'approved_artifacts',side_effect=AssertionError('foreign owner consulted')) as owner:
            self.assertIsNone(self.terminal(bad));self.assertIsNone(self.download('curve.csv',bad))
            owner.assert_not_called()
        self.reader.p=self.rp
        self.unchanged()

    def test_h16_missing_nonselected_member(self):
        self.fresh_closed()
        (self.artifacts/'action.json').unlink()
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('curve.csv'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])

    def test_h17_steps_parent_replaced(self):
        self.fresh_closed()
        steps=self.folder/'steps';old=self.folder/'old-steps'
        steps.rename(old);steps.mkdir(mode=0o700)
        (old/self.aid).rename(steps/self.aid);old.rmdir()
        self.assertNotEqual(steps.stat().st_ino,self.rp.steps_identity[1])
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('report.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])

    def test_h18_source_identity_drift(self):
        self.fresh_closed()
        bad=replace(self.rp,source_identities=tuple((row[0],row[1]+1,*row[2:]) for row in self.rp.source_identities))
        self.reader.p=bad
        self.assertIsNone(self.terminal(bad));self.assertIsNone(self.download('curve.csv',bad))
        self.reader.p=self.rp;self.unchanged()

    def test_h19_session_drift_after_export(self):
        self.fresh_closed();actual=self.guard.checked_bytes
        session=self.o.observe_session()
        def drift(raw):
            checked=actual(raw)
            self.stack.enter_context(patch.object(self.o,'observe_session',return_value=replace(session,closing=True)))
            return checked
        with patch.object(self.guard,'checked_bytes',drift):
            self.assertIsNone(self.download('curve.svg'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])

    def test_h20_tamper_after_export(self):
        self.fresh_closed();actual=self.guard.checked_bytes
        def drift(raw):
            checked=actual(raw)
            target=self.artifacts/'result.txt';old=target.read_bytes();target.write_bytes(b'X'+old[1:])
            return checked
        with patch.object(self.guard,'checked_bytes',drift):
            self.assertIsNone(self.download('report.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])

    def test_h21_fresh_read_exit_loss(self):
        self.fresh_closed();actual=self.store._transaction;calls=[]
        @contextmanager
        def loss(*a,**kw):
            with actual(*a,**kw) as value:yield value
            calls.append(1)
            if len(calls)==2:raise OSError('synthetic second protected read exit loss')
        with patch.object(self.store,'_transaction',loss):
            self.assertIsNone(self.download('report.md'))
        self.assertEqual(len(calls),2);self.unchanged()

class PumpHistoricalBTests(PumpHistoricalTests):
    diameter=32000
