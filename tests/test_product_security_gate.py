"""NZ375 eight oracle groups, independent synthetic fixture expectations.

No model/scanner/filesystem adapter, no real corpus or product imports.
"""
from dataclasses import asdict, replace, FrozenInstanceError
import hashlib
import json
import math
import unittest

from product_security_gate import (Limits,CheckSpec,Manifest,Approval,Admission,
    Regression,Coverage,Finding,Review,Request,Observation,CheckSummary,Report,
    SyntheticAdapter,AdmissionReader,FakeGateRun,aggregate,manifest_digest,
    GateError)

NOW=1_800_000_000
WEEK=604800
ORDER=("SECRETS","SAST","DEPENDENCIES")
TOOLS=("GITLEAKS","SEMGREP","PIP_AUDIT")
SCOPES=("GIT_HISTORY","CANDIDATE_SNAPSHOT","REFERENCE_AND_DECLARATIONS")


def h(label):
    return hashlib.sha256(label.encode("ascii")).hexdigest()


def independent_pin(value):
    # Independent reference serializer, not candidate manifest/finding helper.
    return hashlib.sha256(json.dumps(asdict(value),ensure_ascii=True,
          sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")).hexdigest()


def make_manifest():
    checks=tuple(CheckSpec(ORDER[i],TOOLS[i],("8.30.1","1.2.3","2.3.4")[i],
      h("exe"+str(i)),h("rules"+str(i)),NOW-WEEK+60 if i==2 else None,
      SCOPES[i],h("coverage"+str(i)),(80,40,25)[i],(10000,5000,1000)[i],
      23 if i==2 else None,2 if i==2 else None,("R0001","R0002"))
      for i in range(3))
    return Manifest(1,"1"*32,"2"*32,"a"*40,"b"*40,h("inventory"),
        ORDER,checks,"3"*32,NOW+3600,Limits(),True,True)


class Host:
    def __init__(self,m=None):
        self.m=m or make_manifest()
        self.pin=independent_pin(self.m)
        self.approval=Approval(self.m.approval_id,self.pin,"4"*32,NOW-60,self.m.expiry,True)
        self.state=Admission(self.pin,self.m.run_id,self.m.candidate_sha,
            self.m.inventory_sha256,self.m.approval_id,NOW,False,True,True,True)
        self.regression=Regression(self.pin,self.m.candidate_sha,self.m.inventory_sha256,
            "5"*32,h("regression evidence"),"6"*32,NOW-120,"ACCEPTED_RELEVANT")
        self.clean=tuple(self.observation(i) for i in range(3))

    def observation(self,i,findings=()):
        s=self.m.checks[i]
        c=Coverage(s.coverage_sha256,s.expected_units,s.expected_bytes,
            s.reference_units,s.declaration_units,0 if i==2 else None)
        return Observation(self.m.run_id,self.pin,self.m.candidate_sha,self.m.inventory_sha256,
            s,"FINDINGS" if findings else "CLEAN","COMPLETE",1000+i,1024*1024,
            4096,True,c,len(findings),findings)

    def review(self,i,f,decision="FALSE_POSITIVE",rid="8"*32):
        return Review(self.pin,self.m.candidate_sha,self.m.inventory_sha256,
            ORDER[i],self.m.checks[i].rules_or_advisory_sha256,f.local_id,f.rule_id,
            independent_pin(f),"7"*32,rid,decision,
            "CONFIRMED" if decision=="CONFIRMED" else "SAFE_WRAPPER",
            h("local reviewer rationale"),NOW-15,True)


class Reader(AdmissionReader):
    def __init__(self,*states):
        self.states=states
        self.calls=0

    def snapshot(self):
        i=self.calls;self.calls+=1
        return self.states[min(i,len(self.states)-1)]


class Fake(SyntheticAdapter):
    def __init__(self,host,observations=None,raise_at=None):
        self.host=host
        self.observations=host.clean if observations is None else observations
        self.calls=[]
        self.raise_at=raise_at

    def observe(self,request):
        self.calls.append(request)  # actual entered callback/effect spy
        i=len(self.calls)-1
        if self.raise_at==i:raise RuntimeError("synthetic raw failure MUST_NOT_ECHO")
        assert type(request) is Request
        assert request==Request(self.host.m.run_id,self.host.pin,self.host.m.candidate_sha,
                                 self.host.m.inventory_sha256,self.host.m.checks[i],self.host.m.limits)
        return self.observations[i]


class Tests(unittest.TestCase):
    def setUp(self):
        self.h=Host()

    def aggregate(self,observations=None,reviews=(),**kwargs):
        h=self.h
        args=dict(manifest=h.m,approval=h.approval,state=h.state,
                  observations=h.clean if observations is None else observations,
                  reviews=reviews,regression=h.regression)
        args.update(kwargs)
        return aggregate(**args)

    def run_fake(self,host=None,observations=None,reviews=(),reader=None,adapter=None,**kwargs):
        h=host or self.h
        f=adapter or Fake(h,observations)
        reader=reader or Reader(h.state)
        args=dict(manifest=h.m,approval=h.approval,reader=reader,adapter=f,
                  reviews=reviews,regression=h.regression)
        args.update(kwargs)
        r=FakeGateRun().run(**args)
        return r,f,reader

    def assert_hold(self,r,reason=None):
        self.assertEqual(r.status,"HOLD")
        if reason:self.assertEqual(r.reason,reason)
        self.assertEqual(tuple(x.check_id for x in r.checks),ORDER)
        self.assertTrue(r.synthetic_only)
        self.assertFalse(r.product_coverage_verified)
        self.assertFalse(r.operational_authority)

    def assert_zero(self,r,f,reason=None):
        self.assert_hold(r,reason)
        self.assertEqual(f.calls,[])
        for s in r.checks:
            self.assertEqual(s.status,"NOT_RUN")
            self.assertIsNone(s.finding_count)
            self.assertIsNone(s.coverage_units)

    def test_G1_exact_independent_manifest_and_three_clean_pass(self):
        h=self.h
        self.assertEqual(manifest_digest(h.m),h.pin)
        self.assertEqual(h.pin,independent_pin(h.m))
        r=self.aggregate()
        self.assertEqual((r.status,r.reason),("PASS_SCOPED","COMPLETE"))
        self.assertEqual((r.manifest_sha256,r.candidate_sha,r.inventory_sha256),
                         (h.pin,h.m.candidate_sha,h.m.inventory_sha256))
        self.assertEqual(r.regression_reference_id,h.regression.reference_id)
        for i,s in enumerate(r.checks):
            self.assertEqual((s.check_id,s.status,s.finding_count,s.unresolved,s.confirmed,s.reviewed_false_positive),
                             (ORDER[i],"CLEAN",0,0,0,0))
            self.assertEqual((s.coverage_units,s.coverage_bytes),(h.m.checks[i].expected_units,h.m.checks[i].expected_bytes))
            self.assertEqual((s.expected_tool,s.expected_scope,s.expected_rules_or_advisory_sha256),
                             (TOOLS[i],SCOPES[i],h.m.checks[i].rules_or_advisory_sha256))
        self.assertEqual((r.checks[2].reference_units,r.checks[2].declaration_units),(23,2))
        self.assertFalse(r.operational_authority);self.assertFalse(r.product_coverage_verified)

    def test_G1_actual_three_ordered_fake_calls_once_then_aggregate(self):
        r,f,reader=self.run_fake()
        self.assertEqual(r,self.aggregate())
        self.assertEqual([x.check.check_id for x in f.calls],list(ORDER))
        self.assertEqual(reader.calls,4)
        self.assertEqual(len(f.calls),3)

    def test_G2_missing_duplicate_extra_reordered_inventory_holds(self):
        a,b,c=self.h.clean
        for obs in ((a,b),(a,a,c),(a,b,c,c),(b,a,c),[a,b,c]):
            with self.subTest(n=len(obs)):
                self.assert_hold(self.aggregate(observations=obs))
        for ids in (ORDER[:2],("SECRETS","SECRETS","DEPENDENCIES"),ORDER+("EXTRA",),ORDER[::-1]):
            r,f,_=self.run_fake(manifest=replace(self.h.m,required_check_ids=ids))
            self.assert_zero(r,f,"CHECK_INVENTORY")

    def test_G2_detached_approval_drift_expiry_and_candidate_mutation_zero(self):
        h=self.h
        for a in (None,True,replace(h.approval,manifest_sha256="d"*64),
                  replace(h.approval,approval_id="9"*32),
                  replace(h.approval,expiry=h.approval.expiry+1),
                  replace(h.approval,accepted=False)):
            r,f,_=self.run_fake(approval=a)
            self.assert_zero(r,f,"APPROVAL")
        r,f,_=self.run_fake(manifest=replace(h.m,candidate_sha="c"*40))
        self.assert_zero(r,f,"APPROVAL")
        r,f,_=self.run_fake(reader=Reader(replace(h.state,now=h.approval.expiry)))
        self.assert_zero(r,f,"EXPIRED")

    def test_G2_duplicate_observation_actual_second_callback_no_third(self):
        obs=(self.h.clean[0],self.h.clean[0],self.h.clean[2])
        r,f,_=self.run_fake(observations=obs)
        self.assert_hold(r)
        self.assertEqual([x.check.check_id for x in f.calls],["SECRETS","SAST"])
        self.assertEqual(r.checks[2].status,"NOT_RUN")
        self.assertIsNone(r.checks[2].finding_count)

    def test_G2_advisory_exact_seven_day_boundary_accepts_not_one_second_more(self):
        h=Host(replace(self.h.m,checks=(*self.h.m.checks[:2],replace(self.h.m.checks[2],advisory_as_of=NOW-WEEK))))
        r,f,_=self.run_fake(host=h)
        self.assertEqual(r.status,"PASS_SCOPED")
        self.assertEqual(len(f.calls),3)
        r,f,_=self.run_fake(host=h,reader=Reader(replace(h.state,now=NOW+1)))
        self.assert_zero(r,f,"ADVISORY_STALE")

    def test_G2_current_inventory_candidate_run_approval_binding_zero(self):
        for delta in ({"inventory_sha256":"e"*64},{"candidate_sha":"e"*40},
                      {"run_id":"d"*32},{"approval_id":"d"*32},{"manifest_sha256":"f"*64}):
            r,f,_=self.run_fake(reader=Reader(replace(self.h.state,**delta)))
            self.assert_zero(r,f,"ADMISSION")

    def test_G2_tool_rule_scope_coverage_binding_and_history_pin(self):
        o=self.h.clean[0]
        for delta in ({"version":"8.30.2"},{"tool":"SEMGREP"},{"executable_sha256":"e"*64},
                      {"rules_or_advisory_sha256":"e"*64},{"scope":"CANDIDATE_SNAPSHOT"},
                      {"coverage_sha256":"e"*64}):
            bad=replace(o,check=replace(o.check,**delta))
            r,f,_=self.run_fake(observations=(bad,*self.h.clean[1:]))
            self.assert_hold(r)
            self.assertEqual(len(f.calls),1)
            self.assertIsNone(r.checks[0].finding_count)
        bad=replace(self.h.m,checks=(replace(self.h.m.checks[0],scope="CANDIDATE_SNAPSHOT"),*self.h.m.checks[1:]))
        r,f,_=self.run_fake(manifest=bad)
        self.assert_zero(r,f,"MANIFEST")

    def test_G2_stale_future_or_missing_advisory_no_effect(self):
        for asof in (NOW-WEEK-1,NOW+1):
            h=Host(replace(self.h.m,checks=(*self.h.m.checks[:2],replace(self.h.m.checks[2],advisory_as_of=asof))))
            r,f,_=self.run_fake(host=h)
            self.assert_zero(r,f,"ADVISORY_STALE")
        h=Host(replace(self.h.m,checks=(*self.h.m.checks[:2],replace(self.h.m.checks[2],advisory_as_of=None))))
        r,f,_=self.run_fake(host=h)
        self.assert_zero(r,f,"MANIFEST")

    def test_G2_observation_wrong_candidate_inventory_approval_digest(self):
        o=self.h.clean[0]
        for delta in ({"candidate_sha":"e"*40},{"inventory_sha256":"e"*64},
                      {"manifest_sha256":"e"*64},{"run_id":"e"*32}):
            r,f,_=self.run_fake(observations=(replace(o,**delta),*self.h.clean[1:]))
            self.assert_hold(r,"EVIDENCE_BINDING")
            self.assertEqual(len(f.calls),1)

    def test_G3_free_isolation_unknown_false_stop_and_enforcement_zero(self):
        for name,reason in (("free_verified","FREE_UNKNOWN"),("isolation_verified","ISOLATION_UNKNOWN"),
                            ("enforcement_verified","ENFORCEMENT_UNKNOWN")):
            for value in (None,False,1):
                r,f,_=self.run_fake(reader=Reader(replace(self.h.state,**{name:value})))
                self.assert_zero(r,f,reason)
        for value in (None,True,0):
            r,f,_=self.run_fake(reader=Reader(replace(self.h.state,stop=value)))
            self.assert_zero(r,f,"STOP")
        for field,reason in (("free_verified","FREE_UNKNOWN"),("isolation_verified","ISOLATION_UNKNOWN")):
            h=Host(replace(self.h.m,**{field:None}))
            r,f,_=self.run_fake(host=h)
            self.assert_zero(r,f,reason)

    def test_G3_stop_or_drift_between_checks_no_second_call(self):
        h=self.h
        for second,reason in ((replace(h.state,stop=True),"STOP"),
                              (replace(h.state,inventory_sha256="e"*64),"ADMISSION"),
                              (replace(h.state,now=h.state.now-1),"ADMISSION"),
                              (replace(h.state,now=h.approval.expiry),"EXPIRED")):
            r,f,_=self.run_fake(reader=Reader(h.state,second))
            self.assert_hold(r,reason)
            self.assertEqual([x.check.check_id for x in f.calls],["SECRETS"])
            self.assertEqual(r.checks[0].finding_count,0)
            self.assertIsNone(r.checks[1].finding_count)

    def test_G3_stop_after_last_before_pass_holds(self):
        h=self.h
        r,f,_=self.run_fake(reader=Reader(h.state,h.state,h.state,replace(h.state,stop=True)))
        self.assert_hold(r,"STOP")
        self.assertEqual(len(f.calls),3)

    def test_G3_missing_ports_or_bad_state_refuses(self):
        r=FakeGateRun().run(self.h.m,self.h.approval,None,None,regression=self.h.regression)
        self.assert_hold(r,"ADAPTER_UNAVAILABLE")
        r,f,_=self.run_fake(reader=Reader(None))
        self.assert_zero(r,f,"ADMISSION")

    def failure(self,status,reason,cleanup=None,**delta):
        o=replace(self.h.clean[0],status=status,reason=reason,cleanup_verified=cleanup,
                  coverage=None,finding_count=None,findings=(),rss_bytes=None,output_bytes=None)
        return replace(o,**delta)

    def test_G4_unavailable_timeout_uncertain_stopped_null_and_no_replay(self):
        for status,reason,cleanup,expected in (
            ("UNAVAILABLE","TOOL_UNAVAILABLE",None,"UNAVAILABLE"),
            ("TIMEOUT","DEADLINE",True,"TIMEOUT"),
            ("TIMEOUT","DEADLINE",None,"UNCERTAIN"),
            ("STOPPED","STOP",False,"UNCERTAIN"),
            ("STOPPED","STOP",True,"STOPPED"),
            ("UNCERTAIN","EFFECT_UNKNOWN",None,"UNCERTAIN"),
            ("NOT_RUN","NOT_RUN",None,"NOT_RUN")):
            f=Fake(self.h,(self.failure(status,reason,cleanup),*self.h.clean[1:]))
            run=FakeGateRun()
            args=(self.h.m,self.h.approval,Reader(self.h.state),f)
            r=run.run(*args,regression=self.h.regression)
            self.assert_hold(r,"CHECK_INCOMPLETE")
            self.assertEqual(r.checks[0].status,expected)
            self.assertIsNone(r.checks[0].finding_count);self.assertIsNone(r.checks[0].coverage_units)
            self.assertEqual(len(f.calls),1)
            replay=run.run(*args,regression=self.h.regression)
            self.assert_hold(replay,"REPLAY")
            self.assertEqual(len(f.calls),1)

    def test_G4_noncomplete_must_not_claim_zero_findings(self):
        o=self.failure("UNAVAILABLE","TOOL_UNAVAILABLE",finding_count=0)
        r,f,_=self.run_fake(observations=(o,*self.h.clean[1:]))
        self.assert_hold(r,"INVALID_EVIDENCE")
        self.assertIsNone(r.checks[0].finding_count);self.assertEqual(len(f.calls),1)

    def test_G4_adapter_exception_unknown_effect_no_echo_no_retry(self):
        f=Fake(self.h,raise_at=0)
        run=FakeGateRun()
        r=run.run(self.h.m,self.h.approval,Reader(self.h.state),f,regression=self.h.regression)
        self.assert_hold(r,"EFFECT_UNKNOWN")
        self.assertEqual(r.checks[0].status,"UNCERTAIN")
        self.assertIsNone(r.checks[0].finding_count)
        self.assertNotIn("MUST_NOT_ECHO",repr(r))
        self.assert_hold(run.run(self.h.m,self.h.approval,Reader(self.h.state),f,regression=self.h.regression),"REPLAY")
        self.assertEqual(len(f.calls),1)

    def test_G4_completed_observation_missing_cleanup_unknown(self):
        o=replace(self.h.clean[0],cleanup_verified=None)
        r,f,_=self.run_fake(observations=(o,*self.h.clean[1:]))
        self.assert_hold(r,"CLEANUP_UNKNOWN")
        self.assertEqual(r.checks[0].status,"UNCERTAIN")
        self.assertIsNone(r.checks[0].finding_count)
        self.assertEqual(len(f.calls),1)

    def test_G5_false_positive_self_assertion_not_authority(self):
        f=Finding("a"*32,"R0001","HIGH","FALSE_POSITIVE")
        obs=(self.h.observation(0,(f,)),*self.h.clean[1:])
        r=self.aggregate(obs)
        self.assert_hold(r,"FINDINGS")
        self.assertEqual((r.checks[0].finding_count,r.checks[0].unresolved,r.checks[0].reviewed_false_positive),(1,1,0))

    def test_G5_bound_reviewed_false_positive_retained_count(self):
        f=Finding("a"*32,"R0001","HIGH","FALSE_POSITIVE")
        obs=(self.h.observation(0,(f,)),*self.h.clean[1:])
        review=self.h.review(0,f)
        r=self.aggregate(obs,(review,))
        self.assertEqual(r.status,"PASS_SCOPED")
        self.assertEqual((r.checks[0].status,r.checks[0].finding_count,r.checks[0].unresolved,r.checks[0].reviewed_false_positive),
                         ("FINDINGS",1,0,1))
        self.assertNotIn(f.local_id,repr(r))
        self.assertNotIn(review.rationale_ref_sha256,repr(r))
        rr,spy,_=self.run_fake(observations=obs,reviews=(review,))
        self.assertEqual(rr,r);self.assertEqual(len(spy.calls),3)

    def test_G5_confirmed_and_unresolved_block_even_with_review(self):
        f=Finding("a"*32,"R0001","HIGH","UNRESOLVED")
        g=Finding("b"*32,"R0002","LOW","UNRESOLVED")
        obs=(self.h.observation(0,(f,g)),*self.h.clean[1:])
        r=self.aggregate(obs,(self.h.review(0,f,"CONFIRMED"),))
        self.assert_hold(r,"FINDINGS")
        self.assertEqual((r.checks[0].finding_count,r.checks[0].confirmed,r.checks[0].unresolved),(2,1,1))

    def test_G5_review_mutations_duplicate_or_orphan_fail(self):
        f=Finding("a"*32,"R0001","HIGH","FALSE_POSITIVE")
        obs=(self.h.observation(0,(f,)),*self.h.clean[1:])
        good=self.h.review(0,f)
        for delta in ({"candidate_sha":"c"*40},{"rules_or_advisory_sha256":"c"*64},
                      {"inventory_sha256":"c"*64},{"finding_id":"c"*32},{"rule_id":"R0002"},
                      {"finding_sha256":"c"*64},{"reviewer_id":"0"*32},{"accepted":False},
                      {"rationale_ref_sha256":"0"*64},{"reviewed_at":NOW+1}):
            r=self.aggregate(obs,(replace(good,**delta),))
            self.assert_hold(r,"REVIEW")
        self.assert_hold(self.aggregate(obs,(good,good)),"REVIEW")
        self.assert_hold(self.aggregate(self.h.clean,(good,)),"REVIEW")

    def test_G5_invalid_review_retains_known_candidate_counts_and_never_echoes(self):
        f=Finding("a"*32,"R0001","HIGH","FALSE_POSITIVE")
        obs=(self.h.observation(0,(f,)),*self.h.clean[1:])
        bad=replace(self.h.review(0,f),rationale_code="SECRET_SENTINEL")
        r=self.aggregate(obs,(bad,))
        self.assert_hold(r,"REVIEW")
        self.assertEqual((r.checks[0].finding_count,r.checks[0].unresolved,r.checks[0].reviewed_false_positive),(1,1,0))
        self.assertNotIn("SECRET_SENTINEL",repr(r))
        rr,spy,_=self.run_fake(observations=obs,reviews=(bad,))
        self.assert_zero(rr,spy,"REVIEW")

    def test_G6_raw_extra_fields_and_arbitrary_text_rejected_no_echo(self):
        raw={"status":"CLEAN","raw":"SECRET_SENTINEL"}
        bad=replace(self.h.clean[0],reason="SECRET_SENTINEL")
        for observation in (raw,bad,replace(self.h.clean[0],status="SECRET_SENTINEL"),
                            replace(self.h.clean[0],findings=(raw,),finding_count=1,status="FINDINGS")):
            r,f,_=self.run_fake(observations=(observation,*self.h.clean[1:]))
            self.assert_hold(r)
            self.assertEqual(len(f.calls),1)
            self.assertNotIn("SECRET_SENTINEL",repr(r))
            self.assertIsNone(r.checks[0].finding_count)

    def test_G6_bad_metric_types_negative_nonfinite_and_limits(self):
        o=self.h.clean[0]
        for delta in ({"duration_ms":True},{"duration_ms":-1},{"duration_ms":math.inf},
                      {"rss_bytes":513*1024*1024},{"output_bytes":1024*1024+1},
                      {"finding_count":True},{"finding_count":1},{"cleanup_verified":1}):
            r,f,_=self.run_fake(observations=(replace(o,**delta),*self.h.clean[1:]))
            self.assert_hold(r)
            self.assertEqual(len(f.calls),1)
            self.assertIsNone(r.checks[0].finding_count)

    def test_G6_oversize_findings_and_duplicate_unknown_rule(self):
        f=Finding("a"*32,"R0001","HIGH","UNRESOLVED")
        for findings in ((f,)*1001,(f,f),(replace(f,rule_id="R9999"),),
                         (replace(f,local_id="SECRET_SENTINEL"),)):
            o=self.h.observation(0,findings)
            r,spy,_=self.run_fake(observations=(o,*self.h.clean[1:]))
            self.assert_hold(r)
            self.assertEqual(len(spy.calls),1)
            self.assertNotIn("SECRET_SENTINEL",repr(r))

    def test_G6_structured_size_cap_independent_of_reported_bytes(self):
        h=Host(replace(self.h.m,limits=replace(self.h.m.limits,output_bytes=512)))
        small_claim=replace(h.clean[0],output_bytes=64)
        r,f,_=self.run_fake(host=h,observations=(small_claim,*h.clean[1:]))
        self.assert_hold(r,"LIMIT")
        self.assertEqual(len(f.calls),1)

    def test_G6_manifest_caps_and_unknown_schema_refuse_before_callback(self):
        for limits in (replace(self.h.m.limits,parallel=2),
                       replace(self.h.m.limits,per_check_ms=120001),
                       replace(self.h.m.limits,files=100),
                       replace(self.h.m.limits,input_bytes=15000),
                       replace(self.h.m.limits,findings=True)):
            h=Host(replace(self.h.m,limits=limits))
            r,f,_=self.run_fake(host=h)
            self.assert_zero(r,f,"LIMIT")
        r,f,_=self.run_fake(manifest={"schema":1,"secret":"SECRET_SENTINEL"})
        self.assert_zero(r,f,"MANIFEST")
        self.assertNotIn("SECRET_SENTINEL",repr(r))

    def test_G6_cross_check_duplicate_and_unsorted_findings(self):
        f=Finding("a"*32,"R0001","HIGH","UNRESOLVED")
        g=Finding("b"*32,"R0001","HIGH","UNRESOLVED")
        obs=(self.h.observation(0,(f,)),self.h.observation(1,(f,)),self.h.clean[2])
        r,spy,_=self.run_fake(observations=obs)
        self.assert_hold(r,"INVALID_EVIDENCE")
        self.assertEqual(len(spy.calls),2)
        r,spy,_=self.run_fake(observations=(self.h.observation(0,(g,f)),*self.h.clean[1:]))
        self.assert_hold(r,"INVALID_EVIDENCE")
        self.assertEqual(len(spy.calls),1)

    def test_G7_incomplete_coverage_and_unresolved_dependency_hold(self):
        dep=self.h.clean[2]
        for delta in ({"units_checked":24},{"bytes_checked":999},{"references_checked":22},
                      {"declarations_checked":1},{"unresolved_dependencies":1},
                      {"unresolved_dependencies":None},{"coverage_sha256":"c"*64}):
            obs=(*self.h.clean[:2],replace(dep,coverage=replace(dep.coverage,**delta)))
            r=self.aggregate(obs)
            self.assert_hold(r,"COVERAGE")
            self.assertIsNone(r.checks[2].finding_count)
        o=replace(self.h.clean[0],coverage=None)
        r,f,_=self.run_fake(observations=(o,*self.h.clean[1:]))
        self.assert_hold(r,"COVERAGE")
        self.assertEqual(len(f.calls),1)

    def test_G7_regression_missing_mismatch_unaccepted_zero_calls(self):
        h=self.h
        for r in (None,True,replace(h.regression,candidate_sha="c"*40),
                  replace(h.regression,inventory_sha256="c"*64),
                  replace(h.regression,status="PENDING"),
                  replace(h.regression,accepted_at=NOW+1)):
            self.assert_hold(self.aggregate(regression=r),"REGRESSION")
            out,f,_=self.run_fake(regression=r)
            self.assert_zero(out,f,"REGRESSION")

    def test_G7_aggregate_deadline_limit_no_next_attempt(self):
        h=Host(replace(self.h.m,limits=replace(self.h.m.limits,per_check_ms=1000,aggregate_ms=2000)))
        observations=tuple(replace(o,duration_ms=1000) for o in h.clean)
        r,f,_=self.run_fake(host=h,observations=observations)
        self.assert_hold(r,"AGGREGATE_LIMIT")
        self.assertEqual(len(f.calls),2)
        rr=aggregate(h.m,h.approval,h.state,observations,regression=h.regression)
        self.assert_hold(rr,"AGGREGATE_LIMIT")

    def test_G8_identical_inputs_deterministic_order_immutable_no_effects(self):
        h=self.h
        f=Fake(h)
        r1=self.aggregate();r2=self.aggregate()
        self.assertEqual(r1,r2)
        self.assertEqual(independent_pin(r1),independent_pin(r2))
        self.assertEqual(f.calls,[])
        self.assertEqual(tuple(s.check_id for s in r1.checks),ORDER)
        with self.assertRaises(FrozenInstanceError):r1.status="HOLD"
        self.assertFalse(r1.operational_authority)
        self.assertEqual(set(asdict(r1)),{"status","reason","run_id","manifest_sha256",
            "candidate_sha","inventory_sha256","checks","regression_reference_id",
            "synthetic_only","product_coverage_verified","operational_authority"})

    def test_G8_consumed_attempt_even_on_initial_refusal(self):
        h=self.h;f=Fake(h);run=FakeGateRun()
        r=run.run(h.m,None,Reader(h.state),f,regression=h.regression)
        self.assert_zero(r,f,"APPROVAL")
        rr=run.run(h.m,h.approval,Reader(h.state),f,regression=h.regression)
        self.assert_zero(rr,f,"REPLAY")


if __name__=="__main__":
    unittest.main()
