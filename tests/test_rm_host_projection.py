"""M-093: twelve synthetic P1 control families. No runtime startup."""
import ast
from dataclasses import fields, replace
import hashlib
from pathlib import Path
import unittest

import rm_host_projection as hp
from resource_management import router as rt, contracts as rm, capacity as cap
from resource_management import competency as comp
from test_rm_i1_foundation import AT, MID, END, obs
from test_rm_router import candidate, task, policy, projection, request, flag, hardware_candidate

K = rm.KnowledgeState
M = cap.Metric
D = rt.DecisionStatus
CUT = '2026-01-01T00:00:00.750Z'
ROOT = Path(__file__).resolve().parents[1]


def _raw(c, t):
    """Reuse existing fixture constructors, discard all computed estimates."""
    # The synthetic leaf declares request, action, call and total-token grant
    # dimensions in addition to the original local/provider requirements.
    extras = (
        (cap.CounterKey(cap.Layer.GRANT, 'p1-grant-actions', rm.Unit.COUNT,
                        AT, END), M.ACTIONS, 10),
        (cap.CounterKey(cap.Layer.GRANT, 'p1-grant-calls', rm.Unit.COUNT,
                        AT, END), M.CALLS, 10),
        (cap.CounterKey(cap.Layer.GRANT, 'p1-grant-tokens', rm.Unit.TOKENS,
                        AT, END), M.TOTAL_TOKENS, 300),
    )
    requirements = c.capacity_request.requirements + tuple(
        cap.Requirement(key, metric, True) for key, metric, _ in extras)
    direct, derived = [], []
    for p in c.projections + tuple(projection(key, count)
                                    for key, _, count in extras):
        if any(q.scope == p.counter.scope and q.limit.unit is p.counter.unit
               for q in c.snapshot.quotas):
            derived.append(hp.SnapshotCounter(p.counter, p.outstanding, p.basis))
        else:
            direct.append(p)
    return hp.CandidateSource(
        record_ref='record-' + c.snapshot.snapshot_id,
        task_digest=t.request_digest, resource_ref=rt.ResourceRef.of(c.descriptor),
        descriptor=c.descriptor, snapshot=c.snapshot, qualification=c.qualification,
        profile=c.profile, demand=c.capacity_request.demand,
        demand_method='synthetic-leaf-bounds-r1', demand_observed_at=AT,
        demand_valid_until=END, requirements=requirements,
        ledger_projections=tuple(direct), snapshot_counters=tuple(derived),
        pricing=c.pricing, cooldown=c.cooldown, hardware_bindings=c.hardware_bindings)


def fixture(*cs, t=None, p=None):
    """Composition owner establishes expectations BEFORE evaluated input changes.

    These are synthetic approvals/records, not production authentication.
    Required billing dimensions are explicit for this synthetic text leaf.
    No expected digest is derived by the adapter from an evaluated policy.
    """
    t = t if t is not None else task(deadline=END, minimum_input_tokens=10,
                                    minimum_output_tokens=20)
    p = p if p is not None else policy(t.selection_profile)
    if not cs:
        cs = (candidate(t, p, name='fixture-model-a', provider='ollama',
                        kind=rm.ResourceKind.MODEL_LOCAL),)
    original_scope = request(*cs, t=t, p=p).routing_constraints
    raw = tuple(_raw(c, t) for c in cs)
    expected = tuple(hp.CandidateExpectation(
        resource_ref=r.resource_ref, record_ref=r.record_ref,
        snapshot_id=r.snapshot.snapshot_id,
        qualification_ref=r.qualification.qualification_ref,
        qualification_source_ref=r.qualification.source_ref,
        pricing_source_ref=r.pricing.source_ref,
        demand_digest=cap.fingerprint(r.demand),
        requirements=r.requirements,
        billing_metrics=(M.INPUT_TOKENS, M.OUTPUT_TOKENS)) for r in raw)
    ctx = hp.TaskContext(t, 'fixture-task-owner')
    view = hp.SourceView(
        source_ref='fixture-source-set', task_digest=t.request_digest,
        catalog_revision='catalog-r1',
        grant_view=replace(original_scope, source_ref='fixture-grant'),
        ranking_policy=p, candidates=raw, observed_at=AT, valid_until=END)
    approved = hp.ApprovedContext(
        approval_ref='fixture-policy-approval', task_source_ref=ctx.source_ref,
        task_digest=t.request_digest, source_ref=view.source_ref,
        grant_source_ref='fixture-grant', catalog_revision='catalog-r1',
        ranking_policy_revision=p.policy_revision,
        ranking_policy_digest=p.policy_digest,
        scope=replace(original_scope, source_ref='fixture-approved-scope'),
        expectations=expected, observed_at=AT, valid_until=END)
    return ctx, view, approved


def with_record(view, **changes):
    return replace(view, candidates=(replace(view.candidates[0], **changes),)
                   + view.candidates[1:])


def blob_id(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') +
                        b'\x00' + data).hexdigest()


class PassiveHostProjectionTests(unittest.TestCase):
    def plan(self, case, *, now=MID):
        return hp.preview_plan(*case, as_of=now)

    def no_positive(self, case, *, now=MID):
        p = self.plan(case, now=now)
        self.assertIsNot(p.decision_status, D.SELECTED)
        self.assertIsNone(p.selected_resource)
        self.assertEqual(p.ranked_candidates, ())
        return p

    def refused(self, case, *, now=MID, code=None):
        with self.assertRaises(hp.ProjectionRefused) as cm:
            self.plan(case, now=now)
        if code is not None:
            self.assertEqual(str(cm.exception), code)

    def test_P01_complete_detached_projection(self):
        ctx, view, approved = fixture()
        req = hp.project_request(ctx, view, approved, as_of=MID)
        self.assertIs(type(req), rt.RoutingRequest)
        self.assertEqual(req.task_requirements, ctx.task)
        self.assertEqual(req.catalog_reference, req.catalog.fingerprint())
        self.assertEqual(req.ranking_policy.policy_digest,
                         approved.ranking_policy_digest)
        c = req.candidates[0]
        self.assertEqual(c.demand_binding.request_digest, ctx.task.request_digest)
        self.assertEqual(c.demand_binding.demand_digest,
                         approved.expectations[0].demand_digest)
        self.assertEqual(c.demand_binding.source_snapshot_ref, c.snapshot.snapshot_id)
        self.assertEqual(set(c.capacity_request.requirements),
                         set(approved.expectations[0].requirements))
        self.assertIs(c.capacity_estimate.status, cap.CapacityStatus.SUFFICIENT)
        self.assertIs(c.cost.free_only, cap.FreeStatus.CONFIRMED_FREE)
        p = self.plan((ctx, view, approved))
        self.assertEqual(p, rt.plan(req))
        self.assertIs(p.decision_status, D.SELECTED)
        self.assertEqual(p.selected_resource, view.candidates[0].resource_ref)
        self.assertTrue(p.informational_only)

    def test_P02_required_source_and_composition(self):
        ctx, v, a = fixture()
        for bad in (replace(v, candidates=()), replace(v, source_ref='foreign'),
                    replace(v, grant_view=replace(v.grant_view, source_ref='foreign')),
                    with_record(v, record_ref='foreign')):
            with self.subTest(bad=bad):
                self.refused((ctx, bad, a))
        self.refused((replace(ctx, source_ref='foreign'), v, a))
        # A caller mapping with self-asserted permission/approval is not a
        # detached Host TaskContext. Matching labels do not establish trust.
        self.refused(({'task': ctx.task, 'approved': True,
                       'permission': True}, v, a))
        self.refused((ctx, {'source_ref': v.source_ref, 'candidates': v.candidates}, a))
        self.refused((ctx, v, None))

    def test_P03_exact_resource_version_and_qualification(self):
        ctx, v, a = fixture()
        r = v.candidates[0]
        for bad in (
            with_record(v, descriptor=replace(r.descriptor, settings_digest='c'*64)),
            with_record(v, descriptor=replace(r.descriptor, resource_version=replace(
                r.descriptor.resource_version, adapter_revision='different-adapter'))),
            with_record(v, resource_ref=replace(r.resource_ref, settings_revision='other')),
            with_record(v, qualification=replace(r.qualification,
                                                   qualification_ref='foreign')),
            with_record(v, qualification=replace(r.qualification,
                                                   source_ref='foreign')),
        ):
            self.refused((ctx, bad, a))
        p = self.plan((ctx, v, a))
        self.assertIs(p.decision_status, D.SELECTED)
        self.assertEqual(p.selected_resource.mapping.destination, 'local')
        self.assertEqual(p.selected_resource.key, r.descriptor.key)
        self.assertEqual(p.selected_resource.settings_digest, r.descriptor.settings_digest)

    def test_P04_independently_approved_policy(self):
        ctx, v, a = fixture()
        for altered in (
            replace(v.ranking_policy, policy_revision='other-revision'),
            replace(v.ranking_policy, latency_reference_ms=200),
            replace(v.ranking_policy, telemetry_policy=replace(
                v.ranking_policy.telemetry_policy, max_age_ms=2000)),
        ):
            self.refused((ctx, replace(v, ranking_policy=altered), a),
                         code='POLICY_NOT_APPROVED')
        self.refused((ctx, v, replace(a, ranking_policy_digest='f'*64)),
                     code='POLICY_NOT_APPROVED')
        self.refused((ctx, v, replace(a, valid_until=MID)))
        self.refused((ctx, v, None))
        self.assertIs(self.plan((ctx, v, a)).decision_status, D.SELECTED)

    def test_P05_approved_profile_and_optional_unknown(self):
        ctx, v, a = fixture()
        r = v.candidates[0]
        self.assertIs(self.plan((ctx, v, a)).decision_status, D.SELECTED)
        for profile in (replace(r.profile, approval_status=comp.ApprovalStatus.UNAPPROVED),
                        replace(r.profile, approval_status=comp.ApprovalStatus.REVOKED),
                        replace(r.profile, evaluation_suite=comp.EvaluationSuite('other','r1')),
                        replace(r.profile, settings_digest='c'*64), K.UNKNOWN):
            self.no_positive((ctx, with_record(v, profile=profile), a))
        self.no_positive((ctx, v, replace(a, scope=replace(
            a.scope, approved_profile_digests=()))))
        revoked = candidate(ctx.task, v.ranking_policy,
                            profile_kw={'approval_status': comp.ApprovalStatus.REVOKED})
        revoked_case = fixture(revoked, t=ctx.task, p=v.ranking_policy)
        revoked_req = hp.project_request(*revoked_case, as_of=MID)
        self.assertEqual(revoked_req.routing_constraints.approved_profile_digests, ())
        self.no_positive(revoked_case)
        # A genuinely approved fixture missing the mandatory math dimension.
        t = ctx.task
        p = v.ranking_policy
        lacking = candidate(t, p, profile_kw={'scores': (('coding', 7000),)})
        self.no_positive(fixture(lacking, t=t, p=p))
        # Optional unknown is not a new approval or an artificial zero score
        # marked KNOWN. Existing Router retains the UNKNOWN explanation.
        t = task(deadline=END, quality_requirements=())
        c2, v2, a2 = fixture(t=t)
        pv = self.plan((c2, with_record(v2, profile=K.UNKNOWN), a2))
        self.assertIs(pv.decision_status, D.SELECTED)
        assessment = pv.ranked_candidates[0]
        self.assertIs(assessment.score_components[0].state, K.UNKNOWN)
        self.assertEqual(assessment.score_components[0].normalized, 0)
        self.assertIn(rt.ReasonCode.OPTIONAL_UNKNOWN, assessment.reason_codes)

    def test_P06_explicit_time_no_lifetime_extension(self):
        ctx, v, a = fixture()
        for bad in (replace(v, observed_at=CUT),
                    replace(v, valid_until=MID),
                    with_record(v, demand_observed_at=CUT),
                    with_record(v, demand_valid_until=MID),
                    with_record(v, snapshot=replace(v.candidates[0].snapshot,
                                                     valid_until=MID))):
            self.refused((ctx, bad, a))
        self.refused((ctx, v, replace(a, observed_at=CUT)))
        self.refused((ctx, replace(v, grant_view=replace(v.grant_view,
                                                        observed_at=MID)), a),
                     code='SOURCE_EPOCH_MISMATCH')
        r = v.candidates[0]
        line = r.pricing.lines[0]
        later = replace(line.tariff.price.amount, observed_at=MID)
        tariff = replace(line.tariff, price=replace(line.tariff.price, amount=later))
        pricing = replace(r.pricing, lines=(replace(line, tariff=tariff),)
                          + r.pricing.lines[1:])
        self.refused((ctx, with_record(v, pricing=pricing), a),
                     code='SOURCE_EPOCH_MISMATCH')
        bounded = self.plan((ctx, replace(v, valid_until=CUT), a))
        self.assertIs(bounded.decision_status, D.SELECTED)
        self.assertLessEqual(bounded.valid_until, rm.utc_timestamp(CUT))
        self.assertFalse(bounded.current_at(CUT))
        with self.assertRaises(hp.ProjectionRefused):
            hp.project_request(ctx, v, a, as_of=None)

    def test_P07_task_demand_and_expected_counter_coverage(self):
        ctx, v, a = fixture()
        r = v.candidates[0]
        self.refused((replace(ctx, task=replace(ctx.task, task_id='different-task')),
                      v, a))
        for bad in (with_record(v, task_digest='f'*64),
                    with_record(v, demand=replace(r.demand, settings_digest='c'*64)),
                    with_record(v, demand=replace(r.demand, requests=2)),
                    with_record(v, requirements=r.requirements[:-1]),
                    with_record(v, ledger_projections=r.ledger_projections[:-1])):
            self.refused((ctx, bad, a))
        # Even a separately declared demand below the task minimum must be
        # rejected by the existing Router; no adapter token arithmetic.
        t = task(deadline=END, minimum_output_tokens=30)
        self.no_positive(fixture(t=t))
        # Preserve a declared hardware relation through the passive mapping.
        t = task(deadline=END)
        hardware, _ = hardware_candidate(M.RAM, 16, relation=rt.HardwareRelation.SAME_LIMIT)
        hc, hv, ha = fixture(hardware, t=t)
        req = hp.project_request(hc, hv, ha, as_of=MID)
        self.assertEqual(req.candidates[0].hardware_bindings, hardware.hardware_bindings)
        self.assertIs(self.plan((hc, hv, ha)).decision_status, D.SELECTED)
        self.no_positive((hc, with_record(hv, hardware_bindings=()), ha))

    def test_P08_shared_snapshot_accounting_and_disabled_zero(self):
        t = task(deadline=END)
        p = policy(t.selection_profile)
        shared = rm.QuotaScope('synthetic', rm.ScopeKind.SHARED, 'fixture-account')
        first = candidate(t, p, name='fixture-A', scope=shared)
        second = candidate(t, p, name='fixture-B', scope=shared)
        ctx, v, a = fixture(first, second, t=t, p=p)
        self.assertIs(self.plan((ctx, v, a)).decision_status, D.SELECTED)
        records = list(v.candidates)
        r = records[1]
        def changed(**kw):
            return replace(r, ledger_projections=tuple(
                replace(pr, **kw) if pr.counter.scope == shared else pr
                for pr in r.ledger_projections))
        for different in (changed(remaining=obs(value=3, unit=rm.Unit.RPM)),
                          changed(basis=cap.AccountingBasis.EXCLUDES_RESERVED_UNCERTAIN)):
            bad = replace(v, candidates=(records[0], different))
            self.assertIs(self.no_positive((ctx, bad, a)).decision_status, D.BLOCKED)
        # One snapshot-derived quota: retain exact source and use the accepted
        # projection_from_snapshot interface rather than a prebuilt estimate.
        pr = next(x for x in first.projections if x.counter.scope == shared)
        quota = rm.QuotaObservation(shared, pr.limit, pr.consumed, pr.remaining)
        snap = replace(first.snapshot, quotas=(quota,))
        one = fixture(replace(first, snapshot=snap), t=t, p=p)
        req = hp.project_request(*one, as_of=MID)
        derived = next(x for x in req.candidates[0].projections
                       if x.counter.scope == shared)
        self.assertEqual(derived.snapshot_context.snapshot_digest, rm.digest(snap))
        self.assertIs(self.plan(one).decision_status, D.SELECTED)
        self.refused((one[0], with_record(one[1], snapshot_counters=()), one[2]))
        # Gemini configured zero semantics come from the accepted R2 helper.
        g = candidate(t, p, provider='gemini', name='fixture-disabled')
        cg, vg, ag = fixture(g, t=t, p=p)
        rec = vg.candidates[0]
        disabled = cap.normalize_limit(
            0, rm.Unit.RPM, semantics=cap.LimitSemantics.GEMINI_CONFIGURED,
            source_ref='synthetic-disabled', observed_at=AT, valid_until=END,
            source_kind=rm.SourceKind.CONFIGURATION)
        zero = obs(value=0, unit=rm.Unit.RPM)
        readings = tuple(replace(x, limit=disabled, consumed=zero, remaining=zero)
                         if x.counter.scope is not None else x
                         for x in rec.ledger_projections)
        self.no_positive((cg, with_record(vg, ledger_projections=readings), ag))

    def test_P09_explicit_complete_free_tariff(self):
        ctx, v, a = fixture()
        self.assertIs(self.plan((ctx, v, a)).decision_status, D.SELECTED)
        r = v.candidates[0]
        for state, value, expiry in ((K.KNOWN, 1, END), (K.UNKNOWN, None, END),
                                     (K.ESTIMATED, 0, END), (K.KNOWN, 0, MID)):
            line = r.pricing.lines[0]
            amount = obs(state, value, rm.Unit.COST_MICROS, valid_until=expiry)
            tariff = replace(line.tariff, price=replace(line.tariff.price, amount=amount))
            altered = replace(r.pricing, lines=(replace(line, tariff=tariff),)
                              + r.pricing.lines[1:])
            self.no_positive((ctx, with_record(v, pricing=altered), a))
        incomplete = replace(r.pricing, lines=r.pricing.lines[:-1])
        self.no_positive((ctx, with_record(v, pricing=incomplete), a))

    def test_P10_restricted_scope_permissions_and_deadline(self):
        ctx, v, a = fixture()
        self.refused((ctx, replace(v, grant_view=replace(v.grant_view,
                                                        restricted=False)), a))
        self.refused((ctx, replace(v, grant_view=replace(v.grant_view,
                                                        free_only=K.UNKNOWN)), a))
        self.refused((ctx, replace(v, grant_view=replace(v.grant_view,
                                                        data_class='PRIVATE')), a))
        for change in ({'allowed_destinations': ()}, {'allowed_capabilities': ()},
                       {'allowed_resource_refs': ()}):
            self.no_positive((ctx, replace(v, grant_view=replace(v.grant_view,
                                                                 **change)), a))
        r = v.candidates[0]
        self.no_positive((ctx, with_record(v, snapshot=replace(
            r.snapshot, permission=flag(K.UNKNOWN))), a))
        expired = fixture(t=task(deadline=MID))
        self.assertIs(self.no_positive(expired).decision_reason,
                      rt.ReasonCode.DEADLINE_INFEASIBLE)
        self.assertIs(self.plan((ctx, v, a)).decision_status, D.SELECTED)

    def test_P11_canonical_trace_and_no_raw_payload(self):
        t = task(deadline=END)
        p = policy(t.selection_profile)
        c1 = candidate(t, p, name='fixture-A')
        c2 = candidate(t, p, name='fixture-B')
        ctx, v, a = fixture(c1, c2, t=t, p=p)
        x = self.plan((ctx, v, a))
        vr = replace(v, candidates=tuple(
            replace(r, requirements=tuple(reversed(r.requirements)),
                    ledger_projections=tuple(reversed(r.ledger_projections)))
            for r in reversed(v.candidates)))
        ar = replace(a, expectations=tuple(reversed(a.expectations)))
        y = self.plan((ctx, vr, ar))
        self.assertIs(x.decision_status, D.SELECTED)
        self.assertEqual(x, y)
        self.assertEqual(x.request_digest, ctx.task.request_digest)
        self.assertEqual(x.policy_digest, a.ranking_policy_digest)
        self.assertEqual(x.input_digest, rt.fingerprint(
            hp.project_request(ctx, v, a, as_of=MID)))
        self.assertTrue(x.snapshot_refs)
        self.assertTrue(x.ranked_candidates[0].evidence_refs)
        self.assertEqual(len(x.decision_digest), 64)
        self.assertFalse({'prompt', 'credentials', 'raw_payload', 'lease', 'receipt'}
                         & {f.name for f in fields(rt.RoutePlan)})

    def test_P12_passive_shape_pins_and_lf(self):
        # Test-only inspection; no product imports or live security probes.
        path = ROOT / 'rm_host_projection.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
        self.assertTrue(imports)
        self.assertTrue(all(isinstance(n, ast.ImportFrom) and n.level == 0 and
                            n.module in ('dataclasses', 'resource_management',
                                         'resource_management.catalog') for n in imports))
        calls = [n.func for n in ast.walk(tree) if isinstance(n, ast.Call)]
        self.assertEqual(sum(isinstance(f, ast.Attribute) and f.attr == 'plan' for f in calls), 1)
        self.assertFalse(any(isinstance(f, ast.Name) and f.id in
                             ('open', 'exec', 'eval', '__import__') for f in calls))
        pins = {
            'resource_management/__init__.py': 'f7b46d57105faaaaba608a917d3e546f995856d9',
            'resource_management/capacity.py': '35617d21fdfe632c1897f95ce49f680a9624c2f8',
            'resource_management/catalog.py': '9e1be9bd567b3422bf09a050058fd33e6613dffe',
            'resource_management/competency.py': '9499f2bdd2ca538ec3e30d41c43a7f3d52c03821',
            'resource_management/contracts.py': 'c576ce9fdbe9eaa3b56d6e31c9e26431adfb3a85',
            'resource_management/router.py': '60dfc7a929ba09a4f9b00e4dac6cc1728ab96ccc',
            'resource_management/telemetry.py': '3c0f95d66700feadb043a5da13487c964421db40',
            'docs/resource-management-rm-i3-validation.md': '487450cc19156c791a6bd453258ecdb6ba6e922f',
            'docs/resource-management-router-contract-v1.md': '0ced6f22ea322f80a16e888b60f829d9f50df7a5',
            'docs/rm-i1-foundation.md': '11fd375297a51dd6f23542d37a7c9d3f4e38148e',
            'docs/rm-i2-quotas-capacity.md': '30a02adfc49b1a865fed17f5cbbcd5aca7c0133e',
            'docs/telemetry-policy.json': 'dd37174b751ab54df1a905d12a6db5ae36f5674f',
            'tests/test_rm_capacity.py': '2a6a9a62edbd6b586a3b61c911061813408d2974',
            'tests/test_rm_cost.py': '599fa5795b94c6b0e109c168c3ee341f90ec39ee',
            'tests/test_rm_i1_foundation.py': 'f772febf989435e4c2e1e28798dd358e8dffc1a0',
            'tests/test_rm_ranking.py': 'dc0e24fc31041b9a755e3ddcfcd79951e717fa20',
            'tests/test_rm_router.py': '4cafadddce22186ecbde8d80275e12bb06aa85a4',
            'tests/test_rm_router_isolation.py': 'c251a88b43c565a98dee819a2719b69bc5a0681e',
            'tests/test_rm_telemetry.py': '1622477f91bc488c55cf28aa97abbbf4ab376cee',
        }
        for name, sha in pins.items():
            with self.subTest(path=name):
                self.assertEqual(blob_id((ROOT / name).read_bytes()), sha)
        names = ('rm_host_projection.py', 'tests/test_rm_host_projection.py',
                 'docs/rm-i4-passive-contract.md')
        # .gitattributes itself is not LF-pinned; compare its exact textual
        # rule list on either checkout. Git object identity is a separate gate.
        original = '# Preserve byte-exact Resource Manager fixtures across autocrlf settings.\n'
        original += ''.join('/' + name + ' text eol=lf\n' for name in sorted(pins))
        append = ''.join('/' + name + ' text eol=lf\n' for name in names)
        attrs = (ROOT / '.gitattributes').read_text(encoding='utf-8')
        self.assertEqual(attrs, original + append)
        for name in names:
            data = (ROOT / name).read_bytes()
            self.assertNotIn(b'\r', data)
            self.assertTrue(data.endswith(b'\n'))
        self.assertTrue(self.plan(fixture()).informational_only)
        # Full 185/185 Git-tree and six B2 pin checkout evidence is required
        # separately at qualification; this source test does not certify it.


if __name__ == '__main__':
    unittest.main()
