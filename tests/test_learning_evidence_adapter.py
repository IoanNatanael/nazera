"""CLE-I3 tests: real pinned reader and policy, synthetic authority and artifacts.

No network, inference, real profile, process launch, Docker, native solver or
ACTIVE mode. The test authority is not the common product authority.
"""
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest import mock

import evidence_integrity as journal_integrity
import experience_journal as journal
import identity
from learning_core import LearningEngine, LearningStore, Mode, budget, policy
from learning_core.contract import digest, validate_evidence, ContractError
from learning_evidence_adapter import (Access, Attestation, AuthorityDecision,
    AuthorizedEvidenceAdapter, EvidenceRef, EvidenceRequest, TerminalReceipt, Verdict)

BASE_BLOBS = {
    'experience_journal.py':'43cc47b7922d65d7b5b3582b5ed3440cce0f7055',
    'evidence_integrity.py':'961c675c3d18b029feb94ac84179d6f6a8b6caf0',
    'learning_core/policy.py':'4070bc531c8a66d161a17c1f70e3c5b3332a98d3',
    'learning_core/engine.py':'e1ddb7a8d4bc5fdc387d26c53e3b506c743dce30',
    'learning_core/contract.py':'617c717eef309bde28ee98d558ffb1d76364bf21',
    'learning_core/release_reader.py':'1695348d9a1831a980516c57f31dda42a6c353c5',
}
HISTORIC_IDENTITY_BLOB = '6eb5fefb24130243f93d1a164efe37088e374a52'
CURRENT_IDENTITY_BLOB = 'e0293de7b9f44ac65fd6b5ebb2701997e57a60b6'
LIMITATION = 'Numeric inputs and unit label supplied by agent; dimensional validity not checked.'
MISSION = '1'*32
EVIDENCE = '2'*32
OTHER = '3'*32


def sha(raw): return hashlib.sha256(raw).hexdigest()


def blob(path):
    raw=Path(path).read_bytes().replace(b'\r\n',b'\n')
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def arith(a=2,b=3,result=5,op='add',denominator=1):
    return {'kind':'exact_arithmetic','op':op,'a':a,'b':b,'numerator':result,'denominator':denominator}


def dc(result=12, denominator=1):
    return {'kind':'ideal_dc_resistor','voltage_mv':12000,'resistance_ohm':1000,
            'current_ma_numerator':result,'current_ma_denominator':denominator}


def artifact(expression, value, unit='1'):
    return json.dumps({'expression':expression,'value':value,'unit_label':unit,
                       'limitation':LIMITATION},ensure_ascii=False).encode()


class SyntheticAuthority:
    """Explicit test double. Not an implementation of global authority."""
    def __init__(self, path, reader, raw, expected_request, claim):
        self.path,self.reader,self.raw=path,reader,raw
        self.expected_request=expected_request
        self.expected_claim=digest(claim)
        self.reads=0; self.checks=[]; self.deny_stage=None; self.revoke_stage=None
        self.terminal_enabled=True; self.bad_receipt=None; self.after_read=None
        self.after_check=None; self.receipt_calls=0

    def check(self,binding,operation,reference=None):
        self.checks.append((operation,reference))
        if (binding.request!=self.expected_request or binding.claim_digest!=self.expected_claim
                or binding.lease_id!='fixture-lease' or binding.policy_id!=policy.POLICY_ID
                or binding.policy_version!=policy.POLICY_VERSION or binding.evaluator_digest!=policy.POLICY_DIGEST):
            return AuthorityDecision.DENY
        if self.after_check is not None: self.after_check(operation)
        if self.revoke_stage==operation:return AuthorityDecision.REVOKED
        if self.deny_stage==operation:return AuthorityDecision.DENY
        return AuthorityDecision.ALLOW

    def terminal_receipt(self,binding):
        self.receipt_calls+=1
        if not self.terminal_enabled:return None
        req=binding.request
        exp=self.reader.get_experience(req.experience_id, revision=req.experience_revision)
        with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro', uri=True)) as c:
            row=c.execute("SELECT seq,kind,payload FROM agent_events WHERE mission=? AND kind IN ('completed','completed_unreviewed','inconclusive') ORDER BY seq DESC LIMIT 1",(req.mission_id,)).fetchone()
        if row is None:return None
        seq,status,payload=row
        receipt=TerminalReceipt(binding.digest,req.source_id,req.mission_id,exp['integrity_digest'],seq,
                                digest([req.mission_id,seq,status,json.loads(payload)]),status)
        if self.bad_receipt:receipt=replace(receipt,**self.bad_receipt)
        return receipt

    def read_result(self,binding,expected_digest,expected_size):
        self.reads+=1
        if self.after_read:self.after_read()
        return self.raw


class AlteredReader:
    """An adversarial synthetic read projection, not the positive reader."""
    def __init__(self,reader,exp=None,ev=None):
        self.reader=reader; self.source_id=reader.source_id; self.exp=exp; self.ev=ev
    def get_experience(self,experience_id,revision=None):
        result=self.reader.get_experience(experience_id,revision)
        return self.exp(deepcopy(result)) if self.exp and result is not None else result
    def get_evidence(self,evidence_id,revision=1):
        result=self.reader.get_evidence(evidence_id,revision)
        return self.ev(evidence_id,deepcopy(result)) if self.ev else result


def edit_exp(exp, **changes):
    exp.update(changes)
    exp['integrity_digest']=digest({k:v for k,v in exp.items() if k!='integrity_digest'})
    return exp


class CLEI3Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(journal.__file__).resolve().parent
        for name,expected in BASE_BLOBS.items():
            if blob(root/name)!=expected:
                raise AssertionError('not the CLE-I3 pinned baseline: '+name)
        if blob(root/'identity.py')!=CURRENT_IDENTITY_BLOB:
            raise AssertionError('not the authorized v0.13.0 identity')
        if Path(policy.__file__).resolve()!=root/'learning_core'/'policy.py':
            raise AssertionError('policy imported from different checkout')
        if Path(identity.__file__).resolve()!=root/'identity.py':
            raise AssertionError('identity imported from different checkout')
        if Path(journal_integrity.__file__).resolve()!=root/'evidence_integrity.py':
            raise AssertionError('producer imported from different checkout')
        for name in ('learning_core.engine','learning_core.contract','learning_core.release_reader'):
            module=importlib.import_module(name)
            if Path(module.__file__).resolve()!=root/Path(*name.split('.')).with_suffix('.py'):
                raise AssertionError('Learning Core imported from different checkout: '+name)

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='cle-i3-synthetic-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        # Fail if the tested code unexpectedly attempts a network connection or
        # process creation. Synthetic SQLite and source-file reads are allowed.
        for target in ('socket.socket','socket.create_connection','subprocess.Popen'):
            p=mock.patch(target,side_effect=AssertionError('unexpected network or process'));trap=p.start()
            self.addCleanup(p.stop);self.addCleanup(trap.assert_not_called)

    def fixture(self,claim=None,*,expression='2+3',value=5.0,unit='1',raw=None,
                status='succeeded',legacy=False,closure='completed_unreviewed',
                evidence_kind='calculate',refs=(),origins=(),summary=True):
        path=self.root/('journal-'+str(len(list(self.root.iterdir())))+'.sqlite')
        raw=artifact(expression,value,unit) if raw is None else raw
        claim=arith() if claim is None else claim
        mission={'id':MISSION,'director':'local','local_model':'qwen3:4b','mode':'demo',
            'used':{'steps':1,'tool':0,'local':0,'cloud':0},'schema':1,'limits':{'steps':16,'tool':10,'seconds':1800,'local':0,'cloud':0},
            'deadline':1800000000,'cloud_confirmed':False,'public_network':False,'lab':False,'require_review':False,
            'engineering_models':[],'routes':[],'evidence':[],'observations':[]}
        with closing(sqlite3.connect(path)) as c:
            c.execute('CREATE TABLE agent_missions (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
            c.execute('CREATE TABLE agent_events (seq INTEGER PRIMARY KEY AUTOINCREMENT,mission TEXT NOT NULL REFERENCES agent_missions(id),created REAL NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL)')
            journal.initialize(c)
            with c:
                c.execute('INSERT INTO agent_missions VALUES (?,?)',(MISSION,'{}'))
                def event(kind,payload):
                    return c.execute('INSERT INTO agent_events(mission,created,kind,payload) VALUES(?,?,?,?)',
                                     (MISSION,time.time(),kind,json.dumps(payload))).lastrowid
                action={'kind':'calculate','args':{'expression':expression,'unit':unit},'route':None,
                        'fingerprint':sha(json.dumps({'kind':'calculate','args':{'expression':expression,'unit':unit},
                            'evidence':sorted(refs)},ensure_ascii=False,allow_nan=False,sort_keys=True).encode()),
                        'evidence':list(refs)}
                start_data={'id':EVIDENCE,'step':1,'kind':'calculate','evidence':list(refs)}
                if not legacy:start_data['context']=journal.context(mission,'action',action)
                start=event('action_started',start_data)
                kwargs={'files':[{'sha256':sha(raw),'bytes':len(raw)}], 'evidence_id':EVIDENCE if status=='succeeded' else None}
                if summary:kwargs['result_summary']={'value':value,'unit_verified':False}
                terminal=journal.terminal({'phase':'action','step':1,'started_event_seq':start},status,**kwargs)
                metadata=journal_integrity.build_evidence(evidence_kind,EVIDENCE,[],list(refs),[],
                                                         'sha256:'+sha(raw),origins=origins)
                terminal_seq=event('action_finished' if status=='succeeded' else 'uncertain',
                                   {'id':EVIDENCE,'kind':'calculate','journal':terminal,'evidence_metadata':metadata})
                if closure:event(closure,{'reason':'synthetic fixture'})
        reader=journal.ExperienceReader(path)
        exp=reader.read_after(limit=25)['experiences'][0]
        req=EvidenceRequest(reader.source_id,MISSION,exp['experience_id'],exp['revision'],EvidenceRef(EVIDENCE,1))
        authority=SyntheticAuthority(path,reader,raw,req,claim)
        adapter=AuthorizedEvidenceAdapter(reader,source_id=reader.source_id,lease_id='fixture-lease',authority=authority)
        return path,reader,req,authority,adapter,claim,terminal_seq

    def altered(self,fixture,exp=None,ev=None):
        path,r,req,a,_,claim,seq=fixture
        reader=AlteredReader(r,exp=exp,ev=ev)
        return AuthorizedEvidenceAdapter(reader,source_id=r.source_id,lease_id='fixture-lease',authority=a)

    def assert_block(self,result,reason=None):
        self.assertEqual(result.verdict,Verdict.BLOCKED,result)
        self.assertFalse(result.validation_eligible);self.assertFalse(result.promotion_authorized)
        self.assertIsNone(result.attestation)
        if reason:self.assertEqual(result.reason,reason)

    def assert_fail(self,result,reason=None):
        self.assertEqual(result.verdict,Verdict.FAIL,result)
        self.assertFalse(result.validation_eligible);self.assertFalse(result.promotion_authorized)
        if reason:self.assertEqual(result.reason,reason)

    def test_exact_arithmetic_real_reader_positive(self):
        path,reader,req,a,adapter,claim,_=self.fixture()
        before=sha(path.read_bytes()); exp=reader.get_experience(req.experience_id,1); meta=reader.get_evidence(EVIDENCE,1)
        self.assertEqual(meta['access_class'],'metadata_only');self.assertIsNone(meta['artifact_ref'])
        self.assertEqual(meta['semantic_origin_ids'],[]);self.assertEqual(exp['epistemic_status'],'not_assessed')
        result=adapter.verify(req,claim)
        self.assertEqual(result.verdict,Verdict.PASS,result)
        self.assertTrue(result.validation_eligible);self.assertTrue(result.integrity_verified)
        self.assertEqual(result.access,Access.VALIDATION_ELIGIBLE);self.assertEqual(result.source_access_class,'metadata_only')
        self.assertFalse(result.core_ingestion_available);self.assertFalse(result.promotion_authorized)
        self.assertIsInstance(result.attestation,Attestation)
        at=result.attestation
        self.assertEqual(at.claim_digest,digest(claim));self.assertEqual(at.artifact_digest,sha(a.raw))
        self.assertEqual(at.evidence_ref,req.evidence);self.assertEqual(at.experience_digest,exp['integrity_digest'])
        self.assertEqual(at.evidence_metadata_digest,digest(meta));self.assertEqual(at.original_independence,'UNKNOWN')
        self.assertEqual(at.reference_independence,'CONFIRMED');self.assertEqual(at.original_semantic_origins,())
        self.assertEqual(at.evaluator_digest,policy.POLICY_DIGEST);self.assertEqual(at.verifier_id,policy.VERIFIER_ID)
        self.assertEqual(at.observed_result,'PASS')
        self.assertEqual(a.reads,1);self.assertEqual(sha(path.read_bytes()),before)
        self.assertEqual(reader.get_experience(req.experience_id,1),exp);self.assertEqual(reader.get_evidence(EVIDENCE,1),meta)
        self.assertEqual(json.loads(at.claim_json),claim)
        self.assertNotIn('expression',at.as_record())

    def test_arithmetic_negative_recomputed_not_promoted(self):
        _,_,req,_,adapter,claim,_=self.fixture(arith(result=6),value=6.0)
        result=adapter.verify(req,claim)
        self.assert_fail(result,'independent_reference_counterexample')
        self.assertEqual(result.attestation.observed_result,'FAIL');self.assertTrue(result.integrity_verified)

    def test_dc_positive_exact_ideal_only(self):
        _,_,req,_,adapter,claim,_=self.fixture(dc(),expression='12000/1000',value=12.0,unit='mA')
        result=adapter.verify(req,claim)
        self.assertEqual(result.verdict,Verdict.PASS,result)
        scope=json.loads(result.attestation.validation_scope_json)
        self.assertEqual(scope['assumptions'],{'circuit':'single_ideal_linear_resistor','regime':'dc_steady_state'})
        self.assertEqual(scope['limits'],['ground_proposition_only']);self.assertFalse(result.promotion_authorized)

    def test_dc_negative_recomputed(self):
        _,_,req,_,adapter,claim,_=self.fixture(dc(13),expression='12000/1000',value=13.0,unit='mA')
        self.assert_fail(adapter.verify(req,claim),'independent_reference_counterexample')

    def test_exact_fraction_and_nonterminating_observation(self):
        _,_,req,_,adapter,claim,_=self.fixture(arith(1,2,1,'div',2),expression='1/2',value=0.5)
        self.assertEqual(adapter.verify(req,claim).verdict,Verdict.PASS)
        _,_,req,_,adapter,claim,_=self.fixture(arith(1,3,1,'div',3),expression='1/3',value=1/3)
        self.assert_block(adapter.verify(req,claim),'exact_reported_claim_not_bound')

    def test_metadata_only_without_content_authorization(self):
        _,_,req,a,adapter,claim,_=self.fixture();a.deny_stage='read_result'
        result=adapter.verify(req,claim)
        self.assert_block(result,'authority_denied');self.assertEqual(a.reads,0)
        self.assertEqual(result.source_access_class,'metadata_only');self.assertFalse(result.content_authorized)

    def test_missing_authority_no_reader_calls(self):
        _,r,req,_,_,claim,_=self.fixture()
        with mock.patch.object(r,'get_experience',side_effect=AssertionError('unauthorized read')) as read:
            result=AuthorizedEvidenceAdapter(r,source_id=r.source_id,lease_id='fixture-lease').verify(req,claim)
        self.assert_block(result,'authority_unavailable');read.assert_not_called()

    def test_source_and_mission_binding(self):
        _,r,req,a,adapter,claim,_=self.fixture()
        self.assert_fail(adapter.verify(replace(req,source_id='9'*32),claim),'source_identity_mismatch')
        wrong=replace(req,mission_id='9'*32);a.expected_request=wrong
        self.assert_fail(adapter.verify(wrong,claim),'experience_identity_mismatch');self.assertEqual(a.reads,0)

    def test_evidence_revision_unsupported_and_boolean(self):
        _,_,req,a,adapter,claim,_=self.fixture()
        self.assert_block(adapter.verify(replace(req,evidence=EvidenceRef(EVIDENCE,2)),claim),'evidence_revision_unsupported')
        self.assert_fail(adapter.verify(replace(req,evidence=EvidenceRef(EVIDENCE,True)),claim),'contract_invalid')
        self.assertEqual(a.reads,0)

    def test_wrong_output_and_missing_metadata(self):
        f=self.fixture();_,_,req,a,adapter,claim,_=f
        wrong=replace(req,evidence=EvidenceRef(OTHER,1));a.expected_request=wrong
        self.assert_fail(adapter.verify(wrong,claim),'evidence_not_experience_output')
        a.expected_request=req
        bad=self.altered(f,ev=lambda eid,row:None)
        self.assert_block(bad.verify(req,claim),'evidence_reference_unavailable');self.assertEqual(a.reads,0)

    def test_unknown_legacy_incomplete_not_promoted(self):
        for kwargs in ({'status':'unknown'},{'legacy':True},{'status':'cancelled'}):
            with self.subTest(kwargs=kwargs):
                _,_,req,a,adapter,claim,_=self.fixture(**kwargs)
                self.assert_block(adapter.verify(req,claim),'experience_not_eligible');self.assertEqual(a.reads,0)

    def test_missing_or_unclosed_mission_does_not_infer_completion(self):
        for closure in (None,'inconclusive'):
            with self.subTest(closure=closure):
                _,_,req,a,adapter,claim,_=self.fixture(closure=closure)
                self.assert_block(adapter.verify(req,claim));self.assertEqual(a.reads,0)

    def test_terminal_receipt_binding(self):
        _,_,req,a,adapter,claim,_=self.fixture()
        for changes in ({'binding_digest':'a'*64},{'source_id':'a'*32},{'mission_id':'a'*32},
                        {'experience_digest':'a'*64},{'terminal_event_seq':0},{'terminal_event_digest':'bad'}):
            with self.subTest(changes=changes):
                a.bad_receipt=changes
                self.assert_fail(adapter.verify(req,claim),'terminal_receipt_binding_mismatch')
        self.assertEqual(a.reads,0)

    def test_hash_size_and_snapshot_type(self):
        _,_,req,a,adapter,claim,_=self.fixture(); original=a.raw
        for raw in (original[:-1],bytes([original[0]^1])+original[1:],bytearray(original)):
            with self.subTest(kind=type(raw),length=len(raw)):
                a.raw=raw;self.assert_fail(adapter.verify(req,claim),'artifact_integrity_mismatch')
        a.raw=None;self.assert_block(adapter.verify(req,claim),'artifact_unavailable')

    def test_claim_rebinding_unit_and_summary(self):
        _,_,req,a,adapter,claim,_=self.fixture(arith(3,2,5))
        self.assert_fail(adapter.verify(req,claim),'claim_input_or_unit_mismatch')
        _,_,req,_,adapter,claim,_=self.fixture(dc(),expression='12000/1000',value=12.0,unit='A')
        self.assert_fail(adapter.verify(req,claim),'claim_input_or_unit_mismatch')
        _,_,req,_,adapter,claim,_=self.fixture(raw=artifact('2+3',4.0),value=5.0)
        self.assert_fail(adapter.verify(req,claim),'artifact_summary_mismatch')
        _,_,req,_,adapter,claim,_=self.fixture(raw=artifact('3+2',5.0))
        self.assert_fail(adapter.verify(req,claim),'artifact_action_binding_mismatch')

    def test_opaque_and_invalid_payloads(self):
        for raw in (b'{"expression":"2+3","value":5,"value":5,"unit_label":"1","limitation":"x"}',
                    b'not-json',b'\xff',b'{"value":NaN}',b'['*2000+b']'*2000):
            with self.subTest(length=len(raw)):
                _,_,req,_,adapter,claim,_=self.fixture(raw=raw)
                self.assert_fail(adapter.verify(req,claim),'artifact_format_invalid')

    def test_invalid_claims_and_out_of_scope_expressions(self):
        _,_,req,a,adapter,claim,_=self.fixture()
        for bad in ({**claim,'a':True},{**claim,'denominator':0},{**claim,'kind':'ac_resistor'},
                    {**claim,'verification_records':[]},arith(1,0,1,'div')):
            self.assert_block(adapter.verify(req,bad),'unsupported_claim')
        self.assertEqual(a.reads,0)
        _,_,req,_,adapter,claim,_=self.fixture(expression='sqrt(25)',value=5.0)
        self.assert_block(adapter.verify(req,claim),'expression_out_of_scope')

    def test_forged_attestation_metadata_and_ai_opinion(self):
        f=self.fixture();_,_,req,a,_,claim,_=f
        def fake(eid,row):
            row['verification_records']=[{'method':'fixture','status':'PASS'}];return row
        self.assert_fail(self.altered(f,ev=fake).verify(req,claim),'contract_invalid')
        _,_,req,a,adapter,claim,_=self.fixture(evidence_kind='delegate')
        self.assert_block(adapter.verify(req,claim));self.assertEqual(a.reads,0)
        self.assert_fail(adapter.verify({'attestation_id':'fiction'},claim),'invalid_request')

    def test_dependency_missing_cycle_and_reuse(self):
        f=self.fixture();_,_,req,a,_,claim,_=f
        def missing(eid,row):
            if row:row['dependency_evidence_ids']=[OTHER]
            return row
        self.assert_block(self.altered(f,ev=missing).verify(req,claim),'evidence_reference_unavailable')
        def cycle(eid,row):
            if row:row['dependency_evidence_ids']=[EVIDENCE]
            return row
        self.assert_fail(self.altered(f,ev=cycle).verify(req,claim),'evidence_dependency_cycle')
        def reused(eid,row):
            if eid==EVIDENCE:
                row['observed_reuse_evidence_ids']=[OTHER];return row
            alt=a.reader.get_evidence(EVIDENCE,1);alt['evidence_id']=OTHER;return alt
        self.assert_block(self.altered(f,ev=reused).verify(req,claim),'dependent_evidence_not_eligible')
        self.assertEqual(a.reads,0)

    def test_origin_unknown_not_counted_and_external_origin_blocked(self):
        _,_,req,a,adapter,claim,_=self.fixture(origins=['nasa-power:hourly-point:re'])
        self.assert_block(adapter.verify(req,claim),'external_origin_not_qualified');self.assertEqual(a.reads,0)

    def test_revocation_after_content_read(self):
        _,_,req,a,adapter,claim,_=self.fixture()
        a.after_read=lambda:setattr(a,'revoke_stage','read_result')
        result=adapter.verify(req,claim)
        self.assert_block(result,'authority_revoked');self.assertEqual(result.access,Access.REVOKED)
        self.assertEqual(a.reads,1);self.assertIsNone(result.attestation);self.assertFalse(result.content_authorized)

    def test_revocation_at_issue_and_unavailable_evaluator(self):
        _,_,req,a,adapter,claim,_=self.fixture();a.revoke_stage='issue_attestation'
        self.assert_block(adapter.verify(req,claim),'authority_revoked')
        a.revoke_stage=None
        with mock.patch.object(policy,'POLICY_DIGEST','0'*64):
            self.assert_block(adapter.verify(req,claim),'evaluator_identity_unapproved')
        with mock.patch.object(policy,'reference_spec',side_effect=RuntimeError('sensitive fixture diagnostic')):
            result=adapter.verify(req,claim)
        self.assert_block(result,'trusted_service_unavailable');self.assertNotIn('sensitive',str(result))

    def test_restart_revision_and_stale_request(self):
        path,r,req,a,adapter,claim,seq=self.fixture()
        first=adapter.verify(req,claim);self.assertEqual(first.verdict,Verdict.PASS)
        with closing(sqlite3.connect(path)) as c,c:
            c.execute('BEGIN IMMEDIATE');journal.append_usage_revision(c,seq,2,{'requests':1})
        self.assert_block(adapter.verify(req,claim),'experience_revision_stale')
        r2=journal.ExperienceReader(path);req2=replace(req,experience_revision=2)
        a2=SyntheticAuthority(path,r2,a.raw,req2,claim)
        result=AuthorizedEvidenceAdapter(r2,source_id=r2.source_id,lease_id='fixture-lease',authority=a2).verify(req2,claim)
        self.assertEqual(result.verdict,Verdict.PASS,result)
        self.assertNotEqual(first.attestation.attestation_id,result.attestation.attestation_id)
        self.assertEqual(first.attestation.reference_digest,result.attestation.reference_digest)
        self.assertEqual(r2.get_experience(req.experience_id,1)['usage'],{})
        self.assertEqual(r2.get_experience(req.experience_id,2)['usage']['requests'],1)

    def test_revision_changed_during_verification(self):
        path,_,req,a,adapter,claim,seq=self.fixture()
        def revise():
            with closing(sqlite3.connect(path)) as c,c:
                c.execute('BEGIN IMMEDIATE');journal.append_usage_revision(c,seq,2,{'requests':1})
        a.after_read=revise
        self.assert_block(adapter.verify(req,claim),'experience_revision_stale')

    def test_same_proof_does_not_count_twice(self):
        _,_,req,_,adapter,claim,_=self.fixture()
        first=adapter.verify(req,claim).attestation;second=adapter.verify(req,claim).attestation
        self.assertEqual(first.attestation_id,second.attestation_id)
        self.assertEqual(first.semantic_origins,second.semantic_origins)

    def test_action_fingerprint_binds_omitted_unit(self):
        _,_,req,_,adapter,claim,_=self.fixture(dc(),expression='12000/1000',value=12.0,unit='A',
                                              raw=artifact('12000/1000',12.0,'mA'))
        self.assert_fail(adapter.verify(req,claim),'action_fingerprint_mismatch')

    def test_missing_producer_fields_or_observations_not_authority(self):
        f=self.fixture();_,_,req,a,_,claim,_=f
        def no_provider(eid,row):
            row['producer'].pop('provider');return row
        self.assert_block(self.altered(f,ev=no_provider).verify(req,claim),'unsupported_evidence_producer')
        def no_record(eid,row):
            row['verification_records']=[];return row
        self.assert_block(self.altered(f,ev=no_record).verify(req,claim),'producer_observations_incomplete')
        self.assertEqual(a.reads,0)

    def test_confirmed_cycle_precedes_missing_sibling(self):
        f=self.fixture();_,_,req,a,_,claim,_=f
        def both(eid,row):
            if row:row['dependency_evidence_ids']=['0'*32,EVIDENCE]
            return row
        self.assert_fail(self.altered(f,ev=both).verify(req,claim),'evidence_dependency_cycle')
        self.assertEqual(a.reads,0)

    def test_experience_epistemic_uncertainty_remains_blocked(self):
        f=self.fixture();_,_,req,a,_,claim,_=f
        bad=self.altered(f,exp=lambda exp:edit_exp(exp,epistemic_status='uncertain'))
        self.assert_block(bad.verify(req,claim),'experience_not_eligible');self.assertEqual(a.reads,0)

    def test_plain_boolean_does_not_authorize(self):
        _,_,req,a,adapter,claim,_=self.fixture()
        with mock.patch.object(a,'check',return_value=True):
            self.assert_block(adapter.verify(req,claim),'authority_denied')
        self.assertEqual(a.reads,0)

    def test_action_context_wrong_mission(self):
        f=self.fixture();_,_,req,_,_,claim,_=f
        def changed(exp):
            exp['context']['goal_reference']['mission_id']='4'*32
            return edit_exp(exp,context_digest=digest(exp['context']))
        self.assert_fail(self.altered(f,exp=changed).verify(req,claim),'action_context_binding_mismatch')

    def test_metadata_change_after_read(self):
        f=self.fixture();_,_,req,a,_,claim,_=f
        changed=False
        def switch():
            nonlocal changed
            changed=True
        a.after_read=switch
        def modify(eid,row):
            if changed:row['verification_records']=[]
            return row
        result=self.altered(f,ev=modify).verify(req,claim)
        self.assert_fail(result,'evidence_changed_during_verification')
        self.assertIsNone(result.attestation)

    def test_core_boundary_no_promotion_even_with_valid_attestation(self):
        path,r,req,_,adapter,claim,_=self.fixture(); source_hash=sha(path.read_bytes())
        store=LearningStore(self.root/'learning.sqlite')
        limits={'milliseconds':100000,'checks':10,'calls':0,'tokens':0,'cost_micros':0}
        budget.initialize(store,'fixture-budget',total=limits,execution_reserved={},learning=limits,deadline=time.time()+180)
        baseline={'id':'fixture-baseline','environment':'synthetic','commit':'bf6d3696','suite_id':'cle-i3-fixture',
            'suite_digest':'a'*64,'settings_digest':'b'*64,'model_versions':{},'instrument_versions':{},'budget':limits,
            'learning_mode':'OFF','metrics':{'correctness':None,'completeness':None,'evidence_quality':None,
            'by_domain':{},'tokens':0,'cost_micros':0,'duration_ms':0}}
        LearningEngine.record_baseline(store,baseline)
        off=LearningEngine(store,budget_id='fixture-budget')
        with mock.patch.object(r,'read_after',side_effect=AssertionError('OFF read')) as reader:
            self.assertEqual(off.ingest(r,duration_ms=2000),0);reader.assert_not_called()
        observe=LearningEngine(store,mode=Mode.OBSERVE,budget_id='fixture-budget')
        self.assertEqual(observe.ingest(r,duration_ms=2000),1)
        before=store.counts()
        result=adapter.verify(req,claim)
        self.assertEqual(result.verdict,Verdict.PASS,result);self.assertFalse(result.promotion_authorized)
        self.assertEqual(store.counts(),before)
        # The auxiliary record is deliberately not a legal wire/fixture row.
        with self.assertRaises(ContractError):validate_evidence(result.attestation.as_record())
        self.assertEqual(store.journal_experience(req.experience_id,1),r.get_experience(req.experience_id,1))
        self.assertEqual(store.journal_evidence(r.source_id,EVIDENCE,1),r.get_evidence(EVIDENCE,1))
        with store.read() as c:
            exp=json.loads(c.execute('SELECT body FROM experience').fetchone()[0]);e=json.loads(c.execute('SELECT body FROM evidence').fetchone()[0])
            self.assertEqual(exp['mission_status'],'UNKNOWN');self.assertEqual(exp['epistemic_status'],'UNVERIFIED')
            self.assertEqual(e['access_class'],'metadata_only');self.assertFalse(e['integrity_verified']);self.assertEqual(e['independence'],'UNKNOWN')
        shadow=LearningEngine(store,mode=Mode.SHADOW,budget_id='fixture-budget',baseline_id='fixture-baseline',isolated_experiment=True)
        self.assertEqual(shadow.detect(duration_ms=2000),0)
        self.assertEqual(store.counts()['lesson'],0)
        self.assertEqual(sha(path.read_bytes()),source_hash)


if __name__=='__main__':unittest.main()
