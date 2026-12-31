import hashlib
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from factual_candidate_review import LiteralApproval
from factual_capture_candidate import SourceSnapshot, capture
from factual_catalog_fixture import SCHEMA
from factual_pending_fixture import put_pending, list_pending, SPACE, PREFIX
from factual_pending_review_fixture import accept_pending
from factual_query_fixture import query
from factual_record_codec import decode, encode
from factual_store_fixture import put, identity, SPACE as ACCEPTED_SPACE

P = 'project:'+'a'*32
Q = 'project:'+'b'*32
LITERAL = 'mașină roșie cu jante aurii'
NOW = 100
EXPIRY = 500


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'fixture.sqlite'
        self.db = sqlite3.connect(self.path)
        self.addCleanup(lambda: self.db.close())
        self.db.execute(SCHEMA)
        self.source = self.snapshot()
        self.candidate = self.capture(self.source)
        self.store_pending(self.candidate, self.source)

    def snapshot(self, i=1, revision=2, scope=P, literal=LITERAL):
        return SourceSnapshot(f'{i:032x}', revision, scope, 'user', '🚗 '+literal+' !')

    def capture(self, source, timestamp=NOW, literal=LITERAL):
        result = capture(source, source_message_id=source.message_id,
                         revision=source.revision, scope=source.scope, start=2,
                         end=2+len(literal), value=literal, kind='preference',
                         importance=6, mode='automatic', enabled=True, stop=False,
                         timestamp=timestamp, expiry=EXPIRY)
        self.assertEqual(result.status, 'CANDIDATE_ONLY')
        return result.canonical

    def store_pending(self, candidate, source, timestamp=NOW, literal=LITERAL):
        result = put_pending(self.db, candidate, current=source, scope=source.scope,
                             start=2, end=2+len(literal), timestamp=timestamp,
                             expiry=EXPIRY, now=timestamp, enabled=True, stop=False)
        self.assertEqual(result.status,'STORED_PENDING')

    def approval(self, candidate=None, source=None, literal=LITERAL):
        candidate = self.candidate if candidate is None else candidate
        source = self.source if source is None else source
        return LiteralApproval(hashlib.sha256(candidate).hexdigest(),
                               hashlib.sha256(source.text.encode()).hexdigest(),
                               2, 2+len(literal), 110, 200)

    def transition(self, **kw):
        args = dict(scope=P,pending_id=identity(PREFIX+'a'*32,self.source.message_id),
                    revision=self.source.revision,candidate_sha256=hashlib.sha256(self.candidate).hexdigest(),
                    current=self.source,start=2,end=2+len(LITERAL),
                    approval=self.approval(),now=120,enabled=True,stop=False)
        args.update(kw)
        return accept_pending(self.db,**args)

    def assert_status(self, result, status):
        self.assertEqual(result.status,status)
        self.assertFalse(result.operational_authority)

    def pending(self, scope=P, now=120):
        return list_pending(self.db,scope=scope,now=now,enabled=True,stop=False)

    def accepted(self, scope=P, now=120):
        return query(self.db,scope=scope,now=now,enabled=True,stop=False,query='mașină')

    def put_accepted(self, **changes):
        rec=replace(decode(self.candidate),provenance='USER_REPORTED',**changes)
        put(self.db,rec,scope=rec.scope,enabled=True,stop=False)
        return rec

    def reopen(self):
        self.db.close()
        self.db=sqlite3.connect(self.path)

    def rows(self):
        return self.db.execute('SELECT * FROM chunks ORDER BY id,space').fetchall()

    def unchanged(self, status, **changes):
        before=self.rows()
        data=self.path.read_bytes()
        self.assert_status(self.transition(**changes),status)
        self.assertEqual(self.rows(),before)
        self.assertEqual(self.path.read_bytes(),data)
        self.assertFalse(self.db.in_transaction)

    def test_actual_capture_pending_review_restart_query(self):
        self.assertEqual(self.accepted().records,())
        self.assertEqual(self.pending().records,(decode(self.candidate),))
        self.assert_status(self.transition(),'ACCEPTED_AND_RETIRED')
        self.reopen()
        self.assertEqual(self.pending().records,())
        expected=replace(decode(self.candidate),provenance='USER_REPORTED')
        result=self.accepted()
        self.assertEqual(result.status,'DATA_UNTRUSTED')
        self.assertEqual(result.records,(expected,))
        self.assertFalse(result.operational_authority)
        self.assertEqual(len(self.rows()),1)
        self.assertEqual(self.rows()[0][1],ACCEPTED_SPACE)
        self.assertEqual(self.rows()[0][4],encode(expected).decode())

    def test_replay_does_not_duplicate_or_write(self):
        self.assert_status(self.transition(),'ACCEPTED_AND_RETIRED')
        self.reopen()
        self.unchanged('HOLD_PENDING_UNAVAILABLE')

    def test_no_affirmation_or_wrong_digest(self):
        self.unchanged('HOLD_AFFIRMATION_REQUIRED',approval=None)
        self.unchanged('HOLD_APPROVAL',approval=replace(self.approval(),source_sha256='0'*64))
        self.unchanged('HOLD_APPROVAL',approval=True)
        self.unchanged('HOLD_PENDING_SELECTION',candidate_sha256='0'*64)

    def test_revision_and_current_source_changes(self):
        self.unchanged('HOLD_PENDING_SELECTION',revision=1)
        self.unchanged('HOLD_SOURCE',current=replace(self.source,revision=3))
        self.unchanged('HOLD_SOURCE',current=replace(self.source,message_id='f'*32))
        self.unchanged('HOLD_SOURCE',current=replace(self.source,role='assistant'))
        self.unchanged('HOLD_SPAN',start=3)
        self.unchanged('HOLD_APPROVAL',current=replace(self.source,text=self.source.text+' not'))

    def test_wrong_scope_cannot_touch_other_scope(self):
        other=self.snapshot(scope=Q)
        self.store_pending(self.capture(other),other)
        self.unchanged('HOLD_PENDING_UNAVAILABLE',scope=Q)
        self.unchanged('HOLD_SCOPE',current=other)
        self.assert_status(self.transition(),'ACCEPTED_AND_RETIRED')
        self.assertEqual(self.pending(scope=Q).records,(decode(self.capture(other)),))
        self.assertEqual(self.accepted(scope=Q).records,())

    def test_expiry_and_stop_off(self):
        self.unchanged('HOLD_TIME',now=EXPIRY)
        self.unchanged('HOLD_TIME',now=99)
        self.unchanged('HOLD_APPROVAL',now=200)
        for kwargs,status in ((dict(stop=True),'HOLD_STOP'),(dict(stop=0),'HOLD_STOP'),
                              (dict(enabled=False),'HOLD_DISABLED'),(dict(enabled=1),'HOLD_DISABLED')):
            self.unchanged(status,**kwargs)

    def test_already_accepted_exact_cleanup_without_reasking(self):
        accepted=self.put_accepted()
        self.reopen()
        self.assert_status(self.transition(approval=None),'RETIRED_ALREADY_RECORDED')
        self.reopen()
        self.assertEqual(self.accepted().records,(accepted,))
        self.assertEqual(self.pending().records,())
        self.unchanged('HOLD_PENDING_UNAVAILABLE',approval=None)

    def test_already_accepted_cleanup_still_requires_exact_current_observation(self):
        self.put_accepted()
        self.unchanged('HOLD_SOURCE',approval=None,current=replace(self.source,revision=3))
        self.unchanged('HOLD_TIME',approval=None,now=EXPIRY)
        self.unchanged('HOLD_PENDING_SELECTION',approval=None,revision=1)

    def test_same_revision_different_accepted_conflict(self):
        self.put_accepted(value='mașină albastră')
        self.unchanged('HOLD_STORE_CONFLICT',approval=None)
        self.unchanged('HOLD_STORE_CONFLICT')

    def test_accepted_tombstone_never_resurrect(self):
        self.put_accepted(status='deleted',value='',revision=1)
        self.unchanged('HOLD_STORE_STATE')
        self.assertEqual(self.accepted().records,())

    def test_newer_accepted_revision_and_nonmonotonic_timestamp(self):
        self.put_accepted(revision=3)
        self.unchanged('HOLD_STORE_CONFLICT')

    def test_older_active_accepted_revision_atomically_replaced(self):
        self.put_accepted(revision=1,timestamp=90,value='mașină albastră')
        self.unchanged('HOLD_AFFIRMATION_REQUIRED',approval=None)
        self.assert_status(self.transition(),'ACCEPTED_AND_RETIRED')
        self.reopen()
        self.assertEqual(self.accepted().records,(replace(decode(self.candidate),provenance='USER_REPORTED'),))
        self.assertEqual(self.pending().records,())

    def test_older_accepted_timestamp_conflict(self):
        self.put_accepted(revision=1,timestamp=105)
        self.unchanged('HOLD_STORE_CONFLICT')

    def test_corrupt_accepted_identity_detected_no_new_insert(self):
        self.put_accepted()
        self.db.execute('UPDATE chunks SET id=? WHERE space=?',('f'*64,ACCEPTED_SPACE))
        self.db.commit()
        self.unchanged('HOLD_INVALID')

    def test_duplicate_accepted_scope_source_detected(self):
        self.put_accepted()
        self.db.execute('INSERT INTO chunks SELECT ?,space,source,scope,content,vector,ts FROM chunks WHERE space=?',
                        ('f'*64,ACCEPTED_SPACE))
        self.db.commit()
        self.unchanged('HOLD_STORE_CONFLICT')

    def test_delete_failure_rolls_back_accepted_insert(self):
        seen=[]
        def authorize(action,arg1,arg2,dbname,source):
            if action==sqlite3.SQLITE_INSERT and arg1=='chunks':
                seen.append('insert')
            if action==sqlite3.SQLITE_DELETE and arg1=='chunks':
                seen.append('delete-denied')
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        before=self.rows()
        self.db.set_authorizer(authorize)
        self.unchanged('HOLD_INVALID')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['insert','delete-denied'])
        self.reopen()
        self.assertEqual(self.rows(),before)
        self.assertEqual(self.accepted().records,())
        self.assertEqual(self.pending().records,(decode(self.candidate),))

    def test_delete_failure_rolls_back_accepted_update(self):
        old=self.put_accepted(revision=1,timestamp=90,value='mașină albastră')
        seen=[]
        def authorize(action,arg1,arg2,dbname,source):
            if action==sqlite3.SQLITE_UPDATE and arg1=='chunks':
                seen.append('update')
            if action==sqlite3.SQLITE_DELETE and arg1=='chunks':
                seen.append('delete-denied')
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.db.set_authorizer(authorize)
        self.unchanged('HOLD_INVALID')
        self.db.set_authorizer(None)
        self.assertIn('update',seen)
        self.assertIn('delete-denied',seen)
        self.reopen()
        self.assertEqual(self.accepted().records,(old,))
        self.assertEqual(self.pending().records,(decode(self.candidate),))

    def test_commit_failure_rolls_back_both(self):
        seen=[]
        def authorize(action,arg1,arg2,dbname,source):
            if action==sqlite3.SQLITE_TRANSACTION and arg1=='COMMIT':
                seen.append('commit-denied')
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        self.db.set_authorizer(authorize)
        self.unchanged('HOLD_INVALID')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['commit-denied'])
        self.reopen()
        self.assertEqual(self.accepted().records,())
        self.assertEqual(self.pending().records,(decode(self.candidate),))

    def test_explicit_selected_digest_changes_after_proposal_correction(self):
        new_source=self.snapshot(revision=3)
        new_raw=self.capture(new_source,timestamp=101)
        self.store_pending(new_raw,new_source,timestamp=101)
        self.unchanged('HOLD_PENDING_SELECTION')
        self.assert_status(self.transition(current=new_source,revision=3,
                           candidate_sha256=hashlib.sha256(new_raw).hexdigest(),
                           approval=self.approval(new_raw,new_source)),
                           'ACCEPTED_AND_RETIRED')

    def test_corrupt_pending_and_schema_holds(self):
        self.db.execute("UPDATE chunks SET vector='[]' WHERE space=?",(SPACE,))
        self.db.commit()
        self.unchanged('HOLD_INVALID')
        self.db.execute('CREATE TEMP TABLE chunks(x)')
        self.assert_status(self.transition(),'HOLD_INVALID')
        self.db.execute('DROP TABLE temp.chunks')
        self.db.execute('BEGIN')
        self.assert_status(self.transition(),'HOLD_INVALID')
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()

    def test_accepted_capacity_no_implicit_eviction(self):
        for i in range(512):
            self.put_accepted(source_message_id=f'{i+100:032x}')
        self.unchanged('HOLD_ACCEPTED_CAPACITY')
        self.assertEqual(len(self.rows()),513)
