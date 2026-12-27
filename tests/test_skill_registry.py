"""NZ449 actual checked-in catalogue; independent fixed synthetic review pins.

No runtime integration or license determination. The review pins below were
prepared over the original card/host/budget bytes, not computed from input
at selection. Test-only fixtures are not available to the product registry.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

import skill_registry as reg

CATALOG_PIN = "d56f106a6e734fc66ff757c5a36bf66b0ae78b41f65965bb7157a4c0b686cab6"
CARD_PINS = {
    "context-selection": "339b4de7449ec673633947418d4ba0e0288b3779ab196028f678473cae3a9a2e",
    "engineering-analysis": "b2934377c3a2762e8b7e21c58e3cf292dde7fb74299cef0372517c01db159d1b",
    "evidence-validation": "dedd8ed33a379de8e77172112de0dbfb948558108379d765a2ee15691b8b0326",
    "incident-analysis": "eb935b793592ae7748a1934b23c28ef19c7128327dde0dbc591b48b89cfcc93b",
    "mission-planning": "e92b6ba49bd969d5872d9e5ce5434ead267e76f2d24a48fd7ee51ff65071a99e",
    "python-review": "ba6285b9d979201f736b4f550307ebed2225c28f95b3414de9b5845501cdff26",
    "regression-design": "c044aec73eb81dd267f306f86992be5043d6c8635e75f57c5a1fee920f54679a",
    "report-writing": "19b844e058d449c8dbca5efb3f58a2a1b33cb84eeec04f458233280d6d9b63b9",
    "security-review": "e4fcc891fd35e07192fd7a1e4cca071c3d26a90f169301364b229ae730e99d7f",
    "technical-research": "ce220d2452c6ef0a5bbdff8816b1eae5861e7d730b5bdd4acd1d6f7186eeb577",
}
HOST_PIN = "0919330fd6659f50c4c695bacb9c80192cf7b53d1adffc8825c599557c3e4bfa"
BUDGET_PIN = "76f3b22bad702b3809c9edb85fe47c8c8677ca56525971738310d2f611659ed3"
SMALL_BUDGET_PIN = "8ddfcdbcde336affc1968b34434c4be589ab7425a9a06f1b0ee56f98a996276a"
RESTRICTED_POLICY_PIN = "278ca5a2340259066d5926c8c0b7a2b21d07b71316d4f1f9cb7c6da4c91187a1"
PUBLIC_TUPLE_PIN = "13ab72548b41617f73a4bf8361bde32c7dec1f728506d035234d05ad9f8690e0"
PY_REVIEW_HOST_PIN = "9acb2171920f07a2ee4722a4d543ad0c48682c600c6763e12450678f388e429a"
RAW = (Path(__file__).resolve().parents[1] / "skills_catalog.json").read_bytes()


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def sha(x):
    return hashlib.sha256(x).hexdigest()


def host(**changes):
    result = dict(state="CURRENT_SYNTHETIC", profile="Restricted", learning="OFF",
                  cost="Free-only", decision2="OFF", stopped=False, scope="security",
                  scope_id="4"*32, topic="security-review", compatibility="SYNTHETIC_OFFLINE_TEXT_V1",
                  capability="review", route="local", data_class="LOCAL",
                  grant={"capabilities": ["review"], "routes": ["local"],
                         "data_classes": ["LOCAL", "PUBLIC"]},
                  policy={"capabilities": ["inspect", "review"], "routes": ["local"],
                          "data_classes": ["LOCAL"]},
                  grant_ref="5"*64, policy_ref="6"*64, witness_id="7"*32)
    result.update(changes)
    return result


def budget(**changes):
    result = dict(state="VALIDATED_SYNTHETIC", window=512, occupied=256,
                  generation_reserve=128, framing_reserve=16, witness_id="8"*32)
    result.update(changes)
    return result


def review(name="evidence-validation", **changes):
    result = dict(state="CURRENT_INDEPENDENT_SYNTHETIC", review_ref="a"*32,
                  license_status="REVIEWED_SYNTHETIC_ONLY", license_ref="b"*32,
                  eligibility="VALIDATED_SYNTHETIC", catalog_sha256=CATALOG_PIN,
                  manifest_sha256=CARD_PINS[name], skill_id=name, host_sha256=HOST_PIN,
                  budget_sha256=BUDGET_PIN, token_upper_bound=96)
    result.update(changes)
    return result


def request(**changes):
    result = dict(skill_id="AUTO", capability="review", route="local", data_class="LOCAL")
    result.update(changes)
    return result


def entries():
    return json.loads(RAW)


def find(d, name="evidence-validation"):
    return next(e for e in d["cards"] if e["manifest"]["skill_id"] == name)


def rehash(d, e):
    """Test adversary recomputes self-asserted hashes, never the trusted review."""
    m = e["manifest"]
    body = e["text"].encode("utf-8")
    m.update(content_sha256=sha(body), content_bytes=len(body))
    e["manifest_sha256"] = sha(encode(m))
    d["manifest_sha256"] = sha(encode({"schema": d["schema"], "inventory": sorted(
        [{"skill_id": c["manifest"]["skill_id"], "manifest_sha256": c["manifest_sha256"]}
         for c in d["cards"]], key=lambda x: x["skill_id"])}))
    return encode(d)


class BuiltinSkillsTests(unittest.TestCase):
    def select(self, raw=RAW, *, r=None, h=None, q=None, b=None):
        return reg.select(raw, review() if r is None else r, host() if h is None else h,
                          request() if q is None else q, budget() if b is None else b)

    def held(self, result, why=None):
        self.assertEqual((result["status"], result["selection"], result["operational_status"]),
                         ("HOLD", None, "HOLD"))
        self.assertEqual(result["admission"], "NOT_AUTHORIZED")
        if why:self.assertEqual(result["reason"], why)
        self.assertNotIn("text", result)

    def test_exact_inventory_and_independent_digest_pins(self):
        listed = reg.list_catalog(RAW)
        self.assertEqual(listed["status"], "CATALOG_METADATA_ONLY")
        self.assertEqual(listed["catalog_sha256"], CATALOG_PIN)
        self.assertEqual({m["skill_id"]:m["manifest_sha256"] for m in listed["inventory"]}, CARD_PINS)
        self.assertEqual(len(listed["inventory"]), 10)
        for e in entries()["cards"]:
            m = e["manifest"]; raw = e["text"].encode("utf-8")
            self.assertEqual((m["content_sha256"],m["content_bytes"]),(sha(raw),len(raw)))
            self.assertEqual(sha(encode(m)),CARD_PINS[m["skill_id"]])
            self.assertNotIn(e["text"], str(listed))
        self.assertEqual(listed["operational_status"], "HOLD")
        self.assertEqual(listed["authority"], "NOT_ESTABLISHED")

    def test_positive_single_exact_synthetic_selection(self):
        r = self.select()
        self.assertEqual(r["status"], "SELECTED_SYNTHETIC_DATA_ONLY")
        s = r["selection"]; e = find(entries())
        self.assertEqual(s["skill_id"], "evidence-validation")
        self.assertEqual(s["manifest_sha256"], CARD_PINS[s["skill_id"]])
        self.assertEqual(s["content"], {"type":"DATA_INSTRUCTION_CANDIDATE","text":e["text"]})
        self.assertEqual(s["content_sha256"],sha(e["text"].encode()))
        self.assertEqual(s["illustrative_restrictions"],{"capabilities":["review"],"routes":["local"],"data_classes":["LOCAL"]})
        self.assertEqual((s["supplied_token_upper_bound"],s["synthetic_available_slots"],r["actual_token_count"]),(96,112,"UNKNOWN"))
        self.assertEqual((r["operational_status"],r["authority"],r["admission"],r["scripts"],r["learning"],r["decision2"]),
                         ("HOLD","NOT_ESTABLISHED","NOT_AUTHORIZED","NOT_AUTHORIZED","OFF","OFF"))

    def test_other_exact_card_with_separate_pin(self):
        h = host(scope="engineering",topic="python-review")
        r = self.select(h=h,q=request(skill_id="python-review"),r=review("python-review",host_sha256=PY_REVIEW_HOST_PIN))
        self.assertEqual(r["status"],"SELECTED_SYNTHETIC_DATA_ONLY")
        self.assertEqual(r["selection"]["content"]["text"],find(entries(),"python-review")["text"])

    def test_default_and_unknown_review_license_eligibility(self):
        self.held(reg.select(RAW), "host_shape")
        self.held(reg.select(RAW,None,host(),request(),budget()),"review_unknown_or_invalid")
        for changed in ({"state":"UNKNOWN"},{"license_status":"UNKNOWN"},{"license_ref":None},
                        {"eligibility":"UNKNOWN"},{"state":"REVOKED"},{"state":"CURRENT"}):
            self.held(self.select(r=review(**changed)),"review_unknown_or_invalid")

    def test_tamper_content_and_recomputed_hash(self):
        d = entries();e = find(d);e["text"] += "Changed.\n"
        self.held(self.select(encode(d)),"entry_limit")
        self.held(self.select(rehash(d,e)),"review_binding_mismatch")
        self.assertEqual(reg.list_catalog(rehash(d,e))["status"],"CATALOG_METADATA_ONLY")

    def test_changed_version_and_unrelated_manifest_change_hold(self):
        d = entries();e = find(d);e["manifest"]["version"]="1.0.1"
        self.held(self.select(rehash(d,e)),"review_binding_mismatch")
        d=entries();e=find(d,"report-writing");e["text"]+="New unrelated card.\n"
        self.held(self.select(rehash(d,e)),"review_binding_mismatch")

    def test_changed_catalog_pin_or_card_pin_or_self_approval(self):
        self.held(self.select(r=review(catalog_sha256="0"*64)),"review_binding_mismatch")
        self.held(self.select(r=review(manifest_sha256=CARD_PINS["security-review"])),"review_binding_mismatch")
        d=entries();d["manifest_sha256"]="0"*64
        self.held(self.select(encode(d)),"catalog_digest_mismatch")
        d=entries();e=find(d);e["manifest"]["approved"]=True
        self.held(self.select(rehash(d,e)),"manifest_allowlist")

    def test_scope_topic_and_exact_unknown_no_fallback(self):
        for q in (request(skill_id="python-review"),request(skill_id="missing-skill")):
            r=self.select(q=q)
            self.assertEqual((r["status"],r["selection"]),("NO_MATCH",None))
        r=self.select(h=host(topic="python-review"))
        self.assertEqual((r["status"],r["selection"]),("NO_MATCH",None))
        self.held(self.select(h=host(scope="UNKNOWN")),"host_unknown_or_refuted")

    def test_model_cannot_expand_current_task(self):
        for q in (request(capability="inspect"),request(route="crossref"),request(data_class="PUBLIC")):
            self.held(self.select(q=q),"request_context_mismatch")
        self.held(self.select(q=request(grant={"routes":["local"]})),"request_shape")

    def test_independent_current_host_and_budget_binding(self):
        for h in (host(scope_id="0"*32),host(grant_ref="0"*64),host(policy_ref="0"*64),host(witness_id="0"*32)):
            self.held(self.select(h=h),"review_binding_mismatch")
        self.held(self.select(b=budget(witness_id="0"*32)),"review_binding_mismatch")

    def test_policy_and_grant_intersection_even_with_matching_review(self):
        h=host();h["policy"]["capabilities"]=["inspect"]
        self.held(self.select(h=h,r=review(host_sha256=RESTRICTED_POLICY_PIN)),"task_tuple_outside_intersection")
        h=host(data_class="PUBLIC")
        self.held(self.select(h=h,q=request(data_class="PUBLIC"),r=review(host_sha256=PUBLIC_TUPLE_PIN)),"task_tuple_outside_intersection")

    def test_stop_unknown_route_cost_learning_decision2(self):
        for changed in ({"stopped":True},{"stopped":None},{"stopped":0},{"route":"crossref"},
                        {"profile":"UNKNOWN"},{"cost":"Paid"},{"learning":"ON"},{"decision2":"ON"},
                        {"grant":"UNKNOWN"},{"state":"STALE"},{"data_class":"SECRET"}):
            result=self.select(h=host(**changed))
            self.held(result)

    def test_budget_limit_no_fallback_and_exact_alternate(self):
        b=budget(occupied=304)
        self.held(self.select(b=b,r=review(budget_sha256=SMALL_BUDGET_PIN)),"context_cap_exceeded")
        self.held(self.select(b=b,r=review("security-review",budget_sha256=SMALL_BUDGET_PIN,token_upper_bound=48)),"review_binding_mismatch")
        r=self.select(b=b,q=request(skill_id="security-review"),r=review("security-review",budget_sha256=SMALL_BUDGET_PIN,token_upper_bound=48))
        self.assertEqual(r["selection"]["skill_id"],"security-review")
        self.held(self.select(r=review(token_upper_bound=513)),"context_cap_exceeded")

    def test_unknown_invalid_budget_and_bool(self):
        for b in (budget(state="UNKNOWN"),budget(occupied=True),budget(window=8193),
                  budget(generation_reserve=0),budget(framing_reserve=513),budget(witness_id=None)):
            self.held(self.select(b=b),"budget_unknown_or_invalid")
        self.held(self.select(r=review(token_upper_bound=True)),"review_unknown_or_invalid")

    def test_duplicate_keys_ids_malformed_utf8_and_depth(self):
        for raw in (RAW.replace(b'"schema":',b'"schema":"x","schema":',1),b'\xff',b'['*30+b']'*30,b'{}'):
            self.held(self.select(raw))
        d=entries();d["cards"][-1]=deepcopy(d["cards"][0])
        self.held(self.select(encode(d)),"duplicate_skill")
        d=entries();d["cards"].pop()
        self.held(self.select(encode(d)),"catalog_shape")

    def test_unsafe_metadata_and_unknown_license_manifest(self):
        for field,value in (("scripts",["run.py"]),("path","../SKILL.md"),("url","https://invalid.example"),
                            ("approval",True),("license","UNKNOWN"),("license","MIT"),
                            ("scope","engineering"),("requested_routes",["crossref"]),
                            ("description","marker\x01")):
            d=entries();e=find(d);e["manifest"][field]=value
            r=self.select(rehash(d,e));self.held(r)
            self.assertNotIn("marker",str(r));self.assertNotIn("run.py",str(r))

    def test_content_control_unicode_url_and_byte_limit(self):
        for val in ("marker\x01","marker\u202e","https://invalid.example","marker\t"," "*2):
            d=entries();e=find(d);e["text"]=val
            self.held(self.select(rehash(d,e)),"content_denied")
        d=entries();e=find(d);e["text"]="x"*2048
        self.assertEqual(reg.list_catalog(rehash(d,e))["status"],"CATALOG_METADATA_ONLY")
        e["text"]+="x";self.held(self.select(rehash(d,e)),"manifest_constraints")
        self.held(self.select(b"x"*(reg.MAX_CATALOG+1)),"catalog_limit")

    def test_deterministic_order_and_immutable_inputs(self):
        d=entries();d["cards"].reverse()
        h,q,b,r=host(),request(),budget(),review()
        snapshots=deepcopy((h,q,b,r))
        self.assertEqual(self.select(encode(d),h=h,q=q,b=b,r=r),self.select())
        self.assertEqual((h,q,b,r),snapshots)
        self.assertEqual(reg.list_catalog(encode(d)),reg.list_catalog(RAW))

    def test_exact_max_context_and_unknown_actual_token_count(self):
        # Externally supplied toy bound = 112 slots, exactly remaining.
        r=self.select(r=review(token_upper_bound=112))
        self.assertEqual(r["status"],"SELECTED_SYNTHETIC_DATA_ONLY")
        self.assertEqual(r["actual_token_count"],"UNKNOWN")
        self.held(self.select(r=review(token_upper_bound=113)),"context_cap_exceeded")

    def test_no_catalog_self_approval_or_partial_listing_on_corrupt_item(self):
        d=entries();find(d)["text"]="Arbitrary unreviewed content"
        listed=reg.list_catalog(encode(d))
        self.assertEqual((listed["status"],listed["inventory"],listed["selection"]),("HOLD",[],None))
        self.assertNotIn("Arbitrary",str(listed))
        self.held(reg.select(RAW,None,host(),request(),budget()))
