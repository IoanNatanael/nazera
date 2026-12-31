import hashlib
import unittest
from dataclasses import replace

from factual_candidate_review import LiteralApproval, review
from factual_capture_candidate import SourceSnapshot, capture
from factual_record_codec import CodecError, decode, encode
from factual_retrieval import Candidate, retrieve
from memory_proof_reuse import Proof


class CandidateReviewTests(unittest.TestCase):
    def setUp(self):
        self.scope = 'project:' + 'b'*32
        self.literal = 'vreau mașină roșie cu jante aurii'
        self.source = SourceSnapshot('a'*32, 2, self.scope, 'user',
                                     '🚗 ' + self.literal)
        self.start, self.end = 2, 2 + len(self.literal)
        self.candidate = self.make_candidate()
        self.approval = self.make_approval()

    def make_candidate(self, **overrides):
        args = dict(source_message_id=self.source.message_id,
                    revision=self.source.revision, scope=self.scope,
                    start=self.start, end=self.end, value=self.literal,
                    kind='preference', importance=6, mode='automatic',
                    enabled=True, stop=False, timestamp=100, expiry=300)
        args.update(overrides)
        result = capture(self.source, **args)
        self.assertEqual(result.status, 'CANDIDATE_ONLY')
        return result.canonical

    def make_approval(self, candidate=None, source=None, start=None, end=None):
        candidate = self.candidate if candidate is None else candidate
        source = self.source if source is None else source
        return LiteralApproval(hashlib.sha256(candidate).hexdigest(),
                               hashlib.sha256(source.text.encode('utf-8')).hexdigest(),
                               self.start if start is None else start,
                               self.end if end is None else end, 110, 150)

    def run_review(self, **overrides):
        args = dict(candidate=self.candidate, current=self.source,
                    scope=self.scope, start=self.start, end=self.end,
                    stored=None, approval=self.approval,
                    now=120, enabled=True, stop=False)
        args.update(overrides)
        return review(**args)

    def held(self, result, status):
        self.assertEqual(result.status, status)
        self.assertIsNone(result.canonical)
        self.assertIs(result.operational_authority, False)

    def test_explicit_approval_promotes_exact_policy_record(self):
        result = self.run_review()
        self.assertEqual(result.status, 'REVIEWED_USER_REPORTED')
        candidate = decode(self.candidate)
        promoted = decode(result.canonical)
        self.assertEqual(promoted, replace(candidate, provenance='USER_REPORTED'))
        self.assertFalse(promoted.operational_authority)
        self.assertFalse(result.operational_authority)

    def test_capture_review_retrieve_chain_keeps_literal_untrusted(self):
        result = self.run_review()
        found = retrieve((Candidate(decode(result.canonical)),), scope=self.scope,
                         now=120, enabled=True, stop=False, query='mașină jante')
        self.assertEqual(found.status, 'DATA_UNTRUSTED')
        self.assertEqual(tuple(r.value for r in found.records), (self.literal,))
        self.assertFalse(found.operational_authority)
        inferred = retrieve((Candidate(decode(self.candidate)),), scope=self.scope,
                            now=120, enabled=True, stop=False, query='mașină jante')
        self.assertEqual(inferred.records, ())

    def test_inference_without_approval_holds_even_literal(self):
        self.held(self.run_review(approval=None), 'HOLD_AFFIRMATION_REQUIRED')

    def test_model_role_holds_even_with_approval(self):
        for role in ('assistant', 'tool', 'system', 'model'):
            self.held(self.run_review(current=replace(self.source, role=role)),
                      'HOLD_SOURCE')

    def test_exact_value_and_span_required(self):
        changed = encode(replace(decode(self.candidate), value='mașină albastră'))
        self.held(self.run_review(candidate=changed, approval=self.make_approval(changed)),
                  'HOLD_SPAN')
        self.held(self.run_review(start=3), 'HOLD_SPAN')
        self.held(self.run_review(start=True), 'HOLD_SPAN')

    def test_prior_revision_and_message_mismatch(self):
        for changes in (dict(revision=3), dict(message_id='f'*32)):
            self.held(self.run_review(current=replace(self.source, **changes)),
                      'HOLD_SOURCE')

    def test_cross_project_and_personal_scope(self):
        for scope in ('personal', 'project:'+'c'*32):
            self.held(self.run_review(scope=scope), 'HOLD_SCOPE')
            self.held(self.run_review(current=replace(self.source, scope=scope)), 'HOLD_SCOPE')

    def test_full_snapshot_digest_rejects_context_change(self):
        changed = replace(self.source, text=self.source.text + ' (not really)')
        self.held(self.run_review(current=changed), 'HOLD_APPROVAL')

    def test_approval_binds_occurrence(self):
        repeated = replace(self.source, text=self.source.text + ' ' + self.literal)
        approval = self.make_approval(source=repeated)
        self.held(self.run_review(current=repeated, approval=approval,
                                  start=self.end+1, end=self.end+1+len(self.literal)),
                  'HOLD_APPROVAL')

    def test_approved_weight_and_kind_cannot_be_substituted(self):
        for kind, importance in (('requirement', 9), ('decision', 8), ('context', 5)):
            changed = self.make_candidate(kind=kind, importance=importance)
            self.held(self.run_review(candidate=changed), 'HOLD_APPROVAL')
        forged = replace(decode(self.candidate), importance=10)
        with self.assertRaises(CodecError):
            encode(forged)

    def test_operator_pin_separate_and_pre_promoted_rejected(self):
        for candidate in (self.make_candidate(kind='pin', importance=10, mode='operator_pin'),
                          encode(replace(decode(self.candidate), provenance='USER_REPORTED'))):
            self.held(self.run_review(candidate=candidate), 'HOLD_CANDIDATE')

    def test_independent_external_evidence_is_not_affirmation(self):
        proof = Proof('account', 'project', self.literal, 'proof', 110, 200,
                      'CONFIRMED', True, False, False)
        self.held(self.run_review(approval=proof), 'HOLD_APPROVAL')
        with self.assertRaises(CodecError):
            encode(replace(decode(self.candidate), provenance='INDEPENDENTLY_VERIFIED'))

    def test_off_stop_type_checks(self):
        for stop in (True, 0, None):
            self.held(self.run_review(stop=stop, enabled=False), 'HOLD_STOP')
        for enabled in (False, 1, None):
            self.held(self.run_review(enabled=enabled), 'HOLD_DISABLED')

    def test_expired_approval_and_future_approval(self):
        self.held(self.run_review(now=150), 'HOLD_APPROVAL')
        self.held(self.run_review(now=109), 'HOLD_APPROVAL')
        self.held(self.run_review(approval=replace(self.approval, approved_at=99)),
                  'HOLD_APPROVAL')

    def test_expired_or_future_candidate(self):
        self.held(self.run_review(now=300), 'HOLD_TIME')
        self.held(self.run_review(now=99), 'HOLD_TIME')
        self.held(self.run_review(now=True), 'HOLD_INVALID')

    def test_approval_malformed_and_wrong_digest(self):
        for changes in (dict(approved_at=True), dict(start=True),
                        dict(source_sha256='0'*64), dict(candidate_sha256='0'*64)):
            self.held(self.run_review(approval=replace(self.approval, **changes)),
                      'HOLD_APPROVAL')
        self.held(self.run_review(approval=True), 'HOLD_APPROVAL')

    def test_existing_exact_record_needs_no_repeat_confirmation(self):
        existing = decode(self.run_review().canonical)
        self.held(self.run_review(stored=existing, approval=None), 'ALREADY_RECORDED')

    def test_same_revision_conflict_newer_revision_stale(self):
        existing = decode(self.run_review().canonical)
        for stored in (replace(existing, value='alt literal'), replace(existing, revision=3)):
            self.held(self.run_review(stored=stored), 'HOLD_STORE_CONFLICT')

    def test_tombstone_conflict_supersession_and_expired_store(self):
        existing = decode(self.run_review().canonical)
        for stored in (replace(existing, status='deleted', value=''),
                       replace(existing, status='conflicted'),
                       replace(existing, status='superseded'),
                       replace(existing, expiry=120)):
            self.held(self.run_review(stored=stored), 'HOLD_STORE_STATE')

    def test_old_active_revision_can_be_corrected_after_affirmation(self):
        existing = decode(self.run_review().canonical)
        old = replace(existing, revision=1, value='alt literal', timestamp=90)
        self.held(self.run_review(stored=old, approval=None), 'HOLD_AFFIRMATION_REQUIRED')
        self.assertEqual(self.run_review(stored=old).status, 'REVIEWED_USER_REPORTED')
        self.held(self.run_review(stored=replace(old, timestamp=105)), 'HOLD_STORE_CONFLICT')

    def test_store_scope_and_id_must_match(self):
        existing = decode(self.run_review().canonical)
        for stored in (replace(existing, scope='personal'),
                       replace(existing, source_message_id='c'*32)):
            self.held(self.run_review(stored=stored), 'HOLD_STORE_SCOPE')

    def test_malformed_and_nonactive_candidate_hold(self):
        self.held(self.run_review(candidate=self.candidate+b' '), 'HOLD_INVALID')
        for status in ('deleted', 'superseded', 'conflicted'):
            altered = replace(decode(self.candidate), status=status,
                              value='' if status == 'deleted' else self.literal)
            self.held(self.run_review(candidate=encode(altered)), 'HOLD_CANDIDATE')

    def test_secret_source_still_rejected(self):
        self.held(self.run_review(current=replace(self.source,
                  text=self.source.text+' SYNTHETIC_KNOWN_SECRET')), 'HOLD_SECRET')
