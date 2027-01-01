"""Actual protected append -> explicit inert proposal -> pending-only fixture."""
from dataclasses import replace
from hashlib import sha256
import json
import sqlite3
import unittest
from unittest.mock import patch

from factual_pending_fixture import list_pending
from factual_store_fixture import read as read_facts
import factual_automatic_capture_fixture as auto
import factual_model_proposal_fixture as model
import project_factual_append_automatic_fixture as pipeline
import project_factual_append_receipt_fixture as appended
import project_fixture_append_note_http as append
import test_project_factual_append_automatic_fixture as previous

RAM='Calculatorul meu are 24 GB RAM.'
BLUE='Acum o vreau albastră.'
NOTE='Azi lucrez la proiect. '+RAM+' '+BLUE
HEURISTIC_NOTE='Prefer o mașină roșie cu jante aurii.'
NOW=previous.NOW


def digest(raw):
    return sha256(raw).hexdigest()


class ModelAppendTests(unittest.TestCase):
    url=previous.Tests.url
    snapshot=previous.Tests.snapshot
    snapshot_note=previous.Tests.snapshot_note
    prepare=previous.Tests.prepare
    pending=previous.Tests.pending
    accepted=previous.Tests.accepted
    assert_appended=previous.Tests.assert_appended

    def setUp(self):
        previous.Tests.setUp(self)
        self.prepare_model()

    def prepare_model(self,note=NOTE,literal=RAM,kind='context',expected=3,seq=3):
        self.prepare(note,expected)
        # Independent anticipated ID fixture, never evidence of a source:
        # only actual receipt/current readback verifies this ID after append.
        message_id=sha256(b'NAZERA:factual:explicit-local-user-note:v1\0'
                          +bytes.fromhex(self.p)+bytes.fromhex(self.c)
                          +seq.to_bytes(8,'big')).hexdigest()[:32]
        start=note.index(literal) if literal is not None else 0
        self.payload=dict(version=model.VERSION,source_message_id=message_id,
                          revision=1,scope='project:'+self.p,source_sha256=digest(note.encode()),
                          proposal=None if literal is None else dict(kind=kind,start=start,
                            end=start+len(literal),literal=literal))
        self.raw_proposal=self.encode(self.payload)
        self.approve_raw(self.raw_proposal)

    def encode(self,obj):
        return json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()

    def approve_raw(self,raw):
        self.raw_proposal=raw
        self.model_consent=pipeline.ModelCaptureConsent(self.consent,digest(raw),True)
        self.model_state=pipeline.ModelCaptureSelection(self.model_consent,self.read,
                            self.db,self.p,self.c,digest(raw),True,False,NOW)

    def invoke_model(self,*,consent=True,raw=None,observe=None,append_observe=None):
        return pipeline.append_then_model_capture(self.route,self.raw,self.binding,self.intent,
                    append_observe or (lambda:self.state),
                    model_consent=self.model_consent if consent is True else consent,
                    proposal_raw=self.raw_proposal if raw is None else raw,
                    observe_model=observe or (lambda:self.model_state))

    def pair(self,result,a,b):
        self.assertEqual(result,pipeline.PipelineResult(a,b))
        self.assertFalse(result.operational_authority)
        self.assertFalse(hasattr(result,'receipt'))
        self.assertFalse(hasattr(result,'candidate'))
        self.assertNotIn(RAM,repr(result))

    def test_actual_protected_append_and_exact_model_pending_one_shot(self):
        self.assertIsNone(auto._literal(NOTE))
        with patch.object(append,'fixture_append',wraps=append.fixture_append) as app, \
             patch.object(auto,'put_pending',wraps=auto.put_pending) as writer, \
             patch.object(model,'decode_model_proposal',wraps=model.decode_model_proposal) as decoder, \
             patch.object(auto,'automatic_capture') as heuristic:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','STORED_PENDING')
            self.assertEqual(self.invoke_model(),pipeline.HOLD)
            self.assertEqual(app.call_count,1)
            self.assertEqual(writer.call_count,1)
            self.assertEqual(decoder.call_count,2)
            heuristic.assert_not_called()
        self.assert_appended(NOTE)
        row,=self.pending()
        self.assertEqual((row.source_message_id,row.revision,row.scope,row.value,
                          row.provenance,row.kind,row.importance),
                         (self.payload['source_message_id'],1,'project:'+self.p,RAM,
                          'INFERRED_CANDIDATE','context',4))
        self.assertEqual(self.accepted(),())
        with sqlite3.connect(self.path) as reopened:
            self.assertEqual(list_pending(reopened,scope='project:'+self.p,
                    now=NOW+3*86400,enabled=True,stop=False).records,(row,))
            self.assertEqual(read_facts(reopened,scope='project:'+self.p,
                    now=NOW+3*86400,enabled=True,stop=False),())
        self.assertEqual(self.pending('project:'+self.q),())

    def test_temporal_pronoun_exact_literal_no_hallucination(self):
        self.prepare_model(note=NOTE,literal=BLUE,kind='preference')
        self.pair(self.invoke_model(),'APPENDED_VERIFIED','STORED_PENDING')
        row,=self.pending()
        self.assertEqual((row.value,row.kind,row.importance),(BLUE,'preference',6))
        self.assertNotIn('mașină',row.value)
        self.assertEqual(self.accepted(),())

    def test_default_off_no_model_parse_or_memory_touch(self):
        with patch.object(model,'decode_model_proposal') as decoder, \
             patch.object(auto,'bind_fixture') as binder,patch.object(auto,'automatic_capture') as heuristic:
            self.pair(self.invoke_model(consent=None,observe=lambda:self.fail('observe must not run')),
                      'APPENDED_VERIFIED','DISABLED')
            decoder.assert_not_called();binder.assert_not_called();heuristic.assert_not_called()
        self.assert_appended(NOTE)
        self.assertEqual(self.pending(),())

    def test_explicit_opt_out_no_model_parse(self):
        base=replace(self.consent,opted_in=False)
        consent=replace(self.model_consent,capture=base)
        with patch.object(model,'decode_model_proposal') as decoder,patch.object(auto,'bind_fixture') as binder:
            self.pair(self.invoke_model(consent=consent),'APPENDED_VERIFIED','DISABLED')
            decoder.assert_not_called();binder.assert_not_called()
        self.assertEqual(self.pending(),())

    def test_no_candidate_no_fallback_even_if_note_heuristic_eligible(self):
        self.prepare_model(note=HEURISTIC_NOTE,literal=None)
        with patch.object(auto,'put_pending') as writer,patch.object(auto,'automatic_capture') as heuristic:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','NO_CANDIDATE')
            writer.assert_not_called();heuristic.assert_not_called()
        self.assert_appended(HEURISTIC_NOTE)
        self.assertEqual(self.pending(),())

    def test_malformed_model_proposal_does_not_fallback_to_heuristic(self):
        self.prepare_model(note=HEURISTIC_NOTE,literal=HEURISTIC_NOTE,kind='preference')
        self.approve_raw(b'not JSON')
        with patch.object(auto,'automatic_capture') as heuristic,patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            self.assertEqual(self.invoke_model(),pipeline.HOLD)
            heuristic.assert_not_called();writer.assert_not_called()
        self.assert_appended(HEURISTIC_NOTE)
        self.assertEqual(self.pending(),())

    def test_model_cannot_assign_pin_or_promote_accepted(self):
        self.approve_raw(self.encode({**self.payload,'proposal':{**self.payload['proposal'],
                             'kind':'pin','importance':10,'provenance':'USER_REPORTED'}}))
        with patch.object(auto,'put_pending') as writer,patch.object(auto,'automatic_capture') as heuristic:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called();heuristic.assert_not_called()
        self.assertEqual(self.pending(),())
        self.assertEqual(self.accepted(),())

    def test_independent_raw_digest_mismatch_refused_before_decode(self):
        with patch.object(model,'decode_model_proposal') as decoder,patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(raw=self.raw_proposal+b' '),
                      'APPENDED_VERIFIED','HOLD_CAPTURE')
            decoder.assert_not_called();writer.assert_not_called()
        self.assert_appended(NOTE)

    def test_whole_source_digest_mismatch_despite_valid_opt_in(self):
        self.approve_raw(self.encode({**self.payload,'source_sha256':'0'*64}))
        with patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
        self.assertEqual(self.pending(),())

    def test_model_raw_foreign_project_refused(self):
        self.approve_raw(self.encode({**self.payload,'scope':'project:'+self.q}))
        with patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
        self.assertEqual(self.pending(),())
        self.assertEqual(self.pending('project:'+self.q),())

    def test_independent_model_confirmation_exact_not_heuristic_consent(self):
        # The old heuristic consent object cannot authorize this mode.
        with patch.object(auto,'bind_fixture') as binder,patch.object(model,'decode_model_proposal') as decoder:
            self.pair(self.invoke_model(consent=self.consent),'APPENDED_VERIFIED','HOLD_CAPTURE')
            binder.assert_not_called();decoder.assert_not_called()
        self.assert_appended(NOTE)

    def test_private_model_helper_cannot_use_heuristic_observer(self):
        receipt=appended.append_with_receipt(self.route,self.raw,self.binding,self.intent,lambda:self.state)
        self.assertEqual(receipt.status,'RECEIPT_READY')
        bound=auto.bind_fixture(self.binding,receipt,self.db)
        intent=auto.AutomaticIntent(bound,NOW,True)
        old_observer=lambda:auto.AutomaticAuthority(bound,self.read,self.db,self.p,self.c,
                                                    intent,True,False,NOW)
        with patch.object(auto,'put_pending') as writer,patch.object(model,'decode_model_proposal') as decoder:
            self.assertEqual(pipeline._capture_model_proposal(bound,intent,self.consent,
                             old_observer,self.raw_proposal).status,'HOLD')
            # Model wrapper alone is not enough: base opt-in must already be
            # consumed, and the fresh observer must be the exact model mode.
            self.assertEqual(pipeline._capture_model_proposal(bound,intent,self.model_consent,
                             old_observer,self.raw_proposal).status,'HOLD')
            self.assertTrue(self.consent._take())
            self.assertEqual(pipeline._capture_model_proposal(bound,intent,self.model_consent,
                             old_observer,self.raw_proposal).status,'HOLD')
            writer.assert_not_called();decoder.assert_not_called()
        self.assertEqual(self.pending(),())
        self.assertEqual(self.accepted(),())

    def test_unapproved_model_consent_holds(self):
        consent=replace(self.model_consent,approved=False)
        with patch.object(auto,'bind_fixture') as binder:
            self.pair(self.invoke_model(consent=consent),'APPENDED_VERIFIED','HOLD_CAPTURE')
            binder.assert_not_called()
        self.assertEqual(self.pending(),())

    def test_observed_opt_in_digest_change_before_decode_holds(self):
        with patch.object(model,'decode_model_proposal') as decoder,patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(observe=lambda:replace(self.model_state,proposal_sha256='0'*64)),
                      'APPENDED_VERIFIED','HOLD_CAPTURE')
            decoder.assert_not_called();writer.assert_not_called()

    def test_current_scope_selection_and_lease_rechecked(self):
        states=iter((self.model_state,replace(self.model_state,project=self.q)))
        with patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(observe=lambda:next(states)),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
        self.assert_appended(NOTE)

    def test_expired_opt_in_no_model_attempt(self):
        with patch.object(model,'decode_model_proposal') as decoder:
            self.pair(self.invoke_model(observe=lambda:replace(self.model_state,now=NOW+auto.LEASE_SECONDS)),
                      'APPENDED_VERIFIED','HOLD_CAPTURE')
            decoder.assert_not_called()

    def test_stop_after_second_decode_before_writer_holds(self):
        original=model.decode_model_proposal
        count=[]
        def stop_after(*args,**kwargs):
            result=original(*args,**kwargs);count.append(result.status)
            if len(count)==2:self.f.latch.set()
            return result
        with patch.object(model,'decode_model_proposal',side_effect=stop_after), \
             patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
            self.assertEqual(count,['PROPOSAL_ONLY','PROPOSAL_ONLY'])
        self.assert_appended(NOTE)
        self.assertEqual(self.pending(),())

    def test_intervening_actual_append_stales_first_receipt_after_decode(self):
        original=model.decode_model_proposal
        seen=[]
        def new_note(*args,**kwargs):
            result=original(*args,**kwargs)
            if not seen:
                seen.append(True)
                raw=json.dumps({'expected_revision':4,'text':'Separate local note'}).encode()
                second=appended.UserNoteIntent(self.route,raw,'EXPLICIT_LOCAL_USER_NOTE',True)
                state=replace(self.state,intent=second)
                later=appended.append_with_receipt(self.route,raw,self.binding,second,lambda:state)
                self.assertEqual(later.status,'RECEIPT_READY')
            return result
        with patch.object(model,'decode_model_proposal',side_effect=new_note), \
             patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
        self.assertEqual(tuple(m.text for m in self.snapshot_note().messages[-2:]),(NOTE,'Separate local note'))
        self.assertEqual(self.pending(),())

    def test_stop_before_append_never_decoder(self):
        before=self.snapshot()
        self.f.latch.set()
        with patch.object(model,'decode_model_proposal') as decoder,patch.object(auto,'put_pending') as writer:
            self.assertEqual(self.invoke_model(),pipeline.HOLD)
            decoder.assert_not_called();writer.assert_not_called()
        self.assertEqual(self.snapshot(),before)

    def test_writer_commit_then_actual_stop_uncertain_no_replay(self):
        original=auto.put_pending
        def written_then_stop(*args,**kwargs):
            result=original(*args,**kwargs)
            self.assertEqual(result.status,'STORED_PENDING')
            self.f.latch.set()
            return result
        with patch.object(auto,'put_pending',side_effect=written_then_stop) as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','UNCERTAIN_CAPTURE')
            self.assertEqual(self.invoke_model(),pipeline.HOLD)
            self.assertEqual(writer.call_count,1)
        self.assert_appended(NOTE)
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.accepted(),())

    def test_later_append_cannot_reuse_old_proposal_identity(self):
        old_raw=self.raw_proposal
        self.pair(self.invoke_model(),'APPENDED_VERIFIED','STORED_PENDING')
        self.prepare_model(note=NOTE,expected=4,seq=4)
        self.approve_raw(old_raw)
        with patch.object(auto,'put_pending') as writer,patch.object(auto,'automatic_capture') as heuristic:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called();heuristic.assert_not_called()
        self.assertEqual(self.snapshot_note().conversation.revision,5)
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.pending()[0].source_message_id,
                         json.loads(old_raw)['source_message_id'])

    def test_existing_pending_identity_never_overwritten(self):
        # Synthetic pre-existing row with exact anticipated identity. The
        # actual protected append still verifies source independently, but
        # no new write/refresh may replace an existing same-source proposal.
        source=auto.SourceSnapshot(self.payload['source_message_id'],1,'project:'+self.p,'user',NOTE)
        proposal=model.decode_model_proposal(self.raw_proposal,current=source,scope=source.scope,
                    timestamp=NOW,expiry=NOW+auto.TTL_SECONDS,now=NOW,enabled=True,stop=False)
        self.assertEqual(proposal.status,'PROPOSAL_ONLY')
        self.assertEqual(auto.put_pending(self.db,proposal.canonical,current=source,scope=source.scope,
                         start=proposal.start,end=proposal.end,timestamp=NOW,expiry=NOW+auto.TTL_SECONDS,
                         now=NOW,enabled=True,stop=False).status,'STORED_PENDING')
        before=self.pending()
        with patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
        self.assertEqual(self.pending(),before)
        self.assertEqual(self.accepted(),())

    def test_exact_mode_not_substitutable(self):
        consent=replace(self.model_consent,mode='HEURISTIC')
        with patch.object(auto,'bind_fixture') as binder,patch.object(auto,'automatic_capture') as heuristic:
            self.pair(self.invoke_model(consent=consent),'APPENDED_VERIFIED','HOLD_CAPTURE')
            binder.assert_not_called();heuristic.assert_not_called()

    def test_second_decoder_mismatch_refused_without_writer(self):
        original=model.decode_model_proposal
        calls=[]
        def changed(*args,**kwargs):
            result=original(*args,**kwargs)
            calls.append(result.status)
            return replace(result,source_sha256='0'*64) if len(calls)==2 else result
        with patch.object(model,'decode_model_proposal',side_effect=changed), \
             patch.object(auto,'put_pending') as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
            writer.assert_not_called()
            self.assertEqual(calls,['PROPOSAL_ONLY','PROPOSAL_ONLY'])
        self.assertEqual(self.pending(),())

    def test_pending_readback_mismatch_after_commit_uncertain(self):
        original=auto.list_pending
        calls=[]
        def omit_after(*args,**kwargs):
            listed=original(*args,**kwargs);calls.append(listed.status)
            if len(calls)==2:
                return auto.PendingResult('PENDING_DATA_UNTRUSTED',())
            return listed
        with patch.object(auto,'list_pending',side_effect=omit_after):
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','UNCERTAIN_CAPTURE')
            self.assertEqual(self.invoke_model(),pipeline.HOLD)
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.accepted(),())

    def test_writer_commit_ack_loss_uncertain_no_replay(self):
        original=auto.put_pending
        def lose(*args,**kwargs):
            result=original(*args,**kwargs)
            self.assertEqual(result.status,'STORED_PENDING')
            raise OSError('synthetic acknowledgement loss')
        with patch.object(auto,'put_pending',side_effect=lose) as writer:
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','UNCERTAIN_CAPTURE')
            self.assertEqual(self.invoke_model(),pipeline.HOLD)
            self.assertEqual(writer.call_count,1)
        self.assertEqual(len(self.pending()),1)
        self.assertEqual(self.accepted(),())

    def test_existing_pending_writer_hold_no_accepted_and_no_uncertain_if_verified(self):
        original=auto.put_pending
        # A real bounded store missing its table would fail before writer;
        # use existing writer TTL/STOP guard with an otherwise actual source.
        def writer(*args,**kwargs):
            return original(*args,**{**kwargs,'stop':True})
        with patch.object(auto,'put_pending',side_effect=writer):
            self.pair(self.invoke_model(),'APPENDED_VERIFIED','HOLD_CAPTURE')
        self.assertEqual(self.pending(),())
        self.assertEqual(self.accepted(),())
