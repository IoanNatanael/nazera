"""NZ405 — independent synthetic accounting/continuation oracles.

Only the contention case invokes actual unchanged SecurityControl in a
disposable SQLite fixture; no runtime, provider, quota store or dispatch of
a real effect. Projection never invokes ledger/reservation. Provider window
and account/project evidence are typed mocks, not physical observations.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict,replace,FrozenInstanceError
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import adaptive_resource_budget as b
from security_control import (SecurityControl,SecurityDenied,MissionGrant,
                              ExecutionRequest,ExecutionOutcome,POLICY,MAX_OPERATION_TOKENS)

NOW=1800000000
END=NOW+600
METRICS=("rpm","tpm","rpd","tpd","monthly","neurons","safety_rpd")
MID="1"*32;PROJECT="2"*32;WORK="3"*32;OTHER="4"*32
GEM="gemini:fixture-a";GEM2="gemini:fixture-b";GROQ="groq:fixture-c"
LOCAL="local"
POLICY_PIN="a164bafd949c42a2ae158f144c63dab18b6084456ddd611f1606cd949e7f7225"


def h(label):
    return hashlib.sha256(label.encode("ascii")).hexdigest()


def ident(label):return h(label)[:32]


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=True,sort_keys=True,
        separators=(",",":"),allow_nan=False).encode("ascii")).hexdigest()


def grant_pin(g):
    v=asdict(g);v.pop("grant_sha256")
    return replace(g,grant_sha256=digest(v))


def inventory_pin(missions,rows):
    return digest({"missions":[asdict(x) for x in missions],
                   "executions":[asdict(x) for x in rows]})


def binding(fp,calls=1,tokens=32768,seconds=180):
    return digest({"fingerprint":fp,"calls":calls,"tokens":tokens,"seconds":seconds})


def quotas(limits=None,used=None,as_of=NOW):
    limits=limits or {};used=used or {}
    return b.Quotas(as_of,True,tuple(b.Window(k,"LIMITED",limits[k],used.get(k,0),
        NOW-60,NOW+60) if k in limits else b.Window(k,"NOT_APPLICABLE",None,None,None,None)
        for k in METRICS))


def account(provider):
    return b.Account(provider,ident(provider+" account"),h(provider+" config"),"FREE",True,True,
        NOW,END,quotas({"rpm":20,"rpd":100},{"rpm":2,"rpd":5}),
        quotas({"rpd":50},{"rpd":4}))


def route(name,family=None):
    if name==LOCAL:
        return b.Route(name,ident("local family"),None,h("local config"),True,"FREE",True,True,
            NOW,END,0,8192,4800,3000,None,None,None,None)
    provider=name.split(":",1)[0]
    a=account(provider)
    q=quotas({"rpm":10,"tpm":100000,"rpd":40},{"rpm":1,"tpm":300,"rpd":2})
    return b.Route(name,ident(family or name+" family"),a.account_id,a.config_sha256,True,"FREE",
        True,True,NOW,END,0,32768,16000,4096,q,None,None,None)


def execution(role,step,label,route_id=LOCAL,ordinal=None,mid=MID,state="succeeded",
              work=WORK,receipt=True):
    fp=h(label+" fingerprint")
    seconds=240 if route_id==LOCAL else 180
    calls=int(role in ("director","delegate","review"));tokens=32768*calls
    return b.Execution(mid,ident(label+" execution"),ident(label+" action"),step,role,route_id,
        fp,binding(fp,calls,tokens,seconds),h(label+" payload"),state,calls,tokens,seconds,
        calls,100*calls,True,work if ordinal else None,ordinal,
        h(label+" receipt") if role=="delegate" and receipt else None,
        True if role=="delegate" and receipt else None,True if role=="delegate" and receipt else None)


def counters(rows,mid=MID):
    own=[e for e in rows if e.mission_id==mid]
    return b.Counters(sum(e.role=="director" for e in own),
        sum(e.reserved_calls for e in own if e.route==LOCAL),
        sum(e.reserved_calls for e in own if e.route!=LOCAL),
        sum(e.role in b.TOOL_ROLES and e.role not in ("finish","stop") for e in own))


def fixture(rows=None,*,role="delegate",ordinal=1,requested=GEM,route_ids=(GEM,GROQ,LOCAL),
            director=LOCAL,excluded=(),grant_calls=20,used=None,project_limit=None,
            status="running",ack=False,label="next",snapshot_changes=None):
    rows=tuple(rows) if rows is not None else (execution("director",1,"prior director",director,1),)
    used=used or counters(rows)
    rs=tuple(route(r) if isinstance(r,str) else r for r in route_ids)
    names=tuple(r.route_id for r in rs)
    accounts=tuple(account(p) for p in dict.fromkeys(r.split(":",1)[0] for r in names if r!=LOCAL))
    g=grant_pin(b.Grant(MID,"0"*64,POLICY_PIN,False,24,grant_calls,grant_calls*32768,600,END,
         ("director","delegate","review","calculate"),names,("PUBLIC","LOCAL")))
    missions=(b.MissionUsage(MID,PROJECT,used),)+tuple(b.MissionUsage(mid,PROJECT,counters(rows,mid))
        for mid in sorted({e.mission_id for e in rows}-{MID}))
    inv=inventory_pin(missions,rows)
    step=used.steps+1 if role=="director" else used.steps
    payload=h(label+" payload")
    if role=="director":selection=(director,)
    elif requested=="auto":selection=tuple(r.route_id for r in rs if r.family_id not in excluded)
    else:selection=(requested,)
    proofs=tuple(b.RequestProof(r,ident(label+r+" execution"),h(label+r+" fingerprint"),
            binding(h(label+r+" fingerprint"),seconds=240 if r==LOCAL else 180),
            payload,h(label+r+" context"),True,250) for r in selection)
    p=b.Proposal(1,MID,g.grant_sha256,h("checkpoint"),inv,NOW,WORK,ident(label+" action"),step,ordinal,
        role,requested,payload,ordinal>2 if role!="review" else False,ack,200,100,64,proofs)
    project_limit=project_limit or b.ProjectLimit(60,60,60,60,120,100,100*32768,600,END)
    s=b.Snapshot(1,"ISOLATED_SYNTHETIC",PROJECT,h("project binding"),True,inv,True,MID,
        h("checkpoint"),g,WORK,NOW,NOW,END,status,False,True,True,False,False,
        b.MissionLimits(12,20,20,10,600),used,director,names,excluded,project_limit,
        missions,rows,accounts,rs,2,p)
    if snapshot_changes:s=replace(s,**snapshot_changes)
    return s,p


def update_quota(q,metric,**changes):
    return replace(q,windows=tuple(replace(w,**changes) if w.metric==metric else w for w in q.windows))


def route_change(s,name,**changes):
    return replace(s,routes=tuple(replace(r,**changes) if r.route_id==name else r for r in s.routes))


def account_change(s,name,**changes):
    return replace(s,accounts=tuple(replace(a,**changes) if a.provider==name else a for a in s.accounts))


def approved(s,p,**changes):
    p=replace(p,**changes)
    return replace(s,approved_next=p),p


def regrant(s,p,**changes):
    g=grant_pin(replace(s.grant,**changes))
    p=replace(p,grant_sha256=g.grant_sha256)
    return replace(s,grant=g,approved_next=p),p


def record(s,p,decision,label):
    q=next(x for x in p.proofs if x.route_id==decision.route)
    # Synthetic terminal receipt; no SecurityControl call in this helper.
    return b.Execution(MID,q.execution_id,p.action_id,p.step,p.role,q.route_id,q.fingerprint,
        q.binding_sha256,q.payload_sha256,"succeeded",1,32768,decision.estimated_seconds,1,100,True,
        WORK,p.ordinal,h(label+" receipt") if p.role=="delegate" else None,
        True if p.role=="delegate" else None,True if p.role=="delegate" else None)


class ProjectionTests(unittest.TestCase):
    def assert_hold(self,s,p,reason=None,partial=None):
        d=b.evaluate(s,p)
        self.assertIn(d.status,("HOLD","PARTIAL_HOLD"))
        if reason:self.assertEqual(d.reason,reason)
        if partial is not None:self.assertEqual(d.status,"PARTIAL_HOLD" if partial else "HOLD")
        self.assertIsNone(d.route);self.assertIsNone(d.estimated_calls)
        self.assertIsNone(d.estimated_tokens);self.assertIsNone(d.estimated_seconds)
        return d

    def assert_advisory(self,s,p,route_id):
        d=b.evaluate(s,p)
        self.assertEqual((d.status,d.reason,d.route,d.estimated_calls),
                         ("ADVISORY_CONTINUE","ADVISORY",route_id,1))
        self.assertEqual(d.estimated_tokens,144+64+(3000 if route_id==LOCAL else 4096))
        self.assertEqual(d.estimated_seconds,240 if route_id==LOCAL else 180)
        return d

    def test_G1_separate_model_shared_account_exhaustion(self):
        for scope in ("model","shared","account"):
            s,p=fixture()
            if scope=="model":
                r=s.routes[0];s=route_change(s,GEM,model=update_quota(r.model,"rpm",used=10))
            else:
                a=s.accounts[0];q=getattr(a,scope)
                s=account_change(s,"gemini",**{scope:update_quota(q,"rpd",used=100 if scope=="shared" else 50)})
            self.assert_hold(s,p,"QUOTA_EXHAUSTED")

    def test_G1_all_windows_and_provider_token_reservation(self):
        s,p=fixture(requested=GROQ)
        r=next(r for r in s.routes if r.route_id==GROQ)
        for k in ("tpm","tpd","monthly"):
            q=quotas({"rpm":10,"rpd":40,k:4239 if k!="monthly" else 0})
            self.assert_hold(route_change(s,GROQ,model=q),p,"QUOTA_EXHAUSTED")
        # Input estimate alone would fit; full output and overhead do not.
        q=quotas({"rpm":10,"rpd":40,"tpm":144})
        self.assert_hold(route_change(s,GROQ,model=q),p,"QUOTA_EXHAUSTED")

    def test_G1_cloudflare_neurons_and_nvidia_safety(self):
        cf="cloudflare:@cf/test/model"
        s,p=fixture(requested=cf,route_ids=(cf,LOCAL))
        r=s.routes[0];a=s.accounts[0]
        s=route_change(s,cf,neurons_manual=100,neurons_input_rate=4410,neurons_output_rate=61493)
        s=account_change(s,"cloudflare",shared=quotas({"rpm":20,"rpd":100,"neurons":100},{"neurons":99}))
        self.assert_hold(s,p,"QUOTA_EXHAUSTED")
        n="nvidia:fixture"
        s,p=fixture(requested=n,route_ids=(n,LOCAL))
        s=account_change(s,"nvidia",shared=quotas({"rpm":100,"rpd":100,"safety_rpd":300},{"rpm":30}))
        self.assert_hold(s,p,"QUOTA_EXHAUSTED")
        s=account_change(s,"nvidia",shared=quotas({"rpm":100,"rpd":100,"safety_rpd":300},{"safety_rpd":300}))
        self.assert_hold(s,p,"QUOTA_EXHAUSTED")

    def test_G1_cooldown_missing_and_stale_windows(self):
        s,p=fixture();r=s.routes[0]
        self.assert_hold(route_change(s,GEM,cooldown_until=NOW+1),p,"COOLDOWN")
        self.assert_hold(route_change(s,GEM,cooldown_until=None),p,"QUOTA_UNKNOWN")
        for q,reason in ((replace(r.model,as_of=NOW-31),"STALE"),
                         (replace(r.model,complete=None),"QUOTA_UNKNOWN"),
                         (update_quota(r.model,"rpd",used=None),"QUOTA_UNKNOWN"),
                         (update_quota(r.model,"rpd",reset=NOW),"QUOTA_UNKNOWN"),
                         (replace(r.model,windows=r.model.windows[:-1]),"QUOTA_UNKNOWN")):
            self.assert_hold(route_change(s,GEM,model=q),p,reason)

    def test_G1_gemini_premium_mission_cap_and_independent_context_bound(self):
        premium="gemini:gemini-4-hydrogen"
        rows=[]
        for i in range(1,9):
            oldwork=ident("historical work"+str(i))
            rows.append(execution("director",i,"prem d"+str(i),LOCAL,1,work=oldwork))
            rows.append(execution("delegate",i,"prem a"+str(i),premium,1,work=oldwork))
        rows.append(execution("director",9,"new director",LOCAL,1))
        s,p=fixture(rows,requested=premium,route_ids=(premium,LOCAL))
        self.assert_hold(s,p,"HARD_CAP")
        s,p=fixture()
        # Approximate sum is 4304, but independent conservative bound gives
        # 250+4096. The latter must not be bypassed by the lower estimate.
        q=quotas({"rpm":10,"rpd":40,"tpm":4320})
        self.assert_hold(route_change(s,GEM,model=q),p,"QUOTA_EXHAUSTED")

    def test_G2_unknown_entitlement_account_project_and_pro(self):
        s,p=fixture()
        for changed,reason in ((replace(s,project_complete=None),"PROJECT_UNKNOWN"),
                               (replace(s,project_binding_sha256=None),"PROJECT_UNKNOWN"),
                               (replace(s,inventory_complete=False),"INVENTORY"),
                               (replace(s,pro_enabled=True),"PRO_DISABLED"),
                               (replace(s,decision2=True),"PRO_DISABLED"),
                               (replace(s,learning_off=False),"PRO_DISABLED"),
                               (account_change(s,"gemini",entitlement="UNKNOWN"),"FREE_UNKNOWN"),
                               (account_change(s,"gemini",entitlement_verified=None),"FREE_UNKNOWN"),
                               (account_change(s,"gemini",binding_verified=None),"ACCOUNT_UNKNOWN"),
                               (route_change(s,GEM,account_id=ident("other account")),"ACCOUNT_UNKNOWN")):
            self.assert_hold(changed,p,reason)

    def test_G2_same_provider_no_account_pooling_or_config_drift(self):
        s,p=fixture(requested="auto",route_ids=(GEM,GEM2,LOCAL))
        a=s.accounts[0]
        self.assert_hold(replace(s,accounts=(a,replace(a,account_id=ident("other")))),p,"ACCOUNT_UNKNOWN")
        explicit,p=fixture(requested=GEM2,route_ids=(GEM,GEM2,LOCAL))
        self.assert_hold(route_change(explicit,GEM2,config_sha256=h("drift")),p,"ACCOUNT_UNKNOWN")

    def test_G2_openrouter_paid_or_fallback_never_eligible(self):
        name="openrouter:fixture/model:free"
        s,p=fixture(requested=name,route_ids=(name,LOCAL))
        self.assert_advisory(s,p,name)
        for changes in (dict(zero_price=False),dict(no_fallback=False),dict(tier="PRO")):
            self.assert_hold(route_change(s,name,**changes),p,"FREE_UNKNOWN")

    def test_G3_hard_caps_grant_tokens_project_and_mission(self):
        s,p=fixture()
        for gchange in (dict(calls=1,tokens=32768),dict(actions=1),
                        dict(tokens=32768+5000)):
            x,y=regrant(s,p,**gchange)
            self.assert_hold(x,y,"HARD_CAP")
        for change in (dict(calls=1),dict(actions=1),dict(tokens=32768),dict(cloud=0)):
            self.assert_hold(replace(s,project_limit=replace(s.project_limit,**change)),p,"HARD_CAP")
        self.assert_hold(replace(s,limits=replace(s.limits,cloud=0)),p,"HARD_CAP")

    def test_G3_project_inventory_other_mission_and_no_double_count(self):
        rows=(execution("director",1,"d",LOCAL,1),
              execution("director",1,"other d",GEM,1,OTHER))
        s,p=fixture(rows)
        d=self.assert_advisory(s,p,GEM)
        self.assertEqual(d.hard_remaining.grant_calls,19)
        self.assertEqual(d.hard_remaining.project_calls,98) # two, not four ledger/provider views
        self.assertEqual(d.hard_remaining.project_tokens,100*32768-2*32768)
        self.assert_hold(replace(s,project_limit=replace(s.project_limit,calls=2)),p,"HARD_CAP")
        self.assert_hold(replace(s,missions=(s.missions[0],)),p,"INVENTORY")

    def test_G3_mission_counters_before_reservation_not_refunded(self):
        s,p=fixture(used=b.Counters(1,2,0,1))
        d=self.assert_advisory(s,p,GEM)
        self.assertEqual(d.hard_remaining.project_calls,98)
        self.assertEqual(d.hard_remaining.project_actions,117)
        self.assertEqual(d.hard_remaining.grant_calls,19)

    def test_F01_exact_project_token_boundary_before_and_after_reserve(self):
        director=execution("director",1,"prior director",LOCAL,1)
        review=execution("review",1,"prior review",GEM)
        used=b.Counters(1,1,1,0)
        for rows in ((director,),(director,review)):
            with self.subTest(reserved=len(rows)==2):
                s,p=fixture(rows,role="director",requested=LOCAL,used=used)
                limit=replace(s.project_limit,tokens=3*32768)
                self.assert_hold(replace(s,project_limit=replace(limit,tokens=limit.tokens-1)),p,"HARD_CAP")
                d=self.assert_advisory(replace(s,project_limit=limit),p,LOCAL)
                self.assertEqual(d.hard_remaining.project_tokens,32768)
                self.assertEqual(d.hard_remaining.grant_tokens,(20-len(rows))*32768)

    def test_F01_multiple_missions_local_and_cloud_gaps(self):
        rows=(execution("director",1,"current",LOCAL,1),
              execution("director",1,"other",GEM,1,OTHER))
        s,p=fixture(rows,role="director",requested=LOCAL,used=b.Counters(1,2,0,0))
        missions=(s.missions[0],replace(s.missions[1],used=b.Counters(1,0,3,0)))
        inv=inventory_pin(missions,rows)
        s,p=approved(replace(s,missions=missions,inventory_sha256=inv),p,inventory_sha256=inv)
        d=self.assert_advisory(s,p,LOCAL)
        self.assertEqual(d.hard_remaining.project_calls,95)
        self.assertEqual(d.hard_remaining.project_tokens,95*32768)
        self.assertEqual(d.hard_remaining.grant_tokens,19*32768)

    def test_F01_revoked_identity_covers_only_its_own_counter(self):
        director=execution("director",1,"current",LOCAL,1)
        revoked=replace(execution("review",1,"no start",GEM,state="revoked"),
                        observed_calls=None,observed_tokens=None,metrics_complete=False)
        for rows,charged in (((director,revoked),2),((director,),3)):
            with self.subTest(revoked_present=len(rows)==2):
                s,p=fixture(rows,role="director",requested=LOCAL,used=b.Counters(1,1,2,0))
                d=self.assert_advisory(s,p,LOCAL)
                self.assertEqual(d.hard_remaining.project_calls,97)
                self.assertEqual(d.hard_remaining.project_tokens,(100-charged)*32768)
                self.assertEqual(d.hard_remaining.grant_tokens,19*32768)
                self.assert_hold(replace(s,inventory_complete=False),p,"INVENTORY")

    def test_F01_aligned_charges_and_tool_do_not_add_model_liability(self):
        rows=(execution("director",1,"current",LOCAL,1),
              execution("review",1,"review",GEM),
              execution("calculate",1,"tool"))
        s,p=fixture(rows,role="director",requested=LOCAL)
        d=self.assert_advisory(s,p,LOCAL)
        self.assertEqual(d.hard_remaining.project_actions,117)
        self.assertEqual(d.hard_remaining.project_tokens,98*32768)

    def test_G3_deadline_per_operation_not_sum_of_timeout_reservations(self):
        rows=(execution("director",1,"d1",LOCAL,1),execution("delegate",1,"a1",GEM,1),
              execution("director",2,"d2",LOCAL,2))
        s,p=fixture(rows,ordinal=2)
        d=self.assert_advisory(s,p,GEM)
        self.assertEqual(d.hard_remaining.deadline_seconds,600)
        # 240+180+240 > original window: reservation ceilings are not summed.
        self.assert_hold(replace(s,now=END),p,"STALE")
        x,y=regrant(s,p,seconds=179)
        self.assert_hold(x,y,"DEADLINE")

    def test_G4_two_plus_two_with_actual_separate_director_review_charges(self):
        rows=[]
        for i in range(1,5):
            s,p=fixture(rows,role="director",ordinal=i,requested=LOCAL,label="director"+str(i),grant_calls=10)
            d=self.assert_advisory(s,p,LOCAL);rows.append(record(s,p,d,"director"+str(i)))
            s,p=fixture(rows,ordinal=i,label="delegate"+str(i),grant_calls=10)
            d=self.assert_advisory(s,p,GEM);self.assertEqual(d.soft_remaining,max(0,3-i))
            rows.append(record(s,p,d,"delegate"+str(i)))
            if i==2:
                s,p=fixture(rows,role="director",ordinal=3,requested=LOCAL,label="review director",grant_calls=10)
                d=self.assert_advisory(s,p,LOCAL);rows.append(record(s,p,d,"review director"))
                s,p=fixture(rows,role="review",ordinal=2,requested=GROQ,label="review",grant_calls=10)
                d=self.assert_advisory(s,p,GROQ);rows.append(record(s,p,d,"review"))
        self.assertEqual(len(rows),10)
        s,p=fixture(rows,role="director",ordinal=5,requested=LOCAL,label="fifth",grant_calls=10)
        d=self.assert_hold(s,p,"SOFT_LIMIT",partial=True)
        self.assertEqual(d.evidence_refs,tuple(h("delegate"+str(i)+" receipt") for i in range(1,5)))
        self.assertEqual((d.hard_remaining.grant_calls,d.soft_remaining),(0,0))

    def test_G4_continuation_requires_explicit_request_and_overhead(self):
        rows=(execution("director",1,"d1",LOCAL,1),execution("delegate",1,"a1",GEM,1),
              execution("director",2,"d2",LOCAL,2),execution("delegate",2,"a2",GEM,2))
        s,p=fixture(rows,role="director",ordinal=3,requested=LOCAL)
        x,y=approved(s,p,continuation=False)
        self.assert_hold(x,y,"CONTINUATION",partial=True)
        s,p=fixture(rows,ordinal=3) # no new director for proposed new step
        self.assert_hold(s,p,"DIRECTOR_REQUIRED",partial=True)
        # The same previous step cannot be recycled for next specialist:
        # bind a new distinct step and observe checkpoint refusal.
        x,y=approved(s,p,step=3)
        self.assert_hold(x,y,"CHECKPOINT")
        s,p=fixture(rows,role="director",ordinal=3,requested=LOCAL,grant_calls=4)
        d=self.assert_hold(s,p,"HARD_CAP",partial=True)
        self.assertEqual(d.evidence_refs,(h("a1 receipt"),h("a2 receipt")))

    def test_G5_partial_checkpoint_resume_ack_and_no_restart(self):
        rows=(execution("director",1,"d1",LOCAL,1),execution("delegate",1,"a1",GEM,1),
              execution("director",2,"d2",LOCAL,2))
        s,p=fixture(rows,ordinal=2,status="interrupted",ack=True)
        d=self.assert_advisory(s,p,GEM)
        self.assertEqual(d.evidence_refs,(h("a1 receipt"),))
        x,y=approved(s,p,resume_ack=False)
        self.assert_hold(x,y,"CHECKPOINT")
        self.assert_hold(replace(s,status="budget_exhausted"),p,"CHECKPOINT")
        self.assert_hold(replace(s,checkpoint_sha256=h("new checkpoint")),p,"BINDING")

    def test_G5_missing_receipt_and_failed_partial_never_redo(self):
        for state,receipt in (("succeeded",False),("failed",True)):
            rows=(execution("director",1,"d1",LOCAL,1),
                  execution("delegate",1,"a1",GEM,1,state=state,receipt=receipt),
                  execution("director",2,"d2",LOCAL,2))
            s,p=fixture(rows,ordinal=2)
            self.assert_hold(s,p,"RECEIPT")
        rows=(execution("director",1,"d1",LOCAL,1),execution("delegate",1,"a1",GEM,1),
              execution("director",2,"d2",LOCAL,2),execution("delegate",2,"a2",GEM,2,receipt=False),
              execution("director",3,"d3",LOCAL,3))
        s,p=fixture(rows,ordinal=3)
        d=self.assert_hold(s,p,"RECEIPT",partial=True)
        self.assertEqual(d.evidence_refs,(h("a1 receipt"),))

    def test_G6_duplicate_and_changed_payload_fingerprint_identity(self):
        rows=(execution("director",1,"d1",LOCAL,1),execution("delegate",1,"a1",GEM,1))
        s,p=fixture(rows,ordinal=1)
        e=rows[1]
        q=b.RequestProof(e.route,e.execution_id,e.fingerprint,e.binding_sha256,e.payload_sha256,
                         h("proof"),True,250)
        x,y=approved(s,p,action_id=e.action_id,proofs=(q,),payload_sha256=e.payload_sha256)
        d=self.assert_hold(x,y,"DUPLICATE",partial=True)
        self.assertEqual(d.evidence_refs,(e.receipt_sha256,))
        changed=h("changed payload")
        x2,y2=approved(x,y,payload_sha256=changed,proofs=(replace(q,payload_sha256=changed),))
        self.assert_hold(x2,y2,"IDENTITY_DRIFT",partial=True)
        self.assert_hold(x,replace(y,payload_sha256=changed),"BINDING")

    def test_G6_uncertain_active_and_null_usage_cannot_replay_or_refund(self):
        for state,reason in (("uncertain","UNCERTAIN"),("started","INFLIGHT"),("reserved","INFLIGHT")):
            rows=(execution("director",1,"d1",LOCAL,1),execution("delegate",1,"a1",GEM,1,state=state),
                  execution("director",2,"d2",LOCAL,2))
            s,p=fixture(rows,ordinal=2)
            self.assert_hold(s,p,reason)
        for changes in (dict(metrics_complete=None),dict(observed_tokens=None),dict(observed_tokens=0),
                        dict(observed_calls=0)):
            rows=(replace(execution("director",1,"d1",LOCAL,1),**changes),)
            s,p=fixture(rows)
            self.assert_hold(s,p,"USAGE_UNKNOWN")

    def test_G6_failed_director_no_fallback_and_resume_without_receipt_hold(self):
        rows=(execution("director",1,"failed director",LOCAL,1,state="failed"),)
        s,p=fixture(rows,role="director",ordinal=1,requested=LOCAL)
        self.assert_hold(s,p,"RECEIPT")
        s,p=fixture(status="paused",ack=True)
        self.assert_hold(s,p,"RECEIPT")
        # A revoked no-start charge is not a new token reservation. Mission
        # counters still retain its local call and project call ceiling.
        e=execution("director",1,"revoked distant director",LOCAL,1,work=ident("old work"),state="revoked")
        s,p=fixture((e,),role="director",ordinal=1,requested=LOCAL)
        d=self.assert_advisory(s,p,LOCAL)
        self.assertEqual(d.hard_remaining.grant_calls,20)
        self.assertEqual(d.hard_remaining.project_calls,99)

    def test_G6_duplicate_inventory_and_stale_digest_fail_closed(self):
        e=execution("director",1,"d1",LOCAL,1)
        s,p=fixture((e,e))
        self.assert_hold(s,p,"INVENTORY")
        s,p=fixture()
        self.assert_hold(replace(s,executions=(replace(s.executions[0],state="failed"),)),p,"INVENTORY")
        self.assert_hold(replace(s,grant=replace(s.grant,calls=19)),p,"GRANT")

    def test_G8_stop_dominates_and_no_inflight(self):
        s,p=fixture()
        for stop in (True,None):
            self.assert_hold(replace(s,stop=stop),object(),"STOP")
        self.assert_hold(replace(s,inflight_clear=None),p,"INFLIGHT")

    def test_G8_auto_order_family_exclusion_explicit_never_substitute(self):
        r1=route(GEM,"same");r2=route(GEM2,"same")
        s,p=fixture(requested="auto",route_ids=(r1,r2,GROQ,LOCAL),
                    excluded=(r1.family_id,))
        self.assert_advisory(s,p,GROQ)
        s,p=fixture(requested="auto",route_ids=(GEM2,GEM,LOCAL))
        self.assert_advisory(s,p,GEM2)
        r=s.routes[0]
        self.assert_advisory(route_change(s,GEM2,model=update_quota(r.model,"rpm",used=10)),p,GEM)
        s,p=fixture(requested=GEM2,route_ids=(GEM2,GEM,LOCAL))
        r=s.routes[0]
        self.assert_hold(route_change(s,GEM2,model=update_quota(r.model,"rpm",used=10)),p,"QUOTA_EXHAUSTED")
        s,p=fixture(requested=GEM,excluded=(route(GEM).family_id,))
        self.assert_hold(s,p,"ROUTE_INELIGIBLE")

    def test_G8_director_pin_local_last_and_missing_candidate_proof(self):
        s,p=fixture((),role="director",requested=LOCAL,route_ids=(GEM,LOCAL))
        self.assert_advisory(s,p,LOCAL)
        x,y=approved(s,p,requested_route=GEM,proofs=(replace(p.proofs[0],route_id=GEM),))
        self.assert_hold(x,y,"BINDING")
        s,p=fixture(requested="auto",route_ids=(GEM,GROQ,LOCAL))
        self.assert_hold(replace(s,routes=(s.routes[-1],*s.routes[:-1])),p,"BINDING")
        x,y=approved(s,p,proofs=p.proofs[1:])
        self.assert_hold(x,y,"BINDING")

    def test_context_bound_and_full_token_charge_not_estimate(self):
        s,p=fixture()
        q=p.proofs[0]
        for changes in (dict(context_verified=None),dict(context_tokens=None),
                        dict(context_proof_sha256=None)):
            x,y=approved(s,p,proofs=(replace(q,**changes),))
            self.assert_hold(x,y,"CONTEXT_UNKNOWN")
        x,y=approved(s,p,proofs=(replace(q,context_tokens=16001),))
        self.assert_hold(x,y,"CONTEXT_LIMIT")
        x,y=approved(s,p,overhead_tokens=None)
        self.assert_hold(x,y,"CONTEXT_UNKNOWN")
        x,y=approved(s,p,proofs=(replace(q,binding_sha256=h("wrong request binding")),))
        self.assert_hold(x,y,"BINDING")
        d=self.assert_advisory(s,p,GEM)
        self.assertLess(d.estimated_tokens,32768)
        x,y=regrant(s,p,tokens=32768+d.estimated_tokens)
        self.assert_hold(x,y,"HARD_CAP")

    def test_stale_snapshot_request_and_route_account_expiry(self):
        s,p=fixture()
        self.assert_hold(replace(s,now=NOW+31),p,"STALE")
        self.assert_hold(route_change(s,GEM,expires=NOW),p,"STALE")
        self.assert_hold(account_change(s,"gemini",as_of=NOW-31),p,"STALE")
        self.assert_hold(s,replace(p,snapshot_as_of=NOW-1),"BINDING")

    def test_strict_version_bounds_types_and_no_echo(self):
        s,p=fixture()
        for bad in (replace(p,schema=True),replace(p,input_bytes=True),
                    replace(p,requested_route="https://synthetic.invalid/secret"),
                    replace(p,proofs=list(p.proofs)),{"prompt":"SYNTHETIC-PRIVATE"}):
            self.assert_hold(s,bad)
        self.assert_hold(replace(s,routes=tuple(s.routes[0] for _ in range(41))),p)
        self.assert_hold(replace(s,executions=tuple(s.executions[0] for _ in range(257))),p)
        large=replace(s,executions=tuple(s.executions[0] for _ in range(100)))
        self.assert_hold(large,p,"LIMIT")

    def test_projection_zero_reservations_effect_spies_and_immutable(self):
        s,p=fixture()
        before=(asdict(s),asdict(p))
        with patch.object(SecurityControl,"reserve",side_effect=AssertionError("effect")) as reserve,             patch.object(SecurityControl,"dispatch",side_effect=AssertionError("effect")) as dispatch,             patch("sqlite3.connect",side_effect=AssertionError("effect")) as connect:
            first=self.assert_advisory(s,p,GEM)
            second=b.evaluate(s,p)
            self.assertEqual(first,second)
            reserve.assert_not_called();dispatch.assert_not_called();connect.assert_not_called()
        self.assertEqual((asdict(s),asdict(p)),before)
        with self.assertRaises(FrozenInstanceError):first.route=LOCAL

    def test_G7_two_previews_real_security_control_one_last_slot(self):
        self.assertEqual(POLICY.identity,POLICY_PIN)
        self.assertEqual(MAX_OPERATION_TOKENS,32768)
        with tempfile.TemporaryDirectory(prefix="nz405-") as root:
            path=Path(root)/"control.sqlite"
            c=SecurityControl.initialize(path,clock=lambda:NOW)
            c.register_grant(MissionGrant(MID,frozenset({"director","delegate","review","calculate"}),
                frozenset({LOCAL}),24,2,65536,600,END,frozenset({"PUBLIC","LOCAL"})))
            director=ExecutionRequest.create(MID,"director",{"synthetic":"prior"},
                    destination=LOCAL,calls=1,tokens=32768,seconds=240)
            lease=c.reserve(director);c.dispatch(lease,director)
            c.finalize(lease.execution_id,ExecutionOutcome("succeeded",True,False,1,100))
            row=replace(execution("director",1,"prior",LOCAL,1),
                        execution_id=lease.execution_id,fingerprint=director.fingerprint,
                        binding_sha256=director.binding)
            plans=[]
            for n in (1,2):
                req=ExecutionRequest.create(MID,"delegate",{"synthetic":n},
                        destination=LOCAL,calls=1,tokens=32768,seconds=240)
                s,p=fixture((row,),requested=LOCAL,route_ids=(LOCAL,),grant_calls=2,label="race"+str(n))
                q=replace(p.proofs[0],fingerprint=req.fingerprint,binding_sha256=req.binding)
                s,p=approved(s,p,proofs=(q,))
                d=self.assert_advisory(s,p,LOCAL)
                self.assertEqual(d.hard_remaining.grant_calls,1)
                plans.append(req)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM executions").fetchone(),(1,))
            barrier=threading.Barrier(2,timeout=3)
            def attempt(req):
                barrier.wait()
                try:return c.reserve(req)
                except SecurityDenied as exc:return str(exc)
            with ThreadPoolExecutor(2) as pool:
                results=list(pool.map(attempt,plans))
            wins=[x for x in results if type(x) is not str]
            self.assertEqual(len(wins),1)
            self.assertEqual([x for x in results if type(x) is str],["budget_exhausted"])
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*),COUNT(DISTINCT id),SUM(calls),SUM(tokens) FROM executions").fetchone(),
                                 (2,2,2,65536))
                self.assertEqual(db.execute("SELECT state FROM executions WHERE id=?",(wins[0].execution_id,)).fetchone(),("reserved",))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM sqlite_schema WHERE name='quota_execution_links'").fetchone(),(0,))
            # No dispatch of winner, no provider store. Actual ledger only.


if __name__=="__main__":unittest.main()
