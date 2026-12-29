"""Actual original catalogue and separately frozen synthetic witness digests."""
from dataclasses import asdict, replace, FrozenInstanceError
import hashlib
import json
import unittest
from unittest.mock import patch

import project_skill_bundle as bundle
import skill_registry as reg
from test_skill_registry import CARD_PINS, CATALOG_PIN, RAW, rehash, entries, find

P = "1" * 32
C = "2" * 32
APP = "3" * 32
CASES = {
    "SECURITY": (("evidence-validation", "review"),),
    "ENGINEERING": (("engineering-analysis", "calculate"), ("mission-planning", "review")),
    "SOFTWARE": (("python-review", "review"), ("regression-design", "inspect"), ("mission-planning", "review")),
    "RESEARCH": (("technical-research", "research"), ("report-writing", "review"), ("context-selection", "inspect")),
}
CONTENT = {
    "context-selection": "f4ecbfa27c7b84bc935d5bf3a5241835cc3e9a08ee898b9357b463575d9829f7",
    "engineering-analysis": "1bb4abcdd1a2872f22cf627bbd82ac04dd73da4d4e9d4041c7f5f1974f4b6072",
    "evidence-validation": "294d43fe5c22bb4ff03291803c8c32afd5050ea8385141c5dbdebd909abb06bd",
    "mission-planning": "7773c1981e715978fedc7d11aaaf60207e1dad3decff1bbebf727354127c1c66",
    "python-review": "60c2ba005dc61c4d11c16794e6ef2012e3076cc50466bf75ccb1c2b66d91c3f6",
    "regression-design": "ed288d74f683c84eca45cf1d4413ff87a2929e561d8f8d6e1061b5218daa135e",
    "report-writing": "a6f78755cbbe647d125faa429f8c6e890dc60de2e464503e0b171d2e3398195d",
    "technical-research": "454bf60ca52f82020a139aa2de13b677629044a8a7152b6faa5aefcdc83ebb91",
}


def enc(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def literal_inputs(category, *, plus=0):
    scope = "engineering" if category == "SOFTWARE" else category.lower()
    budget = dict(state="VALIDATED_SYNTHETIC", window=2048, occupied=512,
                  generation_reserve=256, framing_reserve=128, witness_id="9"*32)
    hosts, requests, reviews = [], [], []
    for i, (name, cap) in enumerate(CASES[category]):
        # Exact same grant and policy maps; task tuple varies only by nomination.
        grant = {"capabilities": ["calculate", "inspect", "research", "review"],
                 "routes": ["local"], "data_classes": ["LOCAL", "PUBLIC"]}
        policy = {"capabilities": ["calculate", "inspect", "research", "review"],
                  "routes": ["local"], "data_classes": ["LOCAL"]}
        host = dict(state="CURRENT_SYNTHETIC", profile="Restricted", learning="OFF",
                    cost="Free-only", decision2="OFF", stopped=False, scope=scope,
                    scope_id=C, topic=name, compatibility="SYNTHETIC_OFFLINE_TEXT_V1",
                    capability=cap, route="local", data_class="LOCAL",
                    grant=grant, policy=policy, grant_ref="5"*64, policy_ref="6"*64,
                    witness_id=format(16+i, "032x"))
        request = dict(skill_id=name, capability=cap, route="local", data_class="LOCAL")
        review = dict(state="CURRENT_INDEPENDENT_SYNTHETIC",
                      review_ref=format(32+i, "032x"), license_status="REVIEWED_SYNTHETIC_ONLY",
                      license_ref=format(48+i, "032x"), eligibility="VALIDATED_SYNTHETIC",
                      catalog_sha256=CATALOG_PIN, manifest_sha256=CARD_PINS[name], skill_id=name,
                      host_sha256=sha(enc(host)), budget_sha256=sha(enc(budget)),
                      token_upper_bound=384+(plus if i==0 else 0))
        hosts.append(host);requests.append(request);reviews.append(review)
    return hosts, requests, reviews, budget

FROZEN_PINS = {('ENGINEERING', 0): ('7e400018d4ca4c3ae6a5634d4c71a20d3703a6305f6ad2e5df7377964e50f935',
                      (('7c576a87afe220f75553e1b56c653283720a7b416527f204bc66cf2be79ae77a',
                        '64be8782739382aed1749f42fbd2af4343b6eecf11fda78016cb988e60ef85bb',
                        '5381650b9558b1534bd19d02dcf45a8c3e65e2885e64dc373d1358a4d1f14ba1'),
                       ('c71cafe74cd6e8f017073deccff9b9b1e5bfc0f3005a387e1a0807ae44d3afc4',
                        'a0228df10c6ca50d95652147dc4c18fa6791843cf5d81235ab45ca9a3f5452ec',
                        'ca3b49aed95d48fef6e58fdf13a2d091d9a142b63afd0d8959ec332c5718a0a9'))),
 ('RESEARCH', 0): ('7e400018d4ca4c3ae6a5634d4c71a20d3703a6305f6ad2e5df7377964e50f935',
                   (('5826e5672d0ff4237349ac92ac199c3d44ada2176412713374cf7be9ebc38b8c',
                     '708d4c0e290fb7dcc235868de6e4df20f8836fde6fed33afae2810c4595a32c7',
                     '12ebbf9d11b37d5ba2cea223221b147f356f3fbb5e5f4ed86d86f0ff01e9488f'),
                    ('5a4eb8774979a4deaf894521f1d42b351f21f11eec804fb6d5c75a6b08043806',
                     'ffe18db7931f5c2786c005494ebd157e4fb1ec50cf20eda2a5eca1967e386935',
                     'b10ee978c9168701146e016c1ea83ef728e33d52c5a7a1b04234a39b407c6469'),
                    ('f276e8e9f5f8f067decb352294fcc27b61e27c66c820950e9f89c145952e52b6',
                     '10f8d912c74432fff5b67a42bbc7681e2384525504ba7fbda7093b66b3d568c1',
                     'cd4ea36527125b961d70147abb290ba045552f038e96e8d4b8251987b086a849'))),
 ('SECURITY', 0): ('7e400018d4ca4c3ae6a5634d4c71a20d3703a6305f6ad2e5df7377964e50f935',
                   (('fa256165d63b6ff598ecc3d51d673b1106d27c2d2430f921e698ad49be5f93af',
                     '92ff6350495162a6beafd191cc688adfdd4f34194dc6eff98bd3607febbf1dc8',
                     '13c1ae9ade3a01c352b346f6cc3793020c5dc492bb63fa06c15b8de106fa11bc'),)),
 ('SOFTWARE', 0): ('7e400018d4ca4c3ae6a5634d4c71a20d3703a6305f6ad2e5df7377964e50f935',
                   (('dc4793bf156d93a1ec6eb44fd78f96957d92dea95e31490c49c9ac2b24c4ac45',
                     '3f730e4f8e45019f2502c4a51fb9ad38eb9b3f547bf1505ac332ff99443c0a59',
                     'a59c34bb33de72070134dbe20f453f0796d181efac7ccc7d093b3398be417395'),
                    ('8317db744858bdc6a6f32fb181e2b4d844dbd588b89d77b1d6ee88b1a8219f93',
                     '606c05d3a4fa7d00fa33ec0255174315b8dbadb2f86ed737a517fa074527eb62',
                     'd90f43366f8b924df690bd9620bb7cb012a0d19fdb3232253e2df6c802728ff3'),
                    ('c4bf658abc8156b3c359b4d3f5843158bb781dfc1f5b320fee9b2e52bd7b3096',
                     'a0228df10c6ca50d95652147dc4c18fa6791843cf5d81235ab45ca9a3f5452ec',
                     'fe4075a59f66ad2d187cfda5d4016005458ee821480ecc6d6e3998a3afd3b18a'))),
 ('SOFTWARE', 1): ('7e400018d4ca4c3ae6a5634d4c71a20d3703a6305f6ad2e5df7377964e50f935',
                   (('dc4793bf156d93a1ec6eb44fd78f96957d92dea95e31490c49c9ac2b24c4ac45',
                     '3f730e4f8e45019f2502c4a51fb9ad38eb9b3f547bf1505ac332ff99443c0a59',
                     'dae34ee30542b46cc12bd6d94f0f2c9ca659c34adf6429477ac9b45a634d5ba3'),
                    ('8317db744858bdc6a6f32fb181e2b4d844dbd588b89d77b1d6ee88b1a8219f93',
                     '606c05d3a4fa7d00fa33ec0255174315b8dbadb2f86ed737a517fa074527eb62',
                     'd90f43366f8b924df690bd9620bb7cb012a0d19fdb3232253e2df6c802728ff3'),
                    ('c4bf658abc8156b3c359b4d3f5843158bb781dfc1f5b320fee9b2e52bd7b3096',
                     'a0228df10c6ca50d95652147dc4c18fa6791843cf5d81235ab45ca9a3f5452ec',
                     'fe4075a59f66ad2d187cfda5d4016005458ee821480ecc6d6e3998a3afd3b18a')))}


class Issuer(bundle.BundleAuthority):
    def __init__(self, a):
        self.approval = a
        self.observed = 0
        self.hook = None

    def approved_bundle(self):
        return self.approval

    def observe_bundle(self):
        self.observed += 1
        return replace(self.approval) if self.hook is None else self.hook()


def fixture(category="SOFTWARE", *, plus=0, mutate=None):
    hosts, reqs, reviews, budget = literal_inputs(category, plus=plus)
    if mutate:
        mutate(hosts, reqs, reviews, budget)
        # Negative witnesses are deliberately coherent even when invalid.
        # Test-only issuer, not a product pin minting function.
        for h, r in zip(hosts, reviews):
            r.update(host_sha256=sha(enc(h)), budget_sha256=sha(enc(budget)))
    cards = tuple(bundle.CardInput(enc(h), enc(q), enc(r)) for h,q,r in zip(hosts,reqs,reviews))
    values = tuple((sha(c.host), sha(c.request), sha(c.review)) for c in cards)
    if mutate is None:
        assert (sha(enc(budget)), values) == FROZEN_PINS[category, plus]
    pins = tuple(bundle.CardPin(name, CARD_PINS[name], CONTENT[name], *v, r["token_upper_bound"])
                 for (name,_),v,r in zip(CASES[category],values,reviews))
    a = bundle.BundleApproval(APP,P,C,category,pins,sha(enc(budget)),
                              sum(p.token_upper_bound for p in pins))
    return [Issuer(a),a,P,C,category,RAW,cards,enc(budget)]


class BundleTests(unittest.TestCase):
    def hold(self, args, *, calls=0):
        with patch.object(reg, "select", wraps=reg.select) as select:
            result = bundle.select_bundle(*args)
        self.assertIs(type(result), bundle.BundleHold)
        self.assertEqual(asdict(result), {"status":"HOLD","operational_authority":False,
                                          "actual_token_count":"UNKNOWN"})
        self.assertEqual(select.call_count,calls)

    def positive(self,category):
        args=fixture(category)
        with patch.object(reg,"select",wraps=reg.select) as select:
            result=bundle.select_bundle(*args)
        self.assertIs(type(result),bundle.SkillBundle)
        ids=[n for n,_ in CASES[category]]
        self.assertEqual(select.call_count,len(ids))
        self.assertEqual([x.skill_id for x in result.sections],ids)
        self.assertEqual((result.window,result.occupied,result.generation_reserve,result.framing_reserve,
                          result.available,result.supplied_upper_sum,result.approved_upper_bound),
                         (2048,512,256,128,1152,384*len(ids),384*len(ids)))
        self.assertEqual((result.status,result.runtime_eligibility,result.admission,result.operational_status,
                          result.operational_authority,result.actual_token_count),
                         ("SELECTED_SYNTHETIC_DATA_ONLY","NOT_VERIFIED","NOT_AUTHORIZED","HOLD",False,"UNKNOWN"))
        for s, call, item in zip(result.sections,select.call_args_list,args[6]):
            e=find(entries(),s.skill_id)
            self.assertEqual((s.text,s.manifest_sha256,s.content_sha256,s.token_upper_bound),
                             (e["text"],CARD_PINS[s.skill_id],CONTENT[s.skill_id],384))
            self.assertEqual(sha(s.text.encode()),CONTENT[s.skill_id])
            self.assertEqual(s.license_status,"REVIEWED_SYNTHETIC_ONLY")
            self.assertEqual(call.args,(RAW,json.loads(item.review),json.loads(item.host),
                                        json.loads(item.request),json.loads(args[7])))
            self.assertNotIn("capability",asdict(s))
        self.assertEqual(args[0].observed,2*len(ids)+2)
        with self.assertRaises(FrozenInstanceError):result.sections=()
        with self.assertRaises(FrozenInstanceError):result.sections[0].text="changed"
        print("ACTUAL",category,",".join(ids),"upper",result.supplied_upper_sum,
              "remaining",result.available,"text bytes",sum(len(s.text.encode()) for s in result.sections),
              "selects",select.call_count,flush=True)

    def test_01_security_one(self):self.positive("SECURITY")
    def test_02_engineering_two(self):self.positive("ENGINEERING")
    def test_03_software_three_at_equality(self):self.positive("SOFTWARE")
    def test_04_research_three(self):self.positive("RESEARCH")

    def test_05_aggregate_plus_one_even_if_each_fits(self):
        args=fixture(plus=1)
        self.assertTrue(all(p.token_upper_bound<=512 for p in args[1].cards))
        self.hold(args)
        self.assertEqual(args[0].observed,0)

    def test_06_duplicate_card_and_witnesses(self):
        args=fixture();a=args[1]
        args[1]=replace(a,cards=(a.cards[0],a.cards[0],a.cards[2]));args[0].approval=args[1]
        self.hold(args)
        for group,key in ((0,"witness_id"),(2,"review_ref"),(2,"license_ref")):
            def duplicate(*x):x[group][1][key]=x[group][0][key]
            self.hold(fixture(mutate=duplicate))

    def test_07_foreign_pair_category_and_scope(self):
        for i,v in ((2,"f"*32),(3,"f"*32),(4,"ENGINEERING")):
            args=fixture();args[i]=v
            self.hold(args);self.assertEqual(args[0].observed,0)
        self.hold(fixture(mutate=lambda h,q,r,b:h[1].update(scope_id="f"*32)))

    def test_08_host_and_policy_modes(self):
        for key,value in (("route","remote"),("data_class","PUBLIC"),("stopped",True),
                          ("state","STALE"),("learning","ON"),("cost","Paid"),("decision2","ON"),
                          ("grant_ref","a"*64),("policy_ref","a"*64),("scope","research")):
            def altered(h,q,r,b):h[1][key]=value
            self.hold(fixture(mutate=altered))
        for group in ("grant","policy"):
            def altered(h,q,r,b):h[1][group]["capabilities"].remove("calculate")
            self.hold(fixture(mutate=altered))
        # Equal maps but no requested capability in common intersection.
        def no_intersection(h,q,r,b):
            for v in h:v["policy"]["capabilities"]=["inspect"]
        self.hold(fixture(mutate=no_intersection))

    def test_09_review_and_explicit_nomination(self):
        for key,val in (("license_status","UNKNOWN"),("eligibility","UNKNOWN"),
                        ("state","REVOKED"),("manifest_sha256","f"*64),("token_upper_bound",513)):
            def changed(h,q,r,b):r[1][key]=val
            self.hold(fixture(mutate=changed))
        self.hold(fixture(mutate=lambda h,q,r,b:q[1].update(skill_id="AUTO")))
        self.hold(fixture(mutate=lambda h,q,r,b:q[1].update(skill_id="technical-research")))

    def test_10_catalog_rehashed_tamper(self):
        args=fixture();d=entries();e=find(d,"report-writing");e["text"]+="New unrelated text.\n"
        args[5]=rehash(d,e)
        self.assertEqual(reg.list_catalog(args[5])["status"],"CATALOG_METADATA_ONLY")
        self.hold(args)

    def test_11_malformed_type_canonical_and_budget(self):
        for i,val in ((5,bytearray(RAW)),(6,[]),(7,b"{}"),(7,b" "*1025)):
            args=fixture();args[i]=val;self.hold(args)
        for key,value in (("aggregate_upper_bound",True),("stopped",0),("cards",()),
                          ("cards",list(fixture()[1].cards))):
            args=fixture();args[1]=replace(args[1],**{key:value});args[0].approval=args[1];self.hold(args)
        self.hold(fixture(mutate=lambda h,q,r,b:b.update(occupied=True)))
        self.hold(fixture(mutate=lambda h,q,r,b:b.update(generation_reserve=0)))
        self.hold(fixture(mutate=lambda h,q,r,b:r[0].update(token_upper_bound=True)))
        args=fixture();c=args[6][0];bad=replace(c,host=c.host+b" ")
        p=replace(args[1].cards[0],host_sha256=sha(bad.host))
        args[6]=(bad,*args[6][1:]);args[1]=replace(args[1],cards=(p,*args[1].cards[1:]))
        args[0].approval=args[1];self.hold(args)

    def test_12_forged_result_and_kth_denial(self):
        for fault in ("denial","text","extra","count","authority"):
            args=fixture();real=reg.select;seen=[]
            def changed(*a):
                seen.append(1);r=real(*a)
                if len(seen)==2:
                    if fault=="denial":return {"status":"HOLD"}
                    if fault=="text":r["selection"]["content"]["text"]="forged"
                    if fault=="extra":r["selection"]["extra"]="unexpected"
                    if fault=="count":r["selection"]["content_bytes"]=True
                    if fault=="authority":r["admission"]="AUTHORIZED"
                return r
            with patch.object(reg,"select",side_effect=changed) as select:
                self.assertEqual(bundle.select_bundle(*args),bundle.BundleHold())
                self.assertEqual(select.call_count,2)

    def test_13_mid_select_and_final_authority_loss(self):
        for at in (1,2,3):
            args=fixture();real=reg.select;seen=[]
            def changed(*a):
                result=real(*a);seen.append(1)
                if len(seen)==at:args[0].approval=replace(args[1],stopped=True)
                return result
            with patch.object(reg,"select",side_effect=changed) as select:
                self.assertEqual(bundle.select_bundle(*args),bundle.BundleHold())
                self.assertEqual(select.call_count,at)
        args=fixture()
        args[0].hook=lambda:replace(args[1],stopped=args[0].observed==8)
        self.hold(args,calls=3)

    def test_14_missing_or_reused_observation_and_pin_identity(self):
        args=fixture();args[0].approval=replace(args[1]);self.hold(args)
        args=fixture();args[0].hook=lambda:args[1];self.hold(args)
        args=fixture();old=replace(args[1]);args[0].hook=lambda:old;self.hold(args)

    def test_15_per_card_pin_and_approved_aggregate(self):
        for field in ("host_sha256","request_sha256","review_sha256","content_sha256","manifest_sha256"):
            args=fixture();p=replace(args[1].cards[2],**{field:"0"*64})
            args[1]=replace(args[1],cards=(*args[1].cards[:2],p));args[0].approval=args[1]
            self.hold(args)
        args=fixture();args[1]=replace(args[1],aggregate_upper_bound=1151);args[0].approval=args[1];self.hold(args)
        args=fixture();args[1]=replace(args[1],budget_sha256="0"*64);args[0].approval=args[1];self.hold(args)

    def test_16_selector_mutates_its_copies_no_effect_on_next(self):
        args=fixture();real=reg.select;seen=[]
        def changed(raw,r,h,q,b):
            result=real(raw,r,h,q,b);seen.append((h["topic"],b["occupied"]))
            h["grant"]["capabilities"].clear();r.clear();b["occupied"]=2048;q.clear()
            return result
        with patch.object(reg,"select",side_effect=changed):
            result=bundle.select_bundle(*args)
        self.assertIs(type(result),bundle.SkillBundle)
        self.assertEqual(seen,[(x[0],512) for x in CASES["SOFTWARE"]])

    def test_17_detached_no_io_and_unbounded_result_refused(self):
        args=fixture();real=reg.select
        with patch("builtins.open",side_effect=AssertionError("file read")), \
             patch("os.open",side_effect=AssertionError("file read")), \
             patch.object(reg,"select",wraps=real) as s:
            self.assertIs(type(bundle.select_bundle(*args)),bundle.SkillBundle)
            self.assertEqual(s.call_count,3)
        args=fixture()
        def bad(*a):
            r=real(*a);r["selection"]["content"]["text"]="x"*20000;return r
        with patch.object(reg,"select",side_effect=bad) as s:
            self.assertEqual(bundle.select_bundle(*args),bundle.BundleHold())
            self.assertEqual(s.call_count,1)
