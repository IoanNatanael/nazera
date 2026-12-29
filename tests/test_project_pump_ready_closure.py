"""Fresh same-pin closure admission regression, never adopts an old HOLD."""
from unittest.mock import patch
import sqlite3,json,math,hashlib
from contextlib import closing
from dataclasses import replace
from test_project_pump_ready_run import ReadyRunTests, run_lane, host, execution

class ReadyClosureTests(ReadyRunTests):
    def test_a01_definite_zero_entry_reader_refusals(self):
        self.fresh_ready()
        self.envelope()
        pin=self.f.pin
        before=self.f.path.read_bytes()
        with patch.object(host.sqlite3,'connect',side_effect=AssertionError('unexpected SQL')) as connect:
            for kw in ({'require_reference':1},{'require_reference':True},
                       {'reference':object()}):
                with self.assertRaises(Exception):
                    with host.read_transaction(self.f.path,fixture=pin,**kw):pass
                self.assertNotIn(pin,run_lane._READS)
            connect.assert_not_called()
        self.assertEqual(self.f.path.read_bytes(),before)
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)
        self.assertNotIn(pin,run_lane._PREFLIGHT)
        self.assertEqual(self.verify_preflight(),run_lane.HOLD)
        self.assertTrue(run_lane._PREFLIGHT[pin].checked)
        self.assertNotIn(pin,run_lane._READS)
        self.assertEqual((self.runner.calls,self.x.calls),(0,0))

from test_project_pump_ready_run import EnvelopeOwner,recipe

class FullOwner(EnvelopeOwner):
    def consume_run(self,a):
        self.calls+=1
        return execution.PumpRunSpent(a) if self.calls==1 and a is self.a.run else None

class ClosureTests(ReadyRunTests):
    def actual_engine(self):
        import sys
        from types import ModuleType,SimpleNamespace
        def forbidden(*a,**kw):raise AssertionError('unrelated effect')
        names=('benchmark_policy','gemini_api','python_lab','quotas')
        stubs={n:ModuleType(n) for n in names}
        for m in stubs.values():m.invoke=forbidden
        stubs['quotas'].QuotaError=type('QuotaError',(Exception,),{})
        stubs['benchmark_policy'].delivery=forbidden
        self.stack.enter_context(patch.dict(sys.modules,stubs))
        sys.modules['capacity'].group=forbidden
        sys.modules['engineering_execution'].runtime=SimpleNamespace(EngineeringFailure=type('EngineeringFailure',(Exception,),{}))
        sys.modules['engine'].MODEL='fixture-inert'
        sys.modules.pop('autonomous_engine',None)
        import autonomous_engine
        self.assertTrue(callable(autonomous_engine.load))
        return autonomous_engine

    def test_b01_actual_closure(self):
        self.fresh_ready();self.envelope()
        self.runner=FullOwner(self.ppermit)
        self.actual_engine()
        with patch.object(recipe,'verify_pure',wraps=recipe.verify_pure) as producer:
            answer=run_lane.run_confirmed_ready(self.runner,self.ppermit,self.p,self.c,self.o.a.mission_id)
        ctx=run_lane._PREFLIGHT.get(self.f.pin)
        print('CUTOFF',answer,ctx.phase if ctx else None,'CONSUMES',self.runner.calls,self.x.calls,'PRODUCER',producer.call_count,'POISON',self.f.pin._failed)
        self.assertEqual(answer.status,'PUMP_ARTIFACTS_VERIFIED')
        self.assertEqual((self.runner.calls,self.x.calls,producer.call_count),(1,1,1))
        self.assertEqual(answer.mission_id,self.o.a.mission_id)
        self.assertEqual(ctx.phase,'PAUSED_NO_FURTHER_DISPATCH')
        self.assertEqual(self.mission.stat().st_ino,self.file_id)
        self.assertEqual(self.mission.read_bytes(),self.req.goal.encode('ascii'))
        self.assertEqual(self.f.path.stat().st_ino,self.inode)
        self.assertEqual((self.saver.calls,self.o.calls),(1,1))
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            m=json.loads(db.execute('SELECT payload FROM agent_missions').fetchone()[0])
            self.assertEqual((m['status'],m['used']),('paused',{'steps':1,'local':0,'cloud':0,'tool':1}))
            self.assertEqual(db.execute('SELECT state,cleanup,observed_calls,observed_tokens,transport_started,effect_binding,quota_receipt FROM executions').fetchall(),[('succeeded',1,0,0,0,None,None)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT * FROM execution_activity').fetchall(),[])
            self.assertEqual(len(db.execute('SELECT * FROM agent_events').fetchall()),7)
            rec=json.loads(db.execute('SELECT result_binding FROM executions').fetchone()[0])
            self.assertEqual(tuple(tuple(db.execute('SELECT * FROM '+t+' ORDER BY 1')) for t in
                       ('projects','conversations','conversation_messages')),self.baseline[1])
            self.assertEqual(tuple(db.execute('SELECT * FROM project_agent_ready')),self.baseline[2][4])
            self.assertEqual(tuple(db.execute('SELECT * FROM project_agent_claims')),self.baseline[2][1])
            from test_project_mission_pump_claim import reference_v1
            self.assertEqual(reference_v1(db,('control','grants','executions','execution_activity')),ctx.pair.ledger_sha256)
            # Independent literal domain framing as in the original READY oracle.
            from test_project_mission_pump_claim import PROJECT_CATALOG,PUMP_SHA
            digest=hashlib.sha256(b'NAZERA/project-mission-pump-demand/1\nNAZERA/project-metadata/1\n')
            def encode(v):return json.dumps(v,ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True).encode('ascii')+b'\n'
            def typed(row):
                return [['null',None] if v is None else ['integer',v] if type(v) is int else ['real',v.hex()] if type(v) is float else ['text',v] for v in row]
            for row in sorted(PROJECT_CATALOG,key=lambda x:x[:3]):digest.update(encode(['schema',row[2],typed(row)]))
            for table,order in (('project_scope_version','version'),('projects','id COLLATE BINARY'),
                                ('conversations','project_id COLLATE BINARY,id COLLATE BINARY'),
                                ('conversation_messages','project_id COLLATE BINARY,conversation_id COLLATE BINARY,seq')):
                for row in db.execute('SELECT * FROM '+table+' ORDER BY '+order):digest.update(encode(['row',table,typed(row)]))
            digest.update(encode(['policy_identity',PUMP_SHA]))
            tables=('agent_journal_meta','project_agent_claims','agent_missions','agent_events','project_agent_ready','sqlite_sequence')
            for row in db.execute('SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name,tbl_name'):
                if row[2] in tables:digest.update(encode(['schema',row]))
            for table in tables:
                digest.update(encode(['table',table]))
                for row in db.execute('SELECT * FROM '+table+' ORDER BY 1'):digest.update(encode(['row',table,typed(row)]))
            for row in db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE tbl_name='project_agent_execution_claim' ORDER BY type,name,tbl_name"):
                digest.update(encode(['schema',row]))
            digest.update(encode(['table','project_agent_execution_claim']))
            for row in db.execute('SELECT * FROM project_agent_execution_claim ORDER BY 1'):
                digest.update(encode(['row','project_agent_execution_claim',typed(row)]))
            self.assertEqual(ctx.pair.metadata_sha256,digest.hexdigest())
        self.assertEqual(host._decode_anchor(self.f.marker.read_bytes()),ctx.pair)
        self.assertEqual(self.f.marker.read_bytes(),ctx.raw)
        self.assertEqual(rec['role'],'evidence')
        files={}
        for x in rec['files']:
            b=(self.folder/x['path']).read_bytes()
            self.assertEqual((len(b),hashlib.sha256(b).hexdigest()),(x['size'],x['sha256']))
            self.assertEqual(((self.folder/x['path']).stat().st_dev,(self.folder/x['path']).stat().st_ino),(x['dev'],x['ino']))
            files[x['path'].split('/')[-1]]=b
        self.assertEqual(set(files),{'action.json','curve.csv','curve.svg','report.md','verification.json','result.txt'})
        rows=[tuple(map(float,line.split(','))) for line in files['curve.csv'].decode().splitlines()[1:]]
        self.assertEqual(len(rows),5)
        for i,row in enumerate(rows):
            q=i*.5/3600;d=self.diameter/1e6
            h=8+(.025*30/d+5)*8*q*q/(math.pi**2*9.81*d**4)
            self.assertAlmostEqual(row[0],i*.5,places=11)
            self.assertAlmostEqual(row[4],h,places=9)
            self.assertAlmostEqual(row[5],998*9.81*q*h,places=9)
            self.assertAlmostEqual(row[6],998*9.81*q*h/.65,places=9)
        fp=self.f.path.read_bytes();anchor=self.f.marker.read_bytes()
        self.assertEqual(run_lane.run_confirmed_ready(self.runner,self.ppermit,self.p,self.c,self.o.a.mission_id),execution.HOLD)
        self.assertEqual(execution.run_pump(self.runner,self.ra),execution.HOLD)
        self.assertEqual(execution._claim_selected(self.eb,self.ca),execution.HOLD)
        with self.assertRaises(Exception):
            with host.read_transaction(self.f.path,fixture=self.f.pin):pass
        self.assertNotIn(self.f.pin,execution._RUNS)
        self.assertNotIn(self.f.pin,execution._PUMP_PENDING)
        self.assertEqual((self.runner.calls,self.x.calls),(1,1))
        self.assertEqual((self.f.path.read_bytes(),self.f.marker.read_bytes()),(fp,anchor))
        print('PUMP',self.diameter,'H/Ph/Ps',rows[-1][4:7],'pair',ctx.pair,'files',[(n,len(b),hashlib.sha256(b).hexdigest()) for n,b in sorted(files.items())])

    def setup_run(self):
        self.fresh_ready();self.envelope();self.runner=FullOwner(self.ppermit)
        return self.actual_engine()

    def invoke(self):
        return run_lane.run_confirmed_ready(self.runner,self.ppermit,self.p,self.c,self.o.a.mission_id)

    def test_b02_run_consume_loss(self):
        self.setup_run()
        def lose(a):self.runner.calls+=1;return None
        with patch.object(self.runner,'consume_run',lose):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertEqual((self.runner.calls,self.x.calls),(1,0))
        self.assertTrue(self.f.pin._failed)
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)
        self.assertFalse((self.folder/'steps').exists())

    def test_b03_claim_consume_loss(self):
        self.setup_run()
        def lose(a):self.x.calls+=1;return None
        with patch.object(self.x,'consume_execution',lose):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertEqual((self.runner.calls,self.x.calls),(1,1))
        self.assertTrue(self.f.pin._failed)
        self.assertEqual(self.f.marker.read_bytes(),self.anchor)
        self.assertFalse((self.folder/'steps').exists())

    def test_b04_same_bytes_replaced_inode(self):
        self.setup_run()
        raw=self.mission.read_bytes();temp=self.folder/'replacement'
        temp.write_bytes(raw);temp.replace(self.mission)
        self.assertNotEqual(self.mission.stat().st_ino,self.file_id)
        self.assertEqual(self.invoke(),execution.HOLD)
        self.assertEqual((self.runner.calls,self.x.calls),(0,0))

    def test_b05_stop_mid_capture(self):
        ae=self.setup_run()
        import execution_authority as authority
        actual=ae.safe.write_snapshot
        def stop(root,name,raw,**kw):
            r=actual(root,name,raw,**kw)
            if name.endswith('/curve.csv'):authority._STOP.set()
            return r
        with patch.object(ae.safe,'write_snapshot',stop):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state,transport_started FROM executions').fetchall(),[('started',0)])
        self.assertFalse(any(self.folder.glob('steps/*/curve.svg')))

    def test_b06_claim_commit_return_loss(self):
        self.setup_run()
        real=host.HostConnection.commit
        def lost(db):
            r=real(db)
            if db._component=='pump_claim':raise OSError('synthetic checked commit return loss')
            return r
        with patch.object(host.HostConnection,'commit',lost):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_execution_claim').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM executions').fetchone(),(0,))
        self.assertFalse((self.folder/'steps').exists())

    def test_b07_nested_consume(self):
        self.setup_run()
        real=self.runner.consume_run
        def attempt(a):
            self.assertEqual(self.invoke(),execution.HOLD)
            self.assertEqual(execution.run_pump(self.runner,self.ra),execution.HOLD)
            self.assertEqual(execution._claim_selected(self.eb,self.ca),execution.HOLD)
            with self.assertRaises(Exception):
                with host.read_transaction(self.f.path,fixture=self.f.pin,reference=self.baseline[0],require_reference=True):pass
            with self.assertRaises(Exception):host.connect(self.f.path,fixture=self.f.pin,component='pump_claim')
            return real(a)
        with patch.object(self.runner,'consume_run',attempt):
            self.assertEqual(self.invoke().status,'PUMP_ARTIFACTS_VERIFIED')
        self.assertEqual((self.runner.calls,self.x.calls),(1,1))

    def test_b08_seal_tamper(self):
        ae=self.setup_run()
        real=ae.finish_action
        def tamper(mid,aid,*a,**kw):
            path=self.folder/'steps'/aid/'curve.csv'
            raw=path.read_bytes();path.write_bytes(raw[:-1]+b'x')
            return real(mid,aid,*a,**kw)
        with patch.object(ae,'finish_action',tamper):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('started',)])

    def test_b09_close_commit_return_loss(self):
        self.setup_run()
        real=host.HostConnection.commit
        def lost(db):
            r=real(db)
            if db._component=='pump_close':raise OSError('synthetic checked close return loss')
            return r
        with patch.object(host.HostConnection,'commit',lost):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('succeeded',)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM execution_activity').fetchone(),(0,))


    def test_b10_producer_return_loss(self):
        self.setup_run()
        real=recipe.verify_pure
        def lost(*a,**kw):
            real(*a,**kw)
            raise OSError('synthetic producer return loss')
        with patch.object(recipe,'verify_pure',side_effect=lost) as producer:
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertEqual(producer.call_count,1)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('started',)])

    def test_b11_final_checked_reader_loss(self):
        self.setup_run()
        from contextlib import contextmanager
        real=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with real(*a,**kw) as db:yield db
            t=kw.get('_pump_ready_reader')
            if t is not None and t.purpose=='selected' and t.ctx.run is not None and t.ctx.run.phase=='closed':
                raise OSError('synthetic final checked reader exit loss')
        with patch.object(host,'read_transaction',lost):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        self.assertTrue(run_lane._READS[self.f.pin])
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('succeeded',)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])

    def test_b12_new_entry_foreign_and_stop(self):
        self.setup_run()
        import execution_authority as authority
        with patch.object(self.runner,'approved_ready_run',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('reader')) as rd:
            self.assertEqual(run_lane.run_confirmed_ready(self.runner,self.ppermit,self.q,self.c,self.o.a.mission_id),execution.HOLD)
            authority._STOP.set()
            self.assertEqual(self.invoke(),execution.HOLD)
            own.assert_not_called();rd.assert_not_called()
        self.assertEqual((self.runner.calls,self.x.calls),(0,0))
        self.assertFalse((self.folder/'steps').exists())

    def test_b13_marker_drift_during_run_consume(self):
        self.setup_run()
        from test_project_pump_ready_run import api
        real=self.runner.consume_run
        def drift(a):
            original=getattr(self.server,api.ATTR);delattr(self.server,api.ATTR)
            self.assertIsNone(api.read_slot(self.b,self.new_reader,self.nr,self.p,self.c))
            setattr(self.server,api.ATTR,original)
            return real(a)
        with patch.object(self.runner,'consume_run',drift):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertTrue(self.ctx.invalid);self.assertTrue(self.f.pin._failed)
        self.assertEqual((self.runner.calls,self.x.calls),(1,0))


    def test_b14_active_reader_then_first_closure(self):
        self.setup_run()
        with host.read_transaction(self.f.path,fixture=self.f.pin):
            with patch.object(self.runner,'approved_ready_run',side_effect=AssertionError('owner')) as own:
                self.assertEqual(self.invoke(),execution.HOLD)
                own.assert_not_called()
            self.assertNotIn(self.f.pin,run_lane._PREFLIGHT)
        self.assertNotIn(self.f.pin,run_lane._READS)
        self.assertEqual(self.invoke().status,'PUMP_ARTIFACTS_VERIFIED')
        self.assertEqual((self.runner.calls,self.x.calls),(1,1))

    def test_b15_expired_new_read_proof(self):
        self.setup_run()
        expired=replace(self.ppermit.read,expires_ns=1)
        p=replace(self.ppermit,read=expired)
        p=replace(p,scope_sha256=run_lane.scope_digest(p))
        with patch.object(self.runner,'approved_ready_run',side_effect=AssertionError('owner')) as own,patch.object(host,'read_transaction',side_effect=AssertionError('reader')) as rd:
            self.assertEqual(run_lane.run_confirmed_ready(self.runner,p,self.p,self.c,self.o.a.mission_id),execution.HOLD)
            own.assert_not_called();rd.assert_not_called()
        self.assertEqual((self.runner.calls,self.x.calls),(0,0))
        self.assertFalse((self.folder/'steps').exists())

    def test_b16_claim_child_readback_exit_loss(self):
        self.setup_run()
        from contextlib import contextmanager
        real=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with real(*a,**kw) as db:yield db
            t=kw.get('_pump_ready_reader')
            if t is not None and t.purpose=='commit' and t.ctx.writer.component=='pump_claim':
                raise OSError('synthetic anchored child checked exit loss')
        with patch.object(host,'read_transaction',lost):
            self.assertEqual(self.invoke(),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with closing(sqlite3.connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM project_agent_execution_claim').fetchone(),(1,))
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM executions').fetchone(),(0,))
        self.assertFalse((self.folder/'steps').exists())

class ClosureBTests(ClosureTests):
    diameter=32000

