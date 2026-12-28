"""NZ464 actual NZ434 owner, actual checked-in NZ449 catalogue, no live sink."""
from contextlib import ExitStack
from dataclasses import asdict,replace,FrozenInstanceError
import hashlib
import json
import unittest
from unittest.mock import patch

import project_context_packet as cp
import project_memory_scope as pm
import semantic_memory as memory
import skill_registry as reg
import execution_authority as authority
import export_guard
import test_project_memory_scope as prior
import test_skill_registry as skills

RAW_PIN="5bb4e35ed1c67c801f44d8a01c50f28c12f948f1fe5a5cb8039894fb83d49984"
CAT_PIN="d56f106a6e734fc66ff757c5a36bf66b0ae78b41f65965bb7157a4c0b686cab6"
CARD_PIN="dedd8ed33a379de8e77172112de0dbfb948558108379d765a2ee15691b8b0326"
ENTRY=next(e for e in json.loads(skills.RAW)["cards"] if e["manifest"]["skill_id"]=="evidence-validation")

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=True,
                                     separators=(",",":"),allow_nan=False).encode("ascii")).hexdigest()


class IndependentContext(cp.ContextFixtureAuthority):
    """Fixture issuer pins inputs before the candidate sees the request."""
    def __init__(self,owner,approval):self.owner=owner;self.approval=approval
    def memory_owner(self):return self.owner
    def approved_context(self):return self.approval


def issued(owner,permit,*,k=3,bound=192,window=1024,host_changes=None,request_changes=None):
    raw=skills.RAW
    assert hashlib.sha256(raw).hexdigest()==RAW_PIN
    assert ENTRY["manifest_sha256"]==CARD_PIN
    # The conversation is randomly created by the original owner. The
    # independent synthetic issuer binds that actual ID, not a hardcoded alias.
    h=skills.host(scope_id=permit.conversation_id,**(host_changes or {}))
    b=skills.budget(window=window)
    q=skills.request(**(request_changes or {}))
    r=skills.review(host_sha256=digest(h),budget_sha256=digest(b))
    a=cp.ContextApproval("project_context_packet_v1","e"*32,"P_FIXTURE_ONLY",False,
        digest(asdict(permit)),prior.sha(prior.QUERY),digest(prior.Q),k,RAW_PIN,CAT_PIN,
        "evidence-validation",CARD_PIN,ENTRY["manifest"]["content_sha256"],digest(h),
        digest(q),digest(r),digest(b),bound,window)
    return [IndependentContext(owner,a),owner,a,permit,prior.QUERY,list(prior.Q),k,raw,r,h,q,b]


class PacketTests(unittest.TestCase):
    def setUp(self):
        self.h=prior.ProjectMemoryTests("test_A1_two_projects_identical_source_text_distinct_identity_and_ties")
        self.h.setUp()
        self.addCleanup(self.h.doCleanups);self.addCleanup(self.h.tearDown)
        self.enterContext(patch.object(memory,"search",side_effect=AssertionError("legacy search")))
        self.fallback=memory.search
        self.secret=self.enterContext(patch.object(export_guard,"known_secrets",side_effect=AssertionError("live registry")))

    def tearDown(self):
        self.fallback.assert_not_called();self.secret.assert_not_called()

    def hold(self,result):
        self.assertIs(type(result),cp.ContextHold)
        self.assertEqual(asdict(result),{"status":"HOLD","operational_authority":False,"actual_token_count":"UNKNOWN"})

    def prepared(self,o,**kw):
        entries,_=self.h.fixture_rows(o)
        p=o.permit(o.p,entries,o.c)
        return issued(o,p,**kw),entries

    def test_exact_project_hits_one_reviewed_skill_and_budget(self):
        with self.h.fixture() as o:
            args,entries=self.prepared(o);before=o.state()
            with patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search, \
                 patch.object(reg,"select",wraps=reg.select) as select:
                result=cp.compose(*args)
            self.assertIs(type(result),cp.ContextPacket)
            search.assert_called_once_with(o,args[3],args[4],args[5],args[6]);select.assert_called_once()
            self.assertEqual(select.call_args.args,(args[7],args[8],args[9],args[10],args[11]))
            self.assertEqual(result.status,"SYNTHETIC_DATA_ONLY")
            self.assertEqual((result.operational_status,result.operational_authority,result.actual_token_count),("HOLD",False,"UNKNOWN"))
            self.assertEqual(result.memory.kind,"MEMORY_DATA_UNTRUSTED")
            self.assertEqual(result.memory.scope,"PROJECT_SCOPED_NOT_CONVERSATION_ONLY")
            ids=sorted([entries[0].id,entries[1].id])+[entries[2].id]
            self.assertEqual([x.id for x in result.memory.hits],ids)
            expected={e.id:(e.source_id,e.content_sha256) for e in entries}
            for hit in result.memory.hits:
                self.assertEqual((hit.source,hit.content_sha256),expected[hit.id])
                self.assertEqual(prior.sha(hit.text),hit.content_sha256)
            self.assertEqual(result.skill,cp.SkillSection("SKILL_DATA_CANDIDATE","evidence-validation",
                CARD_PIN,ENTRY["manifest"]["content_sha256"],ENTRY["text"]))
            self.assertEqual((result.memory_token_upper_bound,result.skill_token_upper_bound,result.context_window,
                              result.occupied,result.generation_reserve,result.framing_reserve),(192,96,1024,256,128,16))
            self.assertLessEqual(len(reg.canonical(asdict(result))),16384)
            for forbidden in ("FOREIGN_PRIVATE_SENTINEL",prior.QUERY,str(o.path),args[3].project_anchor_sha256,
                              args[9]["grant_ref"],args[9]["policy_ref"],o.c,o.p):
                self.assertNotIn(forbidden,repr(result))
            with self.assertRaises(FrozenInstanceError):result.skill.text="changed"
            self.assertEqual(o.state(),before)

    def test_wrong_owned_pair_before_root_or_content_and_foreign_owner(self):
        with self.h.fixture() as o:
            entries,_=self.h.fixture_rows(o)
            p=o.permit(o.p,entries,o.d)
            args=issued(o,p);before=o.state()
            with patch.object(o.roots,"recheck",side_effect=AssertionError("root recheck")) as root, \
                 patch.object(pm,"_memory_path",side_effect=AssertionError("memory path")) as path, \
                 patch.object(pm,"_selected",side_effect=AssertionError("content")) as content, \
                 patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search:
                self.hold(cp.compose(*args))
                search.assert_called_once();root.assert_not_called();path.assert_not_called();content.assert_not_called()
            self.assertEqual(o.state(),before)
            with self.h.fixture() as foreign:
                args[1]=foreign
                with patch.object(pm,"project_memory_search",side_effect=AssertionError("search")) as search, \
                     patch.object(reg,"select",side_effect=AssertionError("select")) as select:
                    self.hold(cp.compose(*args));search.assert_not_called();select.assert_not_called()

    def test_unapproved_or_malformed_inputs_stop_before_calls(self):
        with self.h.fixture() as o:
            args,_=self.prepared(o);before=o.state();a=args[2]
            alterations=[(0,None),(2,replace(a,approval_id="f"*32)),(2,replace(a,continuation_enabled=True)),
                (3,replace(args[3],conversation_id=None)),(4,prior.QUERY+" altered"),(5,[4,0,0,0,0,0,0,0]),
                (6,6),(7,args[7]+b" "),(8,None),(8,{**args[8],"license_status":"UNKNOWN"}),
                (9,{**args[9],"scope_id":o.d}),(9,{**args[9],"data_class":"PUBLIC"}),
                (10,{**args[10],"skill_id":"python-review"}),(11,{**args[11],"window":2048})]
            with patch.object(pm,"project_memory_search",side_effect=AssertionError("search")) as search, \
                 patch.object(reg,"select",side_effect=AssertionError("select")) as select:
                for index,value in alterations:
                    changed=list(args);changed[index]=value;self.hold(cp.compose(*changed))
                for changed_approval in (replace(a,mode="C_FIXTURE_ONLY"),replace(a,continuation_enabled=True)):
                    changed=list(args);changed[0]=IndependentContext(o,changed_approval);changed[2]=changed_approval
                    self.hold(cp.compose(*changed))
                with patch.object(authority.restricted_policy,"OFFLINE_DEMO",True):self.hold(cp.compose(*args))
                with patch.object(authority,"RESTRICTED_SESSION",False):self.hold(cp.compose(*args))
                self.h.latch.set();self.hold(cp.compose(*args));self.h.latch.clear()
                search.assert_not_called();select.assert_not_called()
            self.assertEqual(o.state(),before)

    def test_combined_cap_and_exact_boundary(self):
        with self.h.fixture() as o:
            args,_=self.prepared(o,bound=96,window=512);before=o.state()
            # Existing budget leaves 112 slots; 96+96 both fit individually but not together.
            self.assertEqual(512-256-128-16,112)
            with patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search, \
                 patch.object(reg,"select",wraps=reg.select) as select:
                self.hold(cp.compose(*args));search.assert_not_called();select.assert_not_called()
                valid=issued(o,args[3],bound=16,window=512)
                result=cp.compose(*valid)
                self.assertIs(type(result),cp.ContextPacket)
                self.assertEqual(result.memory_token_upper_bound+result.skill_token_upper_bound+
                    result.occupied+result.generation_reserve+result.framing_reserve,result.context_window)
                search.assert_called_once();select.assert_called_once()
            self.assertEqual(o.state(),before)

    def test_no_match_denied_and_tampered_skill_or_memory_no_fallback(self):
        with self.h.fixture() as o:
            args,_=self.prepared(o);before=o.state()
            for bad in (issued(o,args[3],request_changes={"skill_id":"python-review"}),
                        issued(o,args[3],host_changes={"grant":{"capabilities":[],"routes":["local"],"data_classes":["LOCAL"]}})):
                with patch.object(reg,"select",wraps=reg.select) as select,patch.object(pm,"project_memory_search") as search:
                    self.hold(cp.compose(*bad));select.assert_called_once();search.assert_not_called()
            real_select=reg.select
            def wrong(*a):
                result=real_select(*a);result["selection"]["content"]["text"]="forged skill";return result
            with patch.object(reg,"select",side_effect=wrong) as select,patch.object(pm,"project_memory_search") as search:
                self.hold(cp.compose(*args));select.assert_called_once();search.assert_not_called()
            def changed_copy(raw,review,host,request,budget):
                review["token_upper_bound"]=1
                return real_select(raw,review,host,request,budget)
            with patch.object(reg,"select",side_effect=changed_copy) as select,patch.object(pm,"project_memory_search") as search:
                self.hold(cp.compose(*args));select.assert_called_once();search.assert_not_called()
            real_search=pm.project_memory_search
            for alter in (lambda hits:(replace(hits[0],text="different"),*hits[1:]),
                          lambda hits:(replace(hits[0],source="f"*32),*hits[1:]),
                          lambda hits:(hits[0],hits[0],hits[2])):
                def bad_search(*a):return alter(real_search(*a))
                with patch.object(pm,"project_memory_search",side_effect=bad_search) as search:
                    self.hold(cp.compose(*args));search.assert_called_once()
            self.assertEqual(o.state(),before)

    def test_final_export_owner_pin_and_stop_readback(self):
        for fault in ("export","stop","approval","owner","memory","project","root"):
            with self.subTest(fault=fault),self.h.fixture() as o:
                args,_=self.prepared(o);before=o.state()
                def during_export(text):
                    if '"version": "project_context_packet_v1"' not in text:return text
                    if fault=="export":raise PermissionError("not allowed")
                    if fault=="stop":self.h.latch.set()
                    if fault=="approval":args[0].approval=replace(args[2],approval_id="f"*32)
                    if fault=="owner":o.approved=None
                    if fault=="memory":o.seed([])
                    if fault=="project":o.store.save_draft(o.p,o.c,0,"synthetic changed")
                    if fault=="root":o.roots.missing=True
                    return text
                self.h.export.side_effect=during_export
                try:
                    with patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search, \
                         patch.object(reg,"select",wraps=reg.select) as select:
                        self.hold(cp.compose(*args));search.assert_called_once();select.assert_called_once()
                    self.assertTrue(any('"version": "project_context_packet_v1"' in c.args[0]
                                        for c in self.h.export.call_args_list))
                    if fault not in ("memory","project"):self.assertEqual(o.state(),before)
                finally:
                    self.h.latch.clear();self.h.export.side_effect=lambda text:text;self.h.export.reset_mock()

    def test_exact_limits_no_truncation_or_cross_scope(self):
        with self.h.fixture() as o:
            # 8192 memory bytes individually valid; escaped representation
            # exceeds the separate 16KiB whole-packet cap.
            one,ar=prior.ref_chunk(o.p,prior.SRC,0,"\x01"*4095+"a")
            two,br=prior.ref_chunk(o.p,prior.SRC,1,"\x02"*4095+"b")
            three,cr=prior.ref_chunk(o.p,prior.SRC,2,"extra")
            o.seed([ar,br,cr]);p=o.permit(o.p,[one,two,three],o.c);before=o.state()
            for k in (2,3):
                args=issued(o,p,k=k)
                with patch.object(pm,"project_memory_search",wraps=pm.project_memory_search) as search, \
                     patch.object(reg,"select",wraps=reg.select) as select:
                    self.hold(cp.compose(*args));search.assert_called_once();select.assert_called_once()
            args=issued(o,p,k=6)
            with patch.object(pm,"project_memory_search") as search,patch.object(reg,"select") as select:
                self.hold(cp.compose(*args));search.assert_not_called();select.assert_not_called()
            self.assertEqual(o.state(),before)
