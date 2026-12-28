"""Actual guarded host, synthetic identity/digest only; never engine or file."""
from dataclasses import replace
from contextlib import closing
from pathlib import Path
import hashlib
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import security_state as host
import security_control
import project_mission_handoff_schema as mh
from project_native_transaction_owner import enable_fixture
from project_scope import ScopeError
from test_project_metadata_bounds import BoundedFixture, oracle
from test_project_metadata_integrity import Fixture
from project_scope_adapter import PROJECT_CATALOG

GOAL='DEMO offline: calculează densitatea ISA la 0, 1000 și 2000 m; demonstrează recuperarea după o operație numerică invalidă. Nu sunt date măsurate.'
def sha(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()
def dump(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True)
def canon(value):
    return json.dumps(value,ensure_ascii=True,allow_nan=False,sort_keys=True,separators=(',',':'))

def reference(db):
    h=hashlib.sha256(b'NAZERA/project-mission-handoff/1\nNAZERA/project-metadata/1\n')
    def old(kind,table,row):
        typed=[['null',None] if v is None else ['integer',v] if type(v) is int else ['text',v] for v in row]
        h.update(json.dumps([kind,table,typed],ensure_ascii=True,allow_nan=False,separators=(',',':')).encode('ascii')+b'\n')
    for row in sorted(PROJECT_CATALOG,key=lambda x:x[:3]):old('schema',row[2],row)
    for table,order in (('project_scope_version','version'),('projects','id COLLATE BINARY'),
                         ('conversations','project_id COLLATE BINARY,id COLLATE BINARY'),
                         ('conversation_messages','project_id COLLATE BINARY,conversation_id COLLATE BINARY,seq')):
        for row in db.execute('SELECT * FROM '+table+' ORDER BY '+order):old('row',table,row)
    tables=('agent_journal_meta','project_agent_claims','agent_missions','agent_events','project_agent_ready','sqlite_sequence')
    catalog=[r for r in db.execute('SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name,tbl_name') if r[2] in tables]
    for row in catalog:h.update(canon(['schema',row]).encode('ascii')+b'\n')
    for table in tables:
        h.update(canon(['table',table]).encode('ascii')+b'\n')
        for row in db.execute('SELECT * FROM '+table+' ORDER BY 1'):
            typed=[['real',v.hex()] if type(v) is float else ['integer',v] if type(v) is int else ['text',v] for v in row]
            h.update(canon(['row',table,typed]).encode('ascii')+b'\n')
    return h.hexdigest()

class FreshHandoff(BoundedFixture):
    def observe(self):
        return replace(Fixture.observe(self),metadata_policy="PROJECT_MISSION_HANDOFF_V1")

class HandoffTests(unittest.TestCase):
    def fixture(self,kind=FreshHandoff):
        tmp=tempfile.TemporaryDirectory(prefix='nz490-')
        f=kind(Path(tmp.name))
        def clean():
            f.close();tmp.cleanup();host.retire_bounded_fixture(f.pin)
        self.addCleanup(clean)
        return f

    def setup_pair(self):
        f=self.fixture()
        st=f.enable()
        p=st.create_project('Atlas','p0').id
        c=st.create_conversation(p,'Work').id
        q=st.create_project('Peer','p1').id
        d=st.create_conversation(q,'Work').id
        rev=st.save_draft(p,c,0,GOAL).revision
        st.save_draft(q,d,0,'peer private')
        with host.read_transaction(f.path,fixture=f.pin) as db:
            row=db.execute('SELECT id,name,root_path,root_key,root_identity FROM projects WHERE id=?',(p,)).fetchone()
        claim=mh.Claim('a'*32,'b'*32,p,c,rev,sha(GOAL),'c'*32,
                     mh.pin_digest(f.pin),'d'*64,row[4],sha(canon([row[0],*row[2:]])))
        return f,st,claim,q,d

    def make_payload(self,c):
        limits={'steps':4,'local':0,'cloud':0,'tool':3,'seconds':180}
        # Literal ae.create demo checkpoint and event independently framed.
        raw=dump({'schema':1,'id':c.mission_id,'title':'Demo ISA · recuperare după eroare',
                  'goal':GOAL,'mode':'demo','director':'local','local_model':'fixture-inert',
                  'routes':[],'cloud_confirmed':False,'public_network':False,'lab':False,
                  'require_review':False,'engineering_models':[],'limits':limits,
                  'used':{'steps':0,'local':0,'cloud':0,'tool':0},'status':'ready',
                  'created':1700000000.25,'updated':1700000000.25,'deadline':None,'pause_requested':False,
                  'inflight':None,'invalid':0,'attempts':{},'evidence':[],'reviews':[],
                  'observations':[],'uncertain':[],'diagnostics':[],'report':None,'reason':''})
        t=1700000000.5
        event=(1,c.mission_id,t,'created',dump({'director':'local','limits':limits,
                                               'routes':[],'mode':'demo','engineering_models':[]}))
        assoc=mh.Association(c.mission_id,sha(raw),1,sha(canon(event)),sha(GOAL),
                            len(GOAL.encode('utf-8')),'synthetic-dir','synthetic-file')
        return raw,t,event,assoc

    def claim(self,f,c):
        with f.writer('handoff_claim') as db:
            host.handoff_claim(db,c);db.commit()

    def publish(self,f,c):
        raw,t,event,a=self.make_payload(c)
        with f.writer('handoff_publish') as db:
            host.handoff_publish(db,c,raw,t,a);db.commit()
        return raw,event,a

    def snapshot(self,f):
        with host.read_transaction(f.path,fixture=f.pin) as db:
            self.assertEqual(db._before.metadata_sha256,reference(db))
            return db._before,oracle(db)[3],mh.rows(db)

    def test_enable_claim_publish_and_historical_readback(self):
        f,st,c,_,_=self.setup_pair()
        start,projects,old=self.snapshot(f)
        self.assertEqual(old,(((1,'1'*32,'1.0'),),(),(),(),(),()))
        self.assertEqual(start.ledger_sha256,f.ledger)
        self.assertEqual(f.owner.calls,1)
        self.claim(f,c)
        claimed,p1,mid=self.snapshot(f)
        self.assertNotEqual(start.metadata_sha256,claimed.metadata_sha256)
        self.assertEqual((p1,mid[1],mid[2:]),(projects,(c.row(),),((),(),(),())))
        raw,event,a=self.publish(f,c)
        final,p2,rows=self.snapshot(f)
        self.assertEqual((final.ledger_sha256,p2),(f.ledger,projects))
        self.assertNotEqual(final.metadata_sha256,claimed.metadata_sha256)
        self.assertEqual(rows,(old[0],(c.row(),),((c.mission_id,raw),),(event,),(a.row(),),(('agent_events',1),)))
        self.assertEqual(host._decode_anchor(f.marker.read_bytes()),final)
        # Later ordinary metadata update must preserve the historic handoff.
        f.store().save_draft(c.project_id,c.conversation_id,c.saved_revision,'new draft')
        next_pair,_,new_rows=self.snapshot(f)
        self.assertNotEqual(next_pair.metadata_sha256,final.metadata_sha256)
        self.assertEqual(new_rows,rows)
        self.assertEqual(next_pair.ledger_sha256,f.ledger)
        self.assertFalse((f.workspace/'autonomous').exists())

    def test_old_policy_digest_and_exclusion(self):
        f=self.fixture(BoundedFixture)
        st=f.enable()
        p=st.create_project('Old','p0').id
        c=st.create_conversation(p,'Work').id
        st.save_draft(p,c,0,GOAL)
        with host.read_transaction(f.path,fixture=f.pin) as db:
            self.assertEqual(db._before.metadata_sha256,oracle(db)[3])
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_schema WHERE name='project_agent_claims'").fetchone())
        for component in ('handoff_claim','handoff_publish'):
            with self.assertRaises(security_control.SecurityDenied):
                host.connect(f.path,must_exist=True,fixture=f.pin,component=component)
        with self.assertRaises(security_control.SecurityDenied):
            host.FixturePin(replace(f.identity,metadata_policy=mh.POLICY),1,
                            lambda:replace(f.observe(),metadata_policy=mh.POLICY),stop_latch=f.latch)
        self.assertEqual(st.read_conversation(p,c)[0].draft,GOAL)

    def test_foreign_stale_root_and_digest_claim(self):
        f,st,c,q,d=self.setup_pair()
        before=self.snapshot(f)
        for bad in (replace(c,project_id=q),replace(c,conversation_id=d),
                    replace(c,saved_revision=c.saved_revision+1),
                    replace(c,draft_sha256='0'*64),replace(c,owner_pin_sha256='0'*64),
                    replace(c,root_identity='object:peer'),replace(c,root_binding_sha256='0'*64)):
            with f.writer('handoff_claim') as db:
                with self.assertRaises(security_control.SecurityDenied):
                    host.handoff_claim(db,bad)
            self.assertEqual(self.snapshot(f),before)
        self.claim(f,c)
        before=self.snapshot(f)
        with f.writer('handoff_claim') as db:
            with self.assertRaises(security_control.SecurityDenied):
                host.handoff_claim(db,replace(c,approval_id='e'*32,mission_id='f'*32))
        self.assertEqual(self.snapshot(f),before)
        st.save_draft(c.project_id,c.conversation_id,c.saved_revision,'changed')
        before=self.snapshot(f)
        with self.assertRaises(security_control.SecurityDenied):self.publish(f,c)
        self.assertEqual(self.snapshot(f),before)

    def test_fixed_sql_and_cross_component_denials(self):
        f,_,c,_,_=self.setup_pair()
        before=self.snapshot(f)
        with self.assertRaises(security_control.SecurityDenied):
            host.connect(f.path,must_exist=True,fixture=f.pin,component='ledger')
        with self.assertRaises(security_control.SecurityDenied):host.connect(f.path,must_exist=True)
        for component in ('metadata','handoff_claim','handoff_publish'):
            with f.writer(component) as db:
                for sql,args in (
                    ('INSERT INTO project_agent_claims VALUES (?,?,?,?,?,?,?,?,?,?,?)',c.row()),
                    ('INSERT OR REPLACE INTO project_agent_claims VALUES (?,?,?,?,?,?,?,?,?,?,?)',c.row()),
                    ('DELETE FROM project_agent_claims',()),('UPDATE project_agent_ready SET file_identity=\'bad\'',()),
                    ('INSERT INTO agent_missions VALUES (?,?)',(c.mission_id,'{}')),
                    ('INSERT INTO sqlite_sequence VALUES (\'agent_events\',1)',()),
                    ('UPDATE sqlite_sequence SET seq=9',()),
                    ('CREATE TABLE extra(id)',()),('CREATE TRIGGER x AFTER INSERT ON agent_missions BEGIN SELECT 1; END',()),
                    ("ATTACH DATABASE ':memory:' AS other",()),('SAVEPOINT x',())):
                    with self.assertRaises(sqlite3.DatabaseError):db.cursor().execute(sql,args)
                if component!='metadata':
                    with self.assertRaises(sqlite3.DatabaseError):db.cursor().execute("UPDATE conversations SET draft='bad'")
        self.assertEqual(self.snapshot(f),before)

    def test_malformed_publish_and_no_replay(self):
        f,_,c,_,_=self.setup_pair()
        self.claim(f,c)
        before=self.snapshot(f)
        raw,t,_,a=self.make_payload(c)
        for content,assoc in ((raw.replace('"status": "ready"','"status": "running"'),a),
                              (raw.replace('"schema": 1','"schema": true'),a),
                              (raw,replace(a,mission_file_bytes=1)),
                              (raw,replace(a,created_event_sha256='0'*64)),
                              (raw,replace(a,checkpoint_sha256='0'*64))):
            with f.writer('handoff_publish') as db:
                with self.assertRaises(security_control.SecurityDenied):
                    host.handoff_publish(db,c,content,t,assoc)
            self.assertEqual(self.snapshot(f),before)
        self.publish(f,c)
        after=self.snapshot(f)
        with self.assertRaises(security_control.SecurityDenied):self.publish(f,c)
        self.assertEqual(self.snapshot(f),after)

    def test_stop_after_insert_before_anchor(self):
        f,_,c,_,_=self.setup_pair()
        anchor=f.marker.read_bytes()
        with f.writer('handoff_claim') as db:
            host.handoff_claim(db,c)
            f.latch.set()
            with self.assertRaises(security_control.SecurityDenied):db.commit()
        self.assertTrue(f.pin._failed)
        self.assertEqual(f.marker.read_bytes(),anchor)
        with closing(sqlite3.connect(f.path)) as raw:
            self.assertEqual(raw.execute('SELECT count(*) FROM project_agent_claims').fetchone(),(0,))
        with self.assertRaises(security_control.SecurityDenied):host.connect(f.path,must_exist=True,fixture=f.pin,component='handoff_claim')

    def test_anchor_failure_and_commit_uncertainty(self):
        f,_,c,_,_=self.setup_pair()
        self.claim(f,c)
        anchor=f.marker.read_bytes()
        raw,t,_,a=self.make_payload(c)
        original=host.write_anchor
        def fail_after(path,value):
            original(path,value)
            raise OSError('synthetic uncertainty after durable anchor')
        with f.writer('handoff_publish') as db:
            host.handoff_publish(db,c,raw,t,a)
            with patch.object(host,'write_anchor',side_effect=fail_after):
                with self.assertRaises(security_control.SecurityDenied):db.commit()
        self.assertTrue(f.pin._failed)
        self.assertNotEqual(f.marker.read_bytes(),anchor)
        with closing(sqlite3.connect(f.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM project_agent_claims').fetchone(),(1,))
            for tab in ('agent_missions','agent_events','project_agent_ready','sqlite_sequence'):
                self.assertEqual(db.execute('SELECT count(*) FROM '+tab).fetchone(),(0,))
        with self.assertRaises(security_control.SecurityDenied):f.pair()

    def test_readback_loss_after_actual_commit_poison(self):
        f,_,c,_,_=self.setup_pair()
        self.claim(f,c)
        raw,t,event,a=self.make_payload(c)
        with f.writer('handoff_publish') as db:
            host.handoff_publish(db,c,raw,t,a)
            # Inject loss only at the positive readback, after SQLite commit.
            with patch.object(host,'read_transaction',side_effect=OSError('synthetic readback loss')):
                with self.assertRaises(security_control.SecurityDenied):db.commit()
        self.assertTrue(f.pin._failed)
        with closing(sqlite3.connect(f.path)) as db:
            self.assertEqual(db.execute('SELECT * FROM agent_missions').fetchall(),[(c.mission_id,raw)])
            self.assertEqual(db.execute('SELECT * FROM agent_events').fetchall(),[event])
            self.assertEqual(db.execute('SELECT * FROM project_agent_ready').fetchall(),[a.row()])
            self.assertEqual(db.execute('SELECT * FROM sqlite_sequence').fetchall(),[('agent_events',1)])
        with self.assertRaises(security_control.SecurityDenied):f.pair()

    def test_tampered_checkpoint_and_sequence_refuse_old_anchor(self):
        for table,statement in (
                ('agent_missions',"UPDATE agent_missions SET payload='{}'"),
                ('sqlite_sequence',"UPDATE sqlite_sequence SET seq=2")):
            with self.subTest(table=table):
                f,_,c,_,_=self.setup_pair()
                self.claim(f,c);self.publish(f,c)
                anchor=f.marker.read_bytes()
                f.raw(statement)
                with self.assertRaises(security_control.SecurityDenied):f.pair()
                self.assertEqual(f.marker.read_bytes(),anchor)
                with self.assertRaises(security_control.SecurityDenied):
                    host.connect(f.path,must_exist=True,fixture=f.pin,component='metadata')
                self.assertTrue(f.pin._failed)

    def test_anchor_tamper_and_mode1_stop(self):
        f,_,c,_,_=self.setup_pair()
        f.marker.write_bytes(b'{}')
        with self.assertRaises(security_control.SecurityDenied):self.claim(f,c)
        self.assertTrue(f.pin._failed)
        g=self.fixture()
        old=g.marker.read_bytes()
        g.latch.set()
        with self.assertRaises(ScopeError):enable_fixture(g.pin,g.approval,g.owner)
        self.assertEqual(g.owner.calls,0)
        self.assertEqual(g.marker.read_bytes(),old)
        self.assertTrue(g.pin._failed)
