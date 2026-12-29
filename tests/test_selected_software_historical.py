"""Fresh actual Gate B plus independent read-only SOFTWARE historical boundary."""
from contextlib import contextmanager, closing
from dataclasses import replace
import hashlib,json,os,sqlite3,time
from pathlib import Path
from unittest.mock import patch
import project_mission_execution as execution
import project_mission_handoff_schema as mh
import project_mission_software_schema as sw_schema
import security_state as host
import security_control as sc
import execution_authority as authority
import software_delivery_fixture as recipe
from project_scope import ScopeError
from test_selected_software_delivery import SelectedSoftwareTests,PINS

NAMES=('validator.py','test_validator.py','README.md','verification.json')
EXPECTED=dict(zip(NAMES,(PINS[0],PINS[3],PINS[4],
    (1245,'4ce7517f2ecb8a301e09a57357b8408953c70a6dcd3c20043c810c614e8a01cc'))))

class ReadOwner(execution.SoftwareArtifactReadOwner):
    def __init__(self,p):self.p=p;self.observations=0
    def approved_artifacts(self):return self.p
    def observe_artifacts(self):
        self.observations+=1
        return replace(self.p)

class SoftwareHistoricalTests(SelectedSoftwareTests):
    def fresh_closed(self):
        ready=self.fresh_run()
        self.assertEqual(execution.run_software(self.ro,self.ra).status,'ARTIFACTS_VERIFIED_CLI_HOLD')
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
        files=tuple(Path(__file__).resolve().parents[1]/name for name in ('software_csv_validator.py','tests/test_software_csv_validator.py','docs/examples/software-csv-validator/README.md'))
        def signature(p):
            x=p.lstat();return x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns
        self.rp=execution.SoftwareArtifactReadPermit(self.b,self.original,self.f.pin,a,pair,
            hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),state[6][0][4],eid,self.aid,
            rec['record_sha256'],tuple(signature(p) for p in files),'8'*32,time.monotonic_ns()+60_000_000_000)
        self.reader=ReadOwner(self.rp)
        self.initial=self.snapshot()
    def snapshot(self):
        pair,rows,state=self.snap()
        return (pair,rows,state,self.f.marker.read_bytes(),self.f.path.read_bytes(),
                tuple((name,(self.artifacts/name).stat().st_ino,(self.artifacts/name).read_bytes())
                      for name in sorted(p.name for p in self.artifacts.iterdir())),
                (self.folder/'mission.md').read_bytes(),(self.folder/'mission.md').stat().st_ino)
    def terminal(self,p=None,owner=None,project=None,conversation=None,mid=None):
        return execution.software_terminal(owner or self.reader,self.b,p or self.rp,
            self.p if project is None else project,self.c if conversation is None else conversation,self.mid if mid is None else mid)
    def download(self,name,p=None,owner=None,project=None,conversation=None,mid=None):
        return execution.software_download(owner or self.reader,self.b,p or self.rp,
            self.p if project is None else project,self.c if conversation is None else conversation,self.mid if mid is None else mid,name)
    def unchanged(self):
        self.assertEqual(self.snapshot(),self.initial)
        self.assertNotIn(self.f.pin,execution._RUNS)
        self.assertNotIn(self.f.pin,execution._HISTORICAL_SOFTWARE)
        self.assertEqual((self.ro.calls,self.x.calls),(1,1))
    def test_h01_actual_four_returns(self):
        self.fresh_closed()
        proof=self.terminal()
        self.assertIs(type(proof),execution.SoftwareTerminalProof)
        self.assertEqual((proof.status,proof.execution,proof.used,proof.events,proof.receipts,proof.artifacts,proof.captured_files,proof.operational_authority),
            ('ARTIFACTS_VERIFIED_CLI_HOLD','PAUSED_NO_FURTHER_DISPATCH',(1,1,0,0),7,1,4,6,False))
        self.unchanged()
        captured={}
        for name in NAMES:
            raw=self.download(name)
            self.assertIs(type(raw),bytes)
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),EXPECTED[name])
            self.assertEqual(raw,(self.artifacts/name).read_bytes())
            captured[name]=raw;self.unchanged()
        v=json.loads(captured['verification.json'])
        self.assertEqual([x.get('rows',x.get('reason')) for x in v['observations']],
           [2,1,'HEADER','DUPLICATE_ID','QUANTITY','QUANTITY','ITEM_ID','FIELD_COUNT','FRAMING','FRAMING','ENCODING','SIZE','ROW_COUNT','ROW_COUNT'])
        self.assertEqual(v['cli'],'CLI_EXECUTION_NOT_RUN')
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
                self.assertIsNone(self.terminal(**kw));self.assertIsNone(self.download('validator.py',**kw))
            for name in ('action.json','result.txt','../validator.py','steps/'+self.aid+'/validator.py','README.MD','x.py',None):
                self.assertIsNone(self.download(name))
            # A coherently forged foreign permit cannot move the actual
            # independently selected binding to another project or conversation.
            forged=replace(self.rp,original=replace(self.original,claim=replace(self.original.claim,project_id=self.q,conversation_id=self.d)))
            self.assertIsNone(self.terminal(forged,project=self.q,conversation=self.d))
            self.assertIsNone(self.download('validator.py',forged,project=self.q,conversation=self.d))
            owner.assert_not_called();db.assert_not_called();root.assert_not_called();file.assert_not_called()
        self.unchanged()
    def test_h03_wrong_independent_proof(self):
        self.fresh_closed()
        for bad in (replace(self.rp,expires_ns=0),replace(self.rp,source_identities=()),
                    replace(self.rp,execution_claim_sha256='0'*64),replace(self.rp,record_sha256='0'*64),
                    replace(self.rp,execution_id='a'*32),replace(self.rp,action_id='b'*32),
                    replace(self.rp,anchor_sha256='0'*64),replace(self.rp,association=replace(self.rp.association,file_identity='0:0:0'))):
            self.reader.p=bad
            self.assertIsNone(self.terminal(bad));self.assertIsNone(self.download('validator.py',bad))
        self.reader.p=self.rp
        self.assertIsNone(self.terminal(owner=self.ro))
        self.unchanged()
    def test_h04_read_scope_cannot_execute(self):
        self.fresh_closed()
        actual=sc.SecurityControl.result_receipt
        calls=[]
        def checked(control,mid,eid,aid,role):
            scope=execution._HISTORICAL_SOFTWARE.get(self.f.pin)
            self.assertIs(type(scope),execution._HistoricalSoftware)
            self.assertNotIn(self.f.pin,execution._RUNS)
            if not calls:
                calls.append(1)
                req=sc.ExecutionRequest.create(mid,'software_publish_v1',{})
                for fn,args in ((control.reserve,(req,)),(control.dispatch,(None,req)),(control.activity,()),
                                (control.revoke_mission,(mid,)),(control.begin_transport,(eid,mid,'',False)),
                                (control.seal_autonomous_result,(mid,eid,aid,'software_publish_v1','succeeded','evidence',{},[],(1,1),{})),
                                (actual,(control,mid,'a'*32,aid,'evidence'))):
                    with self.assertRaises((ScopeError,sc.SecurityDenied)):fn(*args)
                with self.assertRaises((ScopeError,sc.SecurityDenied)):
                    execution._run_current(scope)
                with self.assertRaises((ScopeError,sc.SecurityDenied)):
                    execution._run_connect(scope,self.f.path,'software_dispatch',self.f.pin)
                with self.assertRaises((ScopeError,sc.SecurityDenied)):
                    self.ae.begin_decision(mid,_run=scope)
            return actual(control,mid,eid,aid,role)
        with patch.object(sc.SecurityControl,'result_receipt',checked):
            self.assertEqual(self.download('validator.py'),(self.artifacts/'validator.py').read_bytes())
        self.assertEqual(calls,[1]);self.unchanged()
    def test_h05_other_member_tamper(self):
        self.fresh_closed()
        (self.artifacts/'result.txt').write_bytes(b'tampered')
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('validator.py'))
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3])
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_h06_extra_inventory(self):
        self.fresh_closed()
        (self.artifacts/'extra.txt').write_bytes(b'extra')
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('README.md'))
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
            self.assertIsNone(self.download('validator.py'))
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3]);self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertNotIn(self.f.pin,execution._HISTORICAL_SOFTWARE)
    def test_h09_owner_drift_during_export(self):
        self.fresh_closed();actual=self.ae.export_guard.checked_bytes
        def drift(raw):
            checked=actual(raw);self.reader.p=replace(self.rp);return checked
        with patch.object(self.ae.export_guard,'checked_bytes',drift):
            self.assertIsNone(self.download('README.md'))
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3]);self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_h10_read_exit_loss(self):
        self.fresh_closed();actual=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with actual(*a,**kw) as db:yield db
            raise OSError('synthetic checked read exit loss')
        with patch.object(host,'read_transaction',lost):
            self.assertIsNone(self.download('validator.py'))
        self.assertEqual(self.f.marker.read_bytes(),self.initial[3]);self.assertEqual(self.f.path.read_bytes(),self.initial[4])
        self.assertNotIn(self.f.pin,execution._HISTORICAL_SOFTWARE)
    def test_h11_anchor_drift_during_export(self):
        self.fresh_closed();actual=self.ae.export_guard.checked_bytes
        def drift(raw):
            checked=actual(raw);self.f.marker.write_bytes(b'changed');return checked
        with patch.object(self.ae.export_guard,'checked_bytes',drift):
            self.assertIsNone(self.download('validator.py'))
        self.assertEqual(self.f.marker.read_bytes(),b'changed');self.assertEqual(self.f.path.read_bytes(),self.initial[4])
    def test_h12_a1_cannot_read(self):
        r=self.prepared()
        self.assertEqual(execution.claim_software(self.eb,self.a).status,'CLAIMED')
        self.mid=r.mission_id;pair,_,state=self.snap()
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0]);original=self.o.read(c)
        self.rp=execution.SoftwareArtifactReadPermit(self.b,original,self.f.pin,a,pair,
            hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),state[6][0][4],
            'b'*32,'c'*32,'f'*64,recipe.source_identities(),'8'*32,time.monotonic_ns()+60_000_000_000)
        self.reader=ReadOwner(self.rp)
        before=self.snap()
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('validator.py'))
        self.assertEqual(self.snap(),before)

    def test_h13_export_denied(self):
        self.fresh_closed()
        with patch.object(self.ae.export_guard,'checked_bytes',side_effect=ValueError('export refused')):
            self.assertIsNone(self.download('validator.py'))
        self.unchanged()

    def test_h14_original_read_permit_drift(self):
        self.fresh_closed();before=self.f.marker.read_bytes()
        self.o.read(self.original.claim)  # independently observed old read replaced
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('validator.py'))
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
            self.assertIsNone(self.terminal(bad));self.assertIsNone(self.download('validator.py',bad))
            owner.assert_not_called()
        self.reader.p=self.rp
        self.unchanged()

    def test_h16_missing_nonselected_member(self):
        self.fresh_closed()
        (self.artifacts/'action.json').unlink()
        self.assertIsNone(self.terminal());self.assertIsNone(self.download('validator.py'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[4])
