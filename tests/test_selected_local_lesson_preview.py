"""Actual fresh selected LOCAL + H/V; no learning admission."""
from contextlib import contextmanager, ExitStack
from dataclasses import replace
import hashlib
import base64
import json
import os
import sys
import threading
import time
import unittest
import uuid
from unittest.mock import patch
from tools.operator_rehearsal import preview_selected_lesson as v
from test_selected_local_history import HistoryTests, Reader, real_guard
import project_selected_local_history as h
import project_mission_execution as execution
import security_state as host
import security_control as sc
import execution_authority as authority
import project_mission_handoff as hand

TRUE=b'{"a":2,"b":2,"denominator":1,"kind":"exact_arithmetic","numerator":4,"op":"add"}'
FALSE=b'{"a":2,"b":2,"denominator":1,"kind":"exact_arithmetic","numerator":5,"op":"add"}'
ACTION=b'{"args": {"expression": "2+2"}, "evidence": [], "fingerprint": "bc082a05777c7fb240c3283c35a22ab7ecb4fd0cd8b40f67fc3cbc16691f14f0", "kind": "calculate", "omitted_args": ["unit"], "route": null}'
RESULT=b'{"expression": "2+2", "value": 4.0, "unit_label": "1", "limitation": "Numeric inputs and unit label supplied by agent; dimensional validity not checked."}'
CANDIDATE=b'{"admission":"NOT_AUTHORIZED","applicability":{"assumptions":{"arithmetic":"exact_rational"},"coverage":"exact_proposition","exclusions":[],"fixed":{},"limits":["ground_proposition_only"],"unknown":[],"validated_points":[],"varied":[]},"claim":{"a":2,"b":2,"denominator":1,"kind":"exact_arithmetic","numerator":4,"op":"add"},"domain":"mathematics","learning_mode":"OFF","memory_type":"semantic","operational_authority":false,"policy_identity":["exact_rational_reference","1.1.0","18f7d9c70ff3fdf22f4f380f838f3e148669dcd22baaaf4ce9801e0793995697","0.13.0-core.2"],"promotion":"NOT_AUTHORIZED","provenance":"SELECTED_SYNTHETIC_SOURCE_VERIFIED","reference":"TRUE_EXACT_REFERENCE","source_kind":"LOCAL_TURN_RECIPE_V1","status":"SYNTHETIC_SELECTED_LESSON_CANDIDATE_PREVIEW","use":"NOT_AUTHORIZED"}'
HOLD=b'{"admission":"NOT_AUTHORIZED","learning_mode":"OFF","operational_authority":false,"promotion":"NOT_AUTHORIZED","status":"HOLD","use":"NOT_AUTHORIZED"}'
def sha(raw):return hashlib.sha256(raw).hexdigest()

class Owner(v.PreviewOwner):
    def __init__(self,a):self.a=a;self.calls=0;self.hook=None
    def approved_preview(self):return self.a
    def observe_preview(self):
        self.calls+=1
        if self.hook:self.hook()
        return replace(self.a)

class PureTests(unittest.TestCase):
    def test_v02_fixed_pins_and_pure_reference(self):
        self.assertNotIn('learning_core',sys.modules)
        self.assertEqual((len(TRUE),sha(TRUE)),(80,'ceade1eb0feed621a9ea3eb0340f44ea372c9da3ddaea7e7c672f51ca243c9eb'))
        self.assertEqual((len(FALSE),sha(FALSE)),(80,'11e2386f05692a16efa059224b4c6445fac10f313c62dd2903f1c751b90d7bbc'))
        self.assertEqual((len(HOLD),sha(HOLD),v.HOLD),(150,'9e938ba245002258ceccf00eba1b6b308eaed1c7f56cdeb43d98c23b7c1d0fa4',HOLD))
        self.assertEqual((len(CANDIDATE),sha(CANDIDATE)),(792,'2f8be1641890fd4d457a61fe09d1b27007548a477a36b6aafda30030e2eb61b6'))
        from learning_core import policy,contract
        v._policy_pin(policy,contract)
        good=json.loads(TRUE);bad=json.loads(FALSE)
        self.assertIs(policy.reference_spec(good)[3](good),True)
        self.assertIs(policy.evaluate_arithmetic(bad),False)
        for claim in ({**good,'a':True},{**good,'a':2.0},{**good,'denominator':0},{**good,'x':0},{**good,'op':'other'}, {'kind':'ideal_dc_resistor'},None):
            self.assertIs(policy.evaluate_arithmetic(claim),None)
        for raw in (FALSE,TRUE+b' ',TRUE.replace(b'"a":2',b'"a":2.0'),TRUE.replace(b'"a":2',b'"a":true'),TRUE.replace(b'"a":2',b'"a":2,"a":2'),b'\xff',b'x'*2049,TRUE.replace(b'"a":2',b'"a":3'),TRUE.replace(b'"denominator":1',b'"denominator":0')):
            with self.assertRaises((ValueError,UnicodeError)):v._claim(raw)
            self.assertEqual(v.preview(None,None,raw),HOLD)
        self.assertEqual(v.preview(None,None,TRUE),HOLD)
    def test_v03_literal_lexemes(self):
        self.assertEqual(v._artifacts(ACTION,RESULT),(4,1))
        for raw in (RESULT.replace(b'4.0',b'4'),RESULT.replace(b'4.0',b'4e0'),RESULT.replace(b'4.0',b'4.000'),RESULT.replace(b'4.0',b'true'),RESULT.replace(b'4.0',b'"4.0"'),RESULT.replace(b'4.0',b'NaN'),RESULT.replace(b'"value": 4.0',b'"value": 4.0,"value": 4.0'),RESULT+b' ',b'\xff'):
            with self.assertRaises((ValueError,UnicodeError)):v._artifacts(ACTION,raw)
        for raw in (ACTION.replace(b'"unit"',b'"other"'),ACTION.replace(b'"evidence": []',b'"evidence": [1]'),ACTION.replace(b'bc082a',b'000000')):
            with self.assertRaises(ValueError):v._artifacts(raw,RESULT)
        self.assertNotIn('learning_core',sys.modules)
    def test_v03_detached_import_boundary(self):
        self.assertNotIn('learning_core',sys.modules)
        self.assertNotIn('learning_host',sys.modules)
        self.assertFalse(v._SPENT);self.assertFalse(v._ACTIVE)
        self.assertFalse(h._ACTIVE)
        self.assertEqual(v.preview(None,None,TRUE),HOLD)
        self.assertNotIn('learning_core',sys.modules)

    def test_v03_default_entry_denies(self):
        import io
        import runpy
        from contextlib import redirect_stdout
        buffer=io.BytesIO()
        out=io.TextIOWrapper(buffer,encoding='utf-8')
        with redirect_stdout(out),self.assertRaises(SystemExit) as denied:
            runpy.run_path(v.__file__,run_name='__main__')
        out.flush()
        self.assertEqual(denied.exception.code,3)
        self.assertEqual(buffer.getvalue(),HOLD)
        self.assertNotIn('learning_core',sys.modules)

class PreviewTests(HistoryTests):
    def preparation(self):
        self.complete()
        self.pa=v.PreviewApproval(self.reader,self.permit,self.p,self.c,self.mid,self.rev,
            sha(TRUE),'18f7d9c70ff3fdf22f4f380f838f3e148669dcd22baaaf4ce9801e0793995697',
            sha(CANDIDATE),uuid.uuid4().hex,self.permit.expires_ns,os.getpid())
        self.vo=Owner(self.pa)
    def preview(self,owner=None,approval=None,claim=TRUE):
        return v.preview(self.vo if owner is None else owner,self.pa if approval is None else approval,claim)
    def done(self):
        self.assertEqual(self.preview(),HOLD)
        self.assertIsNone(self.read())
        self.assertIn(self.f.pin,v._SPENT)
        self.assertNotIn(self.f.pin,v._ACTIVE);self.assertNotIn(self.f.pin,h._ACTIVE)
        self.assertEqual(self.prod.call_count,1)
    def test_v01_actual(self):
        import learning_host
        status=learning_host.status()
        self.assertEqual(status['mode'],'OFF');self.assertNotIn('learning_core',sys.modules)
        self.preparation()
        with patch.object(host,'read_transaction',wraps=host.read_transaction) as reads, patch.object(sc.SecurityControl,'result_receipt',autospec=True,side_effect=sc.SecurityControl.result_receipt) as receipts:
            got=self.preview()
        self.assertEqual(got,CANDIDATE)
        self.assertEqual((reads.call_count,receipts.call_count),(2,4))
        self.assertEqual(self.snapshot(),self.before);self.assertEqual(learning_host.status(),status)
        self.assertEqual(self.prod.call_count,1);self.assertEqual((self.ro.calls,self.x.calls),(1,1))
        self.assertTrue(h._SLOTS[self.f.pin].spent)
        self.done()
        print('ACTUAL V 792 bytes sha',sha(got),'2 protected H reads / 4 receipt lookups / 1 producer / parity',flush=True)
    def test_v02_wrong_claim_scope_before_h(self):
        self.preparation()
        with patch.object(h,'_read_history',side_effect=AssertionError('H started')) as read, patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql:
            for raw in (FALSE,b'',TRUE+b' ',TRUE.replace(b'2,',b'2.0,',1),CANDIDATE):
                self.assertEqual(self.preview(claim=raw),HOLD)
            for a in (replace(self.pa,project=self.q),replace(self.pa,conversation=self.d),
                     replace(self.pa,revision=True),replace(self.pa,mission='a'*32),
                     replace(self.pa,policy_sha256='0'*64),replace(self.pa,candidate_sha256='0'*64),
                     replace(self.pa,claim_sha256=sha(FALSE)),replace(self.pa,preview_id=self.permit.read_id),
                     replace(self.pa,history=replace(self.permit,terminal=replace(self.t))),
                     replace(self.pa,history=replace(self.permit,original=replace(self.a.permit))),
                     replace(self.pa,expires_ns=time.monotonic_ns()-1),replace(self.pa,pid=0)):
                self.assertEqual(self.preview(Owner(a),a),HOLD)
            read.assert_not_called();sql.assert_not_called()
        self.assertEqual((self.vo.calls,self.reader.calls),(0,0));self.assertNotIn(self.f.pin,v._SPENT)
        self.assertEqual(self.preview(),CANDIDATE);self.done()
    def test_v03_wrong_owner_observation(self):
        self.preparation()
        with patch.object(self.vo,'observe_preview',return_value=self.pa),patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql:
            self.assertEqual(self.preview(),HOLD);sql.assert_not_called()
        self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_reentry(self):
        self.preparation();seen=[]
        def reenter():
            if not seen:
                seen.append(self.preview())
                seen.append(self.read())
                t=threading.Thread(target=lambda:seen.append(self.preview()))
                t.start();t.join(2);self.assertFalse(t.is_alive())
                # A forged projection cannot borrow the real active H.
                at=v._ACTIVE[self.f.pin]
                with self.assertRaises(ValueError):v._project(at,h._LessonEvidence(ACTION,RESULT))
        self.vo.hook=reenter
        self.assertEqual(self.preview(),CANDIDATE);self.assertEqual(seen,[HOLD,None,HOLD])
        self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_marker_late(self):
        self.preparation()
        def hook():
            if self.vo.calls==3:delattr(self.server,execution._ATTR)
        self.vo.hook=hook;self.assertEqual(self.preview(),HOLD)
        setattr(self.server,execution._ATTR,self.eb)
        self.done();self.assertTrue(h._SLOTS[self.f.pin].bad)
    def test_v03_stop_after_last_observation(self):
        self.preparation()
        def hook():
            if self.vo.calls==4:authority.request_emergency_stop()
        self.vo.hook=hook
        with patch.object(host,'read_transaction',wraps=host.read_transaction) as reads:
            self.assertEqual(self.preview(),HOLD)
        self.assertEqual(reads.call_count,2);self.done()
    def test_v03_inode_after_last_observation(self):
        self.preparation()
        def hook():
            if self.vo.calls==4:
                path=self.files/'action.json';new=self.files/'replacement'
                new.write_bytes(path.read_bytes());os.replace(new,path)
        self.vo.hook=hook
        self.assertEqual(self.preview(),HOLD);self.done()
    def test_v03_late_owner_loss(self):
        self.preparation()
        def hook():
            if self.vo.calls==4:self.vo.a=replace(self.pa,expires_ns=time.monotonic_ns()-1)
        self.vo.hook=hook
        self.assertEqual(self.preview(),HOLD);self.done()
    def test_v03_replaced_approval_after_final_observation(self):
        self.preparation()
        def observe():
            self.vo.calls+=1
            seen=replace(self.pa)
            if self.vo.calls==4:self.vo.a=replace(self.pa)
            return seen
        with patch.object(self.vo,'observe_preview',side_effect=observe):
            self.assertEqual(self.preview(),HOLD)
        self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_last_history_callback_drifts_preview_owner(self):
        self.preparation();old=h._verified;n=[0]
        def checked(op):
            result=old(op);n[0]+=1
            if n[0]==2:self.reader.hook=lambda:setattr(self.vo,'a',replace(self.pa))
            return result
        with patch.object(h,'_verified',side_effect=checked):
            self.assertEqual(self.preview(),HOLD)
        self.assertEqual(n,[2]);self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_stop_before_owner(self):
        self.preparation();authority.request_emergency_stop()
        with patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql:
            self.assertEqual(self.preview(),HOLD);sql.assert_not_called()
        self.assertEqual((self.vo.calls,self.reader.calls),(0,0));self.done()
    def test_v03_anchor_drift_after_final_observation(self):
        self.preparation()
        def hook():
            if self.vo.calls==4:self.f.marker.write_bytes(b'changed synthetic anchor')
        self.vo.hook=hook
        self.assertEqual(self.preview(),HOLD);self.done()
    def test_v03_foreign_history_approval(self):
        self.preparation()
        a=replace(self.pa,history=replace(self.permit))
        with patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql:
            self.assertEqual(self.preview(Owner(a),a),HOLD);sql.assert_not_called()
        self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_checked_exit_loss(self):
        self.preparation();original=host.read_transaction;n=[0]
        @contextmanager
        def lost(*a,**kw):
            with original(*a,**kw) as db:yield db
            n[0]+=1
            if n[0]==2:raise OSError('synthetic checked exit loss')
        with patch.object(host,'read_transaction',lost):self.assertEqual(self.preview(),HOLD)
        self.assertEqual(n,[2]);self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_source_pin_mismatch_before_core_import(self):
        self.preparation()
        self.assertNotIn('learning_core',sys.modules)
        pins=tuple((name,'0'*64 if name=='policy' else expected) for name,expected in v._SOURCE_PINS)
        with patch.object(v,'_SOURCE_PINS',pins):
            self.assertEqual(self.preview(),HOLD)
        self.assertNotIn('learning_core',sys.modules)
        self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_policy_pin_loss(self):
        self.preparation()
        from learning_core import policy
        with patch.object(policy,'POLICY',('wrong',)):
            self.assertEqual(self.preview(),HOLD)
        self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_guard_late_loss(self):
        self.preparation()
        from project_selected_archive_export import SyntheticSecrets
        other=SyntheticSecrets(('SYNTHETIC_KNOWN_SECRET',))
        def hook():
            if self.vo.calls==3:real_guard.known_secrets=other.known_secrets
        self.vo.hook=hook
        original=real_guard.known_secrets
        try:self.assertEqual(self.preview(),HOLD)
        finally:real_guard.known_secrets=original
        self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_candidate_dummy_secret(self):
        # Distinct actual enrollment approves an independent exact synthetic
        # secret which matches only the eventual candidate, not source bytes.
        from project_selected_archive_export import SyntheticSecrets
        self.guard=SyntheticSecrets((*self.guard.values,'TRUE_EXACT_REFERENCE'))
        self.stack.enter_context(patch.object(real_guard,'known_secrets',self.guard.known_secrets))
        self.preparation()
        self.assertEqual(self.preview(),HOLD)
        self.done();self.assertEqual(self.snapshot(),self.before)
    def test_v03_unenrolled_or_uncertain_no_adoption(self):
        self.enrolled(context=1)
        self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        self.assertIsNone(h.publication(self.e))
        self.assertEqual(v.preview(None,None,TRUE),HOLD)
        self.assertEqual(self.prod.call_count,0)
    def test_v04_off_and_legacy_denial(self):
        import learning_host as lh
        import learning_authority_port as lap
        from learning_core import LearningStore,LearningEngine,ExperienceReader,budget
        status=lh.status();self.assertEqual(status['mode'],'OFF')
        self.preparation()
        for sentinel in (b'SYNTHETIC_KNOWN_SECRET',base64.b64encode(b'SYNTHETIC_KNOWN_SECRET'),
                         'SYNTHETIC_KNOWN_SECRET'.encode('utf-16-le')):
            with self.assertRaises(PermissionError):real_guard.checked_bytes(sentinel)
        with ExitStack() as stack:
            traps=[]
            for obj,names in ((LearningStore,('__init__',)),(LearningEngine,('__init__','ingest','validate','retrieve')),
                   (ExperienceReader,('__init__',)),(lh,('_runtime','observe','shadow')),(budget,('initialize','reserve'))):
                for name in names:traps.append(stack.enter_context(patch.object(obj,name,side_effect=AssertionError('learning operation'))))
            self.assertEqual(self.preview(),CANDIDATE)
            for trap in traps:trap.assert_not_called()
        # Separate original checked diagnostic transaction, after V has
        # released. No admission attempt; an exact old revoked grant denial.
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE name LIKE 'cle_%'").fetchall(),[])
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT count(*) FROM execution_activity').fetchone(),(0,))
            exp={'mission_id':self.mid,'action_id':self.t.action,'output_evidence_id':self.t.action,
                 'action_kind':'calculate','operational_status':'succeeded'}
            with self.assertRaisesRegex(sc.SecurityDenied,'cle_source_grant_revoked_or_missing'):
                lap.terminal_material(db,exp,self.f.pin._handoff_source,self.mid,self.t.action)
        self.assertFalse((self.f.path.parent/'learning').exists())
        self.assertFalse((self.f.path.parent.parent/'learning').exists())
        self.assertEqual(lh.status(),status);self.assertEqual(self.snapshot(),self.before);self.done()
        print('ACTUAL OFF before/after; original grant revoked, legacy terminal_material denied, no CLE tables or learning directory',flush=True)
