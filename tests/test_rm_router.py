"""M-035 families I3-T01..16. Synthetic fixtures only, no product startup."""
from dataclasses import replace
import unittest
from resource_management import router as rt, contracts as rm, capacity as cap, telemetry as tel, competency as comp
from resource_management.catalog import Catalog
from test_rm_i1_foundation import obs, descriptor, profile, snapshot, AT, MID, END, CFG, SETTINGS, SUITE

K=rm.KnowledgeState; R=rm.ResourceKind; D=rt.DecisionStatus; E=rt.EligibilityStatus
CAT='catalog-r1'; POL='policy-r1'; CUT='2026-01-01T00:00:00.750Z'
M=cap.Metric


def policy(selection=rt.SelectionProfile.BALANCED, **kw):
    weights={rt.SelectionProfile.ECONOMY:(3500,1000,1500,3000,1000),rt.SelectionProfile.BALANCED:(5000,1500,1500,1000,1000),rt.SelectionProfile.MAX:(7500,1000,1000,0,500)}
    d=dict(policy_id='synthetic-routing',policy_revision='routing-r1',profile=selection,
           weights_basis_points=weights[selection],competency_dimension_weights=(('math',10000),),required_suite=SUITE,
           competency_min_samples=2,latency_reference_ms=100,headroom_reference_operations=10,
           telemetry_policy=rt.TelemetryPolicy('M032-telemetry-qualification-r1',1000,20,1000))
    d.update(kw); return rt.RankingPolicy(**d)


def task(**kw):
    d=dict(task_id='task-1',mission_id='mission-1',role='worker',domain='engineering',required_capabilities=('math',),
           input_modalities=('text',),output_modalities=('text',),output_contract=('answer',),
           quality_requirements=(rt.QualityRequirement('math',6000,2),),data_class='PUBLIC',risk_class='LOW',
           deadline=K.NOT_APPLICABLE,selection_profile=rt.SelectionProfile.BALANCED)
    d.update(kw); return rt.TaskRequirements(**d)


def flag(value=True, **kw):
    if value is K.UNKNOWN: return obs(K.UNKNOWN,None,**kw)
    return obs(value=value,reason_code=rm.ReasonCode.NONE if value else rm.ReasonCode.UNAVAILABLE,**kw)


def projection(counter, n=10, *, expiry=END, unknown=False, **kw):
    u=counter.unit
    def o(v): return obs(value=v,unit=u,valid_until=expiry)
    d=dict(counter=counter,limit=o(n),consumed=o(0),remaining=obs(K.UNKNOWN,None,u,valid_until=expiry) if unknown else o(n),
           outstanding=o(0),basis=cap.AccountingBasis.INCLUDES_RESERVED_UNCERTAIN,policy_revision=POL)
    d.update(kw); return cap.QuotaProjection(**d)


def candidate(t=None,p=None,*,name='model-A',provider='synthetic',kind=R.MODEL_CLOUD,quality=8000,headroom=8,lat=20,
              dkw=None,skw=None,qkw=None,profile_kw=None,price=0,price_state=K.KNOWN,price_expiry=END,
              capacity_unknown=False,capacity_expiry=END,binding_expiry=END,now=MID,demand_kw=None,
              latency_samples=None,cooldown=None,scope=None):
    t=t or task(); p=p or policy(t.selection_profile)
    k=rm.ResourceKey(kind,provider,name); is_tool=kind is R.TOOL; llm=kind in rm.LLM_KINDS
    scopes=() if kind in (R.TOOL,R.MODEL_LOCAL) else (scope or rm.QuotaScope(provider,rm.ScopeKind.MODEL,'scope-'+name,k),)
    dest='local' if kind is R.MODEL_LOCAL else provider+':'+name
    dargs=dict(quota_scopes=scopes,route_mapping=rm.RouteMapping(dest,'route-r1'),
               model_family=K.NOT_APPLICABLE if is_tool else rm.ModelFamily('family-'+name,'family-r1','family-evidence'),
               context_limit=obs(value=100,unit=rm.Unit.TOKENS) if llm else obs(K.NOT_APPLICABLE,None,rm.Unit.TOKENS),
               output_limit=obs(value=50,unit=rm.Unit.TOKENS) if llm else obs(K.NOT_APPLICABLE,None,rm.Unit.TOKENS))
    dargs.update(dkw or {}); d=descriptor(k,**dargs)
    p_args=dict(model=k,resource_version=d.resource_version,settings_digest=d.settings_digest,profile_id='profile-'+name,
                scores=(('math',quality),('coding',10000-quality)))
    p_args.update(profile_kw or {})
    cp=K.NOT_APPLICABLE if is_tool else profile(**p_args)
    samples=latency_samples if latency_samples is not None else tuple(obs(value=lat,unit=rm.Unit.MILLISECONDS,source_ref=f'{name}-lat-{i}') for i in range(20))
    sargs=dict(snapshot_id='snap-'+provider+'-'+name,resource=k,resource_version=d.resource_version,catalog_revision=CAT,policy_revision=POL,
               permission=flag(),quotas=(),latency_observations=samples,approved_profile_ref=cp.profile_id if type(cp) is comp.CompetencyProfile else K.NOT_APPLICABLE)
    sargs.update(skw or {}); s=snapshot(**sargs)
    qargs=dict(resource_ref=rt.ResourceRef.of(d),qualification_ref=d.qualification_ref,qualified_capabilities=d.capabilities,
               output_contract=('answer',),deterministic_capabilities=('math',) if is_tool else (),observed_at=AT,valid_until=END,source_ref='qualification-fixture')
    qargs.update(qkw or {}); q=rt.QualificationEvidence(**qargs)
    da=dict(resource=k,version=d.resource_version,settings_digest=d.settings_digest,requests=t.requests,actions=1,calls=1,
            input_tokens=10 if llm else K.NOT_APPLICABLE,output_tokens=20 if llm else K.NOT_APPLICABLE,
            neurons=K.NOT_APPLICABLE,duration_ms=30,energy_mwh=K.UNKNOWN,ram_bytes=K.UNKNOWN,vram_bytes=K.UNKNOWN,concurrency=K.UNKNOWN)
    da.update(demand_kw or {}); demand=cap.ResourceDemand(**da)
    g=cap.CounterKey(cap.Layer.GRANT,'mission-grant',rm.Unit.REQUESTS,AT,END)
    l=cap.CounterKey(cap.Layer.LOCAL,'local-'+provider+'-'+name,rm.Unit.REQUESTS,AT,END)
    counters=(g,l)+tuple(cap.CounterKey(cap.Layer.SHARED if sc.kind is rm.ScopeKind.SHARED else cap.Layer.PROVIDER,'counter-'+sc.scope_id,rm.Unit.RPM,AT,END,sc) for sc in scopes)
    cr=cap.CapacityRequest(d,demand,tuple(cap.Requirement(c,M.REQUESTS,True) for c in counters),CAT,POL,True)
    ps=tuple(projection(c,100 if i==0 else headroom,expiry=capacity_expiry,unknown=capacity_unknown and i==1) for i,c in enumerate(counters))
    ce=cap.estimate_capacity((cr,),ps,as_of=now,catalog_revision=CAT,policy_revision=POL)
    bind=rt.DemandBinding.from_inputs(t,s,cr,ps,ce,method='synthetic-demand-r1',observed_at=AT,valid_until=binding_expiry)
    metrics=(M.REQUESTS,) if not llm else (M.INPUT_TOKENS,M.OUTPUT_TOKENS)
    def tariff(m):
        a=obs(price_state,price,rm.Unit.COST_MICROS,valid_until=price_expiry)
        return cap.TariffLine(m,rm.Tariff(rm.CostEstimate(a,'USD'),cap.metric_unit(m),1))
    pricing=cap.Pricing(k,d.resource_version,d.settings_digest,CAT,POL,'pricing-fixture',tuple(tariff(m) for m in metrics))
    cost=cap.estimate_cost(demand,pricing,required_metrics=metrics,catalog_revision=CAT,policy_revision=POL,as_of=now)
    latency=tel.latency(s.latency_observations,as_of=now,max_age_ms=p.telemetry_policy.max_age_ms,min_samples=p.telemetry_policy.min_samples)
    cd=cooldown if cooldown is not None else obs(value=0,unit=rm.Unit.MILLISECONDS)
    return rt.CandidateInput(d,s,q,cp,cr,ps,ce,bind,pricing,metrics,cost,latency,rt.fingerprint(p.telemetry_policy),cd)


def hardware_candidate(metric, observed, *, relation=None, n=16, consumed=0, remaining=None,
                       demand=8, expiry=END, observation_state=K.KNOWN, name='hardware-fixture',
                       projection_basis=cap.AccountingBasis.INCLUDES_RESERVED_UNCERTAIN, outstanding=0,
                       snapshot_observed_at=AT, extra_counter=False):
    """One exact local counter with explicitly described snapshot semantics."""
    field={M.RAM:'ram',M.VRAM:'vram',M.CONCURRENCY:'concurrency'}[metric]
    demand_field={M.RAM:'ram_bytes',M.VRAM:'vram_bytes',M.CONCURRENCY:'concurrency'}[metric]
    unit=cap.metric_unit(metric)
    observed_value=observed if observation_state in (K.KNOWN,K.ESTIMATED) else None
    a=candidate(name=name,provider='ollama',kind=R.MODEL_LOCAL,demand_kw={demand_field:demand},
                skw={field:obs(observation_state,observed_value,unit,valid_until=expiry,observed_at=snapshot_observed_at)})
    key=cap.CounterKey(cap.Layer.LOCAL,'hardware-'+name+'-'+metric.value,unit,AT,END)
    projection_args=dict(consumed=obs(value=consumed,unit=unit),remaining=obs(value=n-consumed if remaining is None else remaining,unit=unit),
                         outstanding=obs(value=outstanding,unit=unit),basis=projection_basis)
    prs=a.projections+(projection(key,n,**projection_args),)
    requirements=a.capacity_request.requirements+(cap.Requirement(key,metric,True),)
    if extra_counter:
        extra=cap.CounterKey(cap.Layer.GRANT,'hardware-grant-'+name,unit,AT,END)
        prs+=(projection(extra,32),); requirements+=(cap.Requirement(extra,metric,True),)
    cr=replace(a.capacity_request,requirements=requirements)
    ce=cap.estimate_capacity((cr,),prs,as_of=MID,catalog_revision=CAT,policy_revision=POL)
    b=rt.DemandBinding.from_inputs(task(),a.snapshot,cr,prs,ce,method='synthetic-demand-r1',observed_at=AT,valid_until=END)
    a=replace(a,capacity_request=cr,projections=prs,capacity_estimate=ce,demand_binding=b)
    if relation is not None:
        a=replace(a,hardware_bindings=(rt.HardwareBinding(key,metric,relation),))
    return a,key


def request(*cs,t=None,p=None,now=MID,ckw=None,catalog=None):
    t=t or task(); p=p or policy(t.selection_profile)
    catalog=catalog if catalog is not None else Catalog(tuple(c.descriptor for c in cs))
    refs=tuple(set(rt.ResourceRef.of(c.descriptor) for c in cs if type(rt.ResourceRef.of(c.descriptor)) is rt.ResourceRef))
    d=dict(mission_ref=t.mission_id,policy_revision=POL,restricted=True,free_only=True,allowed_resource_refs=refs,
           allowed_destinations=tuple(sorted({r.mapping.destination for r in refs})),allowed_capabilities=t.required_capabilities,
           data_class=t.data_class,risk_class=t.risk_class,observed_at=AT,valid_until=END,source_ref='host-projection-fixture',
           approved_profile_digests=tuple(c.profile.fingerprint() for c in cs if type(c.profile) is comp.CompetencyProfile))
    d.update(ckw or {}); return rt.RoutingRequest(t,rt.RoutingConstraints(**d),catalog,CAT,catalog.fingerprint(),cs,p,now)


def filter_result(plan,i):
    return next(f for f in plan.candidate_assessments[0].filter_results if f.filter_id==f'F{i:02}')


class RouterTests(unittest.TestCase):
    def assert_blocked(self,req,reason=None):
        p=rt.plan(req); self.assertIs(p.decision_status,D.BLOCKED); self.assertIsNone(p.selected_resource); self.assertEqual(p.ranked_candidates,())
        if reason is not None: self.assertTrue(reason is p.decision_reason or any(reason in a.reason_codes for a in p.candidate_assessments))
        return p

    def test_I3_T01_contracts_policies(self):
        c=candidate(); x=rt.plan(request(c)); self.assertIs(x.decision_status,D.SELECTED); self.assertEqual(x.contract_version,'router/1.0')
        self.assertEqual(rt.validate_policy(policy()),policy())
        for kw in (dict(weights_basis_points=(5000,1500,1500,0,2000)),dict(latency_reference_ms=0),dict(normalization_revision='bad'),dict(weights_basis_points=(True,1500,1500,1000,1000)),dict(competency_dimension_weights=(('math',1),))):
            with self.subTest(kw=kw),self.assertRaises(rm.ContractError): policy(**kw)
        with self.assertRaises(rm.ContractError): replace(request(c),contract_version='router/9')
        self.assert_blocked(request(c,p=policy(rt.SelectionProfile.MAX)),rt.ReasonCode.INVALID_POLICY)
        with self.assertRaises(rm.ContractError): task(requests=True)

    def test_I3_T02_exact_identity(self):
        a,b=candidate(),candidate(name='model-B')
        for bad in (replace(a,snapshot=b.snapshot),replace(a,profile=b.profile),replace(a,qualification=b.qualification),replace(a,pricing=b.pricing),replace(a,capacity_request=b.capacity_request)):
            with self.subTest(bad=bad):
                self.assert_blocked(request(bad))
        self.assert_blocked(request(a,ckw={'allowed_resource_refs':(rt.ResourceRef.of(b.descriptor),)}))
        self.assert_blocked(replace(request(a),catalog_reference='a'*64),rt.ReasonCode.IDENTITY_MISMATCH)
        # Duplicate key but distinct input: global conflict, not last-write-wins.
        self.assert_blocked(request(a,replace(a,latency_estimate=K.UNKNOWN)),rt.ReasonCode.IDENTITY_MISMATCH)
        self.assertIs(rt.plan(request(a,b)).decision_status,D.SELECTED)
        self.assert_blocked(request(a,b,catalog=Catalog((replace(a.descriptor,settings_revision='other'),b.descriptor))),rt.ReasonCode.IDENTITY_MISMATCH)

    def test_I3_T03_demand_binding(self):
        a=candidate(); t=task(task_id='other-task')
        self.assert_blocked(request(a,t=t),rt.ReasonCode.DEMAND_MISMATCH)
        for b in (replace(a.demand_binding,settings_digest='c'*64),replace(a.demand_binding,demand_digest='c'*64),replace(a.demand_binding,source_snapshot_ref='other')):
            self.assert_blocked(request(replace(a,demand_binding=b)),rt.ReasonCode.DEMAND_MISMATCH)
        # A forged/rebound positive estimate does not survive re-evaluation.
        fake=replace(a.capacity_estimate,repetitions=100)
        forged=rt.DemandBinding.from_inputs(task(),a.snapshot,a.capacity_request,a.projections,fake,method='synthetic-demand-r1',observed_at=AT,valid_until=END)
        self.assert_blocked(request(replace(a,capacity_estimate=fake,demand_binding=forged)),rt.ReasonCode.DEMAND_MISMATCH)
        t=task(minimum_output_tokens=30); self.assert_blocked(request(candidate(t),t=t),rt.ReasonCode.DEMAND_MISMATCH)
        self.assertIs(rt.plan(request(a)).decision_status,D.SELECTED)

    def test_I3_T04_filters_before_ranking(self):
        a=candidate(quality=6500); b=candidate(name='model-B',quality=9900,headroom=0)
        x=rt.plan(request(a,b)); self.assertEqual(x.selected_resource.key,a.descriptor.key)
        self.assertEqual(len(x.ranked_candidates),1)
        bad=next(v for v in x.candidate_assessments if v.resource_key==b.descriptor.key)
        self.assertIsNone(bad.weighted_score); self.assertEqual(bad.score_components,())
        self.assertEqual(rt.rank_candidates(request(a,b)),x.ranked_candidates)
        for arg in ((bad,),bad,x.ranked_candidates):
            with self.assertRaises(rm.ContractError): rt.rank_candidates(arg)
            with self.assertRaises(rm.ContractError): rt.RoutePlan(arg)
        with self.assertRaises(TypeError): replace(x,ranked_candidates=(bad,))

    def test_I3_T05_restricted_disabled(self):
        t=task(selection_profile=rt.SelectionProfile.MAX); p=policy(t.selection_profile)
        a=candidate(t,p,quality=9900,dkw={'administrative_state':rm.AdministrativeState.DISABLED})
        self.assert_blocked(request(a,t=t,p=p),rt.ReasonCode.ADMIN_DISABLED)
        a=candidate(t,p,quality=9900); self.assert_blocked(request(a,t=t,p=p,ckw={'allowed_resource_refs':()}),rt.ReasonCode.RESTRICTED)
        self.assert_blocked(request(a,t=t,p=p,ckw={'restricted':False}))
        b=candidate(t,p,name='local-A',provider='ollama',kind=R.MODEL_LOCAL,quality=6500)
        self.assertEqual(rt.plan(request(a,b,t=t,p=p,ckw={'allowed_resource_refs':(rt.ResourceRef.of(b.descriptor),)})).selected_resource.key,b.descriptor.key)

    def test_I3_T06_unknown_constraints_permissions(self):
        a=candidate(); self.assert_blocked(request(a,ckw={'allowed_resource_refs':K.UNKNOWN}))
        self.assert_blocked(request(a,ckw={'free_only':K.UNKNOWN}))
        for dkw,skw in (({'permitted':flag(K.UNKNOWN)},{}),({}, {'permission':flag(K.UNKNOWN)}),({'permitted':flag(False)},{})):
            x=candidate(dkw=dkw,skw=skw); self.assert_blocked(request(x))
        self.assert_blocked(request(a,ckw={'mission_ref':'wrong-mission'}))
        self.assertIs(rt.plan(request(a)).decision_status,D.SELECTED)

    def test_I3_T07_data_destination(self):
        a=candidate(); self.assert_blocked(request(a,ckw={'allowed_destinations':('other',)}),rt.ReasonCode.DATA_DESTINATION_DENIED)
        self.assert_blocked(request(a,ckw={'data_class':'PRIVATE'})); self.assert_blocked(request(a,ckw={'risk_class':'HIGH'}))
        t=task(data_class=K.UNKNOWN); self.assert_blocked(request(candidate(t),t=t))
        self.assertIs(rt.plan(request(a)).decision_status,D.SELECTED)

    def test_I3_T08_context_modalities_capabilities(self):
        for kw in ({'capabilities':('text',)},{'input_modalities':('image',)},{'output_modalities':('image',)},{'context_limit':obs(value=5,unit=rm.Unit.TOKENS)},{'output_limit':obs(value=5,unit=rm.Unit.TOKENS)}):
            a=candidate(dkw=kw,qkw={'deterministic_capabilities':()}); x=rt.plan(request(a)); self.assertIs(x.decision_status,D.NO_CANDIDATE)
        a=candidate(qkw={'output_contract':('different-output',)}); self.assert_blocked(request(a),rt.ReasonCode.UNQUALIFIED)
        self.assert_blocked(request(candidate(dkw={'context_limit':obs(K.UNKNOWN,None,rm.Unit.TOKENS)})))
        self.assertIs(rt.plan(request(candidate())).decision_status,D.SELECTED)

    def test_I3_T09_capacity_and_unknown(self):
        self.assert_blocked(request(candidate(headroom=0)),rt.ReasonCode.QUOTA_EXHAUSTED)
        self.assert_blocked(request(candidate(capacity_unknown=True)),rt.ReasonCode.CAPACITY_UNKNOWN)
        a=candidate(); self.assert_blocked(request(replace(a,capacity_estimate=K.UNKNOWN)))
        self.assert_blocked(request(replace(a,projections=a.projections[:-1])))
        self.assertEqual(rt.plan(request(a)).ranked_candidates[0].score_components[-1].normalized,8000)
        shared=rm.QuotaScope('synthetic',rm.ScopeKind.SHARED,'shared-test')
        self.assert_blocked(request(candidate(scope=shared),candidate(name='model-B',scope=shared,headroom=3)))
        self.assertIs(rt.plan(request(candidate(scope=shared),candidate(name='model-B',scope=shared))).decision_status,D.SELECTED)
        q=rm.QuotaObservation(a.descriptor.quota_scopes[0],obs(value=8,unit=rm.Unit.RPM),obs(value=8,unit=rm.Unit.RPM),obs(value=0,unit=rm.Unit.RPM))
        self.assert_blocked(request(candidate(skw={'quotas':(q,)})),rt.ReasonCode.DEMAND_MISMATCH)
        # Positive context-bound R2 quota extraction, plus foreign snapshot digest.
        original=a.projections[-1]
        if original.counter.scope is None: original=next(pr for pr in a.projections if pr.counter.scope is not None)
        q=rm.QuotaObservation(original.counter.scope,original.limit,original.consumed,original.remaining)
        good=candidate(skw={'quotas':(q,)})
        direct=next(pr for pr in good.projections if pr.counter.scope is not None)
        derived=cap.projection_from_snapshot(good.descriptor,good.snapshot,direct.counter,outstanding=direct.outstanding,basis=direct.basis,as_of=MID,catalog_revision=CAT,policy_revision=POL)
        def with_projection(pr):
            ps=tuple(pr if v.counter==pr.counter else v for v in good.projections)
            ce=cap.estimate_capacity((good.capacity_request,),ps,as_of=MID,catalog_revision=CAT,policy_revision=POL)
            b=rt.DemandBinding.from_inputs(task(),good.snapshot,good.capacity_request,ps,ce,method='synthetic-demand-r1',observed_at=AT,valid_until=END)
            return replace(good,projections=ps,capacity_estimate=ce,demand_binding=b)
        self.assertIs(rt.plan(request(with_projection(derived))).decision_status,D.SELECTED)
        foreign=replace(derived,snapshot_context=replace(derived.snapshot_context,snapshot_digest='f'*64))
        self.assert_blocked(request(with_projection(foreign)),rt.ReasonCode.DEMAND_MISMATCH)
        # A candidate cannot use another model's sufficient estimate even after rebinding a digest.
        b=candidate(name='model-B',headroom=0)
        fake=rt.DemandBinding.from_inputs(task(),b.snapshot,b.capacity_request,b.projections,a.capacity_estimate,method='synthetic-demand-r1',observed_at=AT,valid_until=END)
        self.assert_blocked(request(replace(b,capacity_estimate=a.capacity_estimate,demand_binding=fake)))

    def test_I3_R01_hardware_contradictions(self):
        H=rt.HardwareRelation; RC=rt.ReasonCode
        for m in (M.RAM,M.VRAM,M.CONCURRENCY):
            with self.subTest(metric=m):
                # M036-F01: observation and R2 projection are not interchangeable.
                a,_=hardware_candidate(m,4,relation=H.SAME_REMAINING)
                self.assertIs(a.capacity_estimate.status,cap.CapacityStatus.SUFFICIENT)
                self.assertEqual(a.capacity_estimate.repetitions,2)
                x=self.assert_blocked(request(a),RC.HARDWARE_CONTRADICTION)
                self.assertIs(filter_result(x,10).status,rt.FilterStatus.FAIL)
                # Both observations are sufficient for one task, but contradictory.
                a,_=hardware_candidate(m,12,relation=H.SAME_LIMIT)
                self.assert_blocked(request(a),RC.HARDWARE_CONTRADICTION)
                a,_=hardware_candidate(m,4)
                self.assertIs(filter_result(self.assert_blocked(request(a),RC.HARDWARE_RELATION_UNKNOWN),10).status,rt.FilterStatus.UNKNOWN)
                # No positive inference from stale, estimated, absent or inapplicable observations.
                for kw in ({'expiry':'2026-01-01T00:00:00.250Z'}, {'observation_state':K.UNKNOWN},
                           {'observation_state':K.ESTIMATED}, {'observation_state':K.NOT_APPLICABLE}):
                    a,_=hardware_candidate(m,16,relation=H.SAME_LIMIT,**kw)
                    self.assert_blocked(request(a),RC.HARDWARE_RELATION_UNKNOWN)
                # Same quantity but different observation epochs is not an equality proof.
                a,_=hardware_candidate(m,16,relation=H.SAME_LIMIT,snapshot_observed_at='2025-12-31T23:59:59.900Z')
                self.assert_blocked(request(a),RC.HARDWARE_RELATION_UNKNOWN)
                # Separate ceiling does not make an explicitly smaller physical bound sufficient.
                a,_=hardware_candidate(m,4,relation=H.DISTINCT_TOTAL)
                self.assert_blocked(request(a),RC.HARDWARE_CONTRADICTION)
                a,_=hardware_candidate(m,5,relation=H.SAME_CONSUMED,consumed=4)
                self.assert_blocked(request(a),RC.HARDWARE_CONTRADICTION)
        a,key=hardware_candidate(M.RAM,16,relation=H.SAME_LIMIT,extra_counter=True)
        self.assert_blocked(request(a),RC.HARDWARE_RELATION_UNKNOWN)
        extra=next(r.counter for r in a.capacity_request.requirements if r.metric is M.RAM and r.counter!=key)
        conflicting=replace(a,hardware_bindings=a.hardware_bindings+(rt.HardwareBinding(extra,M.RAM,H.DISTINCT_USED),))
        self.assert_blocked(request(conflicting),RC.HARDWARE_CONTRADICTION)
        # A foreign counter/metric binding cannot be ignored.
        foreign=replace(key,counter_ref='foreign-hardware')
        self.assert_blocked(request(replace(a,hardware_bindings=(rt.HardwareBinding(foreign,M.RAM,H.SAME_LIMIT),))),RC.HARDWARE_CONTRADICTION)
        with self.assertRaises(rm.ContractError): replace(a,hardware_bindings=a.hardware_bindings+a.hardware_bindings)
        # Distinct eligible alternative remains available; contradictory one never ranked.
        bad,_=hardware_candidate(M.RAM,4,relation=H.SAME_LIMIT,name='bad')
        good,_=hardware_candidate(M.RAM,16,relation=H.SAME_LIMIT,name='good')
        x=rt.plan(request(bad,good)); self.assertEqual(x.selected_resource.key,good.descriptor.key)
        self.assertEqual(len(x.ranked_candidates),1)

    def test_I3_R02_hardware_coherent_and_distinct(self):
        H=rt.HardwareRelation
        for m in (M.RAM,M.VRAM,M.CONCURRENCY):
            for relation,value,kw in ((H.SAME_LIMIT,16,{}),(H.SAME_REMAINING,12,{'consumed':4}),
                                      (H.SAME_CONSUMED,4,{'consumed':4}),
                                      (H.DISTINCT_TOTAL,64,{}),(H.DISTINCT_AVAILABLE,12,{}),
                                      (H.DISTINCT_USED,2,{})):
                with self.subTest(metric=m,relation=relation):
                    a,_=hardware_candidate(m,value,relation=relation,**kw)
                    x=rt.plan(request(a)); self.assertIs(x.decision_status,D.SELECTED)
                    self.assertEqual(x.selected_resource.key,a.descriptor.key)
                    self.assertIs(filter_result(x,10).status,rt.FilterStatus.PASS)
                    self.assertEqual(x.ranked_candidates[0].score_components[4].normalized,10000*a.capacity_estimate.repetitions//10)
        # Raw remaining is not post-reservation available: reuse R2 accounting.
        a,_=hardware_candidate(M.RAM,16,relation=H.SAME_REMAINING,projection_basis=cap.AccountingBasis.EXCLUDES_RESERVED_UNCERTAIN,outstanding=4,expiry=CUT)
        x=rt.plan(request(a)); self.assertIs(x.decision_status,D.SELECTED)
        self.assertEqual(a.capacity_estimate.repetitions,1); self.assertEqual(x.valid_until,rm.utc_timestamp(CUT))
        a,key=hardware_candidate(M.RAM,16,relation=H.SAME_LIMIT,extra_counter=True)
        extra=next(r.counter for r in a.capacity_request.requirements if r.metric is M.RAM and r.counter!=key)
        a=replace(a,hardware_bindings=a.hardware_bindings+(rt.HardwareBinding(extra,M.RAM,H.DISTINCT_TOTAL),))
        x=rt.plan(request(a)); self.assertIs(x.decision_status,D.SELECTED)
        self.assertEqual(x,rt.plan(request(replace(a,hardware_bindings=tuple(reversed(a.hardware_bindings))))))
        # Equal numerics but different semantics are bound into the candidate digest.
        b=replace(a,hardware_bindings=tuple(rt.HardwareBinding(v.counter,v.metric,H.DISTINCT_TOTAL) for v in a.hardware_bindings))
        self.assertNotEqual(x.decision_digest,rt.plan(request(b)).decision_digest)
        # An applicable physical dimension cannot disappear from the R2 inventory.
        omitted=candidate(kind=R.MODEL_LOCAL,provider='ollama',demand_kw={'ram_bytes':8})
        self.assert_blocked(request(omitted),rt.ReasonCode.HARDWARE_RELATION_UNKNOWN)

    def test_I3_T10_cost_free_only(self):
        for kw in ({'price':1},{'price':None,'price_state':K.UNKNOWN},{'price_state':K.ESTIMATED},{'price_expiry':AT.replace('00Z','00.250Z')},{'provider':'openrouter','name':'paid'}):
            self.assert_blocked(request(candidate(**kw)))
        a=candidate(); self.assertIs(rt.plan(request(a)).decision_status,D.SELECTED)
        self.assert_blocked(request(replace(a,cost=K.UNKNOWN)))
        b=candidate(price=1); self.assert_blocked(request(replace(b,cost=a.cost)))
        known_positive=rm.CostEstimate(obs(value=1,unit=rm.Unit.COST_MICROS),'USD')
        self.assert_blocked(request(candidate(skw={'cost_estimate':known_positive})),rt.ReasonCode.NOT_FREE)

    def test_I3_T11_snapshot_expiry(self):
        a=candidate(skw={'valid_until':CUT},binding_expiry='2026-01-01T00:00:00.800Z')
        x=rt.plan(request(a)); self.assertEqual(x.valid_until,rm.utc_timestamp(CUT)); self.assertFalse(x.current_at(CUT)); self.assertTrue(x.current_at(MID))
        self.assert_blocked(request(a,now=CUT),rt.ReasonCode.SNAPSHOT_STALE)
        for kwargs in ({'binding_expiry':CUT},{'capacity_expiry':CUT},{'price_expiry':CUT}):
            z=rt.plan(request(candidate(**kwargs))); self.assertEqual(z.valid_until,rm.utc_timestamp(CUT))
        self.assert_blocked(request(candidate(),ckw={'valid_until':MID}))

    def test_I3_T12_availability_deadline(self):
        self.assert_blocked(request(candidate(skw={'availability':flag(False)})))
        self.assert_blocked(request(candidate(skw={'availability':flag(K.UNKNOWN)})))
        self.assert_blocked(request(candidate(cooldown=obs(value=900,unit=rm.Unit.MILLISECONDS))))
        t=task(deadline='2026-01-01T00:00:00.600Z'); a=candidate(t,lat=40,demand_kw={'duration_ms':60}); x=rt.plan(request(a,t=t))
        self.assertIs(x.decision_status,D.SELECTED); self.assertEqual(x.ranked_candidates[0].deadline_estimate_ms,60)
        self.assertEqual(x.valid_until,rm.utc_timestamp('2026-01-01T00:00:00.540Z'))
        self.assertTrue(x.informational_only)
        self.assert_blocked(request(candidate(t,lat=101),t=t),rt.ReasonCode.DEADLINE_INFEASIBLE)
        self.assert_blocked(request(replace(a,latency_estimate=K.UNKNOWN),t=t),rt.ReasonCode.LATENCY_UNKNOWN)
        self.assert_blocked(request(candidate(t,demand_kw={'duration_ms':K.UNKNOWN}),t=t))

    def test_I3_T13_approved_profiles(self):
        a=candidate(); self.assert_blocked(request(a,ckw={'approved_profile_digests':()}))
        for pkw in ({'approval_status':comp.ApprovalStatus.UNAPPROVED},{'approval_status':comp.ApprovalStatus.REVOKED},{'evaluation_suite':comp.EvaluationSuite('other','r1')},{'settings_digest':'c'*64}):
            self.assert_blocked(request(candidate(profile_kw=pkw)),rt.ReasonCode.COMPETENCY_UNKNOWN)
        self.assert_blocked(request(candidate(skw={'approved_profile_ref':'foreign'})))
        self.assertEqual(rt.plan(request(a)).ranked_candidates[0].score_components[0].normalized,8000)
        math_task=task(quality_requirements=(rt.QualityRequirement('math',0,2),))
        math_policy=policy(competency_dimension_weights=(('math',10000),))
        self.assertEqual(rt.plan(request(candidate(math_task,math_policy,quality=9000),candidate(math_task,math_policy,name='model-B',quality=2000),t=math_task,p=math_policy)).selected_resource.key.native_id,'model-A')
        coding_task=task(domain='coding',quality_requirements=(rt.QualityRequirement('coding',0,2),))
        coding_policy=policy(competency_dimension_weights=(('coding',10000),))
        self.assertEqual(rt.plan(request(candidate(coding_task,coding_policy,quality=9000),candidate(coding_task,coding_policy,name='model-B',quality=2000),t=coding_task,p=coding_policy)).selected_resource.key.native_id,'model-B')

    def test_I3_T14_quality_floors(self):
        t=task(quality_requirements=(rt.QualityRequirement('math',8000,2),rt.QualityRequirement('coding',7000,2)))
        p=policy(competency_dimension_weights=(('math',5000),('coding',5000)))
        a=candidate(t,p,profile_kw={'scores':(('math',9900),('coding',4500))}); self.assertIs(rt.plan(request(a,t=t,p=p)).decision_status,D.NO_CANDIDATE)
        a=candidate(t,p,profile_kw={'scores':(('math',9900),)}); self.assert_blocked(request(a,t=t,p=p),rt.ReasonCode.COMPETENCY_UNKNOWN)
        a=candidate(t,p,profile_kw={'scores':(('math',9900),('coding',8000))}); self.assertIs(rt.plan(request(a,t=t,p=p)).decision_status,D.SELECTED)
        self.assert_blocked(request(candidate(),p=policy(competency_min_samples=3)))

    def test_I3_T15_deterministic_tool_priority(self):
        t=task(quality_requirements=(),exact_deterministic=True); a=candidate(t,quality=10000,headroom=10,lat=1)
        b=candidate(t,name='calc',provider='builtin',kind=R.TOOL,headroom=1,lat=99)
        x=rt.plan(request(a,b,t=t)); self.assertEqual(x.selected_resource.key,b.descriptor.key); self.assertIs(x.decision_reason,rt.ReasonCode.DETERMINISTIC_PRIORITY)
        self.assertEqual(x.ranked_candidates[0].score_components[0].normalized,0); self.assertIs(x.ranked_candidates[0].score_components[0].state,K.NOT_APPLICABLE)
        bad=candidate(t,name='calc',provider='builtin',kind=R.TOOL,dkw={'qualified':flag(False)})
        self.assertEqual(rt.plan(request(a,bad,t=t)).selected_resource.key,a.descriptor.key)
        c=candidate(t,name='calc',provider='builtin',kind=R.TOOL,qkw={'deterministic_capabilities':()}); self.assertEqual(rt.plan(request(a,c,t=t)).selected_resource.key,a.descriptor.key)

    def test_I3_T16_review_exclusions(self):
        t=task(role='reviewer',excluded_families=('family-model-A',),require_distinct_family=True)
        a=candidate(t); b=candidate(t,name='model-B'); x=rt.plan(request(a,b,t=t)); self.assertEqual(x.selected_resource.key,b.descriptor.key)
        self.assert_blocked(request(a,t=t),rt.ReasonCode.FAMILY_EXCLUDED)
        c=candidate(t,name='model-C',dkw={'model_family':K.UNKNOWN}); self.assert_blocked(request(c,t=t),rt.ReasonCode.FAMILY_UNKNOWN)
        t=task(excluded_resources=(a.descriptor.key,)); self.assert_blocked(request(candidate(t),t=t),rt.ReasonCode.RESOURCE_EXCLUDED)
        t=task(require_distinct_family=True); self.assert_blocked(request(candidate(t),t=t),rt.ReasonCode.FAMILY_UNKNOWN)
