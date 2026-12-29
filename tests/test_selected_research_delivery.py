"""Fresh independently approved RESEARCH publication fixture, no emitted execution."""
from dataclasses import replace
import hashlib,json,time,sys
from pathlib import Path
from unittest.mock import patch
import project_mission_execution as execution
import project_mission_handoff as hand
import project_mission_handoff_schema as mh
import project_mission_research_schema as sw_schema
import security_state as host
import security_control as sc
import execution_authority as authority
import research_delivery_fixture as recipe
from test_project_mission_research_claim import ResearchClaimTests,RESEARCH_SHA
import uuid
import research_tools as rt
class ClaimOwner(execution.ResearchClaimOwner):
    def __init__(self,a):
        super().__init__();self.a=a;self.calls=0
    def approved_execution(self):return self.a
    def observe_execution(self):return replace(self.a,session=self.a.binding.owner.observe_session())
    def consume_execution(self,a):
        self.calls+=1
        return execution.ResearchPublicationClaimSpent(a) if a is self.a and self.calls==1 else None

PINS=(('docs/examples/nz479-research-demo/fixture-response.json',599,'3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b'),('docs/examples/nz479-research-demo/verification.json',4323,'5cc8186e4d147b26b72e955275974bb4ab710977a503593377af1611a0ffce1f'))
PROVENANCE=(
 ("The Power Curve Working Group's assessment of wind turbine power performance prediction methods",'10.5194/wes-5-199-2020','https://doi.org/10.5194/wes-5-199-2020',2020,'journal-article','https://wes.copernicus.org/articles/5/199/2020/wes-5-199-2020.html'),
 ('Wind turbine power production and annual energy production depend on atmospheric stability and turbulence','10.5194/wes-1-221-2016','https://doi.org/10.5194/wes-1-221-2016',2016,'journal-article','https://wes.copernicus.org/articles/1/221/2016/'))
GOLDEN={
 'fixture-response.json':(599,'3eade0e0637a899de7aed0cffbcff14488c7570b6c3f4e2264de30383076bf8b'),
 'sources.json':(705,'c303fa790ef762624e55e15f52a9e410f5dd00eb60a3e6928fa33ccf51a4a31b'),
 'report.md':(1282,'569587315f5a18e4807707b65964c11b82b48e057fe4fed5c66d60f9fee261aa'),
 'verification.json':(1515,'28663df32e2114abc89b787b67f4e1e4a01b15111d8d70cff2f0b878d5331ad8'),
 'action.json':(185,'1a3f60ed12e7960db5cffc5678ef963cb3b042efedffd9d6e6287dcffc2d7c5b'),
 'result.txt':(86,'7c2fe3eed335b65ff492de6abb3dd707c65fa36c72fe48d2d381887f92f766e5')}
class RunOwner(execution.ResearchRunOwner):
    def __init__(self,a):self.a=a;self.calls=0;self.lose=False
    def approved_run(self):return self.a
    def observe_run(self):return replace(self.a)
    def consume_run(self,a):
        self.calls+=1
        return execution.ResearchRunSpent(a) if a is self.a and self.calls==1 and not self.lose else None

class SelectedResearchTests(ResearchClaimTests):
    def setUp(self):
        super().setUp()
        self.ae.export_guard.diagnostic=self.ae.export_guard.checked_text
    def fresh_run(self):
        r=hand.prepare_ready(self.b,self.o.a)
        self.assertEqual(r.status,'READY')
        pair,_,state=self.snap()
        c=mh.Claim(*state[1][0]);a=mh.Association(*state[4][0])
        permit=self.o.read(c)
        ca=execution.ResearchPublicationClaimApproval(self.b,c,a,permit,uuid.uuid4().hex,self.o.observe_session(),
            time.monotonic_ns()+60_000_000_000,pair,hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),RESEARCH_SHA,PINS)
        self.x=ClaimOwner(ca)
        provisional=execution.ResearchPublicationClaimBinding(self.x,ca)
        files=tuple(Path(__file__).resolve().parents[1]/name for name in (*[r[0] for r in PINS],'research_tools.py','autonomous_engine.py'))
        def signature(p):
            x=p.lstat();return x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns
        ra=execution.ResearchRunApproval(provisional,uuid.uuid4().hex,time.monotonic_ns()+60_000_000_000,PINS,tuple(signature(p) for p in files),PROVENANCE)
        self.a=replace(ca,run_sha256=execution.research_run_digest(ra));self.x.a=self.a
        self.eb=execution.bind_research_publication_claim(self.x,self.a)
        self.ra=replace(ra,binding=self.eb);self.ro=RunOwner(self.ra)
        self.assertEqual(execution.research_run_digest(self.ra),self.a.run_sha256)
        return r
    def test_b01_actual_full(self):
        r=self.fresh_run();before=self.snap()
        mission=self.folder/'mission.md';raw=mission.read_bytes();inode=mission.stat().st_ino
        with patch.object(rt,'_metadata_records',wraps=rt._metadata_records) as parser, patch.object(rt,'urlopen',side_effect=AssertionError('wire forbidden')) as wire, patch.object(rt,'crossref_wire',side_effect=AssertionError('wire forbidden')) as crossref:
            v=execution.run_research(self.ro,self.ra)
        self.assertEqual(parser.call_count,1);wire.assert_not_called();crossref.assert_not_called()

        self.assertEqual((v.status,v.execution,v.mission_id),('BIBLIOGRAPHIC_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH',r.mission_id))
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
        self.assertEqual({x['path'].split('/')[-1]:(x['size'],x['sha256']) for x in rec['files']},GOLDEN)
        self.assertEqual(sum(x['size'] for x in rec['files']),4372)
        for x in rec['files']:
            b=(self.folder/x['path']).read_bytes()
            self.assertEqual((len(b),hashlib.sha256(b).hexdigest()),(x['size'],x['sha256']))
        folder=self.folder/'steps'/rec['action_id']
        source=json.loads((folder/'sources.json').read_bytes())
        expected=[dict(zip(('title','doi','url','year','type'),p[:5])) for p in PROVENANCE]
        self.assertEqual(source['records'],expected);self.assertEqual(source['evidence_status'],'UNVERIFIED_METADATA')
        verification=json.loads((folder/'verification.json').read_bytes())
        self.assertEqual(verification['publisher_records'],[dict(e,publisher_url=p[5]) for e,p in zip(expected,PROVENANCE)])
        self.assertEqual((verification['live_crossref'],verification['scientific_validation']),(False,'UNCONFIRMED'))
        self.assertEqual((folder/'report.md').read_bytes().count(b'URL text inert:'),2)
        self.assertNotIn(b'https://',(folder/'report.md').read_bytes())
        print('ACTUAL MID' ,r.mission_id,'PAIR',after[0],'RECEIPT',rec['terminal_state'],rec['record_sha256'],[(x['path'].split('/')[-1],x['size'],x['sha256']) for x in rec['files']])
        self.assertNotEqual(execution.run_research(self.ro,self.ra).status,'BIBLIOGRAPHIC_ARTIFACTS_VERIFIED')
    def test_b02_wrong_pins_and_old_claim(self):
        self.fresh_run();before=self.snap()
        self.assertEqual(execution.claim_research(self.eb,self.a),execution.HOLD)
        self.assertEqual(execution._claim_selected(self.eb,self.a),execution.HOLD)
        for a in (replace(self.ra,pins=PINS[:-1]),replace(self.ra,consent_id='8'*32),replace(self.ra,recipe='other'),replace(self.ra,source_identities=()),replace(self.ra,provenance=PROVENANCE[::-1]),replace(self.ra,source_identities=tuple((row[0],row[1]+1,*row[2:]) for row in self.ra.source_identities))):
            self.ro.a=a
            self.assertEqual(execution.run_research(self.ro,a),execution.HOLD)
        self.ro.a=self.ra
        self.assertEqual(execution.run_research(self.x,self.ra),execution.HOLD)
        self.assertEqual(self.snap(),before);self.assertEqual((self.ro.calls,self.x.calls),(0,0))
    def test_b03_stop(self):
        self.fresh_run();before=self.f.marker.read_bytes();authority._STOP.set()
        self.assertEqual(execution.run_research(self.ro,self.ra),execution.HOLD)
        self.assertEqual(self.f.marker.read_bytes(),before);self.assertEqual(self.ro.calls,0)
    def test_b04_consume_loss(self):
        self.fresh_run();before=self.f.marker.read_bytes();self.ro.lose=True
        self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertEqual(self.f.marker.read_bytes(),before)
        self.assertEqual((self.ro.calls,self.x.calls),(1,0))
    def test_b05_parser_mismatch(self):
        self.fresh_run()
        actual=rt._metadata_records
        def wrong(raw):
            rows=actual(raw);rows[0]['year']=True
            return rows
        with patch.object(rt,'_metadata_records',wrong):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state,transport_started FROM executions').fetchall(),[('started',0)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
        self.assertFalse(any(self.folder.glob('steps/*/sources.json')))

    def test_b06_stop_mid_artifact(self):
        self.fresh_run()
        actual=self.ae.safe.write_snapshot
        def stopped(root,name,raw,**kw):
            result=actual(root,name,raw,**kw)
            if name.endswith('/fixture-response.json'):authority._STOP.set()
            return result
        with patch.object(self.ae.safe,'write_snapshot',stopped):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        self.assertEqual((self.ro.calls,self.x.calls),(1,1))
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state,transport_started FROM executions').fetchall(),[('started',0)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
        self.assertFalse(any(self.folder.glob('steps/*/sources.json')))
    def test_b07_collision_denied(self):
        self.fresh_run()
        actual=self.ae.safe.write_snapshot
        def collide(root,name,raw,**kw):
            if name.endswith('/fixture-response.json'):
                target=Path(root)/name
                with target.open('xb') as f:f.write(b'collision')
            return actual(root,name,raw,**kw)
        with patch.object(self.ae.safe,'write_snapshot',collide):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        files=list(self.folder.glob('steps/*/fixture-response.json'))
        self.assertEqual(len(files),1);self.assertEqual(files[0].read_bytes(),b'collision')
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('started',)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
    def test_b08_tamper_before_finalization(self):
        self.fresh_run();actual=self.ae.finish_action
        def tampered(mid,aid,*args,**kw):
            (self.folder/'steps'/aid/'fixture-response.json').write_bytes(b'tampered')
            return actual(mid,aid,*args,**kw)
        with patch.object(self.ae,'finish_action',tampered):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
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
            self.assertEqual(execution.run_research(self.ro,self.ra).status,'BIBLIOGRAPHIC_ARTIFACTS_VERIFIED')
    def test_b10_anchor_ack_loss(self):
        self.fresh_run();actual=host.write_anchor
        def lost(path,pair):
            actual(path,pair)
            # actual durable anchor publication loses acknowledgement; never reset.
            if self.x.calls==1:raise OSError('synthetic anchor ack loss')
        with patch.object(host,'write_anchor',lost):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed);self.assertEqual((self.ro.calls,self.x.calls),(1,1))
        self.assertNotEqual(execution.run_research(self.ro,self.ra).status,'BIBLIOGRAPHIC_ARTIFACTS_VERIFIED')

    def test_b11_terminal_readback_loss(self):
        self.fresh_run();actual=self.ae.tools.verified_record
        def lost(*a,**kw):
            actual(*a,**kw)
            raise OSError('synthetic terminal readback acknowledgement lost')
        with patch.object(self.ae.tools,'verified_record',lost):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state,cleanup FROM executions').fetchall(),[('succeeded',1)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT * FROM execution_activity').fetchall(),[])
        self.assertNotEqual(execution.run_research(self.ro,self.ra).status,'BIBLIOGRAPHIC_ARTIFACTS_VERIFIED')

    def test_b12_old_claim_not_adopted(self):
        r=self.prepared();self.assertEqual(execution.claim_research(self.eb,self.a).status,'CLAIMED')
        before=self.snap()
        ra=execution.ResearchRunApproval(self.eb,uuid.uuid4().hex,time.monotonic_ns()+60_000_000_000,PINS,recipe.source_identities(),PROVENANCE)
        ro=RunOwner(ra)
        self.assertEqual(execution.run_research(ro,ra),execution.HOLD)
        self.assertEqual(ro.calls,0);self.assertEqual(self.snap(),before)

    def test_b13_exact_envelope_rejects_unknown(self):
        with patch.object(rt,'_metadata_records',side_effect=AssertionError('unauthorized parser')) as parser:
            with self.assertRaises(ValueError):recipe.verify_pure(PINS,PROVENANCE,_run=None)
            parser.assert_not_called()
        raw=(Path(__file__).resolve().parents[1]/PINS[0][0]).read_bytes()
        recipe._envelope(raw)
        for modify in (lambda obj:obj['message']['items'][0].update(author=[]),
                       lambda obj:obj['message']['items'][0]['published'].update({'date-parts':[[True]]}),
                       lambda obj:obj['message']['items'].reverse(),
                       lambda obj:obj['message']['items'][0].update(DOI='10.1/foreign')):
            obj=json.loads(raw);modify(obj)
            with self.assertRaises((ValueError,RuntimeError)):recipe._envelope(json.dumps(obj).encode())
        with self.assertRaises((ValueError,RuntimeError)):
            recipe._envelope(raw.replace(b'"status": "ok"',b'"status": "ok", "status":"ok"'))

    def test_b14_extra_file_denied(self):
        self.fresh_run();actual=self.ae.safe.write_snapshot
        def extra(root,name,raw,**kw):
            out=actual(root,name,raw,**kw)
            if name.endswith('/verification.json'):
                (Path(root)/name).with_name('extra.txt').write_bytes(b'extra')
            return out
        with patch.object(self.ae.safe,'write_snapshot',extra):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('started',)])

    def test_b15_same_bytes_inode_tamper(self):
        self.fresh_run();actual=self.ae.finish_action
        def changed(mid,aid,*args,**kw):
            path=self.folder/'steps'/aid/'fixture-response.json'
            old=path.stat().st_ino;other=path.with_name('temp')
            other.write_bytes(path.read_bytes());other.replace(path)
            self.assertNotEqual(path.stat().st_ino,old)
            return actual(mid,aid,*args,**kw)
        with patch.object(self.ae,'finish_action',changed):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state FROM executions').fetchall(),[('started',)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])

    def test_b16_stop_before_reserve(self):
        self.fresh_run();actual=self.ae.admit_action
        def stopped(mid,a,*,_run=None):
            authority._STOP.set()
            return actual(mid,a,_run=_run)
        with patch.object(self.ae,'admit_action',stopped):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM executions').fetchone(),(0,))
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])

    def test_b17_stop_after_sealed_readback(self):
        self.fresh_run();actual=self.ae.tools.verified_record
        def stopped(*a,**kw):
            value=actual(*a,**kw);authority._STOP.set();return value
        with patch.object(self.ae.tools,'verified_record',stopped):
            self.assertEqual(execution.run_research(self.ro,self.ra),execution.UNCERTAIN)
        self.assertTrue(self.f.pin._failed)
        with __import__('contextlib').closing(__import__('sqlite3').connect(self.f.path.as_uri()+'?mode=ro',uri=True)) as db:
            self.assertEqual(db.execute('SELECT state,cleanup FROM executions').fetchall(),[('succeeded',1)])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT * FROM execution_activity').fetchall(),[])
