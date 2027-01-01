"""NZ762 pure registry binder tests and actual non-Windows refusal only."""
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch
from types import ModuleType

import execution_authority as authority
import profile_guard as guard
import storage_paths as storage
import project_session_native_owner_v2 as native


class _SyntheticLifecycle(native.ReviewedHostLifecycle):
    """Inert state for tests; never a production lifecycle or native proof."""
    def __init__(self, epoch):
        super().__init__();self.epoch=epoch;self.calls=0
    def observe_epoch(self):
        self.calls+=1
        return self.epoch


@unittest.skipUnless(os.name=="posix", "pure POSIX state binder only; never run Win32 on synthetic handles")
class NativeOwnerStateTests(unittest.TestCase):
    def setUp(self):
        # Inert, nonexistent lexical names and registry integers only. No
        # profile dirs, actual lock acquisition, native API or file reads.
        self.paths=storage.StoragePaths(Path('/synthetic-not-accessed/profile'),Path('/synthetic-not-accessed/profile/workspace'))
        self.stop=threading.Event();self.closing=threading.Event()
        self.epoch=native.SelectedHostEpoch(self.paths,os.getpid(),'a'*32,self.stop,self.closing)
        self.keys=tuple(os.path.normcase(str(p)) for p in (self.paths.profile,self.paths.workspace))
        self.registry=dict(zip(self.keys,(101,202)))
        self.enterContext(patch.object(storage,'_session_paths',self.paths))
        self.enterContext(patch.object(guard,'_PID',os.getpid()))
        self.enterContext(patch.object(guard,'_HANDLES',self.registry))
        self.enterContext(patch.object(authority,'_STOP',self.stop))
        self.enterContext(patch.object(storage,'session_paths',side_effect=AssertionError('resolver forbidden')))
        self.enterContext(patch.object(guard,'acquire',side_effect=AssertionError('acquire forbidden')))

    def capture(self,binder,epoch=None):
        with storage.LOCK,guard._LOCK:
            return binder.capture_locked(self.epoch if epoch is None else epoch,storage,guard,authority)

    def deny(self,binder,reason,epoch=None):
        with self.assertRaisesRegex(native._Refusal,'^'+reason+'$'):
            self.capture(binder,epoch)

    def assert_hold(self,status):
        self.assertFalse(status.operational_authority);self.assertFalse(status.native_start_authorized)
        self.assertFalse(status.memory_enabled);self.assertFalse(status.file_identity_measured)
        self.assertFalse(status.stop_marker_ledger_measured);self.assertFalse(status.metadata_measured)
        self.assertFalse(status.windows_mutex_observed);self.assertTrue(status.read_only)

    def test_disabled_and_actual_posix_refusal_never_call_lifecycle(self):
        lifecycle=_SyntheticLifecycle(self.epoch)
        off=native.NativeOwnerObserver(lifecycle);r=off.observe()
        self.assertEqual(r.status,'OFF');self.assert_hold(r);self.assertEqual(lifecycle.calls,0)
        missing=native.NativeOwnerObserver(enabled=True)
        self.assertEqual(missing.observe().status,'HOLD_INDEPENDENT_HOST_LIFECYCLE_REQUIRED')
        self.assertEqual(missing.observe().status,'HOLD_NATIVE_OWNER_POISONED')
        observer=native.NativeOwnerObserver(lifecycle,enabled=True)
        self.assertFalse(native._windows());r=observer.observe();self.assert_hold(r)
        self.assertEqual(r.status,'HOLD_NATIVE_WINDOWS_REQUIRED')
        self.assertEqual(observer.observe().status,'HOLD_NATIVE_OWNER_POISONED')
        self.assertEqual(lifecycle.calls,0);self.assertFalse(lifecycle._native_attempted)
        with self.assertRaisesRegex(native._Refusal,'^HOLD_NATIVE_WINDOWS_REQUIRED$'):
            native._observe_existing_windows_objects(native._EpochBinder(),self.epoch)

    def test_lifecycle_one_attempt_base_claim_cannot_be_repeated(self):
        lifecycle=_SyntheticLifecycle(self.epoch)
        self.assertTrue(native.ReviewedHostLifecycle._claim_native_observer(lifecycle))
        self.assertFalse(native.ReviewedHostLifecycle._claim_native_observer(lifecycle))

    def test_process_generation_cannot_be_reclaimed_by_different_epoch_object(self):
        claims=native._EpochClaims()
        claims.claim(self.epoch)
        with self.assertRaisesRegex(native._Refusal,'^HOLD_HOST_GENERATION_ALREADY_ATTEMPTED$'):
            claims.claim(replace(self.epoch))
        claims.claim(replace(self.epoch,generation='b'*32))
        with self.assertRaisesRegex(native._Refusal,'^HOLD_HOST_EPOCH_INVALID$'):
            claims.claim(replace(self.epoch,pid=os.getpid()+1,generation='c'*32))

    def test_overlapping_state_admission_poisoned_outer_before_linearized_result(self):
        # Pure finalization state, not a fake native comparator. The inert
        # candidate flag is deliberately true, but must never become public
        # positive evidence after overlapping admission.
        state=native._ObservationState();entered=threading.Event();resume=threading.Event();results=[]
        def outer():
            self.assertIsNone(state.begin());entered.set()
            if resume.wait(2):
                results.append(state.finish('HOLD_NATIVE_MUTEX_OBSERVED_FILE_METADATA_UNAVAILABLE',True))
        thread=threading.Thread(target=outer);thread.start()
        try:
            self.assertTrue(entered.wait(2))
            r=state.begin();self.assertEqual(r.status,'HOLD_NATIVE_OWNER_BUSY_POISONED');self.assert_hold(r)
        finally:
            resume.set();thread.join(2)
        self.assertFalse(thread.is_alive());self.assertEqual(len(results),1)
        self.assertEqual(results[0].status,'HOLD_NATIVE_OWNER_POISONED');self.assert_hold(results[0])
        self.assertEqual(state.begin().status,'HOLD_NATIVE_OWNER_POISONED')

    def test_finalization_stop_priority_suppresses_inert_candidate(self):
        state=native._ObservationState();self.assertIsNone(state.begin())
        self.stop.set()
        r=state.finish('HOLD_NATIVE_MUTEX_OBSERVED_FILE_METADATA_UNAVAILABLE',True,self.epoch)
        self.assertEqual(r.status,'HOLD_STOP_OR_CLOSING');self.assert_hold(r)
        self.assertEqual(state.begin().status,'HOLD_NATIVE_OWNER_POISONED')

    def test_pure_state_candidate_cannot_produce_native_observed_on_posix(self):
        state=native._ObservationState();self.assertIsNone(state.begin())
        r=state.finish('HOLD_NATIVE_MUTEX_OBSERVED_FILE_METADATA_UNAVAILABLE',True,self.epoch)
        self.assertEqual(r.status,'HOLD_NATIVE_WINDOWS_REQUIRED');self.assert_hold(r)

    def test_lifecycle_exception_text_never_becomes_public_status(self):
        class BadLifecycle(_SyntheticLifecycle):
            def observe_epoch(self):
                raise native._Refusal(r'C:\private\path handle 123')
        with self.assertRaises(native._Refusal) as exc:
            native._read_lifecycle_epoch(BadLifecycle(self.epoch))
        self.assertEqual(native._fixed_refusal(exc.exception),'HOLD_HOST_LIFECYCLE_OBSERVATION_FAILED')
        self.assertEqual(native._fixed_refusal(native._Refusal('secret path handle')),
                         'HOLD_NATIVE_OWNER_OBSERVATION_FAILED')
        self.assertEqual(native._fixed_refusal(native._Refusal('HOLD_STOP_OR_CLOSING')),'HOLD_STOP_OR_CLOSING')

    def test_known_rehearsal_attempt_or_offline_mode_not_production(self):
        rehearsal=ModuleType('project_file_import_rehearsal_fixture');rehearsal._ATTEMPTED=True
        with patch.dict(sys.modules,{'project_file_import_rehearsal_fixture':rehearsal}):
            self.assertTrue(native._known_nonproduction_owner(authority))
        with patch.object(authority.restricted_policy,'OFFLINE_DEMO',True):
            self.assertTrue(native._known_nonproduction_owner(authority))

    def test_existing_registry_binding_only_no_files_or_resolver(self):
        binder=native._EpochBinder()
        with patch.object(Path,'resolve',side_effect=AssertionError('no path resolution')), \
             patch.object(Path,'lstat',side_effect=AssertionError('no path lstat')), \
             patch.object(Path,'stat',side_effect=AssertionError('no path stat')):
            a=self.capture(binder);b=self.capture(binder)
        self.assertIs(a.epoch,self.epoch);self.assertIs(a.registry,self.registry)
        self.assertEqual(a.witnesses,b.witnesses)
        self.assertEqual(tuple(w.retained_handle for w in a.witnesses),(101,202))
        self.assertTrue(all(type(w) is native._WindowsMutexWitness for w in a.witnesses))
        self.assertTrue(all(w.generation==self.epoch.generation for w in a.witnesses))
        # A registry snapshot is private state, not positive native proof.
        r=native.NativeOwnerObservation('HOLD');self.assert_hold(r)
        self.assertNotIn(str(self.paths.profile),repr(r));self.assertNotIn('101',repr(r))

    def test_equal_but_different_selected_object_permanently_poisoned(self):
        binder=native._EpochBinder();self.capture(binder)
        equivalent=storage.StoragePaths(self.paths.profile,self.paths.workspace)
        self.assertEqual(equivalent,self.paths);self.assertIsNot(equivalent,self.paths)
        with patch.object(storage,'_session_paths',equivalent):self.deny(binder,'HOLD_SELECTION_CHANGED')
        self.deny(binder,'HOLD_NATIVE_OWNER_POISONED')

    def test_identical_values_but_different_epoch_is_not_rebound(self):
        binder=native._EpochBinder();self.capture(binder)
        self.deny(binder,'HOLD_HOST_EPOCH_CHANGED',replace(self.epoch))
        self.deny(binder,'HOLD_NATIVE_OWNER_POISONED')

    def test_registry_replacement_handle_drift_and_missing_poison(self):
        for replacement,reason in ((dict(self.registry),'HOLD_MUTEX_REGISTRY_CHANGED'),):
            binder=native._EpochBinder();self.capture(binder)
            with patch.object(guard,'_HANDLES',replacement):self.deny(binder,reason)
            self.deny(binder,'HOLD_NATIVE_OWNER_POISONED')
        binder=native._EpochBinder();self.capture(binder)
        self.registry[self.keys[0]]=303
        self.deny(binder,'HOLD_RETAINED_MUTEX_CHANGED');self.registry[self.keys[0]]=101
        self.deny(binder,'HOLD_NATIVE_OWNER_POISONED')
        binder=native._EpochBinder();self.registry.pop(self.keys[1])
        self.deny(binder,'HOLD_RETAINED_MUTEX_MISSING');self.registry[self.keys[1]]=202
        self.deny(binder,'HOLD_NATIVE_OWNER_POISONED')

    def test_pid_drift_and_missing_selected_path_refuse(self):
        b=native._EpochBinder();self.capture(b)
        with patch.object(guard,'_PID',os.getpid()+1):self.deny(b,'HOLD_OWNER_PID_CHANGED')
        self.deny(b,'HOLD_NATIVE_OWNER_POISONED')
        b=native._EpochBinder()
        with patch.object(storage,'_session_paths',None):self.deny(b,'HOLD_SELECTION_CHANGED')
        self.deny(b,'HOLD_NATIVE_OWNER_POISONED')

    def test_sticky_stop_replacement_or_set_closing_poison(self):
        b=native._EpochBinder();self.capture(b)
        with patch.object(authority,'_STOP',threading.Event()):self.deny(b,'HOLD_STOP_LATCH_CHANGED')
        self.deny(b,'HOLD_NATIVE_OWNER_POISONED')
        b=native._EpochBinder();self.capture(b);self.stop.set()
        self.deny(b,'HOLD_STOP_OR_CLOSING');self.deny(b,'HOLD_NATIVE_OWNER_POISONED')
        # New inert fixture epoch for a distinct closing test; never reset an
        # actual host STOP latch or reuse a poisoned binding.
        new_stop=threading.Event();new_epoch=replace(self.epoch,stop_latch=new_stop,generation='b'*32)
        with patch.object(authority,'_STOP',new_stop):
            b=native._EpochBinder();self.capture(b,new_epoch);self.closing.set()
            self.deny(b,'HOLD_STOP_OR_CLOSING',new_epoch);self.deny(b,'HOLD_NATIVE_OWNER_POISONED',new_epoch)

    def test_same_profile_workspace_one_key_and_distinct_duplicate_handles_refused(self):
        same=storage.StoragePaths(self.paths.profile,self.paths.profile)
        epoch=replace(self.epoch,paths=same,generation='b'*32)
        with patch.object(storage,'_session_paths',same),patch.object(guard,'_HANDLES',{self.keys[0]:101}):
            snapshot=self.capture(native._EpochBinder(),epoch)
            self.assertEqual(len(snapshot.witnesses),1)
        self.registry[self.keys[1]]=101
        b=native._EpochBinder();self.deny(b,'HOLD_MUTEX_SCOPE_CHANGED');self.deny(b,'HOLD_NATIVE_OWNER_POISONED')

    def test_disabled_module_import_does_not_import_host_modules(self):
        root=str(Path(__file__).resolve().parents[1])
        code="import sys;sys.path.insert(0,sys.argv[1]);import project_session_native_owner_v2 as n;assert n.NativeOwnerObserver().observe().status=='OFF';assert n.NativeOwnerObserver(enabled=True).observe().status=='HOLD_INDEPENDENT_HOST_LIFECYCLE_REQUIRED';assert not {'storage_paths','profile_guard','execution_authority','project_native_transaction_owner'} & set(sys.modules)"
        r=subprocess.run([sys.executable,'-I','-S','-B','-c',code,root],env={'PATH':os.defpath},capture_output=True,timeout=10)
        self.assertEqual(r.returncode,0,r.stderr)


if __name__=='__main__':unittest.main()
