"""Fresh actual A0 -> READY -> one bounded selected PUMP publication."""
from dataclasses import replace
from contextlib import closing
import hashlib,json,math,sqlite3,time,uuid
from pathlib import Path
from unittest.mock import patch
import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_pump_schema as schema
import security_state as host
import security_control as sc
import execution_authority as authority
import pump_delivery_fixture as recipe
from test_project_mission_pump_claim import PumpReadyTests,PUMP_SHA

class ClaimOwner(execution.PumpClaimOwner):
    def __init__(self,a):
        super().__init__();self.a=a;self.calls=0
    def approved_execution(self):return self.a
    def observe_execution(self):return replace(self.a,session=self.a.binding.owner.observe_session())
    def consume_execution(self,a):
        self.calls+=1
        return execution.PumpPublicationClaimSpent(a) if a is self.a and self.calls==1 else None
class RunOwner(execution.PumpRunOwner):
    def __init__(self,a):self.a=a;self.calls=0;self.lose=False
    def approved_run(self):return self.a
    def observe_run(self):return replace(self.a)
    def consume_run(self,a):
        self.calls+=1
        return execution.PumpRunSpent(a) if a is self.a and self.calls==1 and not self.lose else None

class SelectedPumpTests(PumpReadyTests):
    def setUp(self):
        super().setUp()
        self.ae.export_guard.diagnostic=self.ae.export_guard.checked_text
    def fresh_run(self,*,stale_pair=False):
        r=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual(r.status,'READY')
        pair,_,state=self.snap()
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0])
        permit=self.o.read(c)
        if stale_pair:pair=host.SnapshotPair(pair.ledger_sha256,'0'*64)
        ca=execution.PumpPublicationClaimApproval(self.b,c,a,permit,uuid.uuid4().hex,self.o.observe_session(),
            time.monotonic_ns()+60_000_000_000,pair,hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),PUMP_SHA,schema.INPUT_PINS,'')
        self.x=ClaimOwner(ca)
        provisional=execution.PumpPublicationClaimBinding(self.x,ca)
        ra=execution.PumpRunApproval(provisional,uuid.uuid4().hex,time.monotonic_ns()+60_000_000_000,recipe.PINS,recipe.source_identities())
        self.a=replace(ca,run_sha256=execution.pump_run_digest(ra));self.x.a=self.a
        self.eb=execution.bind_pump_publication_claim(self.x,self.a)
        self.ra=replace(ra,binding=self.eb);self.ro=RunOwner(self.ra)
        self.assertEqual(execution.pump_run_digest(self.ra),self.a.run_sha256)
        return r
    def test_b01_actual_full(self):
        r=self.fresh_run();before=self.snap()
        mission=self.folder/'mission.md';raw=mission.read_bytes();inode=mission.stat().st_ino
        with patch.object(recipe,'verify_pure',wraps=recipe.verify_pure) as producer:
            v=execution.run_pump(self.ro,self.ra)
        self.assertEqual((v.status,v.execution,v.mission_id),('PUMP_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',r.mission_id))
        self.assertEqual(producer.call_count,1)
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
        self.assertIsNone(m['report']);self.assertEqual(rec['role'],'evidence')
        self.assertEqual({x['path'].split('/')[-1] for x in rec['files']},{'action.json','curve.csv','curve.svg','report.md','verification.json','result.txt'})
        for x in rec['files']:
            b=(self.folder/x['path']).read_bytes()
            self.assertEqual((len(b),hashlib.sha256(b).hexdigest()),(x['size'],x['sha256']))
        folder=self.folder/'steps'/rec['action_id']
        rows=[tuple(map(float,line.split(','))) for line in (folder/'curve.csv').read_text().splitlines()[1:]]
        self.assertEqual(len(rows),5)
        d=self.diameter/1e6
        for i,row in enumerate(rows):
            q=i*.5/3600
            h=8+(.025*30/d+5)*8*q*q/(math.pi**2*9.81*d**4)
            self.assertAlmostEqual(row[0],i*.5,places=11)
            self.assertAlmostEqual(row[4],h,places=9)
            self.assertAlmostEqual(row[5],998*9.81*q*h,places=9)
            self.assertAlmostEqual(row[6],998*9.81*q*h/.65,places=9)
        expected=(10.2849896312,86.063210928) if self.diameter==25000 else (8.69162028856,72.7301414023)
        self.assertAlmostEqual(rows[-1][4],expected[0],places=9);self.assertAlmostEqual(rows[-1][6],expected[1],places=9)
        if self.diameter==25000:
            for n in ('curve.csv','curve.svg','report.md'):
                self.assertEqual((folder/n).read_bytes(),(Path(__file__).resolve().parents[1]/'docs/examples/nz533-pump-engineering'/n).read_bytes())
        else:
            for n in ('curve.csv','curve.svg','report.md'):
                self.assertNotEqual((folder/n).read_bytes(),(Path(__file__).resolve().parents[1]/'docs/examples/nz533-pump-engineering'/n).read_bytes())
        self.assertEqual(execution.run_pump(self.ro,self.ra),execution.UNCERTAIN)
        self.assertEqual((self.ro.calls,self.x.calls),(1,1))
        print('PUMP',self.diameter,r.project_id,r.conversation_id,r.mission_id,'H/P',rows[-1][4],rows[-1][6],'PAIR',after[0],'RECEIPT',rec['terminal_state'],rec['record_sha256'],[(x['path'].split('/')[-1],x['size'],x['sha256']) for x in rec['files']])
    def test_b02_wrong_scope_and_no_claim_only(self):
        self.fresh_run();before=self.snap()
        self.assertEqual(execution._claim_selected(self.eb,self.a),execution.HOLD)
        for a in (replace(self.ra,pins=()),replace(self.ra,recipe='other'),replace(self.ra,source_identities=()),replace(self.ra,consent_id='8'*32)):
            self.ro.a=a
            self.assertEqual(execution.run_pump(self.ro,a),execution.HOLD)
        self.ro.a=self.ra
        self.assertEqual(self.snap(),before);self.assertEqual((self.ro.calls,self.x.calls),(0,0))
    def test_b03_stop(self):
        self.fresh_run();before=self.f.marker.read_bytes();authority._STOP.set()
        self.assertEqual(execution.run_pump(self.ro,self.ra),execution.HOLD)
        self.assertEqual(self.f.marker.read_bytes(),before);self.assertEqual(self.ro.calls,0)
    def test_b04_consume_loss(self):
        self.fresh_run();before=self.f.marker.read_bytes();self.ro.lose=True
        self.assertEqual(execution.run_pump(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.f.marker.read_bytes(),before)
        self.assertEqual((self.ro.calls,self.x.calls),(1,0))
    def test_b05_stop_mid_capture(self):
        self.fresh_run()
        actual=self.ae.safe.write_snapshot
        def stop(root,name,raw,**kw):
            result=actual(root,name,raw,**kw)
            if name.endswith('/curve.csv'):authority._STOP.set()
            return result
        with patch.object(self.ae.safe,'write_snapshot',stop):
            self.assertEqual(execution.run_pump(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state,transport_started FROM executions').fetchall(),[('started',0)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
        self.assertFalse(any(self.folder.glob('steps/*/curve.svg')))
    def test_b06_wrong_args(self):
        self.fresh_run()
        original=self.ae.validate
        def wrong(m,raw,**kw):
            raw=json.loads(json.dumps(raw));raw['args']['parameters']['diameter_um']+=1
            return original(m,raw,**kw)
        with patch.object(self.ae,'validate',wrong):
            self.assertEqual(execution.run_pump(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM executions').fetchone(),(0,))
    def test_b07_tamper_after_capture(self):
        self.fresh_run()
        actual=self.ae.finish_action
        def tamper(mid,aid,*a,**kw):
            p=self.folder/'steps'/aid/'curve.csv'
            raw=p.read_bytes()
            p.write_bytes(raw[:-1]+b'x')
            return actual(mid,aid,*a,**kw)
        with patch.object(self.ae,'finish_action',tamper):
            self.assertEqual(execution.run_pump(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('started',)])

    def test_b08_foreign_mixed_before_effect(self):
        self.fresh_run();before=self.snap()
        foreign=replace(self.eb,approval=replace(self.a,claim=replace(self.a.claim,project_id=self.q)))
        proposed=replace(self.ra,binding=foreign)
        with patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root:
            self.ro.a=proposed
            self.assertEqual(execution.run_pump(self.ro,proposed),execution.HOLD)
            root.assert_not_called()
        self.ro.a=self.ra
        self.server._project_mission_research_http_fixture=None
        with patch.object(self.store,'_scope',side_effect=AssertionError('root touched')) as root:
            self.assertEqual(execution.run_pump(self.ro,self.ra),execution.HOLD)
            root.assert_not_called()
        del self.server._project_mission_research_http_fixture
        self.assertEqual(self.snap(),before);self.assertEqual((self.ro.calls,self.x.calls),(0,0))
        self.assertFalse((self.folder/'steps').exists())

    def test_b09_stale_independent_pair(self):
        self.fresh_run(stale_pair=True);before=self.snap()
        self.assertEqual(execution.run_pump(self.ro,self.ra),execution.HOLD)
        self.assertEqual(self.snap(),before)
        self.assertEqual((self.ro.calls,self.x.calls),(0,0));self.assertFalse((self.folder/'steps').exists())

class SelectedPumpBTests(SelectedPumpTests):
    diameter=32000
