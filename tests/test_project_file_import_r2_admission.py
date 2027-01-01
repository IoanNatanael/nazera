"""Actual current R1 type/seam coexistence and independent synthetic R2 port."""
from dataclasses import replace
import threading
import time
import unittest
from unittest.mock import patch

import project_file_import_r2_admission as r2


def plan():
    now=time.monotonic_ns()
    identity=r2.Identity(r2.COMMIT,r2.TREE,r2.MANIFEST_SHA256,"1"*32,"2"*32,"b"*64,
                         "net:[1234]","net:[1234]","3"*32,"c"*64)
    return r2.Plan(r2.VERSION,identity,"A","4"*32,"5"*32,now,now+60_000_000_000,
                   r2.ORIGIN,threading.Event())


class Owner(r2.Authority):
    def __init__(self,p):
        self.p=p;self.approvals=0;self.observations=0;self.consumes=0
        self.hook=lambda obs:obs
        self.receipt_hook=lambda receipt:receipt
        self.last=None
    def approved_plan(self):
        self.approvals+=1
        return self.p
    def observe(self):
        self.observations+=1
        result=r2.Observation(self.p,replace(self.p.identity),time.monotonic_ns(),
                              (r2.Evidence.VERIFIED,)*len(r2.CHECKS))
        self.last=self.hook(result)
        return self.last
    def consume(self,p):
        self.consumes+=1
        if self.consumes!=1 or p is not self.p:
            raise RuntimeError("consent already spent")
        return self.receipt_hook(r2.ConsentReceipt(p,p.approval_id,time.monotonic_ns(),"CONSUMED"))


class R2Tests(unittest.TestCase):
    def setUp(self):
        self.p=plan();self.owner=Owner(self.p);self.registry=r2.Registry()

    def test_exact_source_and_actual_r1_type_coexistence(self):
        import project_file_import_rehearsal as r1
        old=r1._STATE
        actual=r1.Server()
        self.assertTrue(r2._seam_parity())
        self.assertEqual(self.registry.classify(actual),"R1_SOCKETLESS_UNCHANGED")
        self.assertFalse(hasattr(actual,r2.ATTR))
        result=self.registry.prepare(self.owner,self.p)
        self.assertEqual(result.status,"PREBIND_READY_ONLY")
        self.assertIs(type(result.server),r2.PrebindServer)
        self.assertIs(r1._STATE,old)
        self.assertIsNot(type(result.server),r1.Server)
        self.assertEqual(self.registry.classify(actual),"R1_SOCKETLESS_UNCHANGED")
        self.assertEqual(self.registry.classify(result.server),"R2_PREBIND_ONLY")
        self.assertFalse(result.live_bind_allowed)
        self.assertFalse(result.operational_authority)
        self.assertEqual(self.registry.request_bind(result.server).status,"HOLD")

    def test_default_and_replay_no_live_bind(self):
        self.assertEqual(self.registry.request_bind(None).status,"HOLD")
        self.assertEqual(self.registry.recheck(object(),self.owner).status,"HOLD")
        result=self.registry.prepare(self.owner,self.p)
        self.assertEqual((self.owner.consumes,self.owner.observations),(1,3))
        self.assertEqual(self.registry.recheck(result.server,self.owner).status,"PREBIND_READY_ONLY")
        self.assertEqual(self.owner.consumes,1)
        self.assertEqual(self.registry.prepare(self.owner,self.p).reason,"REPLAY_OR_LIMIT")
        other=replace(self.p,generation="6"*32,approval_id="7"*32)
        self.assertEqual(self.registry.prepare(Owner(other),other).reason,"REPLAY_OR_LIMIT")

    def test_invalid_source_identity_namespace_expiry_no_owner_callback(self):
        for bad in (replace(self.p,identity=replace(self.p.identity,commit="0"*40)),
                    replace(self.p,identity=replace(self.p.identity,browser_namespace_id="net:[9999]")),
                    replace(self.p,identity=replace(self.p.identity,manifest_sha256="bad")),
                    replace(self.p,expires_ns=self.p.issued_ns-1),
                    replace(self.p,origin="http://localhost:8773")):
            owner=Owner(bad)
            result=self.registry.prepare(owner,bad)
            self.assertEqual(result.reason,"PLAN_INVALID")
            self.assertEqual((owner.approvals,owner.observations,owner.consumes),(0,0,0))

    def test_every_missing_physical_observation_holds_without_consent(self):
        for index in range(len(r2.CHECKS)):
            with self.subTest(check=r2.CHECKS[index]):
                p=plan();owner=Owner(p);registry=r2.Registry()
                def missing(o):
                    values=list(o.checks);values[index]=r2.Evidence.UNKNOWN
                    return replace(o,checks=tuple(values))
                owner.hook=missing
                result=registry.prepare(owner,p)
                self.assertEqual(result.status,"HOLD")
                self.assertEqual(owner.consumes,0)
                self.assertEqual(registry.classify(result.server),"R2_PREBIND_ONLY")
                self.assertEqual(registry.prepare(owner,p).reason,"REPLAY_OR_LIMIT")

    def test_no_raw_boolean_and_no_cached_observation(self):
        self.owner.hook=lambda o: replace(o,checks=(True,)*len(r2.CHECKS))
        self.assertEqual(self.registry.prepare(self.owner,self.p).status,"HOLD")
        self.assertEqual(self.owner.consumes,0)
        p=plan();owner=Owner(p);registry=r2.Registry()
        first=[]
        def cached(o):
            if not first:first.append(o)
            return first[0]
        owner.hook=cached
        self.assertEqual(registry.prepare(owner,p).status,"HOLD")
        self.assertEqual(owner.consumes,0)

    def test_marker_loss_or_orphan_is_sticky(self):
        result=self.registry.prepare(self.owner,self.p)
        marker=getattr(result.server,r2.ATTR)
        delattr(result.server,r2.ATTR)
        self.assertEqual(self.registry.recheck(result.server,self.owner).status,"HOLD")
        setattr(result.server,r2.ATTR,marker)
        self.assertEqual(self.registry.recheck(result.server,self.owner).status,"HOLD")
        self.assertEqual(self.registry.classify(result.server),"R2_PREBIND_ONLY")
        class Foreign:pass
        orphan=Foreign();setattr(orphan,r2.ATTR,None)
        self.assertEqual(self.registry.classify(orphan),"R2_ORPHAN_HOLD")
        delattr(orphan,r2.ATTR)
        self.assertEqual(self.registry.classify(orphan),"R2_ORPHAN_HOLD")
        self.assertEqual(self.registry.request_bind(orphan).status,"HOLD")

    def test_lost_consent_and_stop_during_consume_fail_closed(self):
        self.owner.receipt_hook=lambda _:None
        result=self.registry.prepare(self.owner,self.p)
        self.assertEqual(result.status,"HOLD")
        self.assertEqual(self.owner.consumes,1)
        self.assertEqual(self.registry.prepare(self.owner,self.p).reason,"REPLAY_OR_LIMIT")
        p=plan();owner=Owner(p);registry=r2.Registry()
        def stopped(receipt):
            p.stop_latch.set();return receipt
        owner.receipt_hook=stopped
        result=registry.prepare(owner,p)
        self.assertEqual(result.status,"HOLD")
        self.assertTrue(p.stop_latch.is_set())
        self.assertEqual(registry.recheck(result.server,owner).status,"HOLD")

    def test_stop_does_not_wait_for_owner_callback(self):
        entered=threading.Event();resume=threading.Event();finished=[]
        def block(obs):
            entered.set();resume.wait(2);return obs
        self.owner.hook=block
        thread=threading.Thread(target=lambda:finished.append(self.registry.prepare(self.owner,self.p)))
        thread.start()
        self.assertTrue(entered.wait(2))
        server=next(iter(self.registry._records.values())).server
        stop=self.registry.request_stop(server)
        self.assertTrue(self.p.stop_latch.is_set())
        self.assertEqual(stop.reason,"PREBIND_STOP_LATCHED_NO_LIVE_STOP_PROOF")
        resume.set();thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(finished[0].status,"HOLD")
        self.assertEqual(self.owner.consumes,0)

    def test_source_drift_holds_without_callbacks(self):
        with patch.object(r2,"_seam_parity",return_value=False):
            result=self.registry.prepare(self.owner,self.p)
        self.assertEqual(result.status,"HOLD")
        self.assertEqual((self.owner.approvals,self.owner.observations,self.owner.consumes),(0,0,0))

    def test_expired_after_prepare_and_foreign_owner_sticky(self):
        result=self.registry.prepare(self.owner,self.p)
        foreign=Owner(self.p)
        self.assertEqual(self.registry.recheck(result.server,foreign).status,"HOLD")
        self.assertEqual(self.registry.recheck(result.server,self.owner).status,"HOLD")
        p=plan();owner=Owner(p);registry=r2.Registry()
        result=registry.prepare(owner,p)
        with patch.object(r2.time,"monotonic_ns",return_value=p.expires_ns):
            self.assertEqual(registry.recheck(result.server,owner).status,"HOLD")
        self.assertEqual(registry.request_bind(result.server).status,"HOLD")


if __name__=="__main__":
    unittest.main()
