"""Actual protected conversation append and pending SQLite, no live app."""
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from factual_catalog_fixture import SCHEMA
from factual_pending_fixture import list_pending, PendingResult
from factual_store_fixture import read as read_facts
from http_routes import parse
import factual_automatic_capture_fixture as auto
import project_factual_append_automatic_fixture as pipeline
import project_factual_append_receipt_fixture as appended
import project_fixture_append_note_http as append
import test_project_factual_append_receipt_fixture as previous

NOTE = "Prefer o mașină roșie cu jante aurii."
NOW = 100


class Tests(unittest.TestCase):
    url=previous.Tests.url
    snapshot=previous.Tests.snapshot
    snapshot_note=previous.Tests.snapshot_note

    def setUp(self):
        previous.Tests.setUp(self)
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"memory.sqlite"
        self.db=sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute(SCHEMA)
        self.prepare()

    def prepare(self,note=NOTE,expected=3):
        self.raw=json.dumps({"expected_revision":expected,"text":note}).encode()
        self.intent=appended.UserNoteIntent(self.route,self.raw,"EXPLICIT_LOCAL_USER_NOTE",True)
        self.state=replace(self.state,intent=self.intent)
        self.consent=pipeline.CaptureConsent(self.binding,self.intent,self.db,self.p,self.c,NOW,True)
        self.memory=pipeline.CaptureSelection(self.consent,self.read,self.db,self.p,self.c,True,False,NOW)

    def invoke(self,consent=True,observe=None,append_observe=None):
        return pipeline.append_then_capture(self.route,self.raw,self.binding,self.intent,
                append_observe or (lambda:self.state),
                capture_consent=self.consent if consent is True else consent,
                observe_capture=observe or (lambda:self.memory))

    def pending(self,scope=None):
        result=list_pending(self.db,scope=scope or "project:"+self.p,now=NOW,enabled=True,stop=False)
        self.assertEqual(result.status,"PENDING_DATA_UNTRUSTED")
        return result.records

    def accepted(self):
        return read_facts(self.db,scope="project:"+self.p,now=NOW,enabled=True,stop=False)

    def assert_pair(self,result,a,b):
        self.assertEqual(result,pipeline.PipelineResult(a,b))
        self.assertNotIn(NOTE,repr(result))
        self.assertFalse(hasattr(result,"receipt"))
        self.assertFalse(hasattr(result,"candidate"))

    def assert_appended(self,note=NOTE):
        current=self.snapshot_note()
        self.assertEqual(current.conversation.revision,4)
        self.assertEqual(current.messages[-1].text,note)
        self.assertEqual(len(current.messages),3)

    def test_exact_append_capture_one_shot_restart_and_isolation(self):
        with patch.object(append,"fixture_append",wraps=append.fixture_append) as writer, \
             patch.object(auto,"automatic_capture",wraps=auto.automatic_capture) as capture:
            self.assert_pair(self.invoke(),"APPENDED_VERIFIED","STORED_PENDING")
            self.assertEqual(self.invoke(),pipeline.HOLD)
            self.assertEqual(writer.call_count,1)
            self.assertEqual(capture.call_count,1)
        self.assert_appended()
        row,=self.pending()
        self.assertEqual((row.value,row.provenance,row.importance,row.kind),
                         (NOTE,"INFERRED_CANDIDATE",6,"preference"))
        self.assertEqual(self.accepted(),())
        with sqlite3.connect(self.path) as reopened:
            result=list_pending(reopened,scope="project:"+self.p,now=NOW+3*86400,
                                enabled=True,stop=False)
            self.assertEqual(result.records,(row,))
            self.assertEqual(read_facts(reopened,scope="project:"+self.p,now=NOW+3*86400,
                                        enabled=True,stop=False),())
        self.assertEqual(self.pending("project:"+self.q),())

    def test_memory_absent_does_not_read_or_bind_memory(self):
        with patch.object(auto,"bind_fixture") as binder,patch.object(auto,"automatic_capture") as capture:
            self.assert_pair(self.invoke(consent=None,observe=lambda:self.fail("must not observe")),
                             "APPENDED_VERIFIED","DISABLED")
            binder.assert_not_called();capture.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_memory_explicit_off_append_success_no_memory(self):
        consent=replace(self.consent,opted_in=False)
        with patch.object(auto,"bind_fixture") as binder:
            self.assert_pair(self.invoke(consent=consent,observe=lambda:self.fail("must not observe")),
                             "APPENDED_VERIFIED","DISABLED")
            binder.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_ambiguous_literal_append_survives_no_candidate(self):
        self.prepare("Prefer roșu sau albastru")
        self.assert_pair(self.invoke(),"APPENDED_VERIFIED","NO_CANDIDATE")
        self.assert_appended("Prefer roșu sau albastru")
        self.assertEqual(self.pending(),())

    def test_memory_stop_after_receipted_append(self):
        state=replace(self.memory,stop=True)
        with patch.object(auto,"automatic_capture") as capture:
            self.assert_pair(self.invoke(observe=lambda:state),"APPENDED_VERIFIED","HOLD_CAPTURE")
            capture.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_memory_selection_and_clock_change_holds_but_append_valid(self):
        # First fresh selection is valid; later current authority changes before
        # actual capture. No ability to retry the already-committed note.
        states=iter((self.memory,replace(self.memory,conversation=self.d)))
        with patch.object(auto,"put_pending") as writer:
            self.assert_pair(self.invoke(observe=lambda:next(states)),"APPENDED_VERIFIED","HOLD_CAPTURE")
            self.assertEqual(self.invoke(),pipeline.HOLD)
            writer.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_memory_expired_consent_no_attempt(self):
        with patch.object(auto,"automatic_capture") as capture:
            self.assert_pair(self.invoke(observe=lambda:replace(self.memory,now=NOW+auto.LEASE_SECONDS)),
                             "APPENDED_VERIFIED","HOLD_CAPTURE")
            capture.assert_not_called()
        self.assert_appended()

    def test_wrong_bound_consent_no_memory_attempt(self):
        wrong=replace(self.consent,append_intent=replace(self.intent))
        with patch.object(auto,"bind_fixture") as binder:
            self.assert_pair(self.invoke(consent=wrong),"APPENDED_VERIFIED","HOLD_CAPTURE")
            binder.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_missing_memory_schema_preserves_append(self):
        self.db.execute("DROP TABLE chunks")
        self.assert_pair(self.invoke(),"APPENDED_VERIFIED","HOLD_CAPTURE")
        self.assert_appended()

    def test_append_stop_before_write_never_capture(self):
        before=self.snapshot()
        self.f.latch.set()
        with patch.object(append,"fixture_append") as writer,patch.object(auto,"bind_fixture") as binder:
            self.assertEqual(self.invoke(),pipeline.HOLD)
            self.assertEqual(self.invoke(),pipeline.HOLD)
            writer.assert_not_called();binder.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.pending(),())

    def test_append_stale_revision_no_memory(self):
        before=self.snapshot()
        self.prepare(expected=2)
        with patch.object(append,"fixture_append") as writer,patch.object(auto,"bind_fixture") as binder:
            self.assertEqual(self.invoke(),pipeline.HOLD)
            writer.assert_not_called();binder.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_append_possible_commit_uncertain_no_capture_no_retry(self):
        original=append.fixture_append
        def wrong_ack(*args):
            status,raw=original(*args)
            body=json.loads(raw)
            body["message"]["seq"]+=1
            return status,json.dumps(body).encode()
        with patch.object(append,"fixture_append",side_effect=wrong_ack) as writer, \
             patch.object(auto,"bind_fixture") as binder:
            self.assertEqual(self.invoke(),pipeline.UNCERTAIN)
            self.assertEqual(self.invoke(),pipeline.HOLD)
            self.assertEqual(writer.call_count,1)
            binder.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_actual_stop_at_receipt_handoff_preserves_verified_append(self):
        original=appended.append_with_receipt
        def appended_then_stop(*args):
            result=original(*args)
            self.assertEqual(result.status,"RECEIPT_READY")
            self.f.latch.set()
            return result
        with patch.object(appended,"append_with_receipt",side_effect=appended_then_stop), \
             patch.object(auto,"put_pending") as writer:
            self.assert_pair(self.invoke(),"APPENDED_VERIFIED","HOLD_CAPTURE")
            writer.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_intervening_actual_append_stales_receipt_no_capture(self):
        original=appended.append_with_receipt
        def append_two(*args):
            result=original(*args)
            self.assertEqual(result.status,"RECEIPT_READY")
            raw=json.dumps({"expected_revision":4,"text":"Separate local note"}).encode()
            second=appended.UserNoteIntent(self.route,raw,"EXPLICIT_LOCAL_USER_NOTE",True)
            state=replace(self.state,intent=second)
            later=original(self.route,raw,self.binding,second,lambda:state)
            self.assertEqual(later.status,"RECEIPT_READY")
            return result
        with patch.object(appended,"append_with_receipt",side_effect=append_two), \
             patch.object(auto,"put_pending") as writer:
            self.assert_pair(self.invoke(),"APPENDED_VERIFIED","HOLD_CAPTURE")
            writer.assert_not_called()
        self.assertEqual(self.snapshot_note().conversation.revision,5)
        self.assertEqual(tuple(m.text for m in self.snapshot_note().messages[-2:]),
                         (NOTE,"Separate local note"))
        self.assertEqual(self.pending(),())

    def test_capture_commit_then_stop_uncertain_no_repeat(self):
        original=auto.put_pending
        def writer(*args,**kw):
            result=original(*args,**kw)
            self.assertEqual(result.status,"STORED_PENDING")
            self.f.latch.set()
            return result
        with patch.object(auto,"put_pending",side_effect=writer) as wrapped, \
             patch.object(append,"fixture_append",wraps=append.fixture_append) as app:
            self.assert_pair(self.invoke(),"APPENDED_VERIFIED","UNCERTAIN_CAPTURE")
            self.assertEqual(self.invoke(),pipeline.HOLD)
            self.assertEqual(wrapped.call_count,1)
            self.assertEqual(app.call_count,1)
        self.assert_appended()
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.accepted(),())

    def test_unknown_auto_status_is_not_serialized(self):
        with patch.object(auto,"automatic_capture",return_value=auto.AutomaticResult(NOTE)):
            self.assert_pair(self.invoke(),"APPENDED_VERIFIED","UNCERTAIN_CAPTURE")
        self.assert_appended()

    def test_distinct_note_new_intent_not_replay(self):
        self.assert_pair(self.invoke(),"APPENDED_VERIFIED","STORED_PENDING")
        self.prepare("I require local memory",expected=4)
        self.assert_pair(self.invoke(),"APPENDED_VERIFIED","STORED_PENDING")
        rows=self.pending()
        self.assertEqual({r.value for r in rows},{NOTE,"I require local memory"})
        self.assertEqual(len({r.source_message_id for r in rows}),2)
        self.assertEqual(self.snapshot_note().conversation.revision,5)
        self.assertEqual(self.accepted(),())


if __name__=="__main__":
    unittest.main()
