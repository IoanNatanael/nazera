"""M-035 ranking policies, exact arithmetic and deterministic decision records."""
from dataclasses import replace
from itertools import permutations
import unittest
from resource_management import router as rt
from test_rm_router import candidate, request, task, policy, flag, K, D, MID, rm


class RankingTests(unittest.TestCase):
    def test_I3_T17_exact_policy_profiles(self):
        expected={rt.SelectionProfile.ECONOMY:(3500,1000,1500,3000,1000),rt.SelectionProfile.BALANCED:(5000,1500,1500,1000,1000),rt.SelectionProfile.MAX:(7500,1000,1000,0,500)}
        winners=[]
        for profile,weights in expected.items():
            t=task(selection_profile=profile); p=policy(profile)
            a=candidate(t,p,quality=7000,lat=0,headroom=10)
            b=candidate(t,p,name='model-B',quality=9500,lat=95,headroom=1)
            c=candidate(t,p,name='model-C',quality=10000,price=1)
            plan=rt.plan(request(a,b,c,t=t,p=p)); self.assertEqual(p.weights_basis_points,weights)
            self.assertEqual(len(plan.ranked_candidates),2)
            for z in plan.ranked_candidates:
                self.assertEqual(z.score_components[3].normalized,10000)
                self.assertEqual(z.weighted_score,sum(w*v.normalized for w,v in zip(weights,z.score_components)))
            winners.append(plan.selected_resource.key.native_id)
        self.assertEqual(winners,['model-A','model-A','model-B'])

    def test_I3_T18_exact_normalization(self):
        t=task(quality_requirements=()); p=policy(competency_dimension_weights=(('math',3333),('coding',6667)),latency_reference_ms=99,headroom_reference_operations=3)
        a=candidate(t,p,quality=8001,lat=20,headroom=2)
        x=rt.plan(request(a,t=t,p=p)).ranked_candidates[0]
        expected=( (8001*3333+1999*6667)//10000,10000,(79*10000)//99,10000,20000//3 )
        self.assertEqual(tuple(c.normalized for c in x.score_components),expected)
        self.assertEqual(x.weighted_score,sum(w*v for w,v in zip(p.weights_basis_points,expected)))
        self.assertTrue(0<=x.weighted_score<=100000000)
        b=candidate(t,p,lat=150,headroom=100); y=rt.plan(request(b,t=t,p=p)).ranked_candidates[0]
        self.assertEqual((y.score_components[2].normalized,y.score_components[4].normalized),(0,10000))

    def test_I3_T19_optional_unknown_no_renormalization(self):
        t=task(); p=policy(competency_dimension_weights=(('math',5000),('coding',5000)))
        a=candidate(t,p,profile_kw={'scores':(('math',8000),)},latency_samples=())
        x=rt.plan(request(a,t=t,p=p)).ranked_candidates[0]
        self.assertEqual(x.score_components[0].normalized,4000); self.assertIs(x.score_components[0].state,K.UNKNOWN)
        self.assertEqual(x.optional_quality_unknown,('coding',)); self.assertEqual(x.score_components[2].normalized,0)
        self.assertIs(x.score_components[2].state,K.UNKNOWN)
        self.assertEqual(x.weighted_score,sum(w*v.normalized for w,v in zip(p.weights_basis_points,x.score_components)))
        b=candidate(t,p,lat=0,profile_kw={'scores':(('math',8000),('coding',0))}); z=rt.plan(request(b,t=t,p=p)).ranked_candidates[0]
        self.assertIs(z.score_components[0].state,K.KNOWN); self.assertEqual(z.score_components[0].normalized,4000)
        self.assertEqual(z.score_components[2].normalized,10000)
        # Optional evidence that was once valid but is now expired must be
        # UNKNOWN rather than zero latency or a hard eligibility rejection.
        from resource_management import telemetry as tel
        from test_rm_i1_foundation import obs,AT
        early='2026-01-01T00:00:00.100Z'; cut='2026-01-01T00:00:00.250Z'
        samples=tuple(obs(value=5,unit=rm.Unit.MILLISECONDS,source_ref=f'old-{i}',valid_until=cut) for i in range(20))
        fresh=candidate(t,p,latency_samples=samples)
        old=tel.latency(samples,as_of=early,max_age_ms=1000,min_samples=20)
        expired=replace(fresh,latency_estimate=old)
        result=rt.plan(request(expired,t=t,p=p)); self.assertIs(result.decision_status,D.SELECTED)
        self.assertEqual(result.ranked_candidates[0].score_components[2].normalized,0)
        self.assertIs(result.ranked_candidates[0].score_components[2].state,K.UNKNOWN)
        forged=replace(fresh,telemetry_policy_digest='e'*64)
        self.assertIs(rt.plan(request(forged,t=t,p=p)).decision_status,D.BLOCKED)

    def test_I3_T20_permutation_tie_break(self):
        a,b,c=candidate(name='model-A'),candidate(name='model-B'),candidate(name='model-C',quality=9000,headroom=3,lat=20)
        ids={rt.plan(request(*cs)).decision_digest for cs in permutations((a,b,c))}
        self.assertEqual(len(ids),1)
        x=rt.plan(request(a,b)); self.assertEqual(x.selected_resource.key,a.descriptor.key); self.assertIs(x.decision_reason,rt.ReasonCode.CANONICAL_TIE_BREAK)
        # Balanced: +1000 Q contributes 5m, -5 operations H contributes -5m.
        x=rt.plan(request(a,c)); self.assertEqual(x.ranked_candidates[0].weighted_score,x.ranked_candidates[1].weighted_score)
        self.assertEqual(x.selected_resource.key,c.descriptor.key); self.assertIs(x.decision_reason,rt.ReasonCode.COMPETENCY_TIE_BREAK)

    def test_I3_T21_no_candidate_vs_blocked(self):
        self.assertIs(rt.plan(request()).decision_status,D.NO_CANDIDATE)
        a=candidate(dkw={'capabilities':('text',)},skw={'availability':flag(K.UNKNOWN)})
        x=rt.plan(request(a)); self.assertIs(x.decision_status,D.NO_CANDIDATE); self.assertIsNone(x.selected_resource)
        b=candidate(name='model-B',headroom=0); self.assertIs(rt.plan(request(b)).decision_status,D.BLOCKED)
        self.assertIs(rt.plan(request(a,b)).decision_status,D.BLOCKED)
        self.assertIs(rt.plan(request(candidate(name='model-C'),b)).decision_status,D.SELECTED)
        self.assertIs(rt.plan(request(ckw={'valid_until':MID})).decision_status,D.BLOCKED)

    def test_I3_R03_expired_global_deadline(self):
        from test_rm_i1_foundation import AT,END
        for deadline in (AT,MID):
            t=task(deadline=deadline)
            for cs in ((),(candidate(t),),(candidate(t,dkw={'capabilities':('text',)}),)):
                x=rt.plan(request(*cs,t=t))
                self.assertIs(x.decision_status,D.BLOCKED)
                self.assertIs(x.decision_reason,rt.ReasonCode.DEADLINE_INFEASIBLE)
                self.assertIsNone(x.selected_resource); self.assertEqual(x.ranked_candidates,())
                self.assertIsNone(x.valid_until)
        self.assertIs(rt.plan(request(t=task(deadline=END))).decision_status,D.NO_CANDIDATE)
        self.assertIs(rt.plan(request(t=task(deadline=K.NOT_APPLICABLE))).decision_status,D.NO_CANDIDATE)
        t=task(deadline=END); self.assertIs(rt.plan(request(candidate(t),t=t)).decision_status,D.SELECTED)

    def test_I3_R04_optional_unknown_justification(self):
        t=task(quality_requirements=()); p=policy(competency_dimension_weights=(('math',5000),('coding',5000)))
        def check(a,expected,missing):
            x=rt.plan(request(a,t=t,p=p)); self.assertIs(x.decision_status,D.SELECTED)
            z=x.ranked_candidates[0]; f=z.filter_results[12]; q=z.score_components[0]
            self.assertIs(f.status,rt.FilterStatus.PASS); self.assertIs(f.reason,rt.ReasonCode.OPTIONAL_UNKNOWN)
            self.assertIn(rt.ReasonCode.OPTIONAL_UNKNOWN,z.reason_codes)
            self.assertIs(q.state,K.UNKNOWN); self.assertIs(q.reason,rt.ReasonCode.OPTIONAL_UNKNOWN)
            self.assertEqual(q.normalized,expected); self.assertEqual(z.optional_quality_unknown,missing)
            self.assertEqual(z.weighted_score,sum(w*v.normalized for w,v in zip(p.weights_basis_points,z.score_components)))
            return x
        a=candidate(t,p); x=check(replace(a,profile=K.UNKNOWN),0,('coding','math'))
        check(candidate(t,p,profile_kw={'scores':(('math',8000),)}),4000,('coding',))
        known=rt.plan(request(a,t=t,p=p)); self.assertIs(known.ranked_candidates[0].score_components[0].state,K.KNOWN)
        self.assertNotEqual(x.decision_digest,known.decision_digest)
        tool=candidate(t,p,kind=rm.ResourceKind.TOOL,provider='builtin',name='calc')
        z=rt.plan(request(tool,t=t,p=p)).ranked_candidates[0]
        self.assertIs(z.filter_results[12].status,rt.FilterStatus.NOT_APPLICABLE)
        self.assertIs(z.filter_results[12].reason,rt.ReasonCode.OPTIONAL_NOT_APPLICABLE)
        self.assertIs(z.score_components[0].state,K.NOT_APPLICABLE); self.assertEqual(z.optional_quality_unknown,())
        t=task(); z=rt.plan(request(replace(candidate(t),profile=K.UNKNOWN),t=t))
        self.assertIs(z.decision_status,D.BLOCKED)
        self.assertIs(z.candidate_assessments[0].filter_results[12].status,rt.FilterStatus.UNKNOWN)

    def test_I3_T22_justification_fingerprint(self):
        a,b=candidate(),candidate(name='model-B',price=1)
        r=request(a,b); x=rt.plan(r); self.assertEqual(x,rt.plan(request(b,a)))
        self.assertEqual(x.request_digest,r.task_requirements.request_digest); self.assertEqual(x.policy_digest,r.ranking_policy.policy_digest)
        self.assertEqual(len(x.decision_digest),64); self.assertEqual(x.plan_id,'plan-'+x.decision_digest)
        self.assertEqual(len(x.snapshot_refs),2); self.assertTrue(all(v.evidence_refs for v in x.candidate_assessments))
        self.assertEqual((x.ranked_candidates[0].p50_ms,x.ranked_candidates[0].p95_ms),(20,20))
        self.assertNotEqual(x.decision_digest,rt.plan(request(a,b,ckw={'source_ref':'new-source'})).decision_digest)
        self.assertEqual(rt.contract_record(x)['informational_only'],True)
        self.assertNotIn('lease',rt.contract_record(x)); self.assertNotIn('receipt',rt.contract_record(x))
