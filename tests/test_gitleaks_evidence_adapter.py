"""NZ396 — synthetic typed evidence, real NZ380 aggregate, no raw scan data.

Independent fixtures use literal documented pin values, separate witness IDs,
the original NZ380 Host/independent_pin helpers and exact expected decisions.
No file scanning, external process, actual credentials, scanner or model.
"""
from dataclasses import asdict, replace, fields
import hashlib
import json
import unittest

import product_security_gate as gate
import gitleaks_evidence_adapter as adapter
from test_product_security_gate import Host, make_manifest, independent_pin, NOW, h

EXE="17157e2ee8b76fc8b1d8bee607a250e34b8a8023c8bc81822d4b5ee4d78fcb7c"
RULES="e163e53b9e7e8a8511e77271e2b323ed057759542a6d988258afe3a1fa329caf"
PRIVATE_SENTINEL="SYNTHETIC_PRIVATE_SENTINEL_DO_NOT_ECHO"


def independent_bytes(value):
    return json.dumps(asdict(value),ensure_ascii=True,sort_keys=True,
                      separators=(",",":"),allow_nan=False).encode("ascii")


class Fixture:
    def __init__(self,count=0,manifest=None):
        m=manifest or make_manifest()
        spec=replace(m.checks[0],executable_sha256=EXE,rules_or_advisory_sha256=RULES)
        self.host=Host(replace(m,checks=(spec,*m.checks[1:])))
        m=self.host.m
        self.b=adapter.Binding(1,m.run_id,"9"*32,m.repository_id,m.base_sha,
            m.candidate_sha,m.inventory_sha256,self.host.pin,m.approval_id,
            "SECRETS","GITLEAKS","8.30.1","GIT_HISTORY",EXE,RULES,spec.coverage_sha256)
        self.result=adapter.RedactedResult(self.b,count,tuple(adapter.RedactedFinding(
            i,"R0001" if i%2 else "R0002") for i in range(1,count+1)))
        raw=independent_bytes(self.result)
        self.digest=hashlib.sha256(raw).hexdigest()
        self.execution=adapter.HostExecution(self.b,"a"*32,"COMPLETE","STARTED",
            1 if count else 0,200,100_000,len(raw),self.digest)
        self.rules=adapter.RuleWitness(self.b,"b"*32,"8.30.1",EXE,RULES,RULES,
            "EXACT_TAGGED_TOML",0,0,0,False,
            (adapter.RuleAlias("R0001","HIGH"),adapter.RuleAlias("R0002","MEDIUM")))
        self.history=adapter.HistoryWitness(self.b,"c"*32,m.inventory_sha256,spec.coverage_sha256,
            spec.expected_units,spec.expected_bytes,True,False,False,0,0,True,True,True,True)
        self.cleanup=adapter.CleanupWitness(self.b,"d"*32,"VERIFIED_IDLE")
        # Independent assigned IDs deliberately reversed so adapter must sort.
        self.identifiers=adapter.OpaqueRegistry(self.b,"e"*32,self.digest,
            "HOST_ASSIGNED_OPAQUE",tuple(adapter.OpaqueEntry(f.ordinal,f.rule_id,
            ("%032x"%(count+100-f.ordinal))) for f in self.result.findings))

    def projection(self,**kwargs):
        args=dict(manifest=self.host.m,approval=self.host.approval,admission=self.host.state,
            execution=self.execution,result=self.result,rules=self.rules,history=self.history,
            cleanup=self.cleanup,identifiers=self.identifiers)
        args.update(kwargs)
        return adapter.project(**args)

    def report(self,projection,reviews=(),**kwargs):
        args=dict(manifest=self.host.m,approval=self.host.approval,state=self.host.state,
            observations=(projection.observation,*self.host.clean[1:]),
            regression=self.host.regression,reviews=reviews)
        args.update(kwargs)
        return gate.aggregate(**args)

    def incomplete(self,outcome,start="STARTED",**kwargs):
        changes=dict(outcome=outcome,start_state=start,exit_code=None,
                     output_bytes=None,redacted_sha256=None)
        changes.update(kwargs)
        return replace(self.execution,**changes)


class Untouched:
    """Any dereference/serialization of an input is a failure of ordering."""
    def __getattribute__(self,name):
        raise AssertionError("unapproved input was inspected")
    def __repr__(self):
        raise AssertionError("unapproved input was echoed")
    def __eq__(self,other):
        raise AssertionError("unapproved input was compared")


class EvidenceTests(unittest.TestCase):
    def assert_hold(self,f,projection,diagnostic,status="INVALID",reason=None):
        o=projection.observation
        self.assertIs(type(o),gate.Observation)
        self.assertEqual((o.status,projection.diagnostic),(status,diagnostic))
        self.assertIsNone(o.finding_count)
        self.assertIsNone(o.coverage)
        self.assertEqual(o.findings,())
        if reason:self.assertEqual(o.reason,reason)
        report=f.report(projection)
        self.assertEqual(report.status,"HOLD")
        self.assertIsNone(report.checks[0].finding_count)
        self.assertIsNone(report.checks[0].coverage_units)
        self.assertTrue(report.synthetic_only)
        self.assertFalse(report.product_coverage_verified)
        self.assertFalse(report.operational_authority)
        self.assertNotIn(PRIVATE_SENTINEL,json.dumps(asdict(report)))
        return report

    def test_clean_complete_verified_history_actual_aggregate(self):
        f=Fixture()
        p=f.projection()
        o=p.observation
        self.assertEqual((o.status,o.reason,p.diagnostic),("CLEAN","COMPLETE","COMPLETE"))
        self.assertEqual((o.finding_count,o.findings,o.cleanup_verified),(0,(),True))
        self.assertEqual(o.check,f.host.m.checks[0])
        self.assertEqual(o.coverage,gate.Coverage(f.b.coverage_sha256,80,10000,None,None,None))
        self.assertEqual((o.duration_ms,o.rss_bytes,o.output_bytes),(200,100000,len(independent_bytes(f.result))))
        r=f.report(p)
        self.assertEqual((r.status,r.reason),("PASS_SCOPED","COMPLETE"))
        self.assertTrue(r.synthetic_only)
        self.assertFalse(r.product_coverage_verified)
        self.assertFalse(r.operational_authority)
        self.assertEqual(r.checks[0].finding_count,0)

    def test_findings_retained_sorted_opaque_registry_and_unresolved(self):
        f=Fixture(2)
        p=f.projection()
        o=p.observation
        self.assertEqual((o.status,o.finding_count,p.diagnostic),("FINDINGS",2,"FINDINGS"))
        self.assertEqual(o.findings,(gate.Finding("%032x"%100,"R0002","MEDIUM","UNRESOLVED"),
                                     gate.Finding("%032x"%101,"R0001","HIGH","UNRESOLVED")))
        r=f.report(p)
        self.assertEqual((r.status,r.reason),("HOLD","FINDINGS"))
        self.assertEqual((r.checks[0].finding_count,r.checks[0].unresolved,
                          r.checks[0].reviewed_false_positive),(2,2,0))
        data=json.dumps(asdict(r))
        for entry in f.identifiers.entries:self.assertNotIn(entry.local_id,data)
        self.assertNotIn("R0001",data)
        self.assertNotIn("R0002",data)

    def test_independent_reviewer_only_can_dispose_retained_finding(self):
        f=Fixture(1);p=f.projection()
        finding=p.observation.findings[0]
        self.assertEqual(finding.disposition,"UNRESOLVED")
        review=f.host.review(0,finding)
        r=f.report(p,(review,))
        self.assertEqual((r.status,r.reason),("PASS_SCOPED","COMPLETE"))
        self.assertEqual((r.checks[0].finding_count,r.checks[0].reviewed_false_positive),(1,1))
        self.assertEqual(f.report(p,(replace(review,finding_sha256="f"*64),)).status,"HOLD")
        self.assertEqual(f.report(p,(f.host.review(0,finding,decision="CONFIRMED"),)).status,"HOLD")
        self.assertEqual(p.observation.findings[0].disposition,"UNRESOLVED")

    def test_deterministic_repeat_no_mutation_and_no_authority(self):
        f=Fixture(2)
        inputs=(f.result,f.execution,f.rules,f.history,f.cleanup,f.identifiers)
        before=tuple(independent_bytes(x) for x in inputs)
        x=f.projection();y=f.projection()
        self.assertEqual(x,y)
        self.assertEqual(tuple(independent_bytes(v) for v in inputs),before)
        self.assertEqual(f.report(x),f.report(y))
        self.assertEqual({x.name for x in fields(adapter.Projection)},{"observation","diagnostic"})

    def test_no_execution_witness_does_not_read_output(self):
        f=Fixture()
        p=f.projection(execution=None,result=Untouched(),identifiers=Untouched())
        self.assert_hold(f,p,"EXECUTION_UNKNOWN","UNCERTAIN","EFFECT_UNKNOWN")

    def test_unavailable_not_run_and_failed_exit_are_distinct(self):
        f=Fixture()
        for outcome,start,exitcode,diag,status,reason in (
            ("UNAVAILABLE","NOT_STARTED",None,"TOOL_UNAVAILABLE","UNAVAILABLE","TOOL_UNAVAILABLE"),
            ("NOT_RUN","NOT_STARTED",None,"NOT_RUN","NOT_RUN","NOT_RUN"),
            ("FAILED","STARTED",2,"TOOL_FAILURE","INVALID","INVALID_EVIDENCE"),
            ("FAILED","STARTED",1,"TOOL_FAILURE","INVALID","INVALID_EVIDENCE")):
            with self.subTest(outcome=outcome,exitcode=exitcode):
                p=f.projection(execution=f.incomplete(outcome,start,exit_code=exitcode),
                    result=Untouched(),identifiers=Untouched(),history=Untouched(),rules=Untouched())
                self.assert_hold(f,p,diag,status,reason)

    def test_timeout_and_stop_positive_cleanup_preserve_terminal(self):
        f=Fixture(1)
        for outcome,reason in (("TIMEOUT","DEADLINE"),("STOPPED","STOP")):
            p=f.projection(execution=f.incomplete(outcome),result=Untouched())
            self.assert_hold(f,p,outcome,outcome,reason)
            self.assertTrue(p.observation.cleanup_verified)

    def test_timeout_stop_and_complete_with_missing_cleanup_uncertain(self):
        f=Fixture()
        for outcome in ("TIMEOUT","STOPPED","COMPLETE"):
            x=f.execution if outcome=="COMPLETE" else f.incomplete(outcome)
            p=f.projection(execution=x,cleanup=None,result=Untouched())
            self.assert_hold(f,p,"CLEANUP_UNKNOWN","UNCERTAIN","CLEANUP_UNKNOWN")
            self.assertIsNone(p.observation.cleanup_verified)

    def test_unknown_effect_not_normalized_by_idle_cleanup(self):
        f=Fixture()
        p=f.projection(execution=f.incomplete("UNKNOWN","UNKNOWN"),result=Untouched())
        self.assert_hold(f,p,"EXECUTION_UNKNOWN","UNCERTAIN","EFFECT_UNKNOWN")

    def test_cleanup_negative_and_unknown_not_complete(self):
        f=Fixture()
        for kind,expected in (("NOT_CLEAN",False),("UNKNOWN",None)):
            p=f.projection(cleanup=replace(f.cleanup,disposition=kind),result=Untouched())
            self.assert_hold(f,p,"CLEANUP_UNKNOWN","UNCERTAIN","CLEANUP_UNKNOWN")
            self.assertIs(p.observation.cleanup_verified,expected)

    def test_exit_zero_nonzero_contradictions(self):
        for count,exitcode in ((0,1),(0,2),(1,0),(1,3),(1,-1)):
            with self.subTest(count=count,exitcode=exitcode):
                f=Fixture(count)
                self.assert_hold(f,f.projection(execution=replace(f.execution,exit_code=exitcode)),
                                 "EXIT_CONTRADICTION")
        f=Fixture()
        self.assert_hold(f,f.projection(execution=replace(f.execution,exit_code=None)),
                         "EXIT_CONTRADICTION")
        self.assert_hold(f,f.projection(execution=replace(f.execution,start_state="NOT_STARTED")),
                         "EXIT_CONTRADICTION")

    def test_stop_before_any_witness_read_and_unknown_stop(self):
        f=Fixture()
        for stop,status,reason in ((True,"STOPPED","STOP"),(None,"UNCERTAIN","EFFECT_UNKNOWN")):
            a=replace(f.host.state,stop=stop)
            p=f.projection(admission=a,execution=Untouched(),result=Untouched(),
                           history=Untouched(),rules=Untouched(),cleanup=Untouched(),identifiers=Untouched())
            self.assertEqual((p.observation.status,p.observation.reason,p.diagnostic),
                             (status,reason,"ADMISSION_STOP"))
            r=f.report(p,state=a)
            self.assertEqual((r.status,r.reason),("HOLD","STOP"))
            self.assertIsNone(r.checks[0].finding_count)

    def test_detached_admission_invalid_before_any_output(self):
        f=Fixture()
        for state,reason in ((replace(f.host.state,now=f.host.m.expiry),"EXPIRED"),
            (replace(f.host.state,free_verified=None),"FREE_UNKNOWN"),
            (replace(f.host.state,isolation_verified=False),"ISOLATION_UNKNOWN"),
            (replace(f.host.state,enforcement_verified=None),"ENFORCEMENT_UNKNOWN"),
            (replace(f.host.state,candidate_sha="d"*40),"ADMISSION")):
            with self.assertRaises(gate.GateError) as err:
                f.projection(admission=state,execution=Untouched(),result=Untouched())
            self.assertEqual(err.exception.reason,reason)
            self.assertEqual(gate.aggregate(f.host.m,f.host.approval,state,f.host.clean,
                                           regression=f.host.regression).status,"HOLD")
        with self.assertRaises(gate.GateError) as err:
            f.projection(approval=replace(f.host.approval,manifest_sha256="f"*64),
                         execution=Untouched(),result=Untouched())
        self.assertEqual(err.exception.reason,"APPROVAL")

    def test_manifest_fixed_version_tool_scope_and_candidate_exec_pin(self):
        f=Fixture()
        m=f.host.m
        for changes in (dict(version="8.30.2"),dict(tool="GITLEAKS_OTHER"),dict(scope="OTHER")):
            invalid=replace(m,checks=(replace(m.checks[0],**changes),*m.checks[1:]))
            with self.assertRaises(gate.GateError):
                f.projection(manifest=invalid,execution=Untouched())
        # Valid NZ380 spec but not this exact adapter candidate pin: reject.
        for change in (dict(executable_sha256=h("archive is not exe")),dict(rules_or_advisory_sha256=h("other rules"))):
            other=Host(replace(m,checks=(replace(m.checks[0],**change),*m.checks[1:])))
            p=f.projection(manifest=other.m,approval=other.approval,admission=other.state,
                           execution=Untouched(),result=Untouched())
            self.assertEqual((p.diagnostic,p.observation.status),("RULE_BINDING","INVALID"))
            self.assertEqual(gate.aggregate(other.m,other.approval,other.state,
                (p.observation,*other.clean[1:]),regression=other.regression).status,"HOLD")

    def test_binding_each_manifest_identity_and_all_witnesses(self):
        f=Fixture(1)
        changes=(("schema",True),("run_id","1"*31+"2"),("repository_id","3"*32),
            ("base_sha","c"*40),("candidate_sha","a"*40),("inventory_sha256","a"*64),
            ("manifest_sha256","a"*64),("approval_id","a"*32),("check_id","SAST"),
            ("tool","SEMGREP"),("version","8.30.2"),("scope","CANDIDATE_SNAPSHOT"),
            ("executable_sha256","a"*64),("rules_sha256","a"*64),("coverage_sha256","a"*64))
        for attr,value in changes:
            with self.subTest(attr=attr):
                wrong=replace(f.b,**{attr:value})
                self.assert_hold(f,f.projection(execution=replace(f.execution,binding=wrong)),
                                 "EVIDENCE_BINDING")
        # Cross-execution evidence may be well-formed but is not this attempt.
        wrong=replace(f.b,execution_id="f"*32)
        for name in ("result","rules","history","cleanup","identifiers"):
            with self.subTest(witness=name):
                self.assert_hold(f,f.projection(**{name:replace(getattr(f,name),binding=wrong)}),
                                 "EVIDENCE_BINDING")

    def test_duplicate_witness_identity_and_wrong_shape(self):
        f=Fixture()
        self.assert_hold(f,f.projection(history=replace(f.history,witness_id=f.rules.witness_id)),
                         "EVIDENCE_BINDING")
        self.assert_hold(f,f.projection(cleanup=replace(f.cleanup,witness_id=f.execution.witness_id)),
                         "EVIDENCE_BINDING")
        self.assert_hold(f,f.projection(execution={"outcome":"COMPLETE"}),"INVALID_EVIDENCE")

    def test_rule_witness_exact_effective_config_and_source(self):
        f=Fixture(1)
        for attr,value in (("observed_version","8.30.2"),("observed_executable_sha256","a"*64),
            ("effective_rules_sha256","a"*64),("tagged_source_sha256","a"*64),
            ("source","EMBEDDED_ASSUMED")):
            self.assert_hold(f,f.projection(rules=replace(f.rules,**{attr:value})), "RULE_BINDING")
        for attr,value in (("overrides",1),("ignores",1),("baselines",1),
                           ("diagnostics_enabled",True),("overrides",None),("ignores",False)):
            self.assert_hold(f,f.projection(rules=replace(f.rules,**{attr:value})), "RULES_UNVERIFIED")
        self.assert_hold(f,f.projection(rules=None,result=Untouched()),"RULES_UNVERIFIED")

    def test_rule_alias_inventory_duplicate_unknown_order_and_severity(self):
        f=Fixture(2)
        a,b=f.rules.aliases
        for aliases in ((a,a),(b,a),(a,replace(b,rule_id="R9999")),
                        (a,replace(b,severity="UNKNOWN")),(a,),[a,b]):
            self.assert_hold(f,f.projection(rules=replace(f.rules,aliases=aliases)), "RULE_BINDING")

    def test_zero_findings_unknown_history_does_not_establish_coverage(self):
        f=Fixture()
        for history in (None,replace(f.history,all_approved_refs=None),
                        replace(f.history,units_checked=None),
                        replace(f.history,observed_coverage_sha256=None),
                        replace(f.history,skipped_units=None),replace(f.history,egress_denied=None)):
            self.assert_hold(f,f.projection(history=history,result=Untouched()),"COVERAGE_UNKNOWN")

    def test_partial_shallow_skipped_missing_and_unsafe_git_config(self):
        f=Fixture()
        for attr,value in (("all_approved_refs",False),("shallow",True),("partial",True),
            ("missing_units",1),("skipped_units",1),("units_checked",79),("bytes_checked",9999),
            ("lazy_fetch_disabled",False),("git_config_locked",False),("hooks_disabled",False),
            ("egress_denied",False)):
            with self.subTest(attr=attr):
                p=f.projection(history=replace(f.history,**{attr:value}),result=Untouched())
                self.assert_hold(f,p,"COVERAGE_INCOMPLETE")
        for attr in ("observed_inventory_sha256","observed_coverage_sha256"):
            self.assert_hold(f,f.projection(history=replace(f.history,**{attr:"a"*64})),
                             "EVIDENCE_BINDING")

    def test_raw_dict_bytes_strings_and_arbitrary_metadata_refused_without_echo(self):
        f=Fixture(1)
        for raw in (PRIVATE_SENTINEL,PRIVATE_SENTINEL.encode(),
                    {"Secret":PRIVATE_SENTINEL,"File":"synthetic/private/path",
                     "Email":PRIVATE_SENTINEL,"Commit":PRIVATE_SENTINEL,
                     "Fingerprint":PRIVATE_SENTINEL,"Match":PRIVATE_SENTINEL},
                    Untouched()):
            p=f.projection(result=raw)
            self.assert_hold(f,p,"INVALID_EVIDENCE")
            self.assertNotIn(PRIVATE_SENTINEL,json.dumps(asdict(p)))
        r=f.result
        for raw in ({"ordinal":1,"rule_id":"R0001","disposition":"FALSE_POSITIVE"},
                    {"ordinal":1,"rule_id":"R0001","fingerprint":"f"*32}):
            self.assert_hold(f,f.projection(result=replace(r,findings=(raw,))),"INVALID_EVIDENCE")

    def test_malformed_finding_count_record_ordinals_and_unknown_rules(self):
        f=Fixture(2);r=f.result
        for count in (True,-1,None,1001):
            self.assert_hold(f,f.projection(result=replace(r,finding_count=count)),"LIMIT")
        for bad in (replace(r,finding_count=1),replace(r,findings=list(r.findings)),
                    replace(r,findings=(r.findings[0],r.findings[0])),
                    replace(r,findings=(replace(r.findings[0],ordinal=True),r.findings[1])),
                    replace(r,findings=(replace(r.findings[0],rule_id="R9999"),r.findings[1]))):
            self.assert_hold(f,f.projection(result=bad),"INVALID_EVIDENCE")

    def test_result_digest_and_observed_structured_bytes_bound(self):
        f=Fixture(1)
        self.assert_hold(f,f.projection(execution=replace(f.execution,redacted_sha256="f"*64)),
                         "EVIDENCE_BINDING")
        self.assert_hold(f,f.projection(execution=replace(f.execution,output_bytes=f.execution.output_bytes+1)),
                         "EVIDENCE_BINDING")
        tampered=replace(f.result,findings=(adapter.RedactedFinding(1,"R0002"),))
        self.assert_hold(f,f.projection(result=tampered),"EVIDENCE_BINDING")

    def test_identifier_provenance_registry_mapping_and_duplicate_id(self):
        f=Fixture(2);r=f.identifiers
        a,b=r.entries
        for bad in (None,replace(r,source="SECRET_DERIVED_FINGERPRINT"),
                    replace(r,redacted_sha256="a"*64),replace(r,entries=(a,)),
                    replace(r,entries=(a,replace(b,local_id=a.local_id))),
                    replace(r,entries=(a,replace(b,rule_id=a.rule_id))),
                    replace(r,entries=(b,a)),replace(r,entries=(a,replace(b,local_id="0"*32))),
                    replace(r,entries=(a,replace(b,local_id=PRIVATE_SENTINEL)))):
            p=f.projection(identifiers=bad)
            self.assert_hold(f,p,"IDENTIFIERS_UNVERIFIED")
            self.assertNotIn(PRIVATE_SENTINEL,json.dumps(asdict(p)))

    def test_aggregate_refuses_cross_check_duplicate_opaque_id(self):
        f=Fixture(1);p=f.projection()
        same=p.observation.findings[0]
        other=f.host.observation(1,(same,))
        r=f.report(p,observations=(p.observation,other,f.host.clean[2]))
        self.assertEqual((r.status,r.reason),("HOLD","INVALID_EVIDENCE"))

    def test_numeric_bool_negative_nonfinite_and_limits(self):
        f=Fixture()
        for attr,val in (("duration_ms",True),("duration_ms",-1),("duration_ms",120001),
                         ("rss_bytes",float("nan")),("rss_bytes",512*1024**2+1),
                         ("output_bytes",float("inf")),("output_bytes",1024**2+1)):
            self.assert_hold(f,f.projection(execution=replace(f.execution,**{attr:val})),"LIMIT")
        for attr in ("duration_ms","rss_bytes","output_bytes"):
            self.assert_hold(f,f.projection(execution=replace(f.execution,**{attr:None})),
                             "EXIT_CONTRADICTION")
        self.assert_hold(f,f.projection(history=replace(f.history,units_checked=True)),
                         "COVERAGE_INCOMPLETE")
        self.assert_hold(f,f.projection(history=replace(f.history,all_approved_refs=1)),
                         "INVALID_EVIDENCE")

    def test_record_limit_and_structured_output_cap_actual_gate(self):
        template=make_manifest()
        f=Fixture(3,replace(template,limits=replace(template.limits,findings=2)))
        self.assert_hold(f,f.projection(),"LIMIT")
        # Large but bounded redacted list: the output pin is over approved cap.
        # Neither the redacted metadata nor candidate Observation is accepted.
        f=Fixture(1000,replace(template,limits=replace(template.limits,output_bytes=4096)))
        self.assert_hold(f,f.projection(),"LIMIT")
        # Valid redacted fixture bytes may fit but projected findings with IDs
        # and severities exceed the same approved output cap.
        f=Fixture(100,replace(template,limits=replace(template.limits,output_bytes=10000)))
        self.assertLess(f.execution.output_bytes,10000)
        self.assert_hold(f,f.projection(),"LIMIT")

    def test_output_budget_too_small_even_for_failure_record(self):
        template=make_manifest()
        f=Fixture(0,replace(template,limits=replace(template.limits,output_bytes=1)))
        with self.assertRaises(gate.GateError) as err:
            f.projection()
        self.assertEqual(err.exception.reason,"LIMIT")
        r=gate.aggregate(f.host.m,f.host.approval,f.host.state,(),
                         regression=f.host.regression)
        self.assertEqual((r.status,r.reason),("HOLD","CHECK_INVENTORY"))
        self.assertIsNone(r.checks[0].finding_count)

    def test_incomplete_unknown_metrics_remain_unknown_and_empty_registry_required(self):
        f=Fixture()
        p=f.projection(execution=f.incomplete("TIMEOUT",duration_ms=None,rss_bytes=None),
                       result=Untouched(),identifiers=Untouched())
        self.assert_hold(f,p,"TIMEOUT","TIMEOUT","DEADLINE")
        self.assertIsNone(p.observation.duration_ms)
        self.assertIsNone(p.observation.rss_bytes)
        self.assertIsNone(p.observation.output_bytes)
        self.assertIsNone(f.report(p).checks[0].duration_ms)
        self.assert_hold(f,f.projection(identifiers=None),"IDENTIFIERS_UNVERIFIED")

    def test_exact_max_findings_valid_and_count_retained(self):
        f=Fixture(1000)
        p=f.projection()
        self.assertEqual((p.observation.status,p.observation.finding_count),("FINDINGS",1000))
        self.assertEqual(len({x.local_id for x in p.observation.findings}),1000)
        r=f.report(p)
        self.assertEqual((r.status,r.checks[0].finding_count,r.checks[0].unresolved),
                         ("HOLD",1000,1000))

    def test_aggregate_requires_independent_regression(self):
        f=Fixture();p=f.projection()
        r=f.report(p,regression=None)
        self.assertEqual((r.status,r.reason),("HOLD","REGRESSION"))
        self.assertFalse(r.operational_authority)


if __name__=="__main__":
    unittest.main()
