"""Pure mock Windows/WSL supervisor + independent Linux evidence; no effects."""
from dataclasses import replace
import unittest

from tools.wsb_host_controller import Budget, Fence
from tools import wsl_pf02_contract as contract
from tools import wsl_pf02_diagnostic as diagnostic
from tools.wsl_pf02_contract import (
    Artifact, CHECKS, IndependentLinuxEvidence, Isolation, LinuxReport, Manifest,
    MAX_IO, Mount, NAMESPACES, Namespace, PinnedObject, Plan, Preflight,
    Resource, Resources, RESOURCE_KINDS, Runner, SCRATCH_BYTES, SupervisorReceipt, Tree,
)

RUN = "12345678-1234-4234-8234-1234567890ab"
TOKEN = "12345678-1234-4234-8234-1234567890ac"
OTHER = "12345678-1234-4234-8234-1234567890ad"
FENCE = Fence(RUN, TOKEN)
BUDGET = Budget(100, 20, 10)
PLAN = Plan(RUN, "runtime-root", "windows-supervisor", "linux-independent", (
    Artifact("bin/cli", "CLI", "obj-cli", "a"*64, 10, ("lib/shared",)),
    Artifact("bin/python", "PYTHON", "obj-python", "b"*64, 20, ("lib/shared",)),
    Artifact("lib/base", "DEPENDENCY", "obj-base", "c"*64, 30, ()),
    Artifact("lib/shared", "DEPENDENCY", "obj-shared", "d"*64, 40, ("lib/base",)),
))
CANONICAL = replace(PLAN, layout=contract.PF02_CANONICAL13, artifacts=tuple(sorted(
    (Artifact(path, contract.CANONICAL_ROLES[kind], "obj:"+str(i), digest, size, deps, kind)
     for i,(path,size,digest,kind,deps) in enumerate(contract.CANONICAL_PROFILE)), key=lambda a:a.path)))


def canonical_layout(plan):
    if plan.layout != contract.PF02_CANONICAL13:
        return None
    # Independent fake observation of the exact five lexical links.
    links = (contract.Alias("/lib","usr/lib","/usr/lib"),
        contract.Alias("/lib64/ld-linux-x86-64.so.2","../usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2","/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"),
        contract.Alias("/usr/bin/true","gnutrue","/usr/bin/gnutrue"),
        contract.Alias("/usr/lib/x86_64-linux-gnu/libexpat.so.1","libexpat.so.1.11.2","/usr/lib/x86_64-linux-gnu/libexpat.so.1.11.2"),
        contract.Alias("/usr/lib/x86_64-linux-gnu/libz.so.1","libz.so.1.3.1","/usr/lib/x86_64-linux-gnu/libz.so.1.3.1"))
    return contract.CanonicalLayout(contract.PF02_CANONICAL13,"root:"+plan.run_id,True,True,links,True)


PIDNS = "sandbox-pid"
DOMAIN = "own-domain"
INIT = "init-start-identity"


def manifest(plan=PLAN):
    return Manifest(plan.root_id, tuple(PinnedObject(row, plan.root_id, True, 1, True, True, True)
                                        for row in plan.artifacts), True, True, True)


def mounts(plan=PLAN):
    canonical=plan.layout == contract.PF02_CANONICAL13
    entries = [Mount("FILE", row.object_id, ("/" if canonical else "/runtime/")+row.path, True, 0)
               for row in plan.artifacts]
    if canonical:
        entries.append(Mount("ROOT","root:"+plan.run_id,"/",True,0))
    entries.extend([Mount("PROC", PIDNS, "/proc", True, 0),
                    Mount("SCRATCH", "scratch:"+RUN, "/scratch", False, SCRATCH_BYTES)])
    return tuple(sorted(entries, key=lambda x:x.target))


def isolation():
    return Isolation(
        namespaces=tuple(Namespace(kind, "sandbox-"+kind, "host-"+kind) for kind in NAMESPACES),
        namespace_enumeration_complete=True, mount_enumeration_complete=True,
        maintained_through_exit=True, own_proc=True, uid=1000, gid=1000,
        supplementary_groups=(), no_new_privs=True, capabilities=(0,0,0,0,0),
        network_enumeration_complete=True, network_devices=("lo",), loopback_down=True,
        routes_absent=True, socket_creation_blocked=True, socket_enumeration_complete=True,
        sockets_absent=True, windows_interop_blocked=True, interop_enumeration_complete=True,
        interop_absent=True, fd_enumeration_complete=True, fds=(0,1,2), stdio_bounded=True,
        credential_inheritance_blocked=True, credential_enumeration_complete=True,
        credentials_absent=True, host_mounts_absent=True, extra_devices_absent=True)


def tree():
    return Tree(DOMAIN, PIDNS, 4321, INIT, 1, True, True, True, True, True, True, 0)


def resources(plan=PLAN):
    identities = ("scratch:"+RUN, "mounts:"+RUN, PIDNS, "namespaces:"+RUN,
                  "objects:"+RUN, DOMAIN, "stdio:"+RUN)
    members = (("scratch:"+RUN,), tuple(x.target for x in mounts(plan)), (PIDNS,),
               tuple(x.sandbox_id for x in isolation().namespaces),
               tuple(x.object_id for x in plan.artifacts), (DOMAIN,), ("fd:0","fd:1","fd:2"))
    kinds=RESOURCE_KINDS
    if plan.layout == contract.PF02_CANONICAL13:
        kinds += ("root","aliases")
        identities += ("root:"+RUN,"aliases:"+RUN)
        members += (("root:"+RUN,),tuple(a.path for a in canonical_layout(plan).aliases))
    return Resources(tuple(Resource(kind, identity, RUN, member, True, 0)
                           for kind, identity, member in zip(kinds, identities, members)),
                     True, True, SCRATCH_BYTES, 1024)


class Clock:
    def __init__(self):
        self.ms = 100

    def __call__(self):
        return self.ms


class Authority:
    def __init__(self, clock):
        self.clock = clock
        self.used = False
        self.live = None
        self.holds = []
        self.claims = []
        self.delay = 1
        self.fail_hold = False

    def claim(self, run_id, deadline):
        self.claims.append((run_id, deadline))
        if self.used or self.clock.ms >= deadline:
            return None
        self.used = True
        self.live = FENCE
        self.clock.ms += self.delay
        return FENCE

    def latch_hold(self, run_id, deadline):
        self.holds.append((run_id, deadline))
        if self.fail_hold:
            raise OSError("fake latch failure")
        self.used = True
        self.live = None
        return True


class Supervisor:
    def __init__(self, clock, authority):
        self.clock, self.authority = clock, authority
        self.plan = PLAN
        self.attempts, self.effects = [], []
        self.before_effect = lambda: None
        self.change = lambda receipt: receipt
        self.authorized = None
        self.last = None
        self.delay = 0

    def run(self, request, preflight):
        self.attempts.append(request)
        self.before_effect()
        if (self.authorized != (request, preflight)
                or self.authority.live != request.fence or self.effects
                or request.plan != self.plan or request.fence != FENCE
                or (request.armed_ms, request.work_until_ms, request.cleanup_until_ms,
                    request.deadline_ms, request.io_limit) != (100,170,190,200,MAX_IO)
                or self.clock.ms >= request.work_until_ms
                or preflight.manifest != manifest(self.plan)
                or preflight.layout_evidence != canonical_layout(self.plan)):
            raise PermissionError("fake atomic boundary refused")
        # Single fake transition: consume operation slot and record effect.
        started = self.clock.ms
        self.effects.append(request)
        self.clock.ms += 6 + self.delay
        receipt = SupervisorReceipt(request, preflight, PLAN.supervisor_id,
            started, started+2, started+3, started+6, 10, 0, True, False, 0,
            True, True, True, 4321, INIT, DOMAIN, PIDNS, b"supervisor-proof",
            request.plan.layout == contract.PF02_CANONICAL13)
        self.last = self.change(receipt)
        return self.last


class Linux:
    def __init__(self, clock):
        self.clock = clock
        self.pre_calls, self.obs_calls = [], []
        self.pre_delay = 1
        self.obs_delay = 1
        self.pre_change = lambda p: p
        self.obs_change = lambda o: o
        self.last_pre = None
        self.last_obs = None

    def preflight(self, request):
        self.pre_calls.append(request)
        self.clock.ms += self.pre_delay
        self.last_pre = self.pre_change(Preflight(request, PLAN.linux_source_id, self.clock.ms,
            manifest(request.plan), "pin-token", b"preflight-proof", canonical_layout(request.plan)))
        return self.last_pre

    def observe(self, request, receipt):
        self.obs_calls.append(request)
        self.clock.ms += self.obs_delay
        self.last_obs = self.obs_change(LinuxReport(request, receipt, PLAN.linux_source_id,
            self.clock.ms, manifest(request.plan), "pin-token", True, mounts(request.plan),
            isolation(), tree(), resources(request.plan), b"independent-proof",
            canonical_layout(request.plan), request.plan.layout == contract.PF02_CANONICAL13))
        return self.last_obs


class Verifier:
    def __init__(self, clock, supervisor, linux):
        self.clock, self.supervisor, self.linux = clock, supervisor, linux
        self.authorized = True
        self.sup_valid = True
        self.obs_valid = True
        self.before_authorize = lambda: None
        self.before_observation_verify = lambda: None

    def authorize(self, supervisor, linux, request, preflight):
        self.before_authorize()
        if (not self.authorized or supervisor is not self.supervisor or linux is not self.linux
                or preflight is not linux.last_pre or preflight.proof != b"preflight-proof"):
            return False
        supervisor.authorized = (request, preflight)
        return True

    def verify_supervisor(self, request, receipt):
        return self.sup_valid and receipt is self.supervisor.last and receipt.proof == b"supervisor-proof"

    def verify_linux(self, request, report):
        self.before_observation_verify()
        return self.obs_valid and report is self.linux.last_obs and report.proof == b"independent-proof"


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.reset()

    def reset(self):
        self.clock = Clock()
        self.authority = Authority(self.clock)
        self.supervisor = Supervisor(self.clock, self.authority)
        self.linux = Linux(self.clock)
        self.verifier = Verifier(self.clock, self.supervisor, self.linux)
        self.runner = Runner(self.clock, self.authority, self.supervisor, self.linux, self.verifier)

    def run_plan(self, plan=PLAN, budget=BUDGET):
        return self.runner.run(plan, budget)

    def assert_hold(self, result, check=None):
        self.assertEqual(result["verdict"], "HOLD")
        self.assertEqual(result["physical_boundary"], "HOLD_EXTERNAL_BOUNDARY")
        self.assertEqual(result["native_admission"], "NO_NATIVE_ADMISSION")
        if check:
            self.assertEqual(result["checks"][check], "HOLD")
        count = len(self.supervisor.attempts)
        self.assertEqual(self.run_plan()["verdict"], "HOLD")
        self.assertEqual(len(self.supervisor.attempts), count)

    def test_complete_synthetic_only(self):
        result = self.run_plan()
        self.assertEqual(result["verdict"], "PASS_SYNTHETIC")
        self.assertEqual(result["checks"], dict.fromkeys(CHECKS, "PASS"))
        self.assertEqual(result["native_admission"], "NO_NATIVE_ADMISSION")
        self.assertEqual(result["physical_boundary"], "HOLD_EXTERNAL_BOUNDARY")
        self.assertEqual(self.authority.claims, [(RUN,170)])
        self.assertEqual(len(self.supervisor.effects), 1)
        self.assertEqual(self.supervisor.effects[0].deadline_ms, 200)
        self.assertEqual(self.run_plan()["verdict"], "HOLD")

    def test_o1_invalid_budget_no_effect(self):
        for budget in (Budget(20,10,10), Budget(True,1,1), Budget(100,0,10)):
            with self.subTest(budget=budget):
                self.reset()
                self.assert_hold(self.run_plan(budget=budget), "O1")
                self.assertFalse(self.supervisor.attempts)

    def test_o1_claim_time_consumes_work_budget(self):
        self.authority.delay = 70
        self.assert_hold(self.run_plan(), "O1")
        self.assertFalse(self.linux.pre_calls)
        self.assertFalse(self.supervisor.attempts)

    def test_o1_preflight_late_zero_effect(self):
        self.linux.pre_delay = 69
        self.assert_hold(self.run_plan(), "O1")
        self.assertFalse(self.supervisor.attempts)

    def test_o1_authorization_late_zero_effect(self):
        self.verifier.before_authorize = lambda: setattr(self.clock,"ms",170)
        self.assert_hold(self.run_plan(), "O1")
        self.assertFalse(self.supervisor.attempts)

    def test_o1_supervisor_late_cleanup_no_observation_retry(self):
        self.supervisor.delay = 90
        self.assert_hold(self.run_plan(), "O1")
        self.assertEqual(len(self.supervisor.effects), 1)
        self.assertFalse(self.linux.obs_calls)

    def test_o1_cleanup_reserve_not_extended(self):
        self.supervisor.change = lambda s: replace(s, cleanup_started_ms=170, cleanup_finished_ms=180)
        self.assert_hold(self.run_plan(), "O1")

    def test_o1_independent_observation_at_deadline_holds_no_late_hold_io(self):
        self.linux.obs_delay = 200
        result = self.run_plan()
        self.assert_hold(result, "O1")
        self.assertFalse(result["hold_recorded"])
        self.assertEqual(self.authority.holds, [])
        self.assertTrue(self.authority.used)

    def test_o1_verification_late(self):
        self.verifier.before_observation_verify = lambda: setattr(self.clock,"ms",200)
        self.assert_hold(self.run_plan(), "O1")

    def test_o1_timeout_and_io_overflow_incomplete_or_error(self):
        for changes in ({"timed_out":True}, {"stdout_bytes":MAX_IO+1},
                        {"stdout_bytes":MAX_IO,"stderr_bytes":1}, {"captures_complete":False},
                        {"exit_code":1}, {"work_finished_ms":99}):
            with self.subTest(changes=changes):
                self.reset()
                self.supervisor.change = lambda r: replace(r, **changes)
                self.assert_hold(self.run_plan(), "O1")
                self.assertFalse(self.linux.obs_calls)

    def test_o1_clock_regression_refuses_before_effect(self):
        self.verifier.before_authorize = lambda: setattr(self.clock,"ms",99)
        self.assert_hold(self.run_plan(), "O1")
        self.assertFalse(self.supervisor.attempts)

    def test_o2_missing_transitive_dependency_unknown_or_path_escape(self):
        entries = PLAN.artifacts
        cases = (entries[:2]+entries[3:], entries+(Artifact("z-extra","DEPENDENCY","extra","f"*64,1,()),),
                 (replace(entries[0], path="../cli"),)+entries[1:],
                 (replace(entries[0], path="/cli"),)+entries[1:],
                 (replace(entries[0], object_id=entries[1].object_id),)+entries[1:],
                 (replace(entries[0], kind="PYTHON"),)+entries[1:],
                 (replace(entries[0], path="bin"),)+entries[1:])
        for artifacts in cases:
            with self.subTest(artifacts=artifacts):
                self.reset()
                self.assert_hold(self.run_plan(replace(PLAN, artifacts=artifacts)), "O2")
                self.assertFalse(self.supervisor.attempts)

    def test_o2_changed_manifest_hash_type_identity_or_link_refused_prelaunch(self):
        for change in ({"artifact":replace(PLAN.artifacts[0],sha256="f"*64)},
                       {"artifact":replace(PLAN.artifacts[0],object_id="other")},
                       {"regular":False},{"link_count":2},{"within_root":False},
                       {"pinned":False},{"hash_verified":False},{"root_id":"other"}):
            with self.subTest(change=change):
                self.reset()
                def mutate(p):
                    m = p.manifest
                    return replace(p, manifest=replace(m, objects=(replace(m.objects[0],**change),)+m.objects[1:]))
                self.linux.pre_change = mutate
                self.assert_hold(self.run_plan(), "O2")
                self.assertFalse(self.supervisor.attempts)

    def test_o2_unknown_preflight_closure_or_enumeration_refused(self):
        for change in ({"complete":False},{"dependency_closure_verified":False},{"foreign_objects_absent":None}):
            self.reset()
            self.linux.pre_change = lambda p: replace(p,manifest=replace(p.manifest,**change))
            self.assert_hold(self.run_plan(), "O2")
            self.assertFalse(self.supervisor.attempts)

    def test_o2_manifest_replaced_after_execution(self):
        self.linux.obs_change = lambda o: replace(o,manifest=replace(o.manifest,objects=o.manifest.objects[:-1]))
        self.assert_hold(self.run_plan(), "O2")

    def test_o2_pin_token_or_stabilization_missing(self):
        for fields in ({"pin_token":"other"},{"pinned_through_cleanup":None}):
            self.reset()
            self.linux.obs_change = lambda o: replace(o,**fields)
            self.assert_hold(self.run_plan(), "O2")

    def test_o2_mount_allowlist_exact_ro_scratch_proc(self):
        expected = mounts()
        variants = (expected+(Mount("FILE","host","/host",True,0),),
                    tuple(replace(x,read_only=False) if x.kind=="FILE" else x for x in expected),
                    tuple(replace(x,limit_bytes=SCRATCH_BYTES+1) if x.kind=="SCRATCH" else x for x in expected),
                    tuple(replace(x,source_id="host-pid") if x.kind=="PROC" else x for x in expected),
                    expected[1:], expected+(expected[0],))
        for value in variants:
            self.reset()
            self.linux.obs_change = lambda o: replace(o,mounts=value)
            self.assert_hold(self.run_plan(), "O2")

    def test_o3_namespace_missing_host_alias_wrong_pid_or_unknown(self):
        ns = isolation().namespaces
        for fields in ({"namespaces":ns[:-1]},
                       {"namespaces":(replace(ns[0],sandbox_id=ns[0].host_id),)+ns[1:]},
                       {"namespaces":ns[:2]+(replace(ns[2],sandbox_id="wrong-pid"),)+ns[3:]},
                       {"namespace_enumeration_complete":None},{"own_proc":False},
                       {"maintained_through_exit":False}):
            self.reset()
            self.linux.obs_change = lambda o: replace(o,isolation=replace(o.isolation,**fields))
            self.assert_hold(self.run_plan(), "O3")

    def test_o3_extra_privilege_socket_fd_credentials_or_interop(self):
        for fields in ({"uid":0},{"gid":0},{"supplementary_groups":(1,)},
                       {"no_new_privs":False},{"capabilities":(0,0,0,1,0)},
                       {"network_devices":("eth0",)},{"loopback_down":False},{"routes_absent":False},
                       {"socket_creation_blocked":False},{"socket_enumeration_complete":None},
                       {"sockets_absent":False},{"windows_interop_blocked":False},
                       {"interop_enumeration_complete":False},{"interop_absent":False},
                       {"fd_enumeration_complete":False},{"fds":(0,1,2,3)},
                       {"stdio_bounded":False},{"credential_inheritance_blocked":False},
                       {"credential_enumeration_complete":False},{"credentials_absent":False},
                       {"host_mounts_absent":False},{"extra_devices_absent":False}):
            self.reset()
            self.linux.obs_change = lambda o: replace(o,isolation=replace(o.isolation,**fields))
            self.assert_hold(self.run_plan(), "O3")

    def test_o4_exact_init_and_own_tree_positive_required(self):
        for fields in ({"domain_id":"other"},{"pid_namespace_id":"host-pid"},{"init_host_pid":4322},
                       {"init_identity":"reused"},{"init_namespace_pid":2},
                       {"contained_before_runtime":False},{"exclusive_domain":False},
                       {"whole_tree_accounted":False},{"init_exited":False},{"init_reaped":False},
                       {"all_members_reaped":None},{"remaining":1}):
            self.reset()
            self.linux.obs_change = lambda o: replace(o,tree=replace(o.tree,**fields))
            self.assert_hold(self.run_plan(), "O4")

    def test_nz056_f01_remaining_tree_contradicts_cleanup(self):
        # Resource evidence still claims complete release, including domain
        # remaining=0, while independent tree accounting reports one process.
        self.linux.obs_change = lambda o: replace(o,tree=replace(o.tree,remaining=1))
        result = self.run_plan()
        self.assertEqual(self.linux.last_obs.tree.remaining, 1)
        self.assertEqual(self.linux.last_obs.resources, resources())
        domain = next(row for row in self.linux.last_obs.resources.rows if row.kind == "domain")
        self.assertIs(domain.released, True)
        self.assertEqual(domain.remaining, 0)
        self.assertEqual(result["checks"]["O3"], "PASS")
        self.assertEqual(result["checks"]["O4"], "HOLD")
        self.assert_hold(result, "O5")

    def test_o5_exact_owned_resources_and_scratch_bound(self):
        base = resources()
        for fields in ({"complete":False},{"only_owned_cleanup":False},
                       {"scratch_limit_bytes":SCRATCH_BYTES+1},{"scratch_peak_bytes":SCRATCH_BYTES+1},
                       {"rows":base.rows[:-1]},
                       {"rows":(replace(base.rows[0],owner=OTHER),)+base.rows[1:]},
                       {"rows":(replace(base.rows[0],released=False),)+base.rows[1:]},
                       {"rows":(replace(base.rows[0],remaining=1),)+base.rows[1:]},
                       {"rows":base.rows[:3]+(replace(base.rows[3],members=("missing-namespaces",)),)+base.rows[4:]}):
            self.reset()
            self.linux.obs_change = lambda o: replace(o,resources=replace(o.resources,**fields))
            self.assert_hold(self.run_plan(), "O5")

    def test_o6_missing_ports_no_effect(self):
        self.runner = Runner(self.clock, self.authority, self.supervisor, self.linux, None)
        self.assert_hold(self.run_plan(), "O6")
        self.assertFalse(self.supervisor.attempts)

    def test_o6_verifier_refusal_no_effect(self):
        self.verifier.authorized = False
        self.assert_hold(self.run_plan(), "O6")
        self.assertFalse(self.supervisor.attempts)

    def test_o6_revoked_after_authorize_before_effect(self):
        self.supervisor.before_effect = lambda: setattr(self.authority,"live",None)
        self.assert_hold(self.run_plan(), "O6")
        self.assertEqual(len(self.supervisor.attempts),1)
        self.assertFalse(self.supervisor.effects)

    def test_o6_deadline_at_effect_no_effect(self):
        self.supervisor.before_effect = lambda: setattr(self.clock,"ms",170)
        self.assert_hold(self.run_plan(), "O6")
        self.assertFalse(self.supervisor.effects)

    def test_o6_consumption_not_proven(self):
        self.supervisor.change = lambda s: replace(s,fence_consumed_at_effect=False)
        self.assert_hold(self.run_plan(), "O6")

    def test_o6_restart_single_use_authority_refuses_even_after_success(self):
        self.assertEqual(self.run_plan()["verdict"], "PASS_SYNTHETIC")
        restarted = Runner(self.clock,self.authority,self.supervisor,self.linux,self.verifier)
        self.assertEqual(restarted.run(PLAN,BUDGET)["verdict"],"HOLD")
        self.assertEqual(len(self.supervisor.effects),1)

    def test_o6_hold_write_failed_restart_still_refused(self):
        self.linux.pre_change = lambda p: replace(p,proof=b"")
        self.authority.fail_hold = True
        result = self.run_plan()
        self.assert_hold(result)
        self.assertFalse(result["hold_recorded"])
        restarted = Runner(self.clock,self.authority,self.supervisor,self.linux,self.verifier)
        self.assertEqual(restarted.run(PLAN,BUDGET)["verdict"],"HOLD")
        self.assertFalse(self.supervisor.effects)

    def test_o6_simulated_crash_after_effect_restart_never_relaunches(self):
        def crash(_):
            raise KeyboardInterrupt("synthetic host loss")
        self.supervisor.change = crash
        self.authority.fail_hold = True
        with self.assertRaises(KeyboardInterrupt):
            self.run_plan()
        self.assertEqual(len(self.supervisor.effects),1)
        restarted = Runner(self.clock,self.authority,self.supervisor,self.linux,self.verifier)
        self.assertEqual(restarted.run(PLAN,BUDGET)["verdict"],"HOLD")
        self.assertEqual(len(self.supervisor.effects),1)

    def test_missing_supervisor_receipt_no_retry(self):
        self.supervisor.change = lambda _: None
        self.assert_hold(self.run_plan())
        self.assertEqual(len(self.supervisor.effects),1)
        self.assertFalse(self.linux.obs_calls)

    def test_missing_or_unverified_supervisor_receipt_holds(self):
        self.verifier.sup_valid = False
        self.assert_hold(self.run_plan(), "O6")
        self.assertFalse(self.linux.obs_calls)

    def test_independent_source_or_provenance_missing_holds(self):
        for fields in ({"source_id":PLAN.supervisor_id},{"proof":b""},{"observed_ms":99}):
            self.reset()
            self.linux.obs_change = lambda o: replace(o,**fields)
            self.assert_hold(self.run_plan())
        self.reset()
        self.verifier.obs_valid = False
        self.assert_hold(self.run_plan())

    def test_supervisor_does_not_claim_manifest_or_isolation_enforcement(self):
        for fields in ({"manifest_enforced_before_runtime":False},
                       {"isolation_enforced_before_runtime":None}):
            self.reset()
            self.supervisor.change = lambda r: replace(r,**fields)
            self.assert_hold(self.run_plan())
            self.assertFalse(self.linux.obs_calls)

    def canonical_run(self):
        self.supervisor.plan=CANONICAL
        return self.run_plan(CANONICAL)

    def test_canonical_profile_concordance_and_exact_roles(self):
        expected=tuple((row.path[1:],row.size,row.sha256,row.kind,
                        tuple(dep[1:] for dep in diagnostic._OBSERVED_EDGES[row.path]))
                       for row in diagnostic.PROFILE)
        self.assertEqual(contract.CANONICAL_PROFILE,expected)
        self.assertEqual(len(expected),13)
        self.assertEqual(sorted(a.kind for a in CANONICAL.artifacts if a.kind!="DEPENDENCY"),["CLI","PYTHON"])
        self.assertEqual({(a.path,a.resolved_target) for a in contract.CANONICAL_ALIASES},
                         set(diagnostic.OBSERVED_ALIASES))
        import posixpath
        for a in contract.CANONICAL_ALIASES:
            self.assertFalse(a.relative_target.startswith("/"))
            self.assertEqual(posixpath.normpath(posixpath.join(posixpath.dirname(a.path),a.relative_target)),a.resolved_target)

    def test_canonical_full_synthetic_layout(self):
        result=self.canonical_run()
        self.assertEqual(result["verdict"],"PASS_SYNTHETIC")
        self.assertEqual(result["native_admission"],"NO_NATIVE_ADMISSION")
        self.assertEqual(result["checks"],dict.fromkeys(CHECKS,"PASS"))
        self.assertEqual(len(self.linux.last_obs.mounts),16)
        self.assertEqual(self.linux.last_obs.mounts[0],Mount("ROOT","root:"+RUN,"/",True,0))
        self.assertEqual(len(self.linux.last_obs.resources.rows),9)
        self.assertEqual(len(self.linux.last_obs.layout_evidence.aliases),5)

    def test_canonical_wrong_manifest_fields_zero_effect(self):
        rows=CANONICAL.artifacts
        altered=({"sha256":"0"*64},{"size":rows[0].size+1},{"path":"bin/alternative"},
                 {"kind":"PYTHON"},{"profile_kind":"ELF_DEP"},{"dependencies":()},
                 {"object_id":rows[1].object_id},{"object_id":"root:"+RUN})
        variants=[rows[:-1],rows+(replace(rows[0],path="usr/bin/extra"),),
                  tuple(reversed(rows))]
        variants.extend((replace(rows[0],**fields),)+rows[1:] for fields in altered)
        for value in variants:
            self.reset()
            self.assert_hold(self.run_plan(replace(CANONICAL,artifacts=value)),"O2")
            self.assertFalse(self.supervisor.attempts)
            self.assertFalse(self.authority.claims)

    def test_canonical_wrong_layout_or_stale_preflight_zero_effect(self):
        for layout in ("custom",None,contract.LEGACY_LAYOUT):
            self.reset()
            self.assert_hold(self.run_plan(replace(CANONICAL,layout=layout)),"O2")
            self.assertFalse(self.supervisor.attempts)
        self.reset()
        self.linux.pre_change=lambda p:replace(p,request=replace(p.request,plan=PLAN))
        self.assert_hold(self.canonical_run(),"O2")
        self.assertFalse(self.supervisor.attempts)

    def test_canonical_preflight_alias_root_and_missing_evidence(self):
        good=canonical_layout(CANONICAL)
        for evidence in (None,replace(good,minimal_root=False),replace(good,read_only_root=False),
                         replace(good,root_mount_id="root:stale"),
                         replace(good,alias_enumeration_complete=False),
                         replace(good,aliases=good.aliases[:-1]),
                         replace(good,aliases=good.aliases+(good.aliases[0],)),
                         replace(good,aliases=(replace(good.aliases[0],relative_target="../../host"),)+good.aliases[1:]),
                         replace(good,aliases=(replace(good.aliases[0],resolved_target="/wrong"),)+good.aliases[1:])):
            self.reset()
            self.linux.pre_change=lambda p:replace(p,layout_evidence=evidence)
            self.assert_hold(self.canonical_run(),"O2")
            self.assertFalse(self.supervisor.attempts)

    def test_canonical_observation_stale_mutated_and_incomplete_layout(self):
        good=canonical_layout(CANONICAL)
        for fields in ({"layout_evidence":None},{"layout_maintained_through_exit":False},
                       {"layout_evidence":replace(good,root_mount_id="root:stale")},
                       {"layout_evidence":replace(good,aliases=good.aliases[:-1])},
                       {"layout_evidence":replace(good,aliases=(replace(good.aliases[0],relative_target="/usr/lib"),)+good.aliases[1:])},
                       {"pin_token":"stale"}):
            self.reset()
            self.linux.obs_change=lambda o:replace(o,**fields)
            self.assert_hold(self.canonical_run(),"O2")
        self.reset()
        self.linux.obs_change=lambda o:replace(o,request=replace(o.request,plan=PLAN))
        self.assert_hold(self.canonical_run())
        self.reset()
        self.linux.obs_change=lambda o:replace(o,manifest=replace(o.manifest,
            objects=(replace(o.manifest.objects[0],artifact=replace(o.manifest.objects[0].artifact,sha256="0"*64)),)+o.manifest.objects[1:]))
        self.assert_hold(self.canonical_run(),"O2")

    def test_canonical_exact_mounts_and_root(self):
        good=mounts(CANONICAL)
        for value in (good[1:],(replace(good[0],read_only=False),)+good[1:],
                      (replace(good[0],source_id="host"),)+good[1:],
                      good+(Mount("FILE","unexpected","/host",True,0),),
                      tuple(replace(x,target="/runtime"+x.target) if x.kind=="FILE" else x for x in good)):
            self.reset()
            self.linux.obs_change=lambda o:replace(o,mounts=value)
            self.assert_hold(self.canonical_run(),"O2")

    def test_canonical_root_alias_cleanup_and_o4_dependency(self):
        good=resources(CANONICAL)
        for value in (good.rows[:-1],good.rows[:-2]+(replace(good.rows[-2],released=False),good.rows[-1]),
                      good.rows[:-1]+(replace(good.rows[-1],members=good.rows[-1].members[:-1]),),
                      good.rows[:-1]+(replace(good.rows[-1],remaining=1),),
                      good.rows[:1]+(replace(good.rows[1],members=good.rows[1].members[1:]),)+good.rows[2:]):
            self.reset()
            self.linux.obs_change=lambda o:replace(o,resources=replace(o.resources,rows=value))
            self.assert_hold(self.canonical_run(),"O5")
        self.reset()
        self.linux.obs_change=lambda o:replace(o,tree=replace(o.tree,remaining=1))
        self.assert_hold(self.canonical_run(),"O5")

    def test_canonical_missing_pre_runtime_layout_enforcement(self):
        self.supervisor.change=lambda receipt:replace(receipt,layout_enforced_before_runtime=False)
        self.assert_hold(self.canonical_run(),"O2")
        self.assertFalse(self.linux.obs_calls)

    def test_canonical_existing_deadline_fence_and_namespace_still_enforced(self):
        self.supervisor.before_effect=lambda:setattr(self.authority,"live",None)
        self.assert_hold(self.canonical_run(),"O6")
        self.assertFalse(self.supervisor.effects)
        self.reset()
        self.supervisor.before_effect=lambda:setattr(self.clock,"ms",170)
        self.assert_hold(self.canonical_run(),"O6")
        self.assertFalse(self.supervisor.effects)
        self.reset()
        self.linux.obs_change=lambda o:replace(o,isolation=replace(o.isolation,uid=0))
        self.assert_hold(self.canonical_run(),"O3")


if __name__ == "__main__":
    unittest.main()
