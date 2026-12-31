from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sqlite3
import tempfile
import unittest

from factual_catalog_fixture import SCHEMA as FACTUAL_SCHEMA
from factual_note_source_fixture import (AppendReceipt, HistorySnapshot, HOLD,
                                         NoteAuthority, resolve_note_source, snapshot_from_projection)
from factual_pin_fixture import FixtureAuthority, PinConsent, PinResult, parse_ui_request, pin_from_ui
from factual_store_fixture import read
from project_read_only_http import _selected_conversation
from project_scope import ConversationSummary, Message, Store, ScopeError
from test_project_scope import SyntheticVerifier, EXCLUSION

NOTE = '😀 mașină roșie cu jante aurii'
OLD = 'history with unknown role'


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'project.sqlite'
        self.conn = sqlite3.connect(self.path)
        self.addCleanup(self.conn.close)
        self.store = Store(self.conn, SyntheticVerifier(), (EXCLUSION,))
        self.store.initialize()
        self.p = self.store.create_project('A', 'a').id
        self.q = self.store.create_project('B', 'b').id
        self.c = self.store.create_conversation(self.p, 'Chat').id
        self.d = self.store.create_conversation(self.p, 'Other').id
        self.e = self.store.create_conversation(self.q, 'Chat').id
        self.store.append_message(self.p, self.c, 0, OLD)
        self.owner = object()
        self.receipt = self.append(self.p, self.c)
        self.state = self.authorize(self.receipt)

    def snapshot(self,p,c):
        # Actual existing readback projection, no raw DB query for note evidence.
        snap = snapshot_from_projection(_selected_conversation(self.store,p,c))
        self.assertIsInstance(snap,HistorySnapshot)
        return snap

    def append(self,p,c,text=NOTE):
        before = self.snapshot(p,c)
        revision = before.conversation.revision
        # Actual fixture store CAS operation: map its confirmed result into the
        # existing explicit local note acknowledgement shape (201 + scoped seq).
        updated,message = self.store.append_message(p,c,revision,text)
        self.assertEqual(message.text,text)
        self.assertEqual(updated.draft,'')
        acknowledgement = ConversationSummary(updated.id,updated.project_id,updated.name,updated.revision)
        after=self.snapshot(p,c)
        return AppendReceipt(self.owner,'EXPLICIT_LOCAL_USER_NOTE',True,text,
                             sha256(text.encode()).hexdigest(),revision,201,acknowledgement,
                             message.seq,before,after)

    def authorize(self,receipt):
        c=receipt.after.conversation
        return NoteAuthority(self.owner,c.project_id,c.id,self.snapshot(c.project_id,c.id),receipt,True,False,True)

    def resolve(self,receipt=None,observer=None):
        return resolve_note_source(self.receipt if receipt is None else receipt,
                                   (lambda:self.state) if observer is None else observer)

    def refuse(self,receipt=None,observer=None):
        before=self.path.read_bytes()
        changes=self.conn.total_changes
        self.assertEqual(self.resolve(receipt,observer),HOLD)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.conn.total_changes,changes)
        self.assertFalse(self.conn.in_transaction)

    def test_actual_append_receipt_selected_literal_and_stable_id(self):
        first=self.resolve()
        self.assertEqual(first.status,'SOURCE_READY')
        self.assertFalse(first.operational_authority)
        s=first.source
        self.assertEqual((s.project,s.conversation,s.revision,s.role,s.text),(self.p,self.c,1,'user',NOTE))
        self.assertRegex(s.message,'^[a-f0-9]{32}$')
        self.assertEqual(self.resolve(),first)
        self.assertNotIn(OLD,s.text)
        self.assertEqual(self.receipt.appended_seq,2)
        self.assertEqual(self.receipt.after.conversation.revision,2)

    def test_actual_note_source_to_existing_pin_and_file_reopen(self):
        source=self.resolve().source
        fpath=Path(self.tmp.name)/'factual.sqlite'
        db=sqlite3.connect(fpath)
        try:
            db.execute(FACTUAL_SCHEMA)
            payload={'status':'PIN_CONFIRMATION_REQUIRED','operational_authority':False,
                     'project':source.project,'conversation':source.conversation,'message':source.message,
                     'revision':source.revision,'start':0,'end':len(NOTE.encode('utf-16-le'))//2,'fragment':NOTE}
            request=parse_ui_request(payload)
            consent=PinConsent(request,source,1,True)

            def observe():
                current=self.resolve().source
                return FixtureAuthority(db,self.p,self.c,current,consent,True,False)
            self.assertEqual(pin_from_ui(db,payload,observe),PinResult('STORED'))
        finally:
            db.close()
        with sqlite3.connect(fpath) as readback:
            row,=read(readback,scope='project:'+self.p,enabled=True,stop=False,now=3*86400)
            self.assertEqual((row.value,row.provenance,row.importance,row.revision,row.source_message_id),
                             (NOTE,'USER_REPORTED',10,1,source.message))
            self.assertEqual(read(readback,scope='project:'+self.q,enabled=True,stop=False,now=3*86400),())

    def test_new_note_remains_immutable_after_later_append_and_draft(self):
        first=self.resolve()
        new=self.append(self.p,self.c,'new explicit note')
        self.store.save_draft(self.p,self.c,new.after.conversation.revision,'draft only')
        self.state=self.authorize(self.receipt)
        self.assertEqual(self.resolve(),first)
        self.assertNotEqual(self.resolve(new,lambda:self.authorize(new)).source.message,first.source.message)

    def test_same_sequence_text_different_scope_different_id(self):
        receipts=[self.append(p,c) for p,c in ((self.p,self.d),(self.q,self.e))]
        results=[self.resolve(r,lambda:self.authorize(r)) for r in receipts]
        self.assertEqual([r.appended_seq for r in receipts],[1,1])
        self.assertNotEqual(results[0].source.message,results[1].source.message)
        # Also compare two conversations of same project at equal sequence.
        other=self.store.create_conversation(self.p,'Third').id
        r=self.append(self.p,other)
        self.assertNotEqual(results[0].source.message,self.resolve(r,lambda:self.authorize(r)).source.message)

    def test_history_or_missing_receipt_never_provenance(self):
        self.assertEqual(resolve_note_source(None,lambda:self.state),HOLD)
        self.assertEqual(resolve_note_source(self.state.current,lambda:self.state),HOLD)
        stale=replace(self.receipt,appended_seq=1,original_text=OLD,original_sha256=sha256(OLD.encode()).hexdigest())
        self.refuse(stale,lambda:replace(self.state,consented_receipt=stale))
        for kind in ('MODEL_OUTPUT','HISTORICAL_MESSAGE','DRAFT'):
            r=replace(self.receipt,operation=kind)
            self.refuse(r,lambda:replace(self.state,consented_receipt=r))

    def test_unverified_bad_cas_receipt_refused(self):
        receipt=self.receipt
        for change in ({'status':409},{'status':None},{'user_initiated':False},{'user_initiated':1},
                       {'expected_revision':0},{'expected_revision':True},{'appended_seq':True},
                       {'appended_conversation':replace(receipt.appended_conversation,revision=3)},
                       {'original_sha256':'0'*64},{'original_text':NOTE+'!'},{'owner':None}):
            r=replace(receipt,**change)
            self.refuse(r,lambda:replace(self.state,consented_receipt=r))
        with self.assertRaises(ScopeError):
            self.store.append_message(self.p,self.c,receipt.expected_revision,'stale')
        self.assertEqual(self.snapshot(self.p,self.c),receipt.after)

    def test_changed_pre_or_post_history_refused(self):
        receipt=self.receipt
        for change in ({'before':replace(receipt.before,messages=(Message(1,'injected'),))},
                       {'after':replace(receipt.after,messages=(Message(1,OLD),Message(2,'changed')))},
                       {'after':replace(receipt.after,messages=tuple(reversed(receipt.after.messages)))},
                       {'after':replace(receipt.after,conversation=replace(receipt.after.conversation,project_id=self.q))}):
            r=replace(receipt,**change)
            self.refuse(r,lambda:replace(self.state,consented_receipt=r))

    def test_stale_reordered_changed_and_foreign_current_refused(self):
        a=self.receipt.after
        for current in (self.receipt.before, None, replace(a,messages=tuple(reversed(a.messages))),
                        replace(a,messages=(Message(1,OLD),Message(2,'changed'))),
                        replace(a,conversation=replace(a.conversation,revision=1)),
                        self.snapshot(self.q,self.e),self.snapshot(self.p,self.d)):
            self.refuse(observer=lambda:replace(self.state,current=current))
        for change in ({'project':self.q},{'conversation':self.d}):
            self.refuse(observer=lambda:replace(self.state,**change))

    def test_controls_owner_and_exact_consent(self):
        for change in ({'owner':object()},{'confirmed':False},{'confirmed':1},{'enabled':False},
                       {'enabled':1},{'stop':True},{'stop':None},{'consented_receipt':None},
                       {'consented_receipt':replace(self.receipt)}):
            self.refuse(observer=lambda:replace(self.state,**change))
        self.refuse(observer=lambda:(_ for _ in ()).throw(RuntimeError('hidden')))

    def test_reobserve_no_stale_control_or_selection(self):
        for change in ({'stop':True},{'enabled':False},{'confirmed':False},{'owner':object()},
                       {'conversation':self.d},{'current':self.receipt.before},{'consented_receipt':None}):
            states=iter((self.state,replace(self.state,**change)))
            self.refuse(observer=lambda:next(states))
        # Even a legitimate new revision during verification requires fresh call.
        self.store.save_draft(self.p,self.c,self.state.current.conversation.revision,'draft')
        fresh=self.authorize(self.receipt)
        states=iter((self.state,fresh))
        self.refuse(observer=lambda:next(states))
        self.assertEqual(self.resolve(observer=lambda:fresh).status,'SOURCE_READY')

    def test_projection_strict_shape_no_role_or_unknown_fields(self):
        v=_selected_conversation(self.store,self.p,self.c)
        for payload in (v|{'draft':'wrong'},v|{'messages':[{'seq':1,'text':OLD,'role':'user'}]},
                        v|{'messages':[{'seq':True,'text':OLD}]},v|{'messages':[{'seq':2,'text':NOTE}]},
                        v|{'messages':[{'seq':1,'text':'\ud800'}]},v|{'messages':tuple(v['messages'])}):
            self.assertIsNone(snapshot_from_projection(payload))
        self.assertEqual(snapshot_from_projection(v),self.receipt.after)


if __name__=='__main__':
    unittest.main()
