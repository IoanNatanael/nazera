"""Fresh original LOCAL, opt-in H only, actual sealed source facts."""
from contextlib import contextmanager
from dataclasses import replace
import hashlib, json, os, sys, threading, time, unittest, uuid
from unittest.mock import patch
from pathlib import Path
import export_guard as real_guard
from project_selected_archive_export import SyntheticSecrets
import project_selected_local_history as h
import project_mission_execution as execution
import security_state as host
import security_control as sc
import execution_authority as authority
import project_mission_handoff as hand
from test_selected_local_turn_execution import SelectedLocalTests as Original
from test_project_mission_local_turn import LocalClaimTests

class Origin(h.EnrollmentOwner):
    def __init__(self,a):self.a=a
    def approved_enrollment(self):return self.a
    def observe_enrollment(self):return replace(self.a)

class Reader(h.LocalHistoryOwner):
    def __init__(self,p):self.p=p;self.calls=0;self.hook=None
    def approved_history(self):return self.p
    def observe_history(self):
        self.calls+=1
        if self.hook:self.hook()
        return replace(self.p)

class HistoryTests(unittest.TestCase):
    REAL_LOCAL_MODULES=True
    snap=Original.snap
    wire=Original.wire
    response=Original.response
    get=Original.get
    ready_turn=Original.ready_turn
    run_turn=Original.run_turn
    def setUp(self):
        LocalClaimTests.setUp(self)
        # Exact original boundary, not the original permissive test stub.
        # Only the trusted known-secret source is independently bound.
        self.guard=SyntheticSecrets(('SYNTHETIC_KNOWN_SECRET','synthetic-stop-token','peer private'))
        self.stack.enter_context(patch.object(real_guard,'known_secrets',self.guard.known_secrets))
        sys.modules['export_guard']=real_guard
        self.stack.enter_context(patch.object(self.ae,'export_guard',real_guard))
        self.stack.enter_context(patch.object(self.app,'export_guard',real_guard))
        self.assertIs(real_guard.checked_bytes.__globals__,real_guard.__dict__)
        self.assertEqual(real_guard.known_secrets(),set(self.guard.values))
        with self.assertRaises(PermissionError):real_guard.checked_bytes(b'SYNTHETIC_KNOWN_SECRET')
        self.prod=self.stack.enter_context(patch.object(self.ae.tools,'execute',wraps=self.ae.tools.execute))
    def enrolled(self,**kw):
        self.ready_turn(**kw)
        self.e=h.EnrollmentApproval(self.ro,self.ra,self.guard,real_guard,uuid.uuid4().hex,
          min(self.ra.expires_ns,self.a.expires_ns,self.a.permit.expires_ns,self.o.a.expires_ns),os.getpid())
        self.origin=Origin(self.e)
        self.assertTrue(h.enroll(self.origin,self.e))
        self.assertFalse(h.enroll(self.origin,self.e))
        self.assertEqual(self.ro.calls,0);self.assertEqual(self.x.calls,0)
    def complete(self):
        self.enrolled()
        result=self.run_turn()
        self.assertEqual(result.status,'SYNTHETIC_LOCAL_TURN_VERIFIED')
        self.t=h.publication(self.e)
        self.assertIs(type(self.t),h.LocalTerminalPublication)
        self.assertEqual(self.prod.call_count,1);self.assertEqual(self.ro.calls,1);self.assertEqual(self.x.calls,1)
        self.assertNotIn(self.f.pin,execution._RUNS);self.assertNotIn(self.f.pin,execution._LOCAL_PENDING)
        self.assertIn(self.f.pin,execution._SPENT);self.assertIn(self.f.pin,execution._RUN_SPENT)
        self.permit=h.LocalHistoryPermit(self.t,self.a.permit,h.PURPOSE,uuid.uuid4().hex,min(self.e.expires_ns,self.a.permit.expires_ns),os.getpid())
        self.reader=Reader(self.permit);self.mid=self.a.claim.mission_id
        self.files=self.folder/'steps'/self.t.action
        self.before=self.snapshot()
        for path,size,sha in (('action.json',192,'114ed75dab37e83e738a6c1896ad0aaea26ed17ac784bce4693a7aa6f801c2d0'),('result.txt',154,'de46ac735ef58b7416d6722ea450091179ce6f6a48e8fd9f653003a39a38e430')):
            raw=(self.files/path).read_bytes()
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),(size,sha))
        self.assertEqual(json.loads((self.files/'result.txt').read_bytes())['value'],4.0)
    def snapshot(self):
        pair,rows,state=self.snap()
        def info(p):
            x=p.stat();return (x.st_dev,x.st_ino,x.st_uid,x.st_mode,x.st_size,x.st_mtime_ns,x.st_ctime_ns,p.read_bytes() if p.is_file() else None)
        files=tuple((str(p.relative_to(self.folder)),info(p)) for p in (self.folder,self.folder/'mission.md',self.folder/'steps',self.files,self.files/'action.json',self.files/'result.txt'))
        return pair,rows,state,info(self.f.path),info(self.f.marker),files
    def read(self,owner=None,permit=None,scope=None):
        return h.read_history(self.reader if owner is None else owner,self.permit if permit is None else permit,*(scope or (self.p,self.c,self.mid,self.rev)))
    def spent(self):
        self.assertIsNone(self.read())
        self.assertEqual(self.prod.call_count,1);self.assertEqual(self.ro.calls,1)
        self.assertNotIn(self.f.pin,h._ACTIVE)
    def test_h01_actual_history(self):
        self.complete()
        # Real protected transactions and result lookup; no producer or writer.
        with patch.object(host,'read_transaction',wraps=host.read_transaction) as reads, patch.object(sc.SecurityControl,'result_receipt',autospec=True,side_effect=sc.SecurityControl.result_receipt) as receipts:
            proof=self.read()
        self.assertIs(type(proof),h.SourceFacts)
        self.assertEqual((proof.expression,proof.numerator,proof.denominator,proof.operational_authority),('2+2',4,1,False))
        self.assertEqual((proof.execution_id,proof.action_id,proof.record_sha256),(self.t.eid,self.t.action,self.t.record))
        self.assertEqual(reads.call_count,2);self.assertEqual(receipts.call_count,4)
        self.assertEqual(self.snapshot(),self.before)
        self.spent()
        print('ACTUAL H 2 protected reads, 4 receipt lookups, 192/154 exact bytes; full DB/anchor/peer/draft/mission/file parity, 7 events, one producer, original grant revoked')
    def test_h02_wrong_scope_before_io(self):
        self.complete()
        with patch.object(self.o,'observe_read',side_effect=AssertionError('owner called')) as owner, patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql, patch.object(hand,'_workspace',side_effect=AssertionError('root')) as root:
            for scope in ((self.q,self.d,self.mid,self.rev),(self.p,self.d,self.mid,self.rev),(self.p,self.c,'a'*32,self.rev),(self.p,self.c,self.mid,self.rev+1)):
                self.assertIsNone(self.read(scope=scope))
            for p in (replace(self.permit,purpose='PUMP'),replace(self.permit,terminal=replace(self.t)),replace(self.permit,original=replace(self.a.permit))):
                self.assertIsNone(self.read(Reader(p),p))
            self.assertIsNone(self.read(self.x))
            owner.assert_not_called();sql.assert_not_called();root.assert_not_called()
        self.assertEqual(self.reader.calls,0);self.assertIsNotNone(self.read())
        self.assertEqual(self.snapshot(),self.before)
    def test_h03_no_adoption_unenrolled(self):
        self.ready_turn();r=self.run_turn();self.assertEqual(r.status,'SYNTHETIC_LOCAL_TURN_VERIFIED')
        self.assertNotIn(self.f.pin,h._SLOTS)
        e=h.EnrollmentApproval(self.ro,self.ra,self.guard,real_guard,uuid.uuid4().hex,self.ra.expires_ns,os.getpid())
        self.assertFalse(h.enroll(Origin(e),e));self.assertIsNone(h.publication(e))
        self.assertEqual(self.prod.call_count,1)
    def test_h03_failed_closure(self):
        self.enrolled(context=1)
        self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        self.assertIsNone(h.publication(self.e));self.assertEqual(self.prod.call_count,0)
        self.assertTrue(h._SLOTS[self.f.pin].bad)
    def test_h03_stop_before_run(self):
        self.enrolled()
        authority.request_emergency_stop()
        self.assertNotEqual(self.run_turn().status,'SYNTHETIC_LOCAL_TURN_VERIFIED')
        self.assertIsNone(h.publication(self.e));self.assertEqual(self.prod.call_count,0)
    def test_h04_forged_receipt(self):
        self.complete()
        original=sc.SecurityControl.result_receipt
        def wrong(control,*args):
            r=original(control,*args);return {**r,'record_sha256':'0'*64}
        with patch.object(sc.SecurityControl,'result_receipt',wrong):self.assertIsNone(self.read())
        self.assertTrue(h._SLOTS[self.f.pin].bad);self.spent()
        self.assertEqual(self.snapshot(),self.before)
    def test_h05_marker_loss_sticky(self):
        self.complete();delattr(self.server,execution._ATTR)
        self.assertIsNone(self.read());setattr(self.server,execution._ATTR,self.eb)
        self.assertIsNone(h.publication(self.e));self.spent()
    def test_h05_mixed_marker(self):
        self.complete();self.server._project_file_tree_fixture=object()
        self.assertIsNone(self.read());del self.server._project_file_tree_fixture
        self.spent()
    def test_h05_reentry_and_race(self):
        self.complete();attempt=[]
        def reenter():
            if not attempt:
                attempt.append(self.read())
                t=threading.Thread(target=lambda:attempt.append(self.read()))
                t.start();t.join(2);self.assertFalse(t.is_alive())
        self.reader.hook=reenter
        self.assertIsNotNone(self.read());self.assertEqual(attempt,[None,None]);self.spent()
        self.assertEqual(self.snapshot(),self.before)
    def test_h05_owner_loss(self):
        self.complete()
        with patch.object(self.reader,'observe_history',return_value=self.permit):
            self.assertIsNone(self.read())
        self.spent();self.assertEqual(self.snapshot(),self.before)
    def test_h06_same_bytes_new_inode(self):
        self.complete();p=self.files/'action.json';raw=p.read_bytes()
        new=self.files/'replacement';new.write_bytes(raw);os.replace(new,p)
        self.assertIsNone(self.read());self.spent()
    def test_h06_extra_inventory(self):
        self.complete();(self.files/'extra').write_bytes(b'x')
        self.assertIsNone(self.read());self.spent()
    def test_h06_late_tamper(self):
        self.complete()
        # Actual checked_bytes executes. Induce drift in independent owner
        # observation after first full read, not by replacing the guard.
        original=h._verified
        def late(op):
            result=original(op)
            (self.files/'result.txt').write_bytes(b'tamper')
            return result
        with patch.object(h,'_verified',late):self.assertIsNone(self.read())
        self.spent()
    def test_h06_checked_exit_loss(self):
        self.complete();original=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with original(*a,**kw) as db:yield db
            raise OSError('synthetic checked exit loss')
        with patch.object(host,'read_transaction',lost):self.assertIsNone(self.read())
        self.spent();self.assertEqual(self.snapshot(),self.before)
    def test_h06_guard_binding_loss(self):
        self.complete()
        with patch.object(real_guard,'known_secrets',SyntheticSecrets(('SYNTHETIC_KNOWN_SECRET',)).known_secrets):
            self.assertIsNone(self.read())
        self.spent();self.assertEqual(self.snapshot(),self.before)
    def test_h07_stop_first(self):
        self.complete();authority.request_emergency_stop()
        with patch.object(host,'read_transaction',side_effect=AssertionError('SQL')) as sql:
            self.assertIsNone(self.read());sql.assert_not_called()
        self.spent()
    def test_h07_stop_late(self):
        self.complete()
        old=h._verified
        def late(op):
            ret=old(op);authority.request_emergency_stop();return ret
        with patch.object(h,'_verified',late):self.assertIsNone(self.read())
        self.spent()
    def test_h03_loss_after_original_closed_reader(self):
        self.enrolled()
        original=execution._reader
        @contextmanager
        def lost(run):
            with original(run) as db:yield db
            if run.phase=='closed':raise OSError('synthetic final checked reader exit loss')
        with patch.object(execution,'_reader',lost):
            self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        self.assertIsNone(h.publication(self.e))
        self.assertNotIn(self.f.pin,execution._RUNS)
        self.assertNotIn(self.f.pin,execution._LOCAL_PENDING)
        self.assertIn(self.f.pin,execution._SPENT)
        self.assertIn(self.f.pin,execution._RUN_SPENT)
        self.assertEqual(self.prod.call_count,1)
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(1,)])
            self.assertEqual(db.execute('SELECT count(*) FROM execution_activity').fetchone(),(0,))
    def test_h06_parent_replacement(self):
        self.complete()
        parent=self.folder.parent;old=parent.with_name('old-autonomous')
        parent.rename(old);parent.mkdir(mode=0o700)
        (old/self.mid).rename(self.folder)
        self.assertIsNone(self.read());self.spent()
    def test_h07_stop_after_second_checked_exit(self):
        self.complete();original=h._verified;n=[0]
        def late(op):
            result=original(op);n[0]+=1
            if n[0]==2:authority.request_emergency_stop()
            return result
        with patch.object(h,'_verified',late):self.assertIsNone(self.read())
        self.assertEqual(n,[2]);self.spent()
    def test_h05_origin_reentry_before_old_owner(self):
        self.enrolled();seen=[]
        def reenter():
            with patch.object(self.ro,'approved_run',side_effect=AssertionError('old owner invoked by nested run')) as old:
                seen.append(execution.run_local_turn(self.ro,self.ra))
                old.assert_not_called()
            return replace(self.e)
        with patch.object(self.origin,'observe_enrollment',side_effect=reenter):
            self.assertEqual(self.run_turn().status,'SYNTHETIC_LOCAL_TURN_VERIFIED')
        self.assertEqual(seen,[execution.HOLD]);self.assertEqual(self.ro.calls,1)
        self.assertEqual(self.prod.call_count,1);self.assertIsNotNone(h.publication(self.e))
    def test_h05_origin_missing_marker_sticky(self):
        self.enrolled();delattr(self.server,execution._ATTR)
        with patch.object(self.ro,'approved_run',side_effect=AssertionError('old owner')) as old:
            self.assertEqual(self.run_turn(),execution.HOLD);old.assert_not_called()
        setattr(self.server,execution._ATTR,self.eb)
        self.assertEqual(self.run_turn(),execution.HOLD);self.assertIsNone(h.publication(self.e))
        self.assertEqual(self.ro.calls,0);self.assertEqual(self.x.calls,0);self.assertEqual(self.prod.call_count,0)
    def test_h05_root_callback_reentry_denied(self):
        self.complete();original=self.store._scope;seen=[]
        def inspect(*args,**kw):
            op=h._ACTIVE.get(self.f.pin)
            if op is not None:
                with self.assertRaises(hand.ScopeError):execution._run_root(op,self.mid)
                seen.append(True)
            return original(*args,**kw)
        with patch.object(self.store,'_scope',side_effect=inspect):
            self.assertIsNotNone(self.read())
        self.assertTrue(seen);self.assertEqual(self.snapshot(),self.before)
    def test_h04_actual_unrevoked_slot_no_history(self):
        self.enrolled();old=self.ae.finish_action
        def tamper(mid,aid,**kw):
            (self.folder/'steps'/aid/'result.txt').write_text('tampered')
            return old(mid,aid,**kw)
        with patch.object(self.ae,'finish_action',tamper):
            self.assertEqual(self.run_turn(),execution.UNCERTAIN)
        self.assertIsNone(h.publication(self.e))
        with host.read_transaction(self.f.path,fixture=self.f.pin) as db:
            self.assertEqual(db.execute('SELECT revoked FROM grants').fetchall(),[(0,)])
            self.assertEqual(db.execute('SELECT count(*) FROM execution_activity').fetchone(),(1,))
        self.assertEqual(self.prod.call_count,1)
