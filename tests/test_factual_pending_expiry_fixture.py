import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from factual_capture_candidate import SourceSnapshot, capture
from factual_catalog_fixture import SCHEMA
from factual_pending_expiry_fixture import expire_pending
from factual_pending_fixture import put_pending, list_pending, SPACE
from factual_query_fixture import query
from factual_record_codec import decode
from factual_store_fixture import put, SPACE as ACCEPTED_SPACE

P='project:'+'a'*32
Q='project:'+'b'*32
R='project:'+'c'*32
NOW=100
EXPIRY=200
LITERAL='mașină roșie cu jante aurii'


class ExpiryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'expiry.sqlite'
        self.db=sqlite3.connect(self.path,cached_statements=0)
        self.addCleanup(lambda: self.db.close())
        self.db.execute(SCHEMA)

    def source(self,i=1,revision=2,scope=P):
        return SourceSnapshot(f'{i:032x}',revision,scope,'user',LITERAL)

    def candidate(self,source,timestamp=NOW,expiry=EXPIRY):
        result=capture(source,source_message_id=source.message_id,
                       revision=source.revision,scope=source.scope,start=0,
                       end=len(LITERAL),value=LITERAL,kind='preference',importance=6,
                       mode='automatic',enabled=True,stop=False,
                       timestamp=timestamp,expiry=expiry)
        self.assertEqual(result.status,'CANDIDATE_ONLY')
        return result.canonical

    def pending(self,source=None,timestamp=NOW,expiry=EXPIRY,expect='STORED_PENDING'):
        source=self.source() if source is None else source
        raw=self.candidate(source,timestamp,expiry)
        result=put_pending(self.db,raw,current=source,scope=source.scope,start=0,
                           end=len(LITERAL),timestamp=timestamp,expiry=expiry,now=timestamp,
                           enabled=True,stop=False)
        self.assertEqual(result.status,expect)
        return decode(raw)

    def accepted(self,record,**changes):
        rec=replace(record,provenance='USER_REPORTED',**changes)
        put(self.db,rec,scope=rec.scope,enabled=True,stop=False)
        return rec

    def clean(self,**kw):
        args=dict(scope=P,registered_projects=('a'*32,'b'*32),
                  now=EXPIRY,enabled=True,stop=False)
        args.update(kw)
        return expire_pending(self.db,**args)

    def rows(self):
        return self.db.execute('SELECT * FROM chunks ORDER BY id,space').fetchall()

    def status(self,result,status,retired=0,retained=0):
        self.assertEqual((result.status,result.retired,result.retained_expired,
                          result.operational_authority),(status,retired,retained,False))

    def unchanged(self,status,retained=0,**kw):
        before=self.rows()
        data=self.path.read_bytes()
        self.status(self.clean(**kw),status,retained=retained)
        self.assertEqual(self.rows(),before)
        self.assertEqual(self.path.read_bytes(),data)
        self.assertFalse(self.db.in_transaction)

    def reopen(self):
        self.db.close()
        self.db=sqlite3.connect(self.path,cached_statements=0)

    def test_expiry_boundary_and_restart_durable_accepted_proof(self):
        rec=self.pending()
        self.accepted(rec,expiry=None)
        self.unchanged('NO_EXPIRED',now=EXPIRY-1)
        self.status(self.clean(),'EXPIRED_RETIRED',1)
        self.reopen()
        self.assertEqual(self.db.execute('SELECT space FROM chunks').fetchall(),[(ACCEPTED_SPACE,)])
        result=query(self.db,scope=P,now=EXPIRY,enabled=True,stop=False,query='mașină')
        self.assertEqual(result.records,(replace(rec,provenance='USER_REPORTED',expiry=None),))
        self.unchanged('NO_EXPIRED')

    def test_unreviewed_expiry_preserves_replay_guard(self):
        rec=self.pending()
        self.unchanged('HOLD_REPLAY_GUARD',retained=1)
        self.reopen()
        result=list_pending(self.db,scope=P,now=EXPIRY,enabled=True,stop=False)
        self.assertEqual(result.records,())
        self.pending(timestamp=EXPIRY,expiry=EXPIRY+100,expect='HOLD_TIME')
        self.assertEqual(self.db.execute('SELECT count(*) FROM chunks').fetchone(),(1,))
        # Even a trusted newer snapshot cannot replace the expired proposal
        # without an independently designed durable retirement/replay policy.
        self.pending(self.source(revision=3),timestamp=EXPIRY,expiry=EXPIRY+100,
                     expect='HOLD_TIME')

    def test_older_active_accepted_is_not_replay_proof(self):
        rec=self.pending()
        self.accepted(rec,revision=1)
        self.unchanged('HOLD_REPLAY_GUARD',retained=1)

    def test_tombstone_blocks_replay_at_all_revisions_after_cleanup(self):
        rec=self.pending()
        tombstone=self.accepted(rec,status='deleted',value='',revision=1)
        self.status(self.clean(),'EXPIRED_RETIRED',1)
        self.reopen()
        for revision in (2,3):
            self.pending(self.source(revision=revision),timestamp=EXPIRY,
                         expiry=EXPIRY+100,expect='HOLD_ACCEPTED_CONFLICT')
        self.assertEqual(len(self.rows()),1)
        self.assertEqual(query(self.db,scope=P,now=EXPIRY,enabled=True,
                               stop=False,query='mașină').records,())
        self.assertEqual(self.rows()[0][1],ACCEPTED_SPACE)
        self.assertEqual(tombstone.status,'deleted')

    def test_active_accepted_blocks_same_revision_after_cleanup_but_new_revision_requires_current(self):
        rec=self.pending()
        self.accepted(rec)
        self.status(self.clean(),'EXPIRED_RETIRED',1)
        self.reopen()
        self.pending(timestamp=EXPIRY,expiry=EXPIRY+100,expect='HOLD_ACCEPTED_CONFLICT')
        self.pending(self.source(revision=3),timestamp=EXPIRY,expiry=EXPIRY+100)
        self.assertEqual(list_pending(self.db,scope=P,now=EXPIRY,enabled=True,
                                     stop=False).records[0].revision,3)

    def test_newer_accepted_blocks_old_expired_proposal(self):
        rec=self.pending()
        self.accepted(rec,revision=3)
        self.status(self.clean(),'EXPIRED_RETIRED',1)

    def test_mixed_retires_only_proved_expired(self):
        old=self.pending(self.source(i=1))
        self.accepted(old,expiry=None)
        self.pending(self.source(i=2))
        fresh=self.pending(self.source(i=3),expiry=EXPIRY+1)
        self.accepted(fresh,expiry=None)
        self.status(self.clean(),'EXPIRED_RETIRED_WITH_REPLAY_HOLD',1,1)
        count=self.db.execute('SELECT count(*) FROM chunks WHERE space=?',(SPACE,)).fetchone()
        self.assertEqual(count,(2,))
        self.status(self.clean(now=EXPIRY+1),'EXPIRED_RETIRED_WITH_REPLAY_HOLD',1,1)

    def test_scope_and_nonpending_rows_preserved_byte_for_byte(self):
        selected=self.pending()
        self.accepted(selected,expiry=None)
        other=self.pending(self.source(scope=Q))
        self.accepted(other,expiry=None)
        personal=self.pending(self.source(scope='personal'))
        self.accepted(personal,expiry=None)
        self.db.executemany('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',[
            ('f'*64,'legacy','legacy','global','legacy','[]',1.0),
            ('e'*64,'fixture:project-vector:v1','e'*32,'project:v1:'+'a'*32,
             'vector','[]',1.0)])
        self.db.commit()
        before=[row for row in self.rows() if not (row[1]==SPACE and row[3].endswith('a'*32))]
        self.status(self.clean(),'EXPIRED_RETIRED',1)
        self.reopen()
        self.assertEqual(self.rows(),before)
        self.status(self.clean(scope='personal'),'EXPIRED_RETIRED',1)

    def test_unknown_and_malformed_registry_scope_holds(self):
        rec=self.pending()
        self.accepted(rec)
        self.unchanged('HOLD_SCOPE',scope=R)
        self.unchanged('HOLD_SCOPE',registered_projects=('b'*32,))
        self.unchanged('HOLD_INVALID',registered_projects=('a'*32,'a'*32))
        self.unchanged('HOLD_INVALID',registered_projects=['a'*32])
        self.unchanged('HOLD_INVALID',scope='invalid')
        self.pending(self.source(scope=R))
        self.unchanged('HOLD_SCOPE')

    def test_invalid_controls_and_clock_no_writes(self):
        rec=self.pending()
        self.accepted(rec)
        for kw,status in ((dict(stop=True),'HOLD_STOP'),(dict(stop=0),'HOLD_STOP'),
                         (dict(enabled=1),'HOLD_DISABLED'),(dict(enabled=False),'HOLD_DISABLED'),
                         (dict(now=True),'HOLD_TIME'),(dict(now=-1),'HOLD_TIME'),
                         (dict(now=2**53),'HOLD_TIME')):
            self.unchanged(status,**kw)

    def test_selected_corrupt_even_fresh_row_blocks_all_cleanup(self):
        rec=self.pending()
        self.accepted(rec)
        self.pending(self.source(i=2),expiry=EXPIRY+1)
        self.db.execute('UPDATE chunks SET content=? WHERE space=? AND source=?',
                        ('not canonical',SPACE,self.source(i=2).message_id))
        self.db.commit()
        self.unchanged('HOLD_INVALID')

    def test_malformed_accepted_rows_do_not_prove_replay_block(self):
        old=self.pending()
        self.accepted(old)
        self.db.execute('UPDATE chunks SET id=? WHERE space=?',('f'*64,ACCEPTED_SPACE))
        self.db.commit()
        self.unchanged('HOLD_INVALID')

    def test_future_accepted_row_not_proof(self):
        old=self.pending()
        self.accepted(old,timestamp=EXPIRY+1,expiry=None)
        self.unchanged('HOLD_STORE_CONFLICT')

    def test_duplicate_accepted_rows_hold(self):
        old=self.pending()
        self.accepted(old)
        self.db.execute('INSERT INTO chunks SELECT ?,space,source,scope,content,vector,ts FROM chunks WHERE space=?',
                        ('f'*64,ACCEPTED_SPACE))
        self.db.commit()
        self.unchanged('HOLD_STORE_CONFLICT')

    def test_idle_exact_schema_required(self):
        rec=self.pending()
        self.accepted(rec)
        self.db.execute('BEGIN')
        self.status(self.clean(),'HOLD_INVALID')
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()
        self.db.execute('CREATE TEMP TABLE chunks(x)')
        self.status(self.clean(),'HOLD_INVALID')
        self.db.execute('DROP TABLE temp.chunks')
        self.db.execute('CREATE TABLE other(x)')
        self.status(self.clean(),'HOLD_INVALID')

    def test_capacity_reclaimed_only_for_proven_retirements(self):
        for i in range(128):
            rec=self.pending(self.source(i=i+1))
            self.accepted(rec)
        self.pending(self.source(i=129),expect='HOLD_CAPACITY')
        self.status(self.clean(),'EXPIRED_RETIRED',128)
        self.reopen()
        self.assertEqual(self.db.execute('SELECT count(*) FROM chunks WHERE space=?',(SPACE,)).fetchone(),(0,))
        self.pending(self.source(i=129),timestamp=EXPIRY,expiry=EXPIRY+100)
        self.assertEqual(self.db.execute('SELECT count(*) FROM chunks WHERE space=?',(ACCEPTED_SPACE,)).fetchone(),(128,))

    def test_second_delete_denial_rolls_back_first(self):
        for i in (1,2):
            rec=self.pending(self.source(i=i))
            self.accepted(rec)
        seen=[]
        def authorize(action,arg1,arg2,dbname,source):
            if action==sqlite3.SQLITE_DELETE and arg1=='chunks':
                seen.append('delete')
                if len(seen)==2:
                    return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        before=self.rows()
        self.db.set_authorizer(authorize)
        self.unchanged('HOLD_INVALID')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['delete','delete'])
        self.reopen()
        self.assertEqual(self.rows(),before)
        self.status(self.clean(),'EXPIRED_RETIRED',2)

    def test_commit_failure_rolls_back_all_deletes(self):
        for i in (1,2):
            rec=self.pending(self.source(i=i))
            self.accepted(rec)
        seen=[]
        def authorize(action,arg1,arg2,dbname,source):
            if action==sqlite3.SQLITE_TRANSACTION and arg1=='COMMIT':
                seen.append('commit-denied')
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        before=self.rows()
        self.db.set_authorizer(authorize)
        self.unchanged('HOLD_INVALID')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['commit-denied'])
        self.reopen()
        self.assertEqual(self.rows(),before)
