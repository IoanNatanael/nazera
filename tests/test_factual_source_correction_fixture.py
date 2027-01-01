import hashlib
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from factual_capture_candidate import SourceSnapshot, capture
from factual_catalog_fixture import SCHEMA
from factual_pending_fixture import put_pending, list_pending, SPACE as PENDING_SPACE
from factual_pending_review_fixture import accept_pending
from factual_candidate_review import LiteralApproval
from factual_query_fixture import query
from factual_record_codec import FactualRecord, decode, encode
from factual_source_correction_fixture import (
    CorrectionOwner, CorrectionPermit, CorrectionSelection, CorrectionState, correct_source,
)
from factual_store_fixture import put, read, StoreHold, SPACE as ACCEPTED_SPACE, identity

P='project:'+'a'*32
Q='project:'+'b'*32
RED='vreau mașină roșie cu jante aurii'
BLUE='acum o vreau albastră'
NOW=120


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Owner(CorrectionOwner):
    def __init__(self,state,permit):
        self.state=state
        self.permit=permit
        self.lost=False
    def observe_correction(self):
        if self.lost:
            raise OSError('synthetic observation loss')
        return self.state
    def approved_correction(self):
        return self.permit


class CrossSourceCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'fixture.sqlite'
        self.db=sqlite3.connect(self.path,cached_statements=0)
        self.addCleanup(lambda:self.db.close())
        self.db.execute(SCHEMA)
        self.old=FactualRecord('1'*32,1,P,'pin',RED,'USER_REPORTED',10,10,None,'active')
        put(self.db,self.old,scope=P,enabled=True,stop=False)
        self.current=SourceSnapshot('2'*32,1,P,'user','🚗 '+BLUE+'!')
        self.candidate=self.make_candidate(self.current)
        self.new=decode(self.candidate)
        self.store_pending(self.candidate,self.current)
        self.owner,self.permit=self.make_permit()

    def make_candidate(self,source,*,value=BLUE,timestamp=100,expiry=500):
        result=capture(source,source_message_id=source.message_id,revision=source.revision,
                       scope=source.scope,start=2,end=2+len(value),value=value,
                       kind='preference',importance=6,mode='automatic',enabled=True,
                       stop=False,timestamp=timestamp,expiry=expiry)
        self.assertEqual(result.status,'CANDIDATE_ONLY')
        return result.canonical

    def store_pending(self,raw,source,*,value=BLUE,expect='STORED_PENDING'):
        r=decode(raw)
        result=put_pending(self.db,raw,current=source,scope=source.scope,start=2,
                           end=2+len(value),timestamp=r.timestamp,expiry=r.expiry,
                           now=r.timestamp,enabled=True,stop=False)
        self.assertEqual(result.status,expect)

    def make_permit(self,*,old=None,new=None,new_state='pending',current=None,
                    scope=P,now=NOW,enabled=True,stop=False,confirmed=True):
        old=self.old if old is None else old
        new=self.new if new is None else new
        current=self.current if current is None else current
        selection=CorrectionSelection(scope,old.source_message_id,old.revision,sha(encode(old)),
                                      new.source_message_id,new.revision,sha(encode(new)),new_state)
        state=CorrectionState(self.db,scope,('a'*32,'b'*32),1,'c'*32,current,now,enabled,stop)
        permit=CorrectionPermit('d'*32,state,selection,sha(current.text.encode()),
                                2,2+len(new.value),110,200,confirmed)
        return Owner(state,permit),permit

    def approved(self):
        return correct_source(self.owner,self.permit)

    def status(self,result,status):
        self.assertEqual(result.status,status)
        self.assertFalse(result.operational_authority)

    def rows(self):
        return self.db.execute('SELECT * FROM chunks ORDER BY id,space').fetchall()

    def read_query(self,word,scope=P,now=NOW):
        result=query(self.db,scope=scope,enabled=True,stop=False,now=now,query=word)
        self.assertEqual(result.status,'DATA_UNTRUSTED')
        return result.records

    def reopen(self):
        self.db.close()
        self.db=sqlite3.connect(self.path,cached_statements=0)

    def unchanged(self,status,owner=None,permit=None):
        before=self.rows()
        data=self.path.read_bytes()
        owner=self.owner if owner is None else owner
        permit=self.permit if permit is None else permit
        self.status(correct_source(owner,permit),status)
        self.assertEqual(self.rows(),before)
        self.assertEqual(self.path.read_bytes(),data)
        self.assertFalse(self.db.in_transaction)

    def accept_new_normally(self):
        approval=LiteralApproval(sha(self.candidate),sha(self.current.text.encode()),
                                2,2+len(BLUE),110,200)
        result=accept_pending(self.db,scope=P,
            pending_id=identity('project:v1:factual-pending:'+'a'*32,self.current.message_id),
            revision=1,candidate_sha256=sha(self.candidate),current=self.current,
            start=2,end=2+len(BLUE),approval=approval,now=NOW,enabled=True,stop=False)
        self.assertEqual(result.status,'ACCEPTED_AND_RETIRED')
        return replace(self.new,provenance='USER_REPORTED')

    def test_existing_distinct_message_behavior_and_explicit_accepted_correction(self):
        accepted=self.accept_new_normally()
        # Actual existing entry path retains both contradictory statements.
        self.assertEqual(set(self.read_query('vreau')),{self.old,accepted})
        self.assertEqual(self.read_query('roșie'),(self.old,))
        owner,permit=self.make_permit(new=accepted,new_state='accepted')
        before_new=next(r for r in self.rows() if r[2]==accepted.source_message_id)
        self.status(correct_source(owner,permit),'CORRECTED_ACCEPTED')
        self.reopen()
        self.assertEqual(self.read_query('vreau'),(accepted,))
        self.assertEqual(self.read_query('roșie'),())
        self.assertEqual(next(r for r in self.rows() if r[2]==accepted.source_message_id),before_new)

    def test_atomic_pending_to_accepted_and_old_tombstone_restart(self):
        self.assertEqual(self.read_query('vreau'),(self.old,))
        self.status(self.approved(),'CORRECTED_AND_RETIRED')
        self.reopen()
        promoted=replace(self.new,provenance='USER_REPORTED')
        self.assertEqual(self.read_query('albastră'),(promoted,))
        self.assertEqual(self.read_query('roșie'),())
        self.assertEqual(read(self.db,scope=P,enabled=True,stop=False,now=NOW),(promoted,))
        self.assertEqual(list_pending(self.db,scope=P,now=NOW,enabled=True,stop=False).records,())
        old=decode(next(r[4] for r in self.rows() if r[2]==self.old.source_message_id).encode())
        self.assertEqual(old,replace(self.old,revision=2,value='',status='deleted',timestamp=NOW,expiry=None))
        self.assertNotIn(RED, ''.join(r[4] for r in self.rows()))
        # Old source cannot be resurrected through the original API.
        for r in (self.old,replace(self.old,revision=3,timestamp=NOW+1)):
            with self.assertRaises(StoreHold):
                put(self.db,r,scope=P,enabled=True,stop=False)

    def test_exact_tombstone_blocks_old_pending_recapture(self):
        self.status(self.approved(),'CORRECTED_AND_RETIRED')
        old_source=SourceSnapshot(self.old.source_message_id,1,P,'user','🚗 '+RED+'!')
        raw=self.make_candidate(old_source,value=RED,timestamp=NOW+1)
        self.store_pending(raw,old_source,value=RED,expect='HOLD_ACCEPTED_CONFLICT')

    def test_old_tombstone_blocks_new_permit_replay_after_restart(self):
        self.status(self.approved(),'CORRECTED_AND_RETIRED')
        self.reopen()
        owner,permit=self.make_permit()
        self.unchanged('HOLD_OLD_SELECTION',owner,permit)

    def test_same_id_and_wrong_revisions_digests(self):
        for changes,status in ((dict(old_revision=2),'HOLD_OLD_SELECTION'),
                               (dict(old_sha256='0'*64),'HOLD_OLD_SELECTION'),
                               (dict(new_revision=2),'HOLD_NEW_SELECTION'),
                               (dict(new_sha256='0'*64),'HOLD_NEW_SELECTION'),
                               (dict(new_source_id=self.old.source_message_id),'HOLD_SELECTION')):
            permit=replace(self.permit,selection=replace(self.permit.selection,**changes))
            owner=Owner(self.owner.state,permit)
            self.unchanged(status,owner,permit)

    def test_current_source_revision_span_and_digest(self):
        for changes,status in ((dict(revision=2),'HOLD_SOURCE'),(dict(role='assistant'),'HOLD_OBSERVATION'),
                               (dict(scope=Q),'HOLD_SCOPE'),(dict(message_id='f'*32),'HOLD_SOURCE')):
            owner,permit=self.make_permit(current=replace(self.current,**changes))
            self.unchanged(status,owner,permit)
        for changes,status in ((dict(start=3),'HOLD_SPAN'),(dict(source_sha256='0'*64),'HOLD_APPROVAL')):
            permit=replace(self.permit,**changes)
            self.unchanged(status,Owner(self.owner.state,permit),permit)

    def test_whole_source_secret_rejected(self):
        owner,permit=self.make_permit(current=replace(self.current,text=self.current.text+' api_key: x'))
        self.unchanged('HOLD_SECRET',owner,permit)

    def test_scope_and_registry_isolation(self):
        peer=replace(self.old,scope=Q,value='peer red')
        put(self.db,peer,scope=Q,enabled=True,stop=False)
        owner,permit=self.make_permit(scope=Q,current=replace(self.current,scope=Q))
        self.unchanged('HOLD_OLD_SELECTION',owner,permit)
        state=replace(self.owner.state,registered_projects=('b'*32,))
        permit=replace(self.permit,state=state)
        self.unchanged('HOLD_SCOPE',Owner(state,permit),permit)
        self.status(self.approved(),'CORRECTED_AND_RETIRED')
        self.assertEqual(self.read_query('peer',scope=Q),(peer,))

    def test_unrelated_rows_and_namespaces_unchanged(self):
        other=replace(self.old,source_message_id='3'*32,value='unrelated')
        put(self.db,other,scope=P,enabled=True,stop=False)
        self.db.executemany('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',[
            ('f'*64,'legacy','legacy','global','legacy','[]',1.0),
            ('e'*64,'fixture:project-vector:v1','e'*32,'project:v1:'+'a'*32,'vector','[]',1.0)])
        self.db.commit()
        before=[r for r in self.rows() if r[2] not in (self.old.source_message_id,self.new.source_message_id)]
        self.status(self.approved(),'CORRECTED_AND_RETIRED')
        self.assertEqual([r for r in self.rows() if r[2] not in (self.old.source_message_id,self.new.source_message_id)],before)

    def test_explicit_approval_identity_default_off_and_staleness(self):
        owner,permit=self.make_permit(confirmed=False)
        self.unchanged('HOLD_APPROVAL',owner,permit)
        self.unchanged('HOLD_APPROVAL_CHANGED',self.owner,replace(self.permit))
        for kw,status in ((dict(stop=True),'HOLD_STOP'),(dict(enabled=False),'HOLD_DISABLED'),
                         (dict(now=200),'HOLD_APPROVAL')):
            owner,permit=self.make_permit(**kw)
            self.unchanged(status,owner,permit)
        self.owner.state=replace(self.owner.state,generation=2)
        self.unchanged('HOLD_APPROVAL_CHANGED')

    def test_old_and_new_expiry_not_silently_refreshed(self):
        expired=replace(self.old,revision=2,expiry=NOW)
        put(self.db,expired,scope=P,enabled=True,stop=False)
        owner,permit=self.make_permit(old=expired)
        self.unchanged('HOLD_OLD_SELECTION',owner,permit)
        old=replace(expired,revision=3,expiry=None)
        put(self.db,old,scope=P,enabled=True,stop=False)
        owner,permit=self.make_permit(old=old,now=500)
        permit=replace(permit,approved_at=499,valid_until=600)
        owner.permit=permit
        self.unchanged('HOLD_NEW_SELECTION',owner,permit)

    def test_new_existing_store_conflict_requires_explicit_mode(self):
        accepted=replace(self.new,provenance='USER_REPORTED')
        put(self.db,accepted,scope=P,enabled=True,stop=False)
        self.unchanged('HOLD_NEW_STORE_CONFLICT')
        owner,permit=self.make_permit(new=accepted,new_state='accepted')
        self.unchanged('HOLD_NEW_STORE_CONFLICT',owner,permit)

    def test_old_unselected_pending_is_not_implicitly_deleted(self):
        source=SourceSnapshot(self.old.source_message_id,2,P,'user','🚗 '+RED+'!')
        raw=self.make_candidate(source,value=RED)
        self.store_pending(raw,source,value=RED)
        self.unchanged('HOLD_OLD_PENDING_CONFLICT')

    def test_accepted_new_pin_can_be_explicit_replacement(self):
        self.accept_new_normally()
        new=replace(self.new,revision=2,provenance='USER_REPORTED',kind='pin',importance=10)
        put(self.db,new,scope=P,enabled=True,stop=False)
        owner,permit=self.make_permit(new=new,new_state='accepted',current=replace(self.current,revision=2))
        self.status(correct_source(owner,permit),'CORRECTED_ACCEPTED')
        self.assertEqual(self.read_query('albastră'),(new,))

    def test_store_corrupt_duplicate_identity_holds_no_writes(self):
        self.db.execute('INSERT INTO chunks SELECT ?,space,source,scope,content,vector,ts FROM chunks WHERE space=?',
                        ('f'*64,ACCEPTED_SPACE))
        self.db.commit()
        self.unchanged('HOLD_STORE_CONFLICT')

    def test_stop_after_first_write_rolls_back_and_spends_permit(self):
        state=self.owner.state
        seen=[]
        def authorize(action,arg1,arg2,*rest):
            if action==sqlite3.SQLITE_UPDATE and arg1=='chunks' and not seen:
                seen.append('stop')
                self.owner.state=replace(state,stop=True)
            return sqlite3.SQLITE_OK
        before=self.rows()
        self.db.set_authorizer(authorize)
        self.status(self.approved(),'ROLLED_BACK_STOP')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['stop'])
        self.assertEqual(self.rows(),before)
        self.assertFalse(self.db.in_transaction)
        self.owner.state=state
        self.unchanged('HOLD_APPROVAL_SPENT')

    def test_stop_after_insert_rolls_back_both_accepted_mutations(self):
        state=self.owner.state
        seen=[]
        def authorize(action,arg1,arg2,*rest):
            if action==sqlite3.SQLITE_INSERT and arg1=='chunks':
                seen.append('insert-stop')
                self.owner.state=replace(state,stop=True)
            return sqlite3.SQLITE_OK
        before=self.rows()
        self.db.set_authorizer(authorize)
        self.status(self.approved(),'ROLLED_BACK_STOP')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['insert-stop'])
        self.reopen()
        self.assertEqual(self.rows(),before)

    def test_stop_after_pending_delete_before_commit_rolls_back_all_three(self):
        state=self.owner.state
        seen=[]
        def authorize(action,arg1,arg2,*rest):
            if action==sqlite3.SQLITE_DELETE and arg1=='chunks':
                seen.append('delete-stop')
                self.owner.state=replace(state,stop=True)
            return sqlite3.SQLITE_OK
        before=self.rows()
        self.db.set_authorizer(authorize)
        self.status(self.approved(),'ROLLED_BACK_STOP')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['delete-stop'])
        self.assertEqual(self.rows(),before)
        self.owner.state=state
        self.unchanged('HOLD_APPROVAL_SPENT')
        self.reopen()
        self.assertEqual(self.rows(),before)

    def test_stop_observed_after_commit_is_uncertain_not_replayed(self):
        state=self.owner.state
        seen=[]
        def authorize(action,arg1,arg2,*rest):
            if action==sqlite3.SQLITE_TRANSACTION and arg1=='COMMIT':
                seen.append('commit-stop')
                self.owner.state=replace(state,stop=True)
            return sqlite3.SQLITE_OK
        self.db.set_authorizer(authorize)
        self.status(self.approved(),'UNCERTAIN')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['commit-stop'])
        self.reopen()
        self.assertEqual(self.read_query('albastră'),(replace(self.new,provenance='USER_REPORTED'),))
        self.assertEqual(self.read_query('roșie'),())
        owner,permit=self.make_permit()
        self.unchanged('HOLD_OLD_SELECTION',owner,permit)

    def test_foreign_pending_cannot_supply_new_selected_source(self):
        self.db.execute('DELETE FROM chunks WHERE space=?',(PENDING_SPACE,))
        self.db.commit()
        foreign=replace(self.current,scope=Q)
        self.store_pending(self.make_candidate(foreign),foreign)
        self.unchanged('HOLD_NEW_SELECTION')
        self.assertEqual(self.read_query('vreau'),(self.old,))
        self.assertEqual(self.read_query('albastră',scope=Q),())
        self.assertEqual(list_pending(self.db,scope=Q,now=NOW,enabled=True,stop=False).records,
                         (decode(self.make_candidate(foreign)),))

    def test_delete_failure_rolls_back_old_and_new_and_prevents_reuse(self):
        seen=[]
        def authorize(action,arg1,arg2,*rest):
            if action==sqlite3.SQLITE_INSERT and arg1=='chunks':
                seen.append('insert')
            if action==sqlite3.SQLITE_DELETE and arg1=='chunks':
                seen.append('delete-denied')
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        before=self.rows()
        self.db.set_authorizer(authorize)
        self.status(self.approved(),'ROLLED_BACK')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['insert','delete-denied'])
        self.assertEqual(self.rows(),before)
        self.unchanged('HOLD_APPROVAL_SPENT')
        self.reopen()
        self.assertEqual(self.rows(),before)

    def test_commit_failure_rolls_back_all_three_mutations(self):
        seen=[]
        def authorize(action,arg1,arg2,*rest):
            if action==sqlite3.SQLITE_TRANSACTION and arg1=='COMMIT':
                seen.append('commit-denied')
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        before=self.rows()
        self.db.set_authorizer(authorize)
        self.status(self.approved(),'ROLLED_BACK')
        self.db.set_authorizer(None)
        self.assertEqual(seen,['commit-denied'])
        self.reopen()
        self.assertEqual(self.rows(),before)

    def test_postcommit_observer_loss_uncertain_no_replay(self):
        def authorize(action,arg1,arg2,*rest):
            if action==sqlite3.SQLITE_TRANSACTION and arg1=='COMMIT':
                self.owner.lost=True
            return sqlite3.SQLITE_OK
        self.db.set_authorizer(authorize)
        self.status(self.approved(),'UNCERTAIN')
        self.db.set_authorizer(None)
        self.reopen()
        self.assertEqual(self.read_query('albastră'),(replace(self.new,provenance='USER_REPORTED'),))
        self.assertEqual(self.read_query('roșie'),())
        owner,permit=self.make_permit()
        self.unchanged('HOLD_OLD_SELECTION',owner,permit)

    def test_accepted_capacity_holds_before_spending(self):
        for i in range(511):
            rec=replace(self.old,source_message_id=f'{i+100:032x}')
            put(self.db,rec,scope=P,enabled=True,stop=False)
        self.unchanged('HOLD_ACCEPTED_CAPACITY')
        self.assertFalse(self.permit._once.spent)

    def test_nested_transaction_remains_owned_by_caller(self):
        self.db.execute('BEGIN')
        self.status(self.approved(),'HOLD_INVALID')
        self.assertTrue(self.db.in_transaction)
        self.db.rollback()
