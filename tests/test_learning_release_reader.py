"""Read the pinned v0.12.4 reader with the selected source identity.

Set NAZERA_RELEASE_READER_DIR to a directory with the three pinned release
modules, or run this test in the candidate checkout. A separate historical
checkout keeps the original v0.12.4 identity pin. The full demo additionally
requires the complete source checkout. Missing optional source is reported as
SKIP; an explicitly supplied but nonmatching source is a test failure.
"""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from copy import deepcopy
import hashlib
import importlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
import unittest
from unittest import mock

from learning_core import LearningEngine, LearningStore, Mode, ContractError, budget
from learning_core.contract import validate_experience, validate_evidence
from test_learning_core import Base, DURATION, claim, context

COMMIT='c62dafaa14fb514b3ef43d9aad397da3e9321bc6'
BLOBS={
    'experience_journal.py':'43cc47b7922d65d7b5b3582b5ed3440cce0f7055',
    'experience_errors.py':'eabdba12f90d5823392188de59e35f8ae6a48da5',
    'evidence_integrity.py':'961c675c3d18b029feb94ac84179d6f6a8b6caf0',
}
HISTORIC_IDENTITY_BLOB='6eb5fefb24130243f93d1a164efe37088e374a52'
CURRENT_IDENTITY_BLOB='e0293de7b9f44ac65fd6b5ebb2701997e57a60b6'
REPO_ROOT=Path(__file__).resolve().parents[1]


def git_blob(path):
    # Windows checkout may use CRLF; Git's canonical source blob is LF.
    raw=Path(path).read_bytes().replace(b'\r\n',b'\n')
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def sha256(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ReleaseSource:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        selected=os.environ.get('NAZERA_RELEASE_READER_DIR')
        root=Path(selected).resolve() if selected else REPO_ROOT
        if not selected and not (root/'experience_journal.py').is_file():
            raise unittest.SkipTest('v0.12.3 reader source not present; set NAZERA_RELEASE_READER_DIR')
        identity_blob=HISTORIC_IDENTITY_BLOB if root!=REPO_ROOT else CURRENT_IDENTITY_BLOB
        for name,expected in BLOBS.items():
            path=root/name
            if not path.is_file() or git_blob(path)!=expected:
                raise AssertionError(f'not the pinned v0.12.3 blob: {path}')
        if not (root/'identity.py').is_file() or git_blob(root/'identity.py')!=identity_blob:
            raise AssertionError(f'not the selected identity blob: {root / "identity.py"}')
        # Import verified modules, not a local test double or another checkout.
        sys.path.insert(0,str(root))
        cls.addClassCleanup(sys.path.remove,str(root))
        cls.journal=importlib.import_module('experience_journal')
        cls.integrity=importlib.import_module('evidence_integrity')
        for module in (cls.journal,cls.integrity,importlib.import_module('experience_errors'),importlib.import_module('identity')):
            name=Path(module.__file__).name
            expected=identity_blob if name=='identity.py' else BLOBS[name]
            if Path(module.__file__).resolve()!=root/name or git_blob(module.__file__)!=expected:
                raise AssertionError('loaded module is not pinned release source')
        cls.release_root=root


class TestReleaseReader(ReleaseSource,Base):
    def setUp(self):
        super().setUp()
        self.observer=LearningEngine(self.store,mode=Mode.OBSERVE,budget_id='fixture-budget')
        self.source=self.root/'studio.sqlite'
        self.mission='1'*32
        self.evidence_id='3'*32
        self.unknown_action='4'*32
        self.legacy_action='5'*32
        self.make_journal()

    def make_journal(self):
        j=self.journal
        m={'id':self.mission,'director':'local','local_model':'qwen3:4b','mode':'demo',
           'used':{'steps':1,'tool':0,'local':0,'cloud':0},'schema':1,'limits':{'steps':16,'tool':10,'seconds':1800,'local':0,'cloud':0},
           'deadline':1800000000,'cloud_confirmed':False,'public_network':False,'lab':False,'require_review':False,
           'engineering_models':[],'routes':[],'evidence':[],'observations':[]}
        def action(kind,args,refs=()): return {'kind':kind,'args':args,'route':None,'fingerprint':'b'*64,'evidence':list(refs)}
        with closing(sqlite3.connect(self.source)) as c:
            c.execute('CREATE TABLE agent_missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            c.execute('CREATE TABLE agent_events (seq INTEGER PRIMARY KEY AUTOINCREMENT, mission TEXT NOT NULL REFERENCES agent_missions(id), created REAL NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL)')
            j.initialize(c)
            with c:
                c.execute('INSERT INTO agent_missions VALUES (?,?)',(self.mission,'{}'))
                def event(kind,payload):
                    return c.execute('INSERT INTO agent_events(mission,created,kind,payload) VALUES(?,?,?,?)',(self.mission,time.time(),kind,json.dumps(payload))).lastrowid
                # Decision and unrelated row: the release page includes only terminal episodes.
                decision_start=event('decision_started',{'step':1,'context':j.context(m,'decision')})
                event('decision_accepted',{'journal':j.terminal({'phase':'decision','step':1,'started_event_seq':decision_start},'succeeded')})
                event('auxiliary',{'synthetic':True})
                a=action('isa',{'altitudes_m':[0,1000,2000]})
                start=event('action_started',{'id':self.evidence_id,'step':1,'kind':'isa','evidence':[], 'context':j.context(m,'action',a)})
                terminal=j.terminal({'phase':'action','step':1,'started_event_seq':start},'succeeded',evidence_id=self.evidence_id,files=[{'sha256':'a'*64,'bytes':32}])
                metadata=self.integrity.build_evidence('isa',self.evidence_id,[],[],[],'sha256:'+'d'*64)
                event('action_finished',{'id':self.evidence_id,'kind':'isa','journal':terminal,'evidence_metadata':metadata})
                self.success_start=start
                b=action('calculate',{'expression':'2+2'},[self.evidence_id])
                start=event('action_started',{'id':self.unknown_action,'step':2,'kind':'calculate','evidence':[self.evidence_id],'context':j.context(m,'action',b)})
                errors=[{'category':'interruption','code':'interrupted','certainty':'confirmed','http_status':None,'origin_code':None}]
                self.unknown_terminal=event('uncertain',{'id':self.unknown_action,'kind':'calculate','journal':j.terminal({'phase':'action','step':2,'started_event_seq':start},'unknown',errors=errors)})
                self.unknown_start=start
                self.legacy_terminal=event('uncertain',{'id':self.legacy_action,'kind':'calculate','phase':'action','step':3})

    def persisted_cursor(self):
        with self.store.read() as c:
            row=c.execute('SELECT cursor FROM cursors WHERE source=?',(self.reader().source_id,)).fetchone()
            return row[0] if row else None

    def reader(self): return self.journal.ExperienceReader(self.source)

    def test_release_projection_ingested_without_epistemic_upgrade(self):
        reader=self.reader(); page=reader.read_after(limit=25); source_hash=sha256(self.source)
        self.assertEqual(len(page['experiences']),4)
        for row in page['experiences']:
            self.assertEqual(validate_experience(row,reader.source_id),row)
        raw_evidence=reader.get_evidence(self.evidence_id)
        self.assertEqual(validate_evidence(raw_evidence),raw_evidence)
        self.assertNotIn('revision',raw_evidence)
        self.assertIsNone(reader.get_evidence(self.evidence_id,revision=2))
        with mock.patch.object(reader,'get_evidence',wraps=reader.get_evidence) as get:
            self.assertEqual(self.observer.ingest(reader,limit=25,duration_ms=DURATION),4)
            get.assert_called_once_with(self.evidence_id,revision=1)
        self.assertEqual(sha256(self.source),source_hash)
        self.assertEqual(self.persisted_cursor(),page['next_cursor'])
        self.assertEqual(self.store.counts()['experience'],4)
        self.assertEqual(self.store.counts()['evidence'],1)
        self.assertEqual(self.store.counts()['lesson'],0)
        for raw in page['experiences']:
            self.assertEqual(self.store.journal_experience(raw['experience_id'],raw['revision']),raw)
        self.assertEqual(self.store.journal_evidence(reader.source_id,self.evidence_id),raw_evidence)
        self.assertIsNone(self.store.journal_evidence(reader.source_id,self.evidence_id,2))
        with self.store.read() as c:
            rows=[json.loads(r[0]) for r in c.execute('SELECT body FROM evidence')]
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['access_class'],'metadata_only')
            self.assertEqual(rows[0]['independence'],'UNKNOWN')
            self.assertIs(rows[0]['integrity_verified'],False)
            self.assertIsNone(rows[0]['claim_digest'])
            self.assertEqual(rows[0]['verification_records'],[])
            self.assertEqual(rows[0]['release_projection']['verification_records'],raw_evidence['verification_records'])
            self.assertEqual(c.execute('SELECT COUNT(*) FROM experience_evidence').fetchone()[0],2)
            for body, in c.execute('SELECT body FROM experience'):
                row=json.loads(body)
                self.assertEqual(row['mission_status'],'UNKNOWN')
                self.assertEqual(row['epistemic_status'],'UNVERIFIED')
        self.assertEqual(self.engine.detect(duration_ms=DURATION),0)
        self.assertEqual(self.engine.retrieve(context(),duration_ms=DURATION),[])
        self.assertEqual(self.observer.ingest(reader,limit=25,duration_ms=DURATION),0)
        self.assertEqual(self.persisted_cursor(),page['next_cursor'])

    def test_release_restart_unknown_revision_two_atomic_cursor_and_history(self):
        reader=self.reader(); first=reader.read_after(limit=25)
        self.observer.ingest(reader,limit=25,duration_ms=DURATION)
        original=next(x for x in first['experiences'] if x['started_event_seq']==self.unknown_start)
        ident=original['experience_id']; old_cursor=self.persisted_cursor()
        self.assertEqual(original['operational_status'],'unknown')
        with closing(sqlite3.connect(self.source)) as c, c:
            c.execute('BEGIN IMMEDIATE')
            self.journal.append_usage_revision(c,self.unknown_terminal,2,{'requests':1})
        source_hash=sha256(self.source)
        self.store=LearningStore(self.store.path)
        self.observer=LearningEngine(self.store,mode=Mode.OBSERVE,budget_id='fixture-budget')
        resumed=self.reader(); expected=resumed.read_after(old_cursor,limit=25)
        self.assertEqual(len(expected['experiences']),1)
        revised=expected['experiences'][0]
        self.assertEqual(revised['experience_id'],ident)
        self.assertEqual(revised['revision'],2)
        self.assertEqual(revised['usage'],{'requests':1})
        self.assertEqual(revised['operational_status'],'unknown')
        self.assertEqual(revised['epistemic_status'],'not_assessed')
        self.assertIsNone(revised['output_evidence_id'])
        # Fail after record insertion and cursor write, before transaction commit.
        with self.store.transaction() as c:
            c.execute("CREATE TRIGGER test_interrupt BEFORE INSERT ON audit WHEN NEW.event='ingest' BEGIN SELECT RAISE(ABORT,'synthetic interruption'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.observer.ingest(resumed,limit=25,duration_ms=DURATION)
        self.assertEqual(self.persisted_cursor(),old_cursor)
        self.assertIsNone(self.store.journal_experience(ident,2))
        self.assertEqual(self.store.journal_experience(ident,1),original)
        with self.store.transaction() as c: c.execute('DROP TRIGGER test_interrupt')
        self.assertEqual(self.observer.ingest(resumed,limit=25,duration_ms=DURATION),1)
        self.assertEqual(self.persisted_cursor(),expected['next_cursor'])
        self.assertEqual(self.store.journal_experience(ident,1),resumed.get_experience(ident,revision=1))
        self.assertEqual(self.store.journal_experience(ident,2),resumed.get_experience(ident,revision=2))
        self.assertEqual(self.store.journal_experience(ident,2),resumed.get_experience(ident))
        self.assertEqual(self.store.counts()['experience'],5)
        self.assertEqual(self.store.counts()['evidence'],1)
        self.assertEqual(self.observer.ingest(resumed,limit=25,duration_ms=DURATION),0)
        self.assertEqual(sha256(self.source),source_hash)
        self.assertEqual(self.engine.detect(duration_ms=DURATION),0)
        self.assertEqual(self.store.counts()['lesson'],0)
        with self.store.read() as c:
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(c.execute('SELECT rev FROM experience WHERE id=? ORDER BY rev',(ident,)).fetchall(),[(1,),(2,)])

    def test_tampered_release_page_or_attestation_rollback(self):
        reader=self.reader(); original=reader.read_after(limit=25)
        broken=deepcopy(original); broken['experiences'][1]['operational_status']='failed'
        with mock.patch.object(reader,'read_after',return_value=broken):
            with self.assertRaises(ContractError): self.observer.ingest(reader,limit=25,duration_ms=DURATION)
        forged=reader.get_evidence(self.evidence_id)
        forged['verification_records'][0]['status']='PASS'
        with mock.patch.object(reader,'get_evidence',return_value=forged):
            with self.assertRaises(ContractError): self.observer.ingest(reader,limit=25,duration_ms=DURATION)
        self.assertIsNone(self.persisted_cursor())
        self.assertEqual(self.store.counts()['experience'],0)
        self.assertEqual(self.store.counts()['evidence'],0)

    def test_concurrent_release_cursor_compare_and_swap(self):
        # Two real readers see the same immutable page, then race to commit.
        readers=[self.reader(),self.reader()]
        expected=readers[0].read_after(limit=25)
        rendezvous=Barrier(2)
        def attempt(reader):
            original=reader.read_after
            def synchronized(cursor=None,limit=100):
                result=original(cursor,limit)
                rendezvous.wait(timeout=5)
                return result
            with mock.patch.object(reader,'read_after',side_effect=synchronized):
                try:
                    return self.observer.ingest(reader,limit=25,duration_ms=10000)
                except ContractError as exc:
                    return str(exc)
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes=list(pool.map(attempt,readers))
        self.assertIn(4,outcomes)
        self.assertIn('cursor changed concurrently; retry',outcomes)
        self.assertEqual(self.persisted_cursor(),expected['next_cursor'])
        self.assertEqual(self.store.counts()['experience'],4)
        self.assertEqual(self.store.counts()['evidence'],1)

    def test_missing_metadata_reference_is_not_manufactured(self):
        reader=self.reader()
        with mock.patch.object(reader,'get_evidence',return_value=None):
            self.assertEqual(self.observer.ingest(reader,limit=25,duration_ms=DURATION),4)
        self.assertEqual(self.store.counts()['evidence'],0)
        raw=self.store.journal_experience(f'{reader.source_id}:experience:{self.success_start}',1)
        self.assertEqual(raw['output_evidence_id'],self.evidence_id)
        with self.store.read() as c:
            row=self.store._get(c,'experience',(raw['experience_id'],1))
            self.assertEqual(row['unresolved_evidence_ids'],[self.evidence_id])
            self.assertEqual(row['evidence_refs'],[])
        self.assertEqual(self.engine.detect(duration_ms=DURATION),0)


class TestShadowBoundary(Base):
    learning_mode=Mode.SHADOW

    def test_t18_shadow_history_is_not_implicitly_reused(self):
        key,_,_=self.propose(claim(18,2,20),validate=True)
        self.assertEqual(self.engine.retrieve(context(claim(18,2,20)),duration_ms=DURATION),[])
        before=self.store.history(*key)
        reopened=LearningStore(self.store.path)
        with self.assertRaisesRegex(ContractError,'scope mismatch'):
            LearningEngine(reopened,mode=Mode.ACTIVE,budget_id='fixture-budget',baseline_id='baseline',isolated_experiment=True,active_authorized=True)
        self.assertEqual(reopened.history(*key),before)
        with reopened.read() as c:
            self.assertEqual(c.execute('SELECT mode,baseline_id FROM learning_scope').fetchone(),('SHADOW','baseline'))

    def test_scope_is_immutable_and_old_unknown_history_quarantined(self):
        key,_,_=self.propose(claim(18,2,20),validate=True)
        original=self.store.history(*key)
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.transaction() as c: c.execute("UPDATE learning_scope SET mode='ACTIVE'")
        v2=self.root/'legacy-v2.sqlite'
        with closing(sqlite3.connect(self.store.path)) as src, closing(sqlite3.connect(v2)) as dest:
            src.backup(dest)
            with dest:
                dest.execute('DROP TABLE learning_scope')
                dest.execute('PRAGMA user_version=2')
        old=LearningStore(v2)
        self.assertEqual(old.history(*key),original)
        with old.read() as c:
            self.assertEqual(c.execute('SELECT mode FROM learning_scope').fetchone(),('LEGACY_UNCLASSIFIED',))
        with self.assertRaisesRegex(ContractError,'scope mismatch'):
            LearningEngine(old,mode=Mode.ACTIVE,budget_id='fixture-budget',baseline_id='baseline',isolated_experiment=True,active_authorized=True)

    def test_active_retrieval_guard_even_if_mode_field_changes(self):
        self.propose(validate=True)
        # This is not a supported API; exercise defense-in-depth against an
        # in-process host programming error, not a general Python sandbox.
        self.engine._mode=Mode.ACTIVE
        with self.assertRaises(ContractError): self.engine.retrieve(context(),duration_ms=DURATION)


class TestFullReleaseDemo(ReleaseSource,Base):
    def test_actual_demo_no_inference(self):
        if not (self.release_root/'autonomous_engine.py').is_file():
            self.skipTest('complete v0.12.4 checkout unavailable; component reader test is separate')
        self.assertIn(git_blob(self.release_root/'autonomous_engine.py'),('83c0065bda1925d4e4535489936349770fa440f0','6c507bcfa69e86bf190d32833334ed2617531f18'))
        self.assertEqual(git_blob(self.release_root/'tests'/'storage_fixtures.py'),'b5cadf6bd41b24ca1414f48c2d5872bb728eaf77')
        sys.path.insert(0,str(self.release_root/'tests'))
        self.addCleanup(sys.path.remove,str(self.release_root/'tests'))
        import autonomous_engine as ae
        from storage_fixtures import isolated_storage
        if Path(ae.__file__).resolve().parent!=self.release_root:
            self.fail('loaded autonomous engine is not from selected release directory')
        # No model invocation even if the demo unexpectedly tries to call one.
        profile=self.root/'synthetic-profile'; profile.mkdir()
        with isolated_storage(profile):
            with mock.patch.object(ae.tools,'invoke',side_effect=AssertionError('inference forbidden')) as inference:
                mid=ae.create('synthetic release demo',mode='demo')['id']
                ae.claim(mid); ae.run_loop(mid)
                inference.assert_not_called()
            self.assertIn(ae.get(mid)['status'],{'completed','completed_unreviewed'})
            path=profile/'studio.sqlite'; before=sha256(path)
            reader=self.journal.ExperienceReader(path); page=reader.read_after(limit=25)
            self.assertGreater(len(page['experiences']),0)
            observer=LearningEngine(self.store,mode=Mode.OBSERVE,budget_id='fixture-budget')
            self.assertEqual(observer.ingest(reader,limit=25,duration_ms=DURATION),len(page['experiences']))
            for raw in page['experiences']:
                self.assertEqual(self.store.journal_experience(raw['experience_id'],raw['revision']),raw)
            self.assertEqual(sha256(path),before)
            self.assertEqual(self.store.counts()['lesson'],0)
