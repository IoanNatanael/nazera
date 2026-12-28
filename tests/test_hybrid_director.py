"""One real classic Director turn; a synthetic local wire, never inference.

Run effect-bearing methods in fresh isolated processes. The existing engine,
budget evaluator, authority, transport admission, first-byte fence, calculator,
capture, result receipt and anchored ledger all execute unmodified.
"""
from contextlib import ExitStack
from dataclasses import replace
from email.message import Message
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import adaptive_resource_budget as b
import hybrid_director as hybrid
import execution_authority as auth
import profile_guard
import restricted_policy
import security_state as host
import security_control as sc
import stop_signal
import storage_paths
from test_adaptive_resource_budget import (
    GEM, GROQ, LOCAL, PROJECT, WORK, MID, h, ident, account, route,
    grant_pin, inventory_pin, binding, update_quota,
)
from test_nazent_actual_offline_demo import EngineeringFailure, need

GOAL = "Synthetic arithmetic: calculate 2+2, unit 1."
MODEL = "fixture-inert"
LIMITS = {"steps":4,"local":1,"cloud":0,"tool":1,"seconds":600}
ACTION = {"kind":"calculate","reason":"Synthetic bounded arithmetic",
          "args":{"expression":"2+2","unit":"1"},"evidence":[]}
SOURCE = h("independent synthetic operator observation")
SUITE = "fixture-current-suite"


def cases(names=(GEM,GROQ,LOCAL), *, now=None, limits=None, transform=None):
    now = int(time.time()) if now is None else now
    deadline = now+600
    limits = limits or b.MissionLimits(4,1,1,1,600)
    def fresh(q):
        return replace(q,as_of=now,windows=tuple(replace(w,start=now-10,reset=now+60)
            if w.applicability=="LIMITED" else w for w in q.windows))
    accounts = tuple(replace(a,as_of=now,expires=now+30,shared=fresh(a.shared),account=fresh(a.account))
                     for a in (account(n.split(":")[0]) for n in names if n!=LOCAL))
    routes = tuple(replace(r,as_of=now,expires=now+30,model=fresh(r.model) if r.model else None)
                   for r in map(route,names))
    usage = b.Counters(0,0,0,0)
    missions = (b.MissionUsage(MID,PROJECT,usage),)
    inv = inventory_pin(missions,())
    calls = limits.local+limits.cloud
    g = grant_pin(b.Grant(MID,"0"*64,b.POLICY_SHA256,False,limits.steps*2,calls,
        calls*32768,limits.seconds,deadline,("director","calculate"),names,("PUBLIC","LOCAL")))
    project = b.ProjectLimit(4,limits.local,limits.cloud,1,8,calls,calls*32768,600,deadline)
    proofs = []
    for name in names:
        fp=h("prospective "+name)
        payload=h(GOAL)
        rq=b.RequestProof(name,ident(name+" prospective"),fp,
            binding(fp,seconds=240 if name==LOCAL else 180),payload,h("context "+name),True,1900)
        p=b.Proposal(1,MID,g.grant_sha256,h("prospective checkpoint"),inv,now,WORK,
            ident("first action"),1,1,"director",name,payload,False,False,4000,2500,64,(rq,))
        s=b.Snapshot(1,"ISOLATED_SYNTHETIC",PROJECT,h("project binding"),True,inv,True,MID,
            h("prospective checkpoint"),g,WORK,now,now,deadline,"running",False,True,True,False,False,
            limits,usage,name,names,(),project,missions,(),accounts,routes,2,p)
        if transform:s=transform(s)
        proofs.append(hybrid.RouteProof(SOURCE,h(GOAL),MODEL if name==LOCAL else name.split(":",1)[1],
            True,50 if name==GEM else 90,SUITE,True,s,p))
    return now,tuple(proofs)


def approval(now,proofs,*,data="PUBLIC",offline=False):
    return hybrid.Approval(hybrid.SCOPE,SOURCE,h(GOAL),PROJECT,data,offline,SUITE,now,now+30,
                           tuple(hybrid.proof_digest(p) for p in proofs))


class HybridSelectionTests(unittest.TestCase):
    def test_01_preference_default_and_private(self):
        now,ps=cases()
        a=approval(now,ps)
        self.assertEqual(hybrid.select(a,ps,now=now).status,"HOLD")
        self.assertEqual(hybrid.select(a,ps,now=now,enabled=True).route,GEM)
        self.assertEqual(hybrid.select(approval(now,ps,data="PRIVATE"),ps,now=now,enabled=True).route,LOCAL)
        self.assertEqual(hybrid.select(approval(now,ps,offline=True),ps,now=now,enabled=True).route,LOCAL)
        self.assertFalse(hybrid.select(a,ps,now=now,enabled=True).operational_authority)
        self.assertEqual(hybrid.select(a,ps,now=now+31,enabled=True).status,"HOLD")
        self.assertEqual(hybrid.select(a,ps[::-1],now=now,enabled=True).status,"HOLD")

    def test_02_unknown_paid_trial_disabled_and_export(self):
        for changes in ({"zero_price":None},{"zero_price":False},{"tier":"PAID"},
                        {"tier":"TRIAL"},{"no_fallback":None},{"eligible":False},
                        {"expires":1}):
            now,ps=cases((GEM,LOCAL),transform=lambda s:replace(s,routes=tuple(
                replace(r,**changes) if r.route_id==GEM else r for r in s.routes)))
            self.assertEqual(hybrid.select(approval(now,ps),ps,now=now,enabled=True).route,LOCAL)
        now,ps=cases((GEM,LOCAL))
        for changes in ({"production_eligible":False},{"export_approved":False},
                        {"score_suite":"old-suite"},{"model":"other-model"}):
            bad=(replace(ps[0],**changes),ps[1])
            self.assertEqual(hybrid.select(approval(now,bad),bad,now=now,enabled=True).route,LOCAL)
        self.assertEqual(hybrid.select(approval(now,ps[:1],data="PRIVATE"),ps[:1],now=now,enabled=True).status,"HOLD")

    def test_03_shared_model_hard_caps_and_binding(self):
        for scope in ("shared","model","account"):
            def exhausted(s):
                if scope=="model":
                    return replace(s,routes=tuple(replace(r,model=update_quota(r.model,"rpd",used=40))
                        if r.route_id==GEM else r for r in s.routes))
                a=s.accounts[0];q=update_quota(getattr(a,scope),"rpd",
                    used=100 if scope=="shared" else 50)
                return replace(s,accounts=(replace(a,**{scope:q}),))
            now,ps=cases((GEM,LOCAL),transform=exhausted)
            self.assertEqual(hybrid.select(approval(now,ps),ps,now=now,enabled=True).route,LOCAL)
        now,ps=cases((LOCAL,),transform=lambda s:replace(s,project_limit=replace(s.project_limit,tokens=32767)))
        self.assertEqual(hybrid.select(approval(now,ps),ps,now=now,enabled=True).status,"HOLD")
        now,ps=cases((LOCAL,),transform=lambda s:replace(s,stop=True))
        self.assertEqual(hybrid.select(approval(now,ps),ps,now=now,enabled=True).status,"HOLD")
        now,ps=cases((GEM,LOCAL))
        other=(ps[0],replace(ps[1],snapshot=replace(ps[1].snapshot,project_id="e"*32)))
        self.assertEqual(hybrid.select(approval(now,other),other,now=now,enabled=True).status,"HOLD")


class Fixture:
    def __init__(self,test):
        self.stack=test.enterContext(ExitStack())
        assert os.geteuid()!=0 and auth.RESTRICTED_SESSION and restricted_policy.RESTRICTED_SESSION
        assert not auth._STOP.is_set()
        self.profile=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="hybrid-"))).resolve()
        assert self.profile.stat().st_uid==os.geteuid() and self.profile.stat().st_mode&0o077==0
        self.stack.enter_context(patch.dict(os.environ,{"RSA_DATA":str(self.profile)}))
        self.stack.enter_context(patch.object(storage_paths,"_session_paths",None))
        assert storage_paths.workspace_data()==self.profile
        self.path=self.profile/"studio.sqlite"
        assert not self.path.exists() and not auth.is_stopped()
        def close_lock():
            with profile_guard._LOCK:
                os.close(profile_guard._HANDLES.pop(str(self.profile)))
        self.stack.callback(close_lock)
        def forbidden(*args,**kwargs):raise AssertionError("unrelated side effect forbidden")
        names=("engineering_execution","data_engine","external_providers","gemini_api",
               "intelligence_lab","python_lab","tool_ecosystem","engine","capacity","export_guard","model_registry")
        stubs={n:ModuleType(n) for n in names}
        stubs["engineering_execution"].runtime=SimpleNamespace(EngineeringFailure=EngineeringFailure)
        stubs["engine"].MODEL=MODEL
        stubs["capacity"].group=forbidden
        for name,attrs in {"data_engine":("fetch",),"external_providers":("generate",),
                "gemini_api":("generate",),"intelligence_lab":("parse",),"python_lab":("status","run"),
                "tool_ecosystem":("route_preview",),"model_registry":("load",)}.items():
            for attr in attrs:setattr(stubs[name],attr,forbidden)
        def checked(raw):
            need(type(raw) in (str,bytes))
            v=raw.encode() if type(raw) is str else raw
            need(0<len(v)<=65536 and str(self.profile).encode() not in v and b"\x00" not in v)
            v.decode("utf-8","strict");return raw
        guard=stubs["export_guard"];guard.checked_text=guard.checked_bytes=guard.diagnostic=checked
        guard.permitted=lambda raw:checked(raw) is raw
        self.stack.enter_context(patch.dict(sys.modules,stubs))
        assert "autonomous_engine" not in sys.modules and "autonomous_tools" not in sys.modules
        # quotas.refresh_catalog executes at module import. Supply only an
        # empty synthetic catalogue at that bootstrap, never real registry.
        # Subsequent lookups/reservations are forbidden.
        stubs["model_registry"].load=lambda: {"catalog":{}}
        self.ae=importlib.import_module("autonomous_engine")
        stubs["model_registry"].load=forbidden
        self.at=self.ae.tools
        self.http=importlib.import_module("secure_http")
        self.requests=[];self.sent=[];self.effects=[]
        self.stack.enter_context(patch.object(self.at.research_tools,"urlopen",side_effect=forbidden))
        self.stack.enter_context(patch.object(self.at.research_tools,"literature",side_effect=forbidden))
        self.stack.enter_context(patch.object(self.at.quotas,"reserve",side_effect=forbidden))
        self.stack.enter_context(patch.object(self.at.quotas,"reserve_external_mission",side_effect=forbidden))

    def prepare(self):
        now,ps=cases((LOCAL,),limits=b.MissionLimits(**LIMITS))
        selected=hybrid.select(approval(now,ps,data="PRIVATE"),ps,now=now,enabled=True)
        need((selected.route,selected.model,selected.estimated_calls)==(LOCAL,MODEL,1))
        m=self.ae.create(GOAL,mode="live",limits=LIMITS,director=selected.route)
        need(m["local_model"]==selected.model and m["limits"]==LIMITS and not m["routes"]
             and not m["cloud_confirmed"] and not m["public_network"])
        m=self.ae.claim(m["id"])
        # Exact real grant, one local call charged at 32768, no cloud authority.
        with host.read_transaction(self.path) as db:
            row=db.execute("SELECT calls,tokens,routes,actions,seconds FROM grants").fetchone()
            need((row[0],row[1],json.loads(row[2]),row[3],row[4])==(1,32768,["local"],8,600))
            need(db.execute("SELECT count(*) FROM executions").fetchone()==(0,))
        return self.ae.begin_decision(m["id"])

    def response(self,kind="good"):
        raw=json.dumps({"model":MODEL if kind!="wrong_model" else "OTHER","done":True,
            "done_reason":"stop","message":{"role":"assistant","content":json.dumps(ACTION)},
            "prompt_eval_count":190,"eval_count":42}).encode()
        if kind=="bad_json":raw=b"{invalid"
        fixture=self
        class MemorySocket:
            def gettimeout(self):return 1.0
            def settimeout(self,v):pass
            def sendall(self,data):fixture.sent.append(bytes(data))
        class Reply:
            status=200;chunked=False
            def __init__(self):
                self.headers=Message();self.headers["Content-Length"]=str(len(raw))
                self.length=len(raw);self.stream=io.BytesIO(raw)
            def read1(self,n):
                data=self.stream.read(n);self.length-=len(data);return data
            def close(self):self.stream.close()
        class Opener:
            def open(self,request,timeout):
                # Exact actual secure_http._admit already ran. Use its real
                # _FencedSend with a memory socket and the actual ledger's
                # begin_transport at first synthetic write. No socket creation.
                body=json.loads(request.data)
                active=auth.current()
                need(request.full_url=="http://127.0.0.1:11434/api/chat")
                need(body["model"]==MODEL and body["format"]=="json" and body["stream"] is False)
                need(body["messages"]==[{"role":"user","content":fixture.prompt}])
                need(active.arguments=={"prompt":fixture.prompt,"structured":True})
                need(active.prompt_digest==hashlib.sha256(fixture.prompt.encode()).hexdigest())
                fixture.requests.append(body)
                fixture.effects.append((active.execution_id,active.prompt_digest,auth.effect_payload()))
                need(fixture.effects[-1][2]["settings"]["model"]==MODEL)
                need(fixture.effects[-1][2]["settings"]["json_mode"] is True)
                need(fixture.at.quotas.estimate_input(fixture.prompt)+64<=1900)
                sender=fixture.http._FencedSend()
                sender.sock=MemorySocket();sender._metadata=False
                sender.send(request.data)
                if kind=="stop_after_send":auth._STOP.set()
                if kind=="loss":raise TimeoutError("synthetic response lost")
                return Reply()
        self.stack.enter_context(patch.object(self.http,"_build_opener",return_value=Opener()))

    def invoke(self,m):
        self.prompt=self.ae.decision_prompt(m)
        need(len(self.prompt)<=2500 and len(self.prompt.encode())<=4000)
        return self.at.invoke(m,m["director"],self.prompt,True)

    def rows(self):
        with host.read_transaction(self.path) as db:
            columns={r[1] for r in db.execute("PRAGMA table_info(executions)")}
            result_column="result_binding" if "result_binding" in columns else "NULL"
            return db.execute("SELECT action,destination,state,calls,tokens,observed_calls,observed_tokens,cleanup,transport_started,effect_binding,"+result_column+" FROM executions ORDER BY rowid").fetchall()


class ActualHybridTests(unittest.TestCase):
    def test_04_one_actual_turn_receipt(self):
        f=Fixture(self);ae,at=f.ae,f.at
        m=f.prepare();mid=m["id"];f.response()
        answer,usage=f.invoke(m)
        self.assertEqual(usage,{"requests":1,"finishReason":"stop","modelVersion":MODEL,
                              "promptTokenCount":190,"candidatesTokenCount":42,"totalTokenCount":232})
        self.assertEqual(len(f.requests),1);self.assertEqual(len(f.sent),1)
        self.assertEqual(f.rows()[0][:9],("director","local","started",1,32768,None,None,None,1))
        action=ae.validate(m,json.loads(answer))
        self.assertEqual(action["args"],ACTION["args"])
        m=ae.begin_action(mid,action,usage)
        aid=m["inflight"]["id"];root=ae.workspace(mid)
        with ae.safe.capture_result(root,mid,aid) as capture:
            folder=at.safe_path(root,"steps/"+aid)
            ae.safe.write_text(root,"steps/"+aid+"/action.json",ae.dump(ae.journal.action_summary(action)),exclusive=True)
            result=at.execute(m,action,root,folder)
        m=ae.finish_action(mid,aid,result=result,capture=capture)
        self.assertEqual(m["used"],{"steps":1,"local":1,"cloud":0,"tool":1})
        self.assertEqual(m["uncertain"],[]);self.assertIsNone(m["inflight"])
        item=m["evidence"][0];snapshots=at.verified_record(m,item,"evidence",root)
        data=json.loads(next(v for k,v in snapshots.items() if k.endswith("/result.txt")))
        self.assertEqual(data["value"],4.0);self.assertEqual(data["expression"],"2+2")
        receipt=auth.control().result_receipt(mid,item["execution_id"],aid,"evidence")
        self.assertEqual(receipt["record_sha256"],sc.result_record_digest(item))
        rows=f.rows()
        self.assertEqual(rows[0][:9],("director","local","succeeded",1,32768,1,232,1,1))
        self.assertEqual(rows[1][:9],("calculate","","succeeded",0,0,0,0,1,0))
        eid,prompt_sha,effect=f.effects[0]
        self.assertEqual(prompt_sha,hashlib.sha256(f.requests[0]["messages"][0]["content"].encode()).hexdigest())
        self.assertEqual(rows[0][9],hashlib.sha256(sc._json(effect).encode("ascii")).hexdigest())
        self.assertEqual(effect["prompt_sha256"],prompt_sha)
        with host.read_transaction(f.path) as db:
            identity=db.execute("SELECT effect_identity FROM executions WHERE id=?",(eid,)).fetchone()[0]
            self.assertEqual(identity,hashlib.sha256(sc._json({"prompt_sha256":prompt_sha}).encode("ascii")).hexdigest())
        self.assertEqual(receipt,json.loads(rows[1][10]))
        with host.read_transaction(f.path) as db:
            events=db.execute("SELECT kind FROM agent_events WHERE mission=? ORDER BY seq",(mid,)).fetchall()
            self.assertEqual([x[0] for x in events],["created","started","decision_started","decision_accepted","action_started","action_finished"])
        self.assertIsNotNone(ae.can_run(m))
        ae.terminate(mid,"paused","Synthetic single-turn cutoff")
        with host.read_transaction(f.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM execution_activity").fetchone(),(0,))
            self.assertIs(type(db._before),str)
        self.assertEqual(f.rows(),rows)
        with self.assertRaises((sc.SecurityDenied,RuntimeError,ValueError)):f.invoke(m)
        self.assertEqual(len(f.requests),1)
        print("ACTUAL_SYNTHETIC",m["used"],"LEDGER", [r[:9] for r in rows],
              "PROMPT_SHA256",prompt_sha,"CALCULATOR",data["value"])

    def rejected(self,kind):
        f=Fixture(self);m=f.prepare();f.response(kind);mid=m["id"]
        expected={"wrong_model":f.ae.errors.DeliveryError,"bad_json":json.JSONDecodeError,
                  "loss":TimeoutError,"stop_after_send":sc.SecurityDenied}[kind]
        with self.assertRaises(expected) as heard:f.invoke(m)
        print("ACTUAL_REJECTION",kind,type(heard.exception).__name__,str(heard.exception)[:120])
        self.assertEqual(len(f.requests),1)
        if kind=="stop_after_send":
            self.assertTrue(auth.is_stopped())
        f.ae.decision_failure(mid,f.ae.errors.invocation(heard.exception),
            usage=getattr(heard.exception,"usage",None))
        self.assertEqual(f.rows()[0][:5],("director","local","uncertain",1,32768))
        self.assertEqual(f.rows()[0][8],1)
        with self.assertRaises((sc.SecurityDenied,RuntimeError,ValueError)):f.invoke(m)
        self.assertEqual(len(f.requests),1)
        self.assertEqual(len(f.rows()),1)
        self.assertEqual(f.ae.get(mid)["status"],"paused")
        self.assertEqual(f.ae.get(mid)["used"],{"steps":1,"local":1,"cloud":0,"tool":0})

    def test_05_wrong_model_no_replay(self):self.rejected("wrong_model")
    def test_06_invalid_response_no_replay(self):self.rejected("bad_json")
    def test_07_loss_no_replay(self):self.rejected("loss")
    def test_08_stop_after_transport(self):self.rejected("stop_after_send")
