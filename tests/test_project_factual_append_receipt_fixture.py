"""Actual protected fixture path, no listener, live profile or provider."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from factual_catalog_fixture import SCHEMA
from factual_note_source_fixture import NoteAuthority, resolve_note_source, snapshot_from_projection
from factual_pin_fixture import FixtureAuthority, PinConsent, PinResult, parse_ui_request, pin_from_ui
from factual_store_fixture import read as read_facts
from http_routes import parse
import project_factual_append_receipt_fixture as bridge
import project_fixture_append_note_http as append
import project_read_only_http as read
from project_native_transaction_owner import ProtectedFixtureStore
from project_scope import ScopeError
import test_project_fixture_create_conversation as previous

NOTE='😀 mașină roșie cu jante aurii'


class Tests(unittest.TestCase):
    url=previous.CreateConversationTests.url
    snapshot=previous.CreateConversationTests.snapshot

    def setUp(self):
        previous.CreateConversationTests.setUp(self)
        self.append_binding=append._bind_fixture(self.read)
        self.binding=bridge.bind_fixture(self.read,self.append_binding)
        self.route=parse('POST',self.url(self.p,self.c)+'/messages')
        self.raw=json.dumps({'expected_revision':3,'text':NOTE}).encode()
        self.intent=bridge.UserNoteIntent(self.route,self.raw,'EXPLICIT_LOCAL_USER_NOTE',True)
        self.state=bridge.AppendAuthority(self.binding,self.read,self.intent,self.p,self.c,True,False,True)

    def run_append(self,route=None,raw=None,binding=None,intent=None,observer=None):
        return bridge.append_with_receipt(self.route if route is None else route,
                                          self.raw if raw is None else raw,
                                          self.binding if binding is None else binding,
                                          self.intent if intent is None else intent,
                                          (lambda:self.state) if observer is None else observer)

    def snapshot_note(self,p=None,c=None):
        status,body=read.fixture_get(parse('GET',self.url(p or self.p,c or self.c)),self.read)
        self.assertEqual(status,200)
        return snapshot_from_projection(json.loads(body))

    def test_exact_actual_append_receipt_and_source_then_pin(self):
        before=self.snapshot()
        with patch.object(append,'fixture_append',wraps=append.fixture_append) as writer:
            result=self.run_append()
            self.assertEqual(writer.call_count,1)
            self.assertEqual(self.run_append(),bridge.HOLD)
            self.assertEqual(writer.call_count,1)
        self.assertEqual((result.status,result.operational_authority),('RECEIPT_READY',False))
        rec=result.receipt
        self.assertIs(rec.owner,self.read)
        self.assertEqual((rec.original_text,rec.original_sha256,rec.expected_revision,rec.status,rec.appended_seq),
                         (NOTE,sha256(NOTE.encode()).hexdigest(),3,201,3))
        self.assertEqual(rec.before.conversation.revision,3)
        self.assertEqual(rec.after.conversation.revision,4)
        self.assertEqual(rec.after,self.snapshot_note())
        self.assertEqual(rec.after.messages[:-1],rec.before.messages)
        self.assertNotIn(NOTE,repr(result))
        after=self.snapshot()
        self.assertEqual(after[1].ledger_sha256,before[1].ledger_sha256)
        self.assertEqual(len(after[2][3]),len(before[2][3])+1)
        self.assertNotIn('FOREIGN_MESSAGE_B',repr(rec))
        self.assertNotIn('PRIVATE_DRAFT_A',repr(rec))

        def note_observer():
            return NoteAuthority(self.read,self.p,self.c,self.snapshot_note(),rec,True,False,True)
        source=resolve_note_source(rec,note_observer).source
        self.assertEqual((source.text,source.role,source.revision),(NOTE,'user',1))
        with tempfile.TemporaryDirectory() as td:
            dbpath=Path(td)/'factual.sqlite'
            db=sqlite3.connect(dbpath)
            try:
                db.execute(SCHEMA)
                payload={'status':'PIN_CONFIRMATION_REQUIRED','operational_authority':False,'project':self.p,
                         'conversation':self.c,'message':source.message,'revision':1,'start':0,
                         'end':len(NOTE.encode('utf-16-le'))//2,'fragment':NOTE}
                consent=PinConsent(parse_ui_request(payload),source,1,True)
                def pin_observer():
                    current=resolve_note_source(rec,note_observer).source
                    return FixtureAuthority(db,self.p,self.c,current,consent,True,False)
                self.assertEqual(pin_from_ui(db,payload,pin_observer),PinResult('STORED'))
            finally:
                db.close()
            db=sqlite3.connect(dbpath)
            try:
                fact,=read_facts(db,scope='project:'+self.p,enabled=True,stop=False,now=3*86400)
                self.assertEqual((fact.value,fact.provenance,fact.source_message_id),(NOTE,'USER_REPORTED',source.message))
                self.assertEqual(read_facts(db,scope='project:'+self.q,enabled=True,stop=False,now=3*86400),())
            finally:
                db.close()

    def test_route_raw_and_intent_refusal_before_read_and_write(self):
        before=self.snapshot()
        with patch.object(read,'fixture_get',wraps=read.fixture_get) as reader, \
             patch.object(append,'fixture_append',wraps=append.fixture_append) as writer:
            self.assertEqual(self.run_append(raw=b'{}'),bridge.HOLD)
            self.assertEqual(self.run_append(route=parse('POST',self.url(self.q,self.d)+'/messages')),bridge.HOLD)
            for intent in (replace(self.intent,confirmed=False),replace(self.intent,confirmed=1),
                           replace(self.intent,operation='MODEL_OUTPUT')):
                self.assertEqual(self.run_append(intent=intent),bridge.HOLD)
            reader.assert_not_called();writer.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_binding_owner_and_controls_refuse_before_effect(self):
        before=self.snapshot()
        with patch.object(append,'fixture_append',wraps=append.fixture_append) as writer:
            for change in ({'owner':object()},{'binding':replace(self.binding)},{'project':self.q},
                           {'conversation':self.d},{'enabled':False},{'stop':True},{'confirmed':False},
                           {'confirmed':1}):
                intent=replace(self.intent)
                state=replace(self.state,intent=intent,**change)
                self.assertEqual(self.run_append(intent=intent,observer=lambda:state),bridge.HOLD)
            bad=bridge.ReceiptBinding(replace(self.read),self.append_binding)
            intent=replace(self.intent)
            state=replace(self.state,binding=bad,owner=bad.read,intent=intent)
            self.assertEqual(self.run_append(binding=bad,intent=intent,observer=lambda:state),bridge.HOLD)
            writer.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_actual_stop_before_write_and_consumed_intent(self):
        before=self.snapshot()
        self.f.latch.set()
        with patch.object(append,'fixture_append',wraps=append.fixture_append) as writer:
            self.assertEqual(self.run_append(),bridge.HOLD)
            writer.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.run_append(),bridge.HOLD)

    def test_stale_cas_refusal_without_append(self):
        before=self.snapshot()
        raw=json.dumps({'expected_revision':2,'text':NOTE}).encode()
        intent=bridge.UserNoteIntent(self.route,raw,'EXPLICIT_LOCAL_USER_NOTE',True)
        state=replace(self.state,intent=intent)
        with patch.object(append,'fixture_append',wraps=append.fixture_append) as writer:
            self.assertEqual(self.run_append(raw=raw,intent=intent,observer=lambda:state),bridge.HOLD)
            writer.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_definite_conflict_from_actual_append_not_retried(self):
        before=self.snapshot()
        with patch.object(ProtectedFixtureStore,'append_message',side_effect=ScopeError('CONFLICT')) as writer:
            self.assertEqual(self.run_append(),bridge.HOLD)
            self.assertEqual(self.run_append(),bridge.HOLD)
            self.assertEqual(writer.call_count,1)
        self.assertEqual(self.snapshot(),before)

    def test_actual_commit_then_invalid_ack_uncertain_and_no_retry(self):
        before=self.snapshot()
        original=append.fixture_append
        def wrong_ack(*args):
            status,raw=original(*args)
            self.assertEqual(status,201)
            value=json.loads(raw);value['message']['seq']+=1
            return status,json.dumps(value).encode()
        with patch.object(append,'fixture_append',side_effect=wrong_ack) as writer:
            self.assertEqual(self.run_append(),bridge.UNCERTAIN)
            self.assertEqual(self.run_append(),bridge.HOLD)
            self.assertEqual(writer.call_count,1)
        self.assertEqual(len(self.snapshot()[2][3]),len(before[2][3])+1)

    def test_actual_commit_then_scoped_readback_lost_uncertain(self):
        before=self.snapshot()
        original=read.fixture_get
        calls=0
        def readback(*args):
            nonlocal calls
            calls+=1
            return original(*args) if calls==1 else (503,b'{"error":"HOLD_DENIED"}')
        with patch.object(read,'fixture_get',side_effect=readback), \
             patch.object(append,'fixture_append',wraps=append.fixture_append) as writer:
            self.assertEqual(self.run_append(),bridge.UNCERTAIN)
            self.assertEqual(self.run_append(),bridge.HOLD)
            self.assertEqual(writer.call_count,1)
        self.assertEqual(len(self.snapshot()[2][3]),len(before[2][3])+1)

    def test_actual_commit_then_stop_uncertain(self):
        before=self.snapshot()
        original=append.fixture_append
        def stopped(*args):
            status,result=original(*args)
            self.assertEqual(status,201)
            self.f.latch.set()
            return status,result
        with patch.object(append,'fixture_append',side_effect=stopped) as writer:
            self.assertEqual(self.run_append(),bridge.UNCERTAIN)
            self.assertEqual(self.run_append(),bridge.HOLD)
            self.assertEqual(writer.call_count,1)
        self.assertEqual(len(self.snapshot()[2][3]),len(before[2][3])+1)

    def test_stop_or_selection_changes_before_append(self):
        before=self.snapshot()
        for change in ({'stop':True},{'conversation':self.d}):
            intent=replace(self.intent)
            state=replace(self.state,intent=intent)
            states=iter((state,state,replace(state,**change)))
            with patch.object(append,'fixture_append',wraps=append.fixture_append) as writer:
                self.assertEqual(self.run_append(intent=intent,observer=lambda:next(states)),bridge.HOLD)
                writer.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_uncertainty_from_actual_adapter_once_no_receipt(self):
        before=self.snapshot()
        # Actual protected writer commits, then the adapter readback fails.
        original=ProtectedFixtureStore._messages
        calls=0
        def messages(store,*args):
            nonlocal calls
            calls+=1
            if calls==2:raise RuntimeError('private readback failure')
            return original(store,*args)
        with patch.object(ProtectedFixtureStore,'_messages',messages), \
             patch.object(append,'fixture_append',wraps=append.fixture_append) as writer:
            self.assertEqual(self.run_append(),bridge.UNCERTAIN)
            self.assertEqual(self.run_append(),bridge.HOLD)
            self.assertEqual(writer.call_count,1)
        self.assertEqual(len(self.snapshot()[2][3]),len(before[2][3])+1)


if __name__=='__main__':
    unittest.main()
