"""Actual fixture-only V2 steps; immutable original cap and V1 gate preserved."""
from dataclasses import replace
import unittest
from unittest.mock import patch

import adaptive_resource_budget as b
import adaptive_extension_admission_fixture as v2
from security_control import ExecutionRequest,SecurityControl,SecurityDenied
from test_adaptive_resource_budget import fixture,approved,quotas,account_change,route_change,NOW,MID,GEM,GEM2,LOCAL
from test_adaptive_extension_plan_fixture import plan_for,authorize


class Journey:
    def __init__(self,n=4):
        self.n=n
        self.cap=4+2*n
        self.plan=None
        initial,_=fixture((),role="director",ordinal=1,requested=LOCAL,route_ids=(GEM,GEM2,LOCAL),
                          grant_calls=self.cap)
        self.fixture=v2.Fixture(initial)

    def close(self):
        self.fixture.close()

    def inputs(self,role,ordinal,route=None,*,quota_limit=10):
        route=route or (LOCAL if role=="director" else GEM)
        label=f"exact-{role}-{ordinal}"
        req=ExecutionRequest.create(MID,role,{"synthetic":label},destination=route,data_class="PUBLIC",
                                   calls=1,tokens=32768,seconds=240 if route==LOCAL else 180)
        rows=self.fixture.rows()
        s,p=fixture(rows,role=role,ordinal=ordinal,requested=route,route_ids=(GEM,GEM2,LOCAL),
                    grant_calls=self.cap,label=label)
        used=sum(e.role=="delegate" for e in rows)
        s=account_change(s,"gemini",shared=quotas({"rpm":20,"rpd":quota_limit},{"rpm":used,"rpd":used}),
                         account=quotas({"rpd":quota_limit},{"rpd":used}))
        s=route_change(s,GEM,model=quotas({"rpm":10,"tpm":400000,"rpd":quota_limit},
                                      {"rpm":used,"tpm":used*32768,"rpd":used}))
        payload=v2.payload_digest(req)
        s,p=approved(s,p,payload_sha256=payload,proofs=(replace(p.proofs[0],fingerprint=req.fingerprint,
                                     binding_sha256=req.binding,payload_sha256=payload),))
        return s,p,req

    def intent(self,s,p,req):
        consent=v2.StepConsent(v2.VERSION,self.fixture,v2.digest(s),v2.digest(p),req.binding,
                             v2.digest(self.plan) if self.plan else None,
                             tuple(e.receipt_sha256 for e in self.fixture.rows() if e.role=="delegate"),
                             NOW,True)
        state=v2.StepAuthority(self.fixture,consent,s,p,True,False,NOW)
        return consent,state

    def step(self,role,ordinal,route=None,**kw):
        s,p,req=self.inputs(role,ordinal,route,**kw)
        consent,state=self.intent(s,p,req)
        return self.fixture.execute(s,p,req,consent,lambda:state)

    def baseline(self):
        for i in (1,2):
            for role in ("director","delegate"):
                assert self.step(role,i).status=="QUALIFIED_FIXTURE_STEP"

    def arm(self):
        s,p,_=self.inputs("director",3)
        plan=plan_for(s,p,self.n)
        owner=authorize(plan)
        result=self.fixture.arm(owner,owner.a,s,p,plan)
        if result.status=="PLAN_ARMED_FIXTURE":
            self.plan=plan
        return result

    def advance(self,until):
        for i in range(3,until+1):
            for role in ("director","delegate"):
                assert self.step(role,i).status=="QUALIFIED_FIXTURE_STEP"


class Tests(unittest.TestCase):
    def make(self,n=4):
        j=Journey(n)
        self.addCleanup(j.close)
        j.baseline()
        self.assertEqual(j.arm().status,"PLAN_ARMED_FIXTURE")
        return j

    def test_actual_fifth_and_sixth_specialist_calls_in_same_ledger(self):
        for n in (3,4):
            j=self.make(n)
            j.advance(4)
            s,p,_=j.inputs("director",5)
            self.assertEqual(b.evaluate(s,p).reason,"SOFT_LIMIT")
            for i in range(5,3+n):
                self.assertEqual(j.step("director",i).status,"QUALIFIED_FIXTURE_STEP")
                self.assertEqual(j.step("delegate",i).status,"QUALIFIED_FIXTURE_STEP")
            rows=j.fixture.rows()
            self.assertEqual(len([r for r in rows if r.role=="delegate"]),2+n)
            self.assertEqual(len({r.execution_id for r in rows}),j.cap)
            self.assertEqual(j.fixture.accounting(),(j.cap,j.cap,j.cap*32768,j.cap*100))
            self.assertEqual(j.step("director",3+n),v2.Result("HOLD"))
            self.assertEqual(j.fixture.accounting(),(j.cap,j.cap,j.cap*32768,j.cap*100))

    def test_changed_quota_caps_route_and_stale_exact_request_hold(self):
        j=self.make()
        before=j.fixture.accounting()
        self.assertEqual(j.step("director",3,quota_limit=11),v2.Result("HOLD"))
        s,p,req=j.inputs("director",3)
        consent,state=j.intent(s,p,req)
        changed=replace(req,arguments='{"synthetic":"different"}')
        self.assertEqual(j.fixture.execute(s,p,changed,consent,lambda:state),v2.Result("HOLD"))
        self.assertEqual(j.fixture.accounting(),before)
        self.assertEqual(j.step("director",3).status,"QUALIFIED_FIXTURE_STEP")
        self.assertEqual(j.step("delegate",3,GEM2),v2.Result("HOLD"))

    def test_reserve_failure_and_post_reservation_failure_roll_back_atomically(self):
        j=self.make()
        before=j.fixture.accounting()
        with patch.object(SecurityControl,"reserve",side_effect=SecurityDenied("budget_exhausted")):
            self.assertEqual(j.step("director",3),v2.Result("HOLD"))
        self.assertEqual(j.fixture.accounting(),before)
        original=SecurityControl.reserve
        def fail_after_reserve(c,req):
            original(c,req)
            raise SecurityDenied("injected fixture failure")
        with patch.object(SecurityControl,"reserve",fail_after_reserve):
            self.assertEqual(j.step("director",3),v2.Result("HOLD"))
        self.assertEqual(j.fixture.accounting(),before)
        self.assertEqual(len(j.fixture.rows()),4)

    def test_stop_and_uncertain_no_continuation(self):
        j=self.make()
        s,p,req=j.inputs("director",3)
        consent,state=j.intent(s,p,req)
        result=j.fixture.execute(s,p,req,consent,lambda:state,synthetic_uncertain=True)
        self.assertEqual(result,v2.Result("UNCERTAIN_FIXTURE"))
        self.assertEqual(j.fixture.accounting(),(5,5,5*32768,500))
        self.assertEqual(j.step("delegate",3),v2.Result("HOLD"))
        j=self.make();j.fixture.stop()
        self.assertEqual(j.step("director",3),v2.Result("HOLD"))
        self.assertEqual(j.fixture.accounting(),(4,4,4*32768,400))

    def test_approval_one_use_and_post_write_control_drift_rolls_back(self):
        j=self.make()
        s,p,req=j.inputs("director",3)
        consent,state=j.intent(s,p,req)
        states=iter((state,state,replace(state,stop=True)))
        self.assertEqual(j.fixture.execute(s,p,req,consent,lambda:next(states)),v2.Result("HOLD"))
        self.assertEqual(j.fixture.accounting(),(4,4,4*32768,400))
        self.assertEqual(j.fixture.execute(s,p,req,consent,lambda:state),v2.Result("HOLD"))

    def test_actual_ledger_receipt_mismatch_holds(self):
        j=self.make()
        # Test-only fault injection against disposable internal table.
        s,p,req=j.inputs("director",3)
        consent,state=j.intent(s,p,req)
        j.fixture._db.execute("UPDATE extension_receipts SET version='wrong' WHERE seq=1")
        j.fixture._db.commit()
        self.assertEqual(j.fixture.execute(s,p,req,consent,lambda:state),v2.Result("HOLD"))

    def test_receipt_digest_tamper_detected_even_with_matching_snapshot(self):
        import json
        j=self.make()
        raw,=j.fixture._db.execute("SELECT canonical FROM extension_receipts WHERE seq=2").fetchone()
        body=json.loads(raw)
        body["receipt_sha256"]="a"*64
        j.fixture._db.execute("UPDATE extension_receipts SET canonical=? WHERE seq=2",(json.dumps(body),))
        j.fixture._db.commit()
        self.assertEqual(j.step("director",3),v2.Result("HOLD"))


if __name__=="__main__":
    unittest.main()
