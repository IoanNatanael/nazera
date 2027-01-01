"""Actual protected append ACK + existing pending capture; no live route."""
from contextlib import contextmanager
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

import factual_automatic_capture_fixture as auto
import project_factual_append_automatic_fixture as pipeline
import project_factual_append_receipt_fixture as appended
import project_fixture_append_note_http as append
import project_read_only_http as read
import test_project_factual_append_automatic_fixture as prior

NOTE=prior.NOTE


class Tests(unittest.TestCase):
    url=prior.Tests.url
    snapshot=prior.Tests.snapshot
    snapshot_note=prior.Tests.snapshot_note
    setUp=prior.Tests.setUp
    prepare=prior.Tests.prepare
    pending=prior.Tests.pending
    accepted=prior.Tests.accepted
    assert_appended=prior.Tests.assert_appended

    def invoke(self,consent=True,observe=None):
        return pipeline.append_then_capture_host_v1(
            self.route,self.raw,self.binding,self.intent,lambda:self.state,
            capture_consent=self.consent if consent is True else consent,
            observe_capture=observe or (lambda:self.memory))

    def assert_result(self,result,append_status,candidate_status,ack=None):
        self.assertIs(type(result),pipeline.HostAppendResult)
        self.assertEqual((result.append_status,result.candidate_status),
                         (append_status,candidate_status))
        self.assertEqual(result.version,pipeline.HOST_ACK_VERSION)
        self.assertFalse(result.operational_authority)
        self.assertFalse(hasattr(result,'receipt'))
        self.assertFalse(hasattr(result,'source'))
        self.assertNotIn(NOTE,repr(result))
        if ack is None:
            self.assertEqual((result.ack_status,result.http_status,result.acknowledgement),
                             ('HOLD_ACK',None,None))
        else:
            self.assertEqual((result.ack_status,result.http_status,result.acknowledgement),
                             ('ACK_READY',201,ack))
            body=json.loads(ack)
            self.assertEqual(set(body),{'conversation','message'})
            self.assertEqual(set(body['conversation']),{'id','project_id','name','revision'})
            self.assertEqual((body['conversation']['id'],body['conversation']['project_id'],
                              body['conversation']['revision']),(self.c,self.p,4))
            self.assertEqual(body['message'],{'seq':3})
            self.assertNotIn(NOTE,ack.decode())

    def test_exact_writer_ack_once_and_existing_pending_capture(self):
        actual=append.fixture_append;observed=[]
        def writer(*args):
            status,ack=actual(*args);self.assertEqual(status,201)
            observed.append(ack)
            return status,ack
        with patch.object(append,'fixture_append',side_effect=writer) as app, \
             patch.object(read,'fixture_get',wraps=read.fixture_get) as reader, \
             patch.object(auto,'automatic_capture',wraps=auto.automatic_capture) as capture:
            self.assert_result(self.invoke(),'APPENDED_VERIFIED','STORED_PENDING',observed[0])
            self.assert_result(self.invoke(),'HOLD_APPEND','NOT_ATTEMPTED')
            self.assertEqual((app.call_count,capture.call_count,reader.call_count),(1,1,4))
        self.assert_appended()
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.pending()[0].provenance,'INFERRED_CANDIDATE')
        self.assertEqual(self.accepted(),())
        self.assertEqual(self.pending('project:'+self.q),())

    def test_off_and_invalid_memory_consent_never_touch_memory_ack_retained(self):
        actual=append.fixture_append;observed=[]
        def writer(*args):
            status,ack=actual(*args);observed.append(ack);return status,ack
        with patch.object(append,'fixture_append',side_effect=writer), \
             patch.object(auto,'bind_fixture') as bind:
            self.assert_result(self.invoke(consent=None,observe=lambda:self.fail('memory observed')),
                               'APPENDED_VERIFIED','DISABLED',observed[0])
            bind.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())
        self.prepare('Prefer numai local',expected=4)
        wrong=replace(self.consent,conversation=self.d)
        with patch.object(auto,'bind_fixture') as bind:
            result=self.invoke(consent=wrong)
            self.assertEqual((result.append_status,result.candidate_status,result.ack_status),
                             ('APPENDED_VERIFIED','HOLD_CAPTURE','ACK_READY'))
            self.assertEqual(json.loads(result.acknowledgement)['conversation']['revision'],5)
            bind.assert_not_called()
        self.assertEqual(self.pending(),())

    def test_late_actual_stop_withholds_ack_not_verified_append(self):
        original=appended.append_with_receipt
        def append_then_stop(*args):
            result=original(*args)
            if result.status=='RECEIPT_READY':self.f.latch.set()
            return result
        with patch.object(appended,'append_with_receipt',side_effect=append_then_stop), \
             patch.object(auto,'put_pending') as writer:
            self.assert_result(self.invoke(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            self.assert_result(self.invoke(),'HOLD_APPEND','NOT_ATTEMPTED')
            writer.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_memory_owner_stop_observation_sticky_ack_withheld(self):
        # Even if the append observer and actual latch still look clear, an
        # explicit negative memory owner observation cannot be hidden by HOLD.
        with patch.object(auto,'put_pending') as writer:
            self.assert_result(self.invoke(observe=lambda:replace(self.memory,stop=True)),
                               'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
        self.assertFalse(self.f.latch.is_set())
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_pending_commit_then_stop_uncertain_ack_withheld_no_retry(self):
        original=auto.put_pending
        def writer(*args,**kwargs):
            result=original(*args,**kwargs);self.assertEqual(result.status,'STORED_PENDING')
            self.f.latch.set();return result
        with patch.object(auto,'put_pending',side_effect=writer) as capture, \
             patch.object(append,'fixture_append',wraps=append.fixture_append) as app:
            self.assert_result(self.invoke(),'APPENDED_VERIFIED','UNCERTAIN_CAPTURE')
            self.assert_result(self.invoke(),'HOLD_APPEND','NOT_ATTEMPTED')
            self.assertEqual((app.call_count,capture.call_count),(1,1))
        self.assert_appended()
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.accepted(),())

    def test_intervening_append_holds_ack_without_reappend(self):
        original=appended.append_with_receipt
        def two(*args):
            result=original(*args);self.assertEqual(result.status,'RECEIPT_READY')
            raw=json.dumps({'expected_revision':4,'text':'another user note'}).encode()
            intent=appended.UserNoteIntent(self.route,raw,'EXPLICIT_LOCAL_USER_NOTE',True)
            state=replace(self.state,intent=intent)
            self.assertEqual(original(self.route,raw,self.binding,intent,lambda:state).status,'RECEIPT_READY')
            return result
        with patch.object(appended,'append_with_receipt',side_effect=two), \
             patch.object(auto,'put_pending') as writer:
            self.assert_result(self.invoke(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
        self.assertEqual(self.snapshot_note().conversation.revision,5)
        self.assertEqual([m.text for m in self.snapshot_note().messages[-2:]],[NOTE,'another user note'])
        self.assertEqual(self.pending(),())

    def test_append_wrong_ack_uncertain_and_no_capture_no_replay(self):
        original=append.fixture_append
        def wrong(*args):
            status,ack=original(*args);body=json.loads(ack);body['message']['seq']+=1
            return status,json.dumps(body).encode()
        with patch.object(append,'fixture_append',side_effect=wrong) as app, \
             patch.object(auto,'bind_fixture') as bind:
            self.assert_result(self.invoke(),'UNCERTAIN_APPEND','NOT_ATTEMPTED')
            self.assert_result(self.invoke(),'HOLD_APPEND','NOT_ATTEMPTED')
            self.assertEqual(app.call_count,1);bind.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_noncanonical_equivalent_ack_verified_append_but_no_capture(self):
        original=append.fixture_append
        def noncanonical(*args):
            status,ack=original(*args)
            return status,b' '+ack
        with patch.object(append,'fixture_append',side_effect=noncanonical) as app, \
             patch.object(auto,'bind_fixture') as bind:
            self.assert_result(self.invoke(),'APPENDED_VERIFIED','NOT_ATTEMPTED')
            self.assert_result(self.invoke(),'HOLD_APPEND','NOT_ATTEMPTED')
            self.assertEqual(app.call_count,1);bind.assert_not_called()
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_owner_selection_changes_after_capture_ack_withheld(self):
        original=auto.automatic_capture
        def captured(*args):
            result=original(*args);self.assertEqual(result.status,'STORED_PENDING')
            self.state=replace(self.state,conversation=self.d)
            return result
        with patch.object(auto,'automatic_capture',side_effect=captured):
            self.assert_result(self.invoke(),'APPENDED_VERIFIED','STORED_PENDING')
        self.assert_appended()
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.accepted(),())

    def test_selected_owner_drifts_after_metadata_transaction_ack_withheld(self):
        actual=pipeline._current_ack
        store=self.read.store
        original=store._transaction
        @contextmanager
        def tx(*args,**kwargs):
            with original(*args,**kwargs) as result:
                yield result
            # Actual protected read has closed; pin/STOP remain clear, but
            # independent selected owner now points at another conversation.
            self.state=replace(self.state,conversation=self.d)
        def after_read(*args):
            with patch.object(store,'_transaction',side_effect=tx):
                return actual(*args)
        with patch.object(pipeline,'_current_ack',side_effect=after_read):
            self.assert_result(self.invoke(consent=None),'APPENDED_VERIFIED','DISABLED')
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_post_read_selected_owner_observation_changes_revision_ack_withheld(self):
        actual=pipeline._current_ack
        store=self.read.store
        calls=0
        def after_check(result,binding,intent,observe):
            def observed():
                nonlocal calls
                calls+=1
                if calls==2:
                    # Actual protected revision changes after the first read;
                    # selection values themselves remain identical.
                    store.save_draft(self.p,self.c,4,'later local draft')
                return observe()
            return actual(result,binding,intent,observed)
        with patch.object(pipeline,'_current_ack',side_effect=after_check):
            self.assert_result(self.invoke(consent=None),'APPENDED_VERIFIED','DISABLED')
        self.assertEqual(calls,2)
        self.assertEqual(self.snapshot_note().conversation.revision,5)
        self.assertEqual(self.snapshot_note().messages[-1].text,NOTE)
        self.assertEqual(self.pending(),())

    def test_last_selected_owner_callback_cannot_reenter_protected_writer(self):
        actual=pipeline._current_ack
        store=self.read.store
        calls=0
        def last(result,binding,intent,observe):
            def observed():
                nonlocal calls
                calls+=1
                if calls==3:
                    store.save_draft(self.p,self.c,4,'must not be written while reading')
                return observe()
            return actual(result,binding,intent,observed)
        with patch.object(pipeline,'_current_ack',side_effect=last):
            self.assert_result(self.invoke(consent=None),'APPENDED_VERIFIED','DISABLED')
        self.assertEqual(calls,3)
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_final_root_callback_changes_selection_ack_withheld(self):
        actual=pipeline._current_ack
        scope=self.read.store._scope
        calls=0
        def drift(project):
            nonlocal calls
            result=scope(project);calls+=1
            if calls==2:self.state=replace(self.state,conversation=self.d)
            return result
        def final_scope(*args):
            with patch.object(self.read.store,'_scope',side_effect=drift):
                return actual(*args)
        with patch.object(pipeline,'_current_ack',side_effect=final_scope):
            self.assert_result(self.invoke(consent=None),'APPENDED_VERIFIED','DISABLED')
        self.assertEqual(calls,2)
        self.assert_appended()
        self.assertEqual(self.pending(),())

    def test_stale_cas_and_stop_before_append_no_memory_or_ack(self):
        before=self.snapshot()
        self.prepare(expected=2)
        with patch.object(append,'fixture_append') as app,patch.object(auto,'bind_fixture') as bind:
            self.assert_result(self.invoke(),'HOLD_APPEND','NOT_ATTEMPTED')
            self.prepare(expected=3);self.f.latch.set()
            self.assert_result(self.invoke(),'HOLD_APPEND','NOT_ATTEMPTED')
            app.assert_not_called();bind.assert_not_called()
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.pending(),())


if __name__=='__main__':unittest.main()
