"""Fresh independently approved SOFTWARE publication fixture, no emitted execution."""
from dataclasses import replace
import hashlib,json,time,sys
from pathlib import Path
from unittest.mock import patch
import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_software_schema as sw_schema
import security_state as host
import security_control as sc
import execution_authority as authority
import software_delivery_fixture as recipe
from test_project_mission_software_claim import SoftwareClaimTests,ClaimOwner,SOFTWARE_SHA

PINS=((5653,'4b2b5798be45b379679009491395737a2803233b0422a630f181155fed3400ae'),
      (6428,'406f82bee5f3714567d36d6312c76b491eade1b429d81b342127e614128cc5c4'),
      (2130,'934df951cc6b3385eb83ed1bbf3a77053d5d5c5e34f49f810840195c5afbb73c'),
      (6415,'487974f6a4dd333cbf9a9c44c5e925aabfe40e1bfb51c26be76ef69aa3ab2d12'),
      (2135,'24c4be5bce1f2eda974971a6aafb61aabb6b61be710a7bff15965b018c14cd8c'),
      (9573,'0f50335041db2e9e181aebd65615cb7b542cba4ce8d12e29e7fa7745d0ff89d4'))
class RunOwner(execution.RunOwner):
    def __init__(self,a):self.a=a;self.calls=0;self.lose=False
    def approved_run(self):return self.a
    def observe_run(self):return replace(self.a)
    def consume_run(self,a):
        self.calls+=1
        return execution.SoftwareRunSpent(a) if a is self.a and self.calls==1 and not self.lose else None

class SelectedSoftwareTests(SoftwareClaimTests):
    def setUp(self):
        super().setUp()
        self.ae.export_guard.diagnostic=self.ae.export_guard.checked_text
    def fresh_run(self):
        r=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual(r.status,'READY')
        pair,_,state=self.snap()
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0])
        permit=self.o.read(c)
        ca=execution.SoftwareClaimApproval(self.b,c,a,permit,'e'*32,self.o.observe_session(),
            time.monotonic_ns()+60_000_000_000,pair,hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),SOFTWARE_SHA,PINS[0][1])
        self.x=ClaimOwner(ca)
        provisional=execution.SoftwareClaimBinding(self.x,ca)
        files=tuple(Path(__file__).resolve().parents[1]/name for name in ('software_csv_validator.py','tests/test_software_csv_validator.py','docs/examples/software-csv-validator/README.md'))
        def signature(p):
            x=p.lstat();return x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns
        ra=execution.SoftwareRunApproval(provisional,'9'*32,time.monotonic_ns()+60_000_000_000,PINS,tuple(signature(p) for p in files))
        self.a=replace(ca,run_sha256=execution.software_run_digest(ra));self.x.a=self.a
        self.eb=execution.bind_software_claim(self.x,self.a)
        self.ra=replace(ra,binding=self.eb);self.ro=RunOwner(self.ra)
        self.assertEqual(execution.software_run_digest(self.ra),self.a.run_sha256)
        return r
    def test_b01_actual_full(self):
        r=self.fresh_run();before=self.snap()
        mission=self.folder/'mission.md';raw=mission.read_bytes();inode=mission.stat().st_ino
        v=execution.run_software(self.ro,self.ra)
        self.assertEqual((v.status,v.execution,v.mission_id),('ARTIFACTS_VERIFIED_CLI_HOLD','PAUSED_NO_FURTHER_DISPATCH',r.mission_id))
        after=self.snap();self.assertEqual(after[1],before[1]);self.assertEqual(after[2][4],before[2][4])
        self.assertEqual((mission.read_bytes(),mission.stat().st_ino),(raw,inode))
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['status'],m['used']),('paused',{'steps':1,'local':0,'cloud':0,'tool':1}))
            self.assertEqual(db.execute('SELECT state,cleanup,observed_calls,observed_tokens,transport_started,effect_binding,quota_receipt FROM executions').fetchall(),[('succeeded',1,0,0,0,None,None)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT * FROM execution_activity').fetchall(),[])
            self.assertEqual(len(db.execute('SELECT * FROM agent_events').fetchall()),7)
            rec=json.loads(db.execute('SELECT result_binding FROM executions').fetchone()[0])
        for x in rec['files']:
            b=(self.folder/x['path']).read_bytes()
            self.assertEqual((len(b),hashlib.sha256(b).hexdigest()),(x['size'],x['sha256']))
        print('ACTUAL MID',r.mission_id,'PAIR',after[0],'RECEIPT',rec['terminal_state'],rec['record_sha256'],[(x['path'].split('/')[-1],x['size'],x['sha256']) for x in rec['files']])
        self.assertNotEqual(execution.run_software(self.ro,self.ra).status,'ARTIFACTS_VERIFIED_CLI_HOLD')
    def test_b02_wrong_pins_and_old_claim(self):
        self.fresh_run();before=self.snap()
        self.assertEqual(execution.claim_software(self.eb,self.a),execution.HOLD)
        for a in (replace(self.ra,pins=PINS[:-1]),replace(self.ra,consent_id='8'*32),replace(self.ra,recipe='other'),replace(self.ra,source_identities=())):
            self.ro.a=a
            self.assertEqual(execution.run_software(self.ro,a),execution.HOLD)
        self.ro.a=self.ra
        self.assertEqual(self.snap(),before);self.assertEqual((self.ro.calls,self.x.calls),(0,0))
    def test_b03_stop(self):
        self.fresh_run();before=self.f.marker.read_bytes();authority._STOP.set()
        self.assertEqual(execution.run_software(self.ro,self.ra),execution.HOLD)
        self.assertEqual(self.f.marker.read_bytes(),before);self.assertEqual(self.ro.calls,0)
    def test_b04_consume_loss(self):
        self.fresh_run();before=self.f.marker.read_bytes();self.ro.lose=True
        self.assertEqual(execution.run_software(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.f.marker.read_bytes(),before)
        self.assertEqual((self.ro.calls,self.x.calls),(1,0))
    def test_b05_reviewed_bytes_vectors(self):
        out=dict(recipe.verify_pure(PINS))
        self.assertEqual(set(out),{'validator.py','test_validator.py','README.md','verification.json','result.txt'})
        for name,pin in zip(('validator.py','test_validator.py','README.md'),(PINS[0],PINS[3],PINS[4])):
            self.assertEqual((len(out[name]),hashlib.sha256(out[name]).hexdigest()),pin)
        v=json.loads(out['verification.json'])
        self.assertEqual([x.get('rows',x.get('reason')) for x in v['observations']],
           [2,1,'HEADER','DUPLICATE_ID','QUANTITY','QUANTITY','ITEM_ID','FIELD_COUNT','FRAMING','FRAMING','ENCODING','SIZE','ROW_COUNT','ROW_COUNT'])
        self.assertEqual(v['cli'],'CLI_EXECUTION_NOT_RUN')
        with self.assertRaises(ValueError):recipe.reviewed_files(PINS[:-1])
        import software_csv_validator as trusted
        # A wrong typed result cannot certify a recipe. Stub only negative test.
        with patch.object(trusted,'_quantity',return_value=False):
            with self.assertRaises(ValueError):recipe.verify_pure(PINS)

    def test_b06_stop_mid_artifact(self):
        self.fresh_run()
        actual=self.ae.safe.write_snapshot
        def stopped(root,name,raw,**kw):
            result=actual(root,name,raw,**kw)
            if name.endswith('/validator.py'):authority._STOP.set()
            return result
        with patch.object(self.ae.safe,'write_snapshot',stopped):
            self.assertEqual(execution.run_software(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        self.assertEqual((self.ro.calls,self.x.calls),(1,1))
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state,transport_started FROM executions').fetchall(),[('started',0)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
        self.assertFalse(any(self.folder.glob('steps/*/test_validator.py')))
    def test_b07_collision_denied(self):
        self.fresh_run()
        actual=self.ae.safe.write_snapshot
        def collide(root,name,raw,**kw):
            if name.endswith('/validator.py'):
                target=Path(root)/name
                with target.open('xb') as f:f.write(b'collision')
            return actual(root,name,raw,**kw)
        with patch.object(self.ae.safe,'write_snapshot',collide):
            self.assertEqual(execution.run_software(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        files=list(self.folder.glob('steps/*/validator.py'))
        self.assertEqual(len(files),1);self.assertEqual(files[0].read_bytes(),b'collision')
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('started',)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
    def test_b08_tamper_before_finalization(self):
        self.fresh_run();actual=self.ae.finish_action
        def tampered(mid,aid,*args,**kw):
            (self.folder/'steps'/aid/'validator.py').write_bytes(b'tampered')
            return actual(mid,aid,*args,**kw)
        with patch.object(self.ae,'finish_action',tampered):
            self.assertEqual(execution.run_software(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('started',)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
    def test_b09_wrong_action_and_scope(self):
        self.fresh_run();actual=self.ae.admit_action
        def wrong(mid,a,*,_run=None):
            for bad in ({**a,'args':{'recipe':'other'}},{**a,'kind':'calculate'}):
                with self.assertRaises((sc.SecurityDenied,__import__('project_scope').ScopeError)):actual(mid,bad,_run=_run)
            with self.assertRaises((sc.SecurityDenied,__import__('project_scope').ScopeError)):actual('a'*32,a,_run=_run)
            return actual(mid,a,_run=_run)
        with patch.object(self.ae,'admit_action',wrong):
            self.assertEqual(execution.run_software(self.ro,self.ra).status,'ARTIFACTS_VERIFIED_CLI_HOLD')
    def test_b10_anchor_ack_loss(self):
        self.fresh_run();actual=host.write_anchor
        def lost(path,pair):
            actual(path,pair)
            # actual durable anchor publication loses acknowledgement; never reset.
            if self.x.calls==1:raise OSError('synthetic anchor ack loss')
        with patch.object(host,'write_anchor',lost):
            self.assertEqual(execution.run_software(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertEqual((self.ro.calls,self.x.calls),(1,1))
        self.assertNotEqual(execution.run_software(self.ro,self.ra).status,'ARTIFACTS_VERIFIED_CLI_HOLD')

    def test_b11_terminal_readback_loss(self):
        self.fresh_run();actual=self.ae.tools.verified_record
        def lost(*a,**kw):
            actual(*a,**kw)
            raise OSError('synthetic terminal readback acknowledgement lost')
        with patch.object(self.ae.tools,'verified_record',lost):
            self.assertEqual(execution.run_software(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state,cleanup FROM executions').fetchall(),[('succeeded',1)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT * FROM execution_activity').fetchall(),[])
        self.assertNotEqual(execution.run_software(self.ro,self.ra).status,'ARTIFACTS_VERIFIED_CLI_HOLD')
