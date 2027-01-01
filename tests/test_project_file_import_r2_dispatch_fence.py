"""Actual R1 parser/route shape, synthetic R2 classification only."""
from dataclasses import replace
import time
import unittest
from unittest.mock import patch

import project_file_import_r2_dispatch_fence as r2
import project_file_import_rehearsal as r1
from test_project_file_import_r2_admission import plan as pre_plan, Owner as PreOwner


class Owner(r2.Authority):
    def __init__(self,p):
        self.p=p;self.calls=0;self.consumes=0
        self.hook=lambda o:o
        self.receipt=lambda r:r
    def approved_session(self):return self.p
    def observe_session(self):
        self.calls+=1
        return self.hook(r2.Observation(self.p,replace(self.p.scope),time.monotonic_ns(),
                                        (r2.pre.Evidence.VERIFIED,)*len(r2.CHECKS)))
    def consume_session(self,p):
        self.consumes+=1
        if self.consumes!=1 or p is not self.p:raise RuntimeError("spent")
        return self.receipt(r2.Receipt(p,p.approval_id,time.monotonic_ns(),"CONSUMED"))


def wire(method,target,*,token=None,body=b"",host="127.0.0.1:8773",extra=()):
    if target==r1.PAGE and token is None:
        site,mode,dest="none","navigate","document"
    elif target in (r1.CSS,r1.JS):
        site,mode,dest="same-origin","no-cors","style" if target==r1.CSS else "script"
    else:
        site,mode,dest="same-origin","cors","empty"
    headers=[("Host",host),("Sec-Fetch-Site",site),("Sec-Fetch-Mode",mode),("Sec-Fetch-Dest",dest)]
    if token is not None:headers.append(("X-Studio-Token",token))
    if method=="POST":headers.extend((("Origin",r2.pre.ORIGIN),("Content-Type","application/json"),
                                      ("Content-Length",str(len(body)))))
    headers.extend(extra)
    return (method+" "+target+" HTTP/1.1\r\n"+"".join(k+": "+v+"\r\n" for k,v in headers)+"\r\n").encode()+body


class FenceTests(unittest.TestCase):
    def setUp(self):
        self.pre=r2.pre.Registry();self.pp=pre_plan();self.po=PreOwner(self.pp)
        result=self.pre.prepare(self.po,self.pp)
        self.server=result.server
        self.registry=r2.Registry(self.pre)
        self.scope=r2.Scope("6"*32,"7"*32,3,"8"*32)
        now=time.monotonic_ns()
        self.plan=r2.SessionPlan(r2.VERSION,self.server,self.pp.generation,"9"*32,"a"*32,
                                  self.scope,now,now+30_000_000_000,"C"*22,"T"*43)
        self.owner=Owner(self.plan)
        self.base=f"/api/projects/{self.scope.project_id}/conversations/{self.scope.conversation_id}/file-import/3/{self.scope.slot_id}/"

    def attach(self):
        result=self.registry.attach(self.server,self.po,self.owner,self.plan)
        self.assertEqual(result.status,"READY_SOCKETLESS_ONLY")
        self.assertFalse(result.live_dispatch_allowed)
        return result

    def send(self,*args,**kw):
        result=self.registry.dispatch(self.server,wire(*args,**kw))
        self.assertFalse(result.operational_authority)
        self.assertFalse(result.live_dispatch_allowed)
        self.assertFalse(result.wire_response)
        return result

    def locked(self):
        for target in (r1.PAGE,r1.CSS,r1.JS):
            self.assertEqual(self.send("GET",target).status,"CLASSIFIED_SOCKETLESS_ONLY")

    def pair(self):
        self.assertEqual(self.send("POST",r1.PAIR,body=b'{"code":"'+self.plan.challenge.encode()+b'"}').route,"PAIR")

    def served(self):
        self.attach();self.locked();self.pair()
        self.assertEqual(self.send("GET",r1.PAGE,token=self.plan.token).status,"CLASSIFIED_SOCKETLESS_ONLY")

    def test_default_deny_r1_unchanged_unregistered_prebind(self):
        with patch.object(r1,"_parse",side_effect=AssertionError("parser")) as parser:
            self.assertEqual(self.send("GET",r1.PAGE).reason,"UNREGISTERED")
            actual=r1.Server()
            self.assertEqual(self.registry.classify(actual),"R1_SOCKETLESS_UNCHANGED")
            self.assertEqual(self.registry.dispatch(actual,wire("GET",r1.PAGE)).reason,"NO_FALLBACK")
            parser.assert_not_called()

    def test_actual_r1_parser_pair_scope_and_no_effectful_handler(self):
        old=r1._STATE
        with patch.object(r1,"_parse",wraps=r1._parse) as parser, \
             patch.object(r1,"handle",side_effect=AssertionError("handler")) as handler:
            self.served()
            self.assertEqual(self.send("GET",self.base+"preview",token=self.plan.token).route,"PREVIEW")
            self.assertEqual(self.send("GET",self.base+"preview",token=self.plan.token).reason,"REPLAY")
            self.assertEqual(self.send("POST",self.base+"confirm",token=self.plan.token,
                body=b'{"confirm":true}').reason,"ORIGINAL_IMPORT_WITNESS_AND_PERMIT_REQUIRED")
            self.assertEqual(self.send("GET",self.base+"reconcile",token=self.plan.token).reason,
                             "ORIGINAL_IMPORT_WITNESS_AND_PERMIT_REQUIRED")
            self.assertGreaterEqual(parser.call_count,9)
            handler.assert_not_called()
        self.assertIs(r1._STATE,old)
        self.assertEqual(self.owner.consumes,1)

    def test_invalid_framing_scope_and_ordinary_routes_no_owner(self):
        self.served()
        calls=self.owner.calls
        raws=[
            wire("GET","/api/projects",token=self.plan.token),
            wire("GET",self.base+"preview?x=1",token=self.plan.token),
            wire("GET",self.base+"preview",token=self.plan.token,host="localhost:8773"),
            wire("GET",self.base+"preview",token=self.plan.token,extra=(("Cookie","x"),)),
            wire("GET",self.base+"preview",token=self.plan.token,extra=(("Host","127.0.0.1:8773"),)),
            wire("GET",self.base.replace(self.scope.project_id,"f"*32)+"preview",token=self.plan.token),
            wire("GET",self.base+"preview",token="X"*43),
            wire("GET",self.base+"preview",token=self.plan.token)+b"extra",
            wire("POST",self.base+"confirm",token=self.plan.token,body=b'{"confirm":false}'),
        ]
        for raw in raws:
            with self.subTest(raw=raw[:45]):
                self.assertEqual(self.registry.dispatch(self.server,raw).status,"HOLD")
        self.assertEqual(self.owner.calls,calls)

    def test_locked_order_pair_wrong_attempt_cap(self):
        self.attach()
        self.assertEqual(self.send("GET",r1.CSS).reason,"LOCKED_ROUTE_ORDER")
        self.locked()
        self.assertEqual(self.send("GET",r1.PAGE).reason,"LOCKED_ROUTE_ORDER")
        for _ in range(5):
            self.assertEqual(self.send("POST",r1.PAIR,body=b'{"code":"'+b'X'*22+b'"}').reason,"PAIR_REJECTED")
        self.assertEqual(self.send("POST",r1.PAIR,body=b'{"code":"'+b'C'*22+b'"}').reason,"STATE_NOT_CURRENT")

    def test_stop_exact_subset_owner_independent_after_marker_loss(self):
        self.served();calls=self.owner.calls
        self.assertEqual(self.send("POST",r2.STOP,token="X"*43,body=b"{}").reason,"AUTH_REQUIRED")
        self.assertEqual(self.send("POST",r2.STOP,token=self.plan.token,body=b"{ }").reason,"INVALID_SHAPE")
        delattr(self.server,r2.ATTR)
        result=self.send("POST",r2.STOP,token=self.plan.token,body=b"{}")
        self.assertEqual(result.reason,"PREBIND_STOP_LATCHED_NO_LIVE_STOP_PROOF")
        self.assertTrue(self.pp.stop_latch.is_set())
        self.assertEqual(self.owner.calls,calls)
        self.assertEqual(self.send("POST",r2.STOP,token=self.plan.token,body=b"{}").reason,
                         "PREBIND_STOP_ALREADY_LATCHED")
        self.assertEqual(self.send("GET",self.base+"preview",token=self.plan.token).status,"HOLD")

    def test_marker_drift_orphan_no_fallback(self):
        self.attach();marker=getattr(self.server,r2.ATTR)
        delattr(self.server,r2.ATTR)
        self.assertEqual(self.send("GET",r1.PAGE).reason,"CURRENTNESS_LOST")
        setattr(self.server,r2.ATTR,marker)
        self.assertEqual(self.send("GET",r1.PAGE).reason,"STATE_NOT_CURRENT")
        class Foreign:pass
        f=Foreign();setattr(f,r2.ATTR,None)
        self.assertEqual(self.registry.classify(f),"R2_ORPHAN_HOLD")
        delattr(f,r2.ATTR)
        self.assertEqual(self.registry.classify(f),"R2_ORPHAN_HOLD")
        self.assertEqual(self.registry.dispatch(f,wire("GET",r1.PAGE)).reason,"NO_FALLBACK")

    def test_unregistered_prebind_marker_orphan_cannot_be_restored(self):
        setattr(self.server,r2.ATTR,object())
        self.assertEqual(self.registry.classify(self.server),"R2_ORPHAN_HOLD")
        delattr(self.server,r2.ATTR)
        self.assertEqual(self.registry.attach(self.server,self.po,self.owner,self.plan).reason,"REPLAY_OR_MARKER")
        self.assertEqual(self.registry.classify(self.server),"R2_ORPHAN_HOLD")
        self.assertEqual(self.owner.consumes,0)

    def test_independent_session_receipt_and_replay(self):
        self.owner.receipt=lambda r:None
        self.assertEqual(self.registry.attach(self.server,self.po,self.owner,self.plan).status,"HOLD")
        self.assertEqual(self.owner.consumes,1)
        self.assertEqual(self.registry.attach(self.server,self.po,self.owner,self.plan).reason,"REPLAY_OR_MARKER")
        self.assertEqual(self.send("GET",r1.PAGE).status,"HOLD")

    def test_missing_session_observation_and_expiry(self):
        self.attach()
        self.owner.hook=lambda o: replace(o,checks=(r2.pre.Evidence.UNKNOWN,)*len(r2.CHECKS))
        self.assertEqual(self.send("GET",r1.PAGE).reason,"CURRENTNESS_LOST")
        self.owner.hook=lambda o:o
        self.assertEqual(self.send("GET",r1.PAGE).reason,"STATE_NOT_CURRENT")

    def test_stop_before_pair_no_auth_and_prebind_latch_no_fallback(self):
        self.attach()
        self.assertEqual(self.send("POST",r2.STOP,token=self.plan.token,body=b"{}").reason,"AUTH_REQUIRED")
        self.assertFalse(self.pp.stop_latch.is_set())
        self.pre.request_stop(self.server)
        self.assertEqual(self.send("GET",r1.PAGE).reason,"CURRENTNESS_LOST")


if __name__=="__main__":
    unittest.main()
