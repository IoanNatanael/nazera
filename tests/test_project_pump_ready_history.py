"""Fresh same-pin input, actual calculation and separately approved C read."""
from contextlib import contextmanager, closing, ExitStack
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import hashlib, json, math, sqlite3, time, uuid, os

from test_project_pump_ready_closure import ClosureTests,run_lane,execution,host,recipe
from test_selected_pump_historical import GOLD, RESULT, NAMES
import project_pump_ready_history as history
import project_pump_input as api
import project_pump_input_ready as ready
import execution_authority as authority

class CReader(history.HistoryOwner):
    def __init__(self,p):self.p=p;self.hook=None
    def approved_history(self):return self.p
    def observe_history(self):
        if self.hook:self.hook()
        return replace(self.p)

class HistoryTests(ClosureTests):
    def completed(self):
        self.setup_run()
        self.producer=self.stack.enter_context(patch.object(recipe,'verify_pure',wraps=recipe.verify_pure))
        result=self.invoke()
        self.assertEqual(result.status,'PUMP_ARTIFACTS_VERIFIED')
        self.assertEqual(self.producer.call_count,1)
        self.stack.enter_context(patch.object(recipe,'_module',side_effect=AssertionError('producer import in C')))
        self.addCleanup(lambda:self.assertEqual(self.producer.call_count,1))
        self.pin=self.f.pin
        self.t=history._TERMINALS[self.pin]
        self.mid=result.mission_id;self.w=self.t.witness
        self.artifacts=self.folder/'steps'/self.w.aid
        x=self.t.envelope.proof
        # The independent fixture authority observes actual read-only DB state,
        # not a re-executed producer or an adopted earlier terminal fixture.
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            row=db.execute('SELECT id,result_binding FROM executions').fetchone()
            rec=json.loads(row[1])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT * FROM execution_activity').fetchall(),[])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM agent_events').fetchone(),(7,))
            self.assertEqual(db.execute('SELECT state,cleanup,observed_calls,observed_tokens,transport_started,effect_binding,quota_receipt FROM executions').fetchall(),[('succeeded',1,0,0,0,None,None)])
        self.assertEqual(row[0],self.w.eid)
        self.assertEqual(rec['record_sha256'],self.w.record_sha256)
        self.assertEqual(host._decode_anchor(self.f.marker.read_bytes()),self.t.pair)
        q=execution.PumpArtifactReadPermit(x.binding,self.t.envelope.read.original,self.pin,x.association,self.t.pair,
            hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),self.t.claim_digest,row[0],rec['action_id'],
            rec['record_sha256'],recipe.source_identities(),(self.artifacts.parent.stat().st_dev,self.artifacts.parent.stat().st_ino),
            self.w,self.eb,uuid.uuid4().hex,min(self.t.envelope.read.expires_ns,self.t.envelope.expires_ns))
        self.cp=history.HistoryPermit(self.t,q);self.cr=CReader(self.cp)
        self.initial=self.parity()
    def parity(self):
        return (self.f.path.stat().st_ino,self.f.path.read_bytes(),self.f.marker.read_bytes(),
                self.mission.stat().st_ino,self.mission.read_bytes(),tuple((f.name,f.stat().st_ino,f.read_bytes()) for f in sorted(self.artifacts.iterdir())))
    def term(self,p=None,owner=None,project=None,conversation=None,mid=None):
        return history.terminal(owner or self.cr,p or self.cp,self.p if project is None else project,
                                self.c if conversation is None else conversation,self.mid if mid is None else mid)
    def get_artifact(self,name):
        return history.download(self.cr,self.cp,self.p,self.c,self.mid,name)
    def unchanged(self):
        self.assertEqual(self.parity(),self.initial)
        self.assertEqual((self.saver.calls,self.o.calls,self.runner.calls,self.x.calls,self.producer.call_count),(1,1,1,1,1))
        self.assertNotIn(self.pin,execution._RUNS)
        self.assertNotIn(self.pin,execution._PUMP_PENDING)
        self.assertNotIn(self.pin,execution._HISTORICAL_PUMP)
        self.assertNotIn(self.pin,history._ACTIVE)
        self.assertIs(history._TERMINALS[self.pin],self.t)
        self.assertFalse(self.ctx.active)
    def test_c01_actual_four_returns(self):
        self.completed()
        proof=self.term()
        print('TERMINAL',proof)
        self.assertIs(type(proof),execution.PumpTerminalProof)
        self.assertEqual((proof.status,proof.execution,proof.used,proof.events,proof.receipts,proof.artifacts,proof.captured_files,proof.operational_authority),
            ('PUMP_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',(1,1,0,0),7,1,4,6,False))
        self.unchanged()
        captured={}
        for name in NAMES:
            b=self.get_artifact(name)
            self.assertIs(type(b),bytes)
            self.assertEqual((len(b),hashlib.sha256(b).hexdigest()),GOLD[self.diameter][name])
            self.assertEqual(b,(self.artifacts/name).read_bytes())
            sample=Path(__file__).resolve().parents[1]/'docs/examples/nz538-selected-pump'/('a' if self.diameter==25000 else 'b')/name
            self.assertEqual(b,sample.read_bytes())
            captured[name]=b
            self.unchanged()
        rows=[tuple(map(float,l.split(','))) for l in captured['curve.csv'].decode().splitlines()[1:]]
        self.assertEqual(len(rows),5)
        for i,row in enumerate(rows):
            q=i*.5/3600;d=self.diameter/1e6
            h=8+(.025*30/d+5)*8*q*q/(math.pi**2*9.81*d**4)
            self.assertAlmostEqual(row[0],i*.5,places=11)
            self.assertAlmostEqual(row[4],h,places=9)
            self.assertAlmostEqual(row[5],998*9.81*q*h,places=9)
            self.assertAlmostEqual(row[6],998*9.81*q*h/.65,places=9)
        self.assertEqual((proof.head_m,proof.hydraulic_w,proof.shaft_w),rows[-1][4:7])
        for path,size,sha,role,dev,ino in self.w.entries:
            f=self.folder/path;raw=f.read_bytes();st=f.stat()
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),dict(GOLD[self.diameter],**{'result.txt':RESULT})[f.name])
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest(),st.st_dev,st.st_ino),(size,sha,dev,ino))
        self.assertEqual(self.term(),proof)
        self.assertEqual(self.get_artifact('report.md'),captured['report.md'])
        self.unchanged()
        out=Path(os.environ['TMPDIR']).parent/'returned'
        out.mkdir(mode=0o700)
        for name,b in captured.items():(out/name).write_bytes(b)
        print('CAPTURE',self.diameter,sum(map(len,captured.values())),[(n,len(b),hashlib.sha256(b).hexdigest()) for n,b in captured.items()])
    def test_c02_foreign_and_forged_before_io(self):
        self.completed()
        with patch.object(self.cr,'approved_history',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as rd:
            for kw in ({'project':'1'*32},{'conversation':'2'*32},{'mid':'3'*32},{'p':replace(self.cp,terminal=replace(self.t))}):
                self.assertIsNone(self.term(**kw))
            self.assertIsNone(self.get_artifact('../report.md'))
            self.assertIsNone(self.get_artifact('action.json'))
            own.assert_not_called();rd.assert_not_called()
        self.unchanged()
    def test_c03_distinct_owner_replay_expiry(self):
        self.completed()
        self.assertIsNone(self.term(owner=self.runner))
        expired=replace(self.cp,original=replace(self.cp.original,expires_ns=time.monotonic_ns()-1))
        self.assertIsNone(self.term(expired,CReader(expired)))
        self.assertIsNotNone(self.term())
        self.assertIsNone(self.term(owner=CReader(self.cp)))
        copied=replace(self.cp)
        self.assertIsNone(self.term(copied,CReader(copied)))
        self.unchanged()
    def test_c04_nested_and_raw_denied(self):
        self.completed()
        def nested():
            self.assertIsNone(self.term())
            self.assertIsNone(execution.pump_terminal(self.cr,self.cp.original.binding,self.cp.original,self.p,self.c,self.mid))
            with self.assertRaises(Exception):
                with host.read_transaction(self.f.path,fixture=self.pin,reference=self.t.pair,require_reference=True):pass
            with self.assertRaises(Exception):host.connect(self.f.path,must_exist=True,fixture=self.pin,component='pump_dispatch')
        self.cr.hook=nested
        self.assertIsNotNone(self.term())
        self.cr.hook=None
        self.unchanged()
    def test_c05_sticky_marker(self):
        self.completed()
        marker=getattr(self.server,api.READ_ATTR)
        delattr(self.server,api.READ_ATTR)
        self.assertIsNone(self.term())
        setattr(self.server,api.READ_ATTR,marker)
        self.assertIsNone(self.term())
        self.assertTrue(self.ctx.invalid)
        self.unchanged()
    def test_c06_nonrequested_tamper(self):
        self.completed()
        (self.artifacts/'result.txt').write_bytes(b'x'*66)
        self.assertIsNone(self.get_artifact('curve.csv'))
        self.assertIsNone(self.term())
        self.assertEqual(self.initial[:5],self.parity()[:5])
    def test_c07_extra_inventory(self):
        self.completed()
        (self.artifacts/'extra.txt').write_bytes(b'x')
        self.assertIsNone(self.get_artifact('report.md'))
        self.assertEqual(self.initial[:5],self.parity()[:5])
    def test_c08_same_bytes_inode(self):
        self.completed()
        f=self.artifacts/'action.json';b=f.read_bytes();f.rename(self.artifacts/'old')
        f.write_bytes(b);(self.artifacts/'old').unlink()
        self.assertIsNone(self.term())
    def test_c09_export_refusal(self):
        self.completed()
        with patch.object(self.guard,'permitted',return_value=False):
            self.assertIsNone(self.get_artifact('curve.svg'))
        self.unchanged()
    def test_c10_stop_during_export(self):
        self.completed()
        actual=self.guard.permitted
        def stop(*a,**kw):
            authority._STOP.set()
            return actual(*a,**kw)
        with patch.object(self.guard,'permitted',stop):self.assertIsNone(self.get_artifact('report.md'))
        self.unchanged()
    def test_c11_owner_drift_during_export(self):
        self.completed()
        actual=self.guard.permitted
        def drift(*a,**kw):
            self.cr.p=replace(self.cp)
            return actual(*a,**kw)
        with patch.object(self.guard,'permitted',drift):self.assertIsNone(self.get_artifact('curve.csv'))
        self.unchanged()
    def test_c12_lost_host_exit(self):
        self.completed()
        orig=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with orig(*a,**kw) as db:
                yield db
                raise RuntimeError('checked host exit lost')
        with patch.object(host,'read_transaction',lost):self.assertIsNone(self.term())
        self.assertTrue(run_lane._READS.get(self.pin))
        self.assertIsNone(self.term())
        self.unchanged()
    def test_c13_lost_store_exit(self):
        self.completed()
        original=self.store._lease.check
        # Fail at the lease exit, after the actual host's checked read closes.
        def lose():
            op=history._ACTIVE.get(self.pin)
            if op and op.ticket and op.ticket.host_closed:raise RuntimeError('lease exit lost')
            return original()
        with patch.object(self.store._lease,'check',lose):self.assertIsNone(self.term())
        self.assertTrue(run_lane._READS.get(self.pin))
        self.assertIsNone(self.term())
        self.unchanged()
    def test_c14_no_terminal_after_loss(self):
        self.setup_run()
        with patch.object(self.runner,'consume_run',return_value=None):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertNotIn(self.f.pin,history._TERMINALS)
    def test_c15_anchor_drift(self):
        self.completed()
        self.f.marker.write_bytes(b'wrong')
        self.assertIsNone(self.term())
        self.assertEqual(self.f.path.read_bytes(),self.initial[1])
    def test_c16_late_missing_member(self):
        self.completed()
        actual=self.guard.permitted
        def drift(*a,**kw):
            (self.artifacts/'action.json').unlink()
            return actual(*a,**kw)
        with patch.object(self.guard,'permitted',drift):self.assertIsNone(self.get_artifact('report.md'))
        self.assertEqual(self.f.path.read_bytes(),self.initial[1])

    def test_c17_source_drift(self):
        self.completed()
        identities=recipe.source_identities()
        changed=(tuple(x+1 for x in identities[0]),identities[1])
        with patch.object(recipe,'source_identities',return_value=changed):
            self.assertIsNone(self.term())
        self.unchanged()

    def test_c18_late_second_checked_exit_loss(self):
        self.completed()
        orig=host.read_transaction
        calls=0
        @contextmanager
        def lose(*a,**kw):
            nonlocal calls
            calls+=1
            with orig(*a,**kw) as db:yield db
            if calls==2:raise RuntimeError('late checked return lost')
        with patch.object(host,'read_transaction',lose):
            self.assertIsNone(self.get_artifact('report.md'))
        self.assertEqual(calls,2)
        self.assertTrue(run_lane._READS.get(self.pin))
        self.assertIsNone(self.term())
        self.unchanged()

    def test_c19_session_drift(self):
        self.completed()
        self.app._session_token='other-synthetic-session'
        self.assertIsNone(self.term())
        self.unchanged()

    def test_c20_scope_receipt_only(self):
        self.completed()
        original=execution._historical_pump_state
        checked=[]
        def probe(scope,db):
            from security_control import SecurityControl
            control=SecurityControl.in_transaction(db)
            with self.assertRaises(Exception):control.activity()
            with self.assertRaises(Exception):db.execute("UPDATE control SET stopped=1")
            with self.assertRaises(Exception):
                host._pump_runtime_scope(db,'check_running')
            checked.append(True)
            return original(scope,db)
        with patch.object(execution,'_historical_pump_state',probe):
            self.assertIsNotNone(self.term())
        self.assertTrue(checked)
        self.unchanged()

    def test_c21_execution_marker_replacement_sticky(self):
        self.completed()
        m=getattr(self.server,execution._ATTR)
        setattr(self.server,execution._ATTR,None)
        self.assertIsNone(self.term())
        setattr(self.server,execution._ATTR,m)
        self.assertIsNone(self.term())
        self.assertTrue(self.ctx.invalid)
        self.unchanged()

    def test_c22_generic_svg_still_denied(self):
        self.completed()
        raw=(self.artifacts/'curve.svg').read_bytes()
        self.assertFalse(self.guard.downloadable('curve.svg',raw))
        self.assertEqual(self.get_artifact('curve.svg'),raw)
        self.unchanged()

    def test_c23_export_callback_no_reader_ticket(self):
        self.completed()
        original=self.guard.permitted
        checked=[]
        def attempted(*a,**kw):
            op=history._ACTIVE[self.pin]
            with self.assertRaises(Exception):
                with history.reader(op):pass
            self.assertIsNone(self.term())
            checked.append(True)
            return original(*a,**kw)
        with patch.object(self.guard,'permitted',attempted):
            self.assertIsNotNone(self.term())
        self.assertTrue(checked)
        self.unchanged()

    def test_c24_no_terminal_after_durable_close_exit_loss(self):
        self.setup_run()
        orig=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with orig(*a,**kw) as db:yield db
            t=kw.get('_pump_ready_reader')
            if t is not None and t.purpose=='selected' and t.ctx.run is not None and t.ctx.run.phase=='closed':
                raise OSError('synthetic final checked read return lost')
        with patch.object(host,'read_transaction',lost):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertNotIn(self.f.pin,history._TERMINALS)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('succeeded',)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM execution_activity').fetchone(),(0,))

class HistoryBTests(HistoryTests):
    diameter=32000
