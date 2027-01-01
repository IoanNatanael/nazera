"""Inert state only; no native handles, real profile, listener or launch."""
from dataclasses import replace
import os
from pathlib import Path
import threading
import unittest
from unittest.mock import patch

import execution_authority as authority
import profile_guard as guard
import storage_paths as storage
from tools.restricted_demo import launch_receipt_v2 as v


class State(unittest.TestCase):
    def setUp(self):
        self.pin=v._SourcePin("1"*40,"2"*40,"3"*64)
        root=Path.cwd()/"not-accessed"/("NZ379-"+"a"*32)
        profile=root/("NZ379-"+"b"*32)
        self.session=storage.StoragePaths(profile,profile)
        registry={os.path.normcase(str(profile)):303}
        pair=v._RetainedPair(root,profile,(100,1),(100,2),101,202,registry,303)
        self.stop=threading.Event();self.closing=threading.Event()
        self.epoch=v._Epoch(self.pin,self.session,os.getpid(),pair,"4"*64,
                            "START OFFLINE",100,500,self.stop,self.closing)
        self.enterContext(patch.object(storage,"_session_paths",self.session))
        self.enterContext(patch.object(storage,"session_paths",side_effect=AssertionError("resolver")))
        self.enterContext(patch.object(guard,"_HANDLES",registry))
        self.enterContext(patch.object(guard,"acquire",side_effect=AssertionError("acquire")))
        self.enterContext(patch.object(guard,"_PID",os.getpid()))
        self.enterContext(patch.object(authority,"_STOP",self.stop))
        self.state=v._ReceiptState(self.pin)

    def call(self, operation, epoch=None, observed=200, now=201, pair=None):
        e=self.epoch if epoch is None else epoch
        o=v._Observation(e,e.retained if pair is None else pair,observed)
        return getattr(self.state,operation)(e,o,now,storage,guard,authority)

    def deny(self,operation,reason,**kw):
        with self.assertRaisesRegex(v._Refusal,"^"+reason+"$"):self.call(operation,**kw)

    def no_authority(self, result):
        self.assertFalse(result.native_evidence_measured or result.launch_authorized
                         or result.operational_authority or result.listener_created
                         or result.cleanup_qualified)

    def test_default_and_enabled_public_hold_no_evidence_input(self):
        for enabled,status in ((False,"OFF"),(True,"HOLD_NATIVE_LAUNCH_RECEIPT_ISSUER_UNAVAILABLE")):
            r=v.launch_admission(enabled=enabled);self.assertEqual(r.status,status);self.no_authority(r)
        with self.assertRaises(TypeError):v.launch_admission(enabled=True,receipt=self.epoch)

    def test_one_capture_fresh_consume_no_authority_no_replay(self):
        self.no_authority(self.call("capture"))
        self.no_authority(self.call("consume",observed=220,now=221))
        self.deny("consume","HOLD_RECEIPT_SPENT",observed=230,now=231)
        self.deny("capture","HOLD_RECEIPT_SPENT")

    def test_acquisition_consent_or_wrong_pin_not_adopted(self):
        for e,reason in ((replace(self.epoch,action="CONFIRM OFFLINE"),"HOLD_LAUNCH_CONSENT"),
                         (replace(self.epoch,challenge_sha256="0"*64),"HOLD_LAUNCH_CONSENT"),
                         (replace(self.epoch,pin=replace(self.pin)),"HOLD_FOREIGN_EPOCH")):
            self.state=v._ReceiptState(self.pin)
            self.deny("capture",reason,epoch=e)
            self.deny("capture","HOLD_RECEIPT_SPENT")

    def test_foreign_replaced_epoch_or_retained_pair_poison(self):
        self.call("capture")
        self.deny("consume","HOLD_FOREIGN_EPOCH",epoch=replace(self.epoch),observed=220,now=221)
        self.deny("consume","HOLD_RECEIPT_SPENT")
        self.state=v._ReceiptState(self.pin);self.call("capture")
        self.deny("consume","HOLD_SELECTED_SCOPE_CHANGED",pair=replace(self.epoch.retained),observed=220,now=221)

    def test_stop_closing_pid_selection_registry_loss_poison(self):
        for target,change,reason in (
            (self.stop,"event","HOLD_STOP_OR_CLOSING"),(self.closing,"event","HOLD_STOP_OR_CLOSING"),
            (guard,("_PID",os.getpid()+1),"HOLD_FOREIGN_PROCESS"),
            (storage,("_session_paths",replace(self.session)),"HOLD_SELECTED_SCOPE_CHANGED"),
            (guard,("_HANDLES",dict(guard._HANDLES)),"HOLD_RETAINED_MUTEX_CHANGED")):
            self.state=v._ReceiptState(self.pin);self.call("capture")
            if change=="event":
                target.set()
                try:self.deny("consume",reason,observed=220,now=221)
                finally:target.clear() # inert synthetic latch only
            else:
                with patch.object(target,*change):self.deny("consume",reason,observed=220,now=221)
            self.deny("consume","HOLD_RECEIPT_SPENT")

    def test_stale_clock_replayed_observation_and_consume_without_capture(self):
        self.deny("consume","HOLD_RECEIPT_NOT_CAPTURED")
        self.deny("capture","HOLD_RECEIPT_SPENT")
        for observed,now,reason in ((200,201,"HOLD_REPLAYED_OBSERVATION"),
                                    (220,500,"HOLD_STALE_OR_EXPIRED"),
                                    (220,219,"HOLD_STALE_OR_EXPIRED")):
            self.state=v._ReceiptState(self.pin);self.call("capture")
            self.deny("consume",reason,observed=observed,now=now)
        self.state=v._ReceiptState(self.pin)
        self.deny("capture","HOLD_STALE_OR_EXPIRED",epoch=replace(self.epoch,expires_ns=v.MAX_LIFETIME_NS+101))

    def test_consume_observation_cannot_predate_admission_or_regress_clock(self):
        for observed,now in ((220,221),(399,401)):
            self.state=v._ReceiptState(self.pin)
            self.call("capture",observed=200,now=400)
            self.deny("consume","HOLD_MONOTONIC_REGRESSION",observed=observed,now=now)
            self.deny("consume","HOLD_RECEIPT_SPENT",observed=410,now=411)
        self.state=v._ReceiptState(self.pin)
        self.call("capture",observed=200,now=400)
        self.no_authority(self.call("consume",observed=400,now=401))

    def test_old_observation_and_duplicate_capture_spend_attempt(self):
        e=replace(self.epoch,expires_ns=v.MAX_AGE_NS+1000)
        self.deny("capture","HOLD_STALE_OR_EXPIRED",epoch=e,observed=200,now=v.MAX_AGE_NS+201)
        self.state=v._ReceiptState(self.pin);self.call("capture")
        self.deny("capture","HOLD_RECEIPT_ALREADY_CAPTURED",observed=220,now=221)
        self.deny("consume","HOLD_RECEIPT_SPENT")

    def test_concurrent_consume_has_one_inert_result_only(self):
        self.call("capture")
        barrier=threading.Barrier(3)
        results=[]
        def attempt():
            barrier.wait(timeout=2)
            try:results.append(self.call("consume",observed=220,now=221))
            except v._Refusal as exc:results.append(str(exc))
        threads=[threading.Thread(target=attempt) for _ in range(2)]
        for t in threads:t.start()
        barrier.wait(timeout=2)
        for t in threads:t.join(2)
        self.assertTrue(all(not t.is_alive() for t in threads))
        self.assertEqual(len(results),2)
        self.assertIn("HOLD_RECEIPT_SPENT",results)
        match=[r for r in results if type(r) is v.LaunchAdmission]
        self.assertEqual(len(match),1);self.no_authority(match[0])

    def test_retained_registry_extra_handle_or_same_object_id_refused(self):
        with patch.dict(guard._HANDLES,{"unexpected":909}):
            self.deny("capture","HOLD_RETAINED_MUTEX_CHANGED")
        self.state=v._ReceiptState(self.pin)
        e=replace(self.epoch,retained=replace(self.epoch.retained,profile_id=self.epoch.retained.root_id))
        self.deny("capture","HOLD_RETAINED_IDENTITY",epoch=e)
