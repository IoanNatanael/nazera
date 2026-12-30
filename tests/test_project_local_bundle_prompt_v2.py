"""Fresh actual selected P profiles; independent conservative budget projection."""
from contextlib import ExitStack
from dataclasses import fields, replace, asdict, FrozenInstanceError
import json
from unittest.mock import patch
import project_local_bundle_prompt as preview
import project_skill_bundle as sb
import project_memory_scope as pm
import project_goal_preflight as goal
import skill_registry as reg
import security_state as host
import test_project_local_bundle_prompt as prior
from test_project_local_bundle_prompt import canonical, sha, OBJECTIVE, HOSTILE

class Issuer(preview.PreviewAuthorityV2):
    def __init__(self,a):
        self.approval=a
        self.hook=None
    def approved_preview_v2(self):return self.approval
    def observe_preview_v2(self):return replace(self.approval) if self.hook is None else self.hook()

class FullFramingTests(prior.BundlePromptTests):
    def issue(self,o,category="ENGINEERING",count=2,F=663,*,window=None,legacy_delta=0,text=OBJECTIVE):
        # Independent issuance in harness: prior literal fixture builds exact
        # canonical reviews over the conservative legacy window, NOT full W.
        W=256+256+512+512*count+F+128 if window is None else window
        excess=F-512; projected=W-excess
        args,want=self.prepare_bundle(o,category,count=count,framing=512,
                                      window=projected+legacy_delta,text=text)
        old=args[1]; raw=json.loads(args[8])
        projection=preview.FramingProjection(W,F,excess,projected,512,
                                               raw["witness_id"],sha(args[8]))
        fields_old={f.name:getattr(old,f.name) for f in fields(preview.PreviewApproval)}
        fields_old["bounds"]=replace(old.bounds,window=W,framing=F)
        a=preview.PreviewApprovalV2(**fields_old,projection=projection)
        args[:2]=[Issuer(a),a]
        return args,want

    def change(self,args,**kw):
        args[1]=replace(args[1],**kw);args[0].approval=args[1]

    def deny(self,args,counts=(0,0,0,0),mode="P"):
        with ExitStack() as st:
            spies=[st.enter_context(patch.object(mod,n,wraps=getattr(mod,n))) for mod,n in
                   ((goal,"_read"),(sb,"select_bundle"),(pm,"project_memory_search"),(reg,"select"))]
            result=preview.preview_v2(*args,mode=mode)
        self.assertEqual(asdict(result),{"status":"HOLD","operational_authority":False,"actual_token_count":"UNKNOWN"})
        self.assertIs(type(result),preview.PreviewHold)
        self.assertEqual(tuple(s.call_count for s in spies),counts)

    def actual(self,category,count,F,*,window=None):
        with self.fixture() as o:
            args,wanted=self.issue(o,category,count,F,window=window)
            snapshot=o.state()
            with ExitStack() as st:
                spies=[st.enter_context(patch.object(mod,n,wraps=getattr(mod,n))) for mod,n in
                       ((goal,"_read"),(sb,"select_bundle"),(pm,"project_memory_search"),(reg,"select"))]
                writer=st.enter_context(patch.object(host,"connect",side_effect=AssertionError("writer")))
                result=preview.preview_v2(*args)
            self.assertIs(type(result),preview.PreviewV2)
            self.assertEqual(tuple(s.call_count for s in spies),(2,1,1,count))
            writer.assert_not_called()
            self.assertEqual(result.prompt,wanted)
            self.assertEqual(result.prompt_sha256,sha(wanted))
            self.assertEqual(result.version,"project_local_bundle_prompt_v2")
            self.assertEqual((result.actual_token_count,result.runtime_eligibility,result.admission,
                              result.operational_authority,result.cloud_export),
                             ("UNKNOWN","NOT_VERIFIED","NOT_AUTHORIZED",False,False))
            self.assertEqual(result.bounds,args[1].bounds)
            self.assertEqual(result.projection,args[1].projection)
            b=result.bounds; p=result.projection; legacy=json.loads(args[8])
            remaining=b.window-b.occupied-b.objective-b.memory-b.generation-F
            self.assertEqual(reg._budget(legacy),remaining)
            self.assertEqual((result.registry_occupied,result.registry_generation_reserve,result.available),(1024,128,remaining))
            self.assertEqual((legacy["window"],legacy["occupied"],legacy["framing_reserve"],
                              legacy["generation_reserve"]),(b.window-(F-512),1024,512,128))
            self.assertEqual(p.registry_budget_sha256,sha(args[8]))
            self.assertEqual(p.registry_witness,legacy["witness_id"])
            self.assertEqual(b.skills,count*512)
            self.assertEqual(remaining,b.skills if window is None else window-1024-128-F)
            self.assertGreaterEqual(remaining,b.skills)
            for call in spies[3].call_args_list:
                self.assertEqual(call.args[-1],legacy)
            obj=json.loads(result.prompt)
            self.assertEqual(obj["objective"],OBJECTIVE)
            self.assertEqual(len(obj["memory"]),3)
            self.assertIn(HOSTILE,[r[1] for r in obj["memory"]])
            self.assertEqual(len(obj["skills"]),count)
            overhead=len(wanted)-sum(len(canonical(t)) for t in
                 [obj["objective"],*(r[1] for r in obj["memory"]),*(r[3] for r in obj["skills"])])
            self.assertEqual(overhead,{"ENGINEERING":663,"SOFTWARE":810,"RESEARCH":813}[category])
            self.assertLessEqual(overhead,F)
            for s in (o.p,o.c,o.q,o.d,"PEER_DRAFT_SENTINEL","PEER_MEMORY_SENTINEL",prior.memory.QUERY,str(o.path)):
                self.assertNotIn(s,result.prompt)
            self.assertEqual(o.state(),snapshot)
            with self.assertRaises(FrozenInstanceError):result.projection.excess=0
            print("ACTUAL V2",category,count,"skills 3 hits bytes",len(wanted),"sha",sha(wanted),
                  "floor",overhead,"W/F/E/W'/f",b.window,F,p.excess,p.registry_window,p.registry_framing,
                  "available",remaining,"SUM",b.skills,"parity True",flush=True)

    def test_v01_engineering_two_equality(self):self.actual("ENGINEERING",2,663)
    def test_v02_software_three_equality(self):self.actual("SOFTWARE",3,810)
    def test_v03_research_three_equality(self):self.actual("RESEARCH",3,813)
    def test_v04_max_framing_unused_slots(self):self.actual("ENGINEERING",2,2048,window=8192)

    def test_v05_plus_one_all_categories(self):
        for cat,n,F in (("ENGINEERING",2,663),("SOFTWARE",3,810),("RESEARCH",3,813)):
            with self.subTest(category=cat),self.fixture() as o:
                args,_=self.issue(o,cat,n,F,window=1024+128+n*512+F-1)
                before=o.state()
                self.assertEqual(reg._budget(json.loads(args[8])),n*512-1)
                self.deny(args);self.assertEqual(o.state(),before)

    def test_v06_bounds_and_projection(self):
        for F,W in ((512,None),(2049,None),(True,None),(663,151),(662,None),(663,8193)):
            with self.subTest(F=F,W=W),self.fixture() as o:
                args,_=self.issue(o,F=F,window=W);self.deny(args)
        with self.fixture() as o:
            args,_=self.issue(o)
            old=args[1]
            for key,val in (("full_window",True),("excess",False),("registry_window",1),
                            ("registry_framing",513),("registry_witness","1"*32),
                            ("registry_budget_sha256","0"*64)):
                self.change(args,projection=replace(old.projection,**{key:val}));self.deny(args)
            for key,val in (("occupied",257),("objective",True),("memory",513),
                            ("generation",129),("skills",1025),("window",old.bounds.window+1)):
                self.change(args,projection=old.projection,bounds=replace(old.bounds,**{key:val}))
                self.deny(args)

    def test_v07_independently_rehashed_wrong_projected_window(self):
        with self.fixture() as o:
            args,_=self.issue(o,legacy_delta=151)
            self.assertEqual(reg._budget(json.loads(args[8])),1175)
            self.deny(args)

    def test_v08_foreign_wrong_owner_permit_mode_stop(self):
        with self.fixture() as o:
            args,_=self.issue(o);a=args[1]
            for selection in (replace(args[2],project_id=o.q),replace(args[2],conversation_id=o.d),
                              replace(args[2],category="SOFTWARE")):
                bad=list(args);bad[2]=selection
                with patch.object(o.roots,"recheck",side_effect=AssertionError("root")) as root:
                    self.deny(bad);root.assert_not_called()
            self.change(args,permit=replace(a.permit,conversation_id=o.d));self.deny(args)
            args[:2]=[Issuer(a),a]
            for mode in ("D","C",None):self.deny(args,mode=mode)
            args[0].hook=lambda:a;self.deny(args);args[0].hook=None
            args[0].hook=lambda:replace(a,projection=replace(a.projection));self.deny(args)
            args[0].hook=None
            o.f.latch.set();self.deny(args)

    def test_v09_wrong_pins_and_version_no_fallback(self):
        with self.fixture() as o:
            args,_=self.issue(o)
            self.assertEqual(preview.preview(*args),preview.PreviewHold())
            for index,replacement in ((3,"different"),(4,[1]*8),(8,b"{}"),(7,args[7][::-1]),
                                      (7,args[7][:-1])):
                bad=list(args);bad[index]=replacement;self.deny(bad)
            card=args[7][0]; review=json.loads(card.review);review["license_status"]="FORGED"
            bad=list(args);bad[7]=(replace(card,review=canonical(review).encode("ascii")),*args[7][1:])
            self.deny(bad)
        with self.fixture() as o:
            args,_=self.prepare_bundle(o)
            self.deny(args)

    def test_v10_actual_second_and_third_registry_denial(self):
        for k in (2,3):
            with self.subTest(k=k),self.fixture() as o:
                args,_=self.issue(o,"SOFTWARE",3,810);before=o.state();real=reg.select;calls=[];statuses=[]
                def refuse_at(*a):
                    calls.append(1)
                    if len(calls)==k:
                        # Call real original selector with an invalid review
                        # at the effect-free selection boundary; no fake PASS.
                        a=list(a);a[1]={}
                    r=real(*a)
                    statuses.append(r.get("status"))
                    return r
                with patch.object(reg,"select",side_effect=refuse_at),patch.object(
                        pm,"project_memory_search",side_effect=AssertionError("search")) as search:
                    self.assertEqual(preview.preview_v2(*args),preview.PreviewHold())
                    self.assertEqual(len(calls),k);search.assert_not_called()
                    self.assertEqual(statuses,["SELECTED_SYNTHETIC_DATA_ONLY"]*(k-1)+["HOLD"])
                self.assertEqual(o.state(),before)

    def test_v11_forged_and_reordered_bundle(self):
        for fault in ("reordered","missing","forged"):
            with self.subTest(fault=fault),self.fixture() as o:
                args,_=self.issue(o,"SOFTWARE",3,810);before=o.state();real=sb.select_bundle
                def changed(*a):
                    r=real(*a);self.assertIs(type(r),sb.SkillBundle)
                    sections=r.sections[::-1] if fault=="reordered" else r.sections[:-1] if fault=="missing" else (replace(r.sections[0],text="different"),*r.sections[1:])
                    return replace(r,sections=sections)
                with patch.object(sb,"select_bundle",side_effect=changed),patch.object(
                        pm,"project_memory_search",side_effect=AssertionError("search")) as search:
                    self.assertEqual(preview.preview_v2(*args),preview.PreviewHold());search.assert_not_called()
                self.assertEqual(o.state(),before)

    def test_v12_owner_drift_during_actual_bundle_and_search(self):
        for mod,name in ((sb,"select_bundle"),(pm,"project_memory_search")):
            with self.subTest(phase=name),self.fixture() as o:
                args,_=self.issue(o);before=o.state();real=getattr(mod,name)
                def drift(*a):
                    result=real(*a);args[0].approval=replace(args[1],stopped=True);return result
                with patch.object(mod,name,side_effect=drift) as spy:
                    self.assertEqual(preview.preview_v2(*args),preview.PreviewHold());spy.assert_called_once()
                self.assertEqual(o.state(),before)

    def test_v13_digest_secret_stale_and_export_loss(self):
        with self.fixture() as o:
            args,_=self.issue(o);self.change(args,expected_prompt_sha256="0"*64)
            self.deny(args,(1,1,1,2))
        with self.fixture() as o:
            args,_=self.issue(o,text="SYNTHETIC_KNOWN_SECRET");self.deny(args,(1,0,0,0))
        with self.fixture() as o:
            args,_=self.issue(o);o.store.save_draft(o.p,o.c,1,"Changed");self.deny(args)
        with self.fixture() as o:
            args,_=self.issue(o);real=pm._guard_record
            def drift(value,boundary):
                real(value,boundary)
                if "prompt" in value:o.f.latch.set()
            with patch.object(pm,"_guard_record",side_effect=drift):
                self.assertEqual(preview.preview_v2(*args),preview.PreviewHold())

    def test_v14_altered_memory(self):
        with self.fixture() as o:
            args,_=self.issue(o);before=o.state();real=pm.project_memory_search
            def change(*a):
                hits=real(*a);return (replace(hits[0],text="changed"),*hits[1:])
            with patch.object(pm,"project_memory_search",side_effect=change) as spy:
                self.assertEqual(preview.preview_v2(*args),preview.PreviewHold());spy.assert_called_once()
            self.assertEqual(o.state(),before)

    def test_v15_forged_review_even_with_new_byte_pins(self):
        with self.fixture() as o:
            args,_=self.issue(o,"RESEARCH",3,813);a=args[1];old=a.bundle_approval
            cards=list(args[7]);review=json.loads(cards[1].review)
            review["state"]="FORGED"
            cards[1]=replace(cards[1],review=canonical(review).encode("ascii"))
            pins=list(old.cards);pins[1]=replace(pins[1],review_sha256=sha(cards[1].review))
            # Even separately issued byte pins cannot override original
            # registry validation of a synthetic review's state.
            bad=replace(old,cards=tuple(pins))
            issuer=prior.bundle_fixtures.Issuer(bad)
            self.change(args,bundle_approval=bad,bundle_authority=issuer)
            args[7]=tuple(cards);self.deny(args)

    def test_v16_early_projection_before_owner_or_root(self):
        with self.fixture() as o:
            args,_=self.issue(o,legacy_delta=1)
            with patch.object(args[0],"approved_preview_v2",side_effect=AssertionError("owner")) as owner,patch.object(
                    o.roots,"recheck",side_effect=AssertionError("root")) as root:
                self.deny(args);owner.assert_not_called();root.assert_not_called()
