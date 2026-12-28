"""Actual Gemini Director with memory-only transport, not real inference.

Every effect-bearing test uses a newly allocated nonroot disposable classic
profile and MID. No real key, model server, provider, or registry.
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
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import adaptive_resource_budget as b
import hybrid_director as hybrid
import execution_authority as auth
import profile_guard
import restricted_policy
import security_state as host
import security_control as sc
import storage_paths
from test_hybrid_director import GOAL, ACTION, cases, approval, SUITE
from test_nazent_actual_offline_demo import EngineeringFailure, need

MODEL = "gemini-4-hydrogen"
ROUTE = "gemini:"+MODEL
LIMITS = {"steps":4,"local":0,"cloud":1,"tool":1,"seconds":600}
# In-memory marker only; no real key or saved configuration.
PLACEHOLDER = "SYNTHETIC-NOT-A-KEY"
USAGE = {"promptTokenCount":190,"candidatesTokenCount":42,"totalTokenCount":232}


class Fixture:
    def __init__(self,stack):
        self.stack=stack
        assert os.geteuid()!=0 and auth.RESTRICTED_SESSION and restricted_policy.RESTRICTED_SESSION
        assert "GEMINI_API_KEY" not in os.environ and not auth._STOP.is_set()
        self.profile=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="hybrid-gemini-"))).resolve()
        assert self.profile.stat().st_uid==os.geteuid() and self.profile.stat().st_mode&0o077==0
        stack.enter_context(patch.dict(os.environ,{"RSA_DATA":str(self.profile)}))
        stack.enter_context(patch.object(storage_paths,"_session_paths",None))
        assert storage_paths.workspace_data()==self.profile
        self.path=self.profile/"studio.sqlite";self.quota_path=self.profile/"quota.sqlite"
        assert not self.path.exists() and not self.quota_path.exists() and not auth.is_stopped()
        def close_lock():
            with profile_guard._LOCK:
                os.close(profile_guard._HANDLES.pop(str(self.profile)))
        stack.callback(close_lock)
        def forbidden(*args,**kwargs):raise AssertionError("unrelated effect forbidden")
        names=("engineering_execution","data_engine","external_providers","intelligence_lab",
               "python_lab","engine","capacity","export_guard","model_registry","credentials",
               "semantic_memory","specialist_tools")
        stubs={n:ModuleType(n) for n in names}
        stubs["engineering_execution"].runtime=SimpleNamespace(EngineeringFailure=EngineeringFailure)
        stubs["engine"].MODEL="fixture-inert"
        stubs["capacity"].group=lambda provider,model: "synthetic-gemini" if (provider,model)==("gemini",MODEL) else forbidden()
        stubs["external_providers"].PROVIDERS=()
        stubs["external_providers"].all_status=lambda:{}
        stubs["intelligence_lab"].VERSION=SUITE
        stubs["intelligence_lab"].ROLE_SKILLS={"general":{"planning":1},"planning":{"planning":1}}
        stubs["intelligence_lab"].current_approvals=lambda:[{"provider":"gemini","model":MODEL,
            "suite":SUITE,"scores":{"planning":9}}]
        for name,attrs in {"data_engine":("fetch",),"external_providers":("generate",),
                "intelligence_lab":("parse",),"python_lab":("status","run"),
                "credentials":("save","forget"),"model_registry":("replace_catalog","record_probe","save_benchmark")}.items():
            for attr in attrs:setattr(stubs[name],attr,forbidden)
        # Actual Gemini restore receives an empty credential observation;
        # every further credential operation is prohibited.
        bootstrap=[]
        def empty():
            bootstrap.append("empty")
            need(len(bootstrap)==1)
            return None
        stubs["credentials"].load=empty
        stubs["model_registry"].load=lambda:{"catalog":{MODEL:{"present":True,"candidate":True,
            "alias":False,"input":16000,"output":4096}},"updated":True}
        def checked(raw):
            need(type(raw) in (str,bytes))
            v=raw.encode() if type(raw) is str else raw
            need(0<len(v)<=65536 and str(self.profile).encode() not in v and b"\x00" not in v
                 and PLACEHOLDER.encode() not in v)
            v.decode("utf-8","strict");return raw
        guard=stubs["export_guard"];guard.checked_text=guard.checked_bytes=guard.diagnostic=checked
        guard.permitted=lambda raw:checked(raw) is raw
        stack.enter_context(patch.dict(sys.modules,stubs))
        assert not any(n in sys.modules for n in ("autonomous_engine","autonomous_tools","gemini_api","quotas","tool_ecosystem"))
        self.ae=importlib.import_module("autonomous_engine");self.at=self.ae.tools
        self.g=self.at.gemini_api;self.q=self.at.quotas;self.http=importlib.import_module("secure_http")
        need(bootstrap==["empty"] and not self.g.KEY and not self.g.FREE)
        stubs["credentials"].load=forbidden
        for key,value in (("KEY",PLACEHOLDER),("MODEL",MODEL),("FREE",True),("ENABLED",{MODEL})):
            stack.enter_context(patch.object(self.g,key,value))
        self.requests=[];self.sent=[];self.effects=[]
        stack.enter_context(patch.object(self.at.research_tools,"urlopen",side_effect=forbidden))
        stack.enter_context(patch.object(self.at.research_tools,"literature",side_effect=forbidden))
        stack.enter_context(patch.object(self.q,"reserve_external_mission",side_effect=forbidden))

    def prepare(self):
        rpm,tpm,rpd=self.q.LIMITS[MODEL]
        def transform(s):
            rs=[]
            for r in s.routes:
                if r.route_id==ROUTE:
                    windows=tuple(replace(w,limit={"rpm":rpm,"tpm":tpm,"rpd":rpd}[w.metric],used=0)
                                  if w.metric in ("rpm","tpm","rpd") else w for w in r.model.windows)
                    r=replace(r,model=replace(r.model,windows=windows))
                rs.append(r)
            return replace(s,routes=tuple(rs))
        now,ps=cases((ROUTE,),limits=b.MissionLimits(**LIMITS),transform=transform)
        selected=hybrid.select(approval(now,ps,data="PUBLIC"),ps,now=now,enabled=True)
        need((selected.route,selected.model,selected.estimated_calls)==(ROUTE,MODEL,1))
        m=self.ae.create(GOAL,mode="live",limits=LIMITS,director=selected.route,
                         routes=[selected.route],cloud_confirmed=True,public_network=False)
        need(m["limits"]==LIMITS and m["director"]==ROUTE and m["routes"]==[ROUTE]
             and m["cloud_confirmed"] and not m["public_network"])
        m=self.ae.claim(m["id"])
        with host.read_transaction(self.path) as db:
            row=db.execute("SELECT calls,tokens,routes,actions,seconds FROM grants").fetchone()
            need((row[0],row[1],json.loads(row[2]),row[3],row[4])==(1,32768,[ROUTE],8,600))
            need(db.execute("SELECT count(*) FROM executions").fetchone()==(0,))
        need(not self.quota_rows())
        return self.ae.begin_decision(m["id"])

    def quota_rows(self):
        with host.read_transaction(self.quota_path) as db:
            rows=db.execute("SELECT c.id,c.model,c.tokens,c.mission,l.execution_id,l.ledger FROM calls c LEFT JOIN quota_execution_links l ON l.row_id=c.id AND l.ledger='calls' ORDER BY c.id").fetchall()
            need(db.execute("SELECT count(*) FROM external_calls").fetchone()==(0,))
            need(type(db._before) is str)
            return rows

    def rows(self):
        with host.read_transaction(self.path) as db:
            columns={r[1] for r in db.execute("PRAGMA table_info(executions)")}
            result_column="result_binding" if "result_binding" in columns else "NULL"
            return db.execute("SELECT id,action,destination,state,calls,tokens,observed_calls,observed_tokens,cleanup,transport_started,effect_binding,quota_receipt,"+result_column+" FROM executions ORDER BY rowid").fetchall()

    def response(self,kind="good"):
        obj={"modelVersion":MODEL,"usageMetadata":dict(USAGE),
             "candidates":[{"finishReason":"STOP","content":{"role":"model","parts":[{"text":json.dumps(ACTION)}]}}]}
        if kind=="wrong_model":obj["modelVersion"]="other-model"
        if kind=="missing_model":del obj["modelVersion"]
        if kind=="missing_usage":del obj["usageMetadata"]
        if kind=="bad_usage":obj["usageMetadata"]["promptTokenCount"]=True
        if kind=="overflow":obj["usageMetadata"]={"promptTokenCount":32768,"candidatesTokenCount":42,"totalTokenCount":32810}
        if kind=="inconsistent":obj["usageMetadata"]["totalTokenCount"]=231
        if kind=="blocked":obj["promptFeedback"]={"blockReason":"SAFETY"}
        if kind=="truncated":obj["candidates"][0]["finishReason"]="MAX_TOKENS"
        if kind=="bad_action_json":obj["candidates"][0]["content"]["parts"][0]["text"]="{broken"
        if kind=="blocked_candidate":obj["candidates"][0]["safetyRatings"]=[{"blocked":True}]
        raw=json.dumps(obj).encode() if kind!="bad_json" else b"{invalid"
        if kind=="duplicate":raw=raw.replace(b'"modelVersion":',b'"modelVersion":"other-model","modelVersion":',1)
        fixture=self
        class MemorySocket:
            def gettimeout(self):return 1.0
            def settimeout(self,v):pass
            def sendall(self,data):fixture.sent.append(bytes(data))
        class Reply:
            status=200;chunked=False
            def __init__(self):
                self.headers=Message();self.length=len(raw)+(1 if kind=="wire_truncated" else 0)
                self.headers["Content-Length"]=str(self.length)
                self.stream=io.BytesIO(raw)
            def read1(self,n):
                data=self.stream.read(n);self.length-=len(data);return data
            def close(self):self.stream.close()
        class Opener:
            def open(self,request,timeout):
                # Actual secure_http._admit/_wire_effect already validated.
                body=json.loads(request.data);active=auth.current()
                need(request.full_url=="https://generativelanguage.googleapis.com/v1beta/models/"+MODEL+":generateContent")
                need(body=={"contents":[{"parts":[{"text":fixture.prompt}]}],
                            "generationConfig":{"maxOutputTokens":4096,"temperature":.2}})
                need(active.arguments=={"prompt":fixture.prompt,"structured":True})
                need(active.route==ROUTE and active.prompt_digest==hashlib.sha256(fixture.prompt.encode()).hexdigest())
                fixture.requests.append(body)
                fixture.effects.append((active.execution_id,active.prompt_digest,auth.effect_payload()))
                expected=fixture.q.estimate_input(fixture.prompt)
                need(expected+64<=1900)
                rows=fixture.quota_rows()
                need(len(rows)==1 and rows[0][1:]==(MODEL,expected,active.mission_id,active.execution_id,"calls"))
                need(fixture.q.reservation_matches(active.execution_id,MODEL,rows[0][0]))
                need(auth.control().quota_receipt(active.execution_id)=="gemini:"+str(rows[0][0]))
                sender=fixture.http._FencedSend();sender.sock=MemorySocket();sender._metadata=False
                sender.send(request.data)
                if kind=="stop":auth._STOP.set()
                if kind=="loss":raise TimeoutError("synthetic response lost")
                if kind=="429":raise HTTPError(request.full_url,429,"synthetic rate limit",{"Retry-After":"60"},None)
                return Reply()
        self.stack.enter_context(patch.object(self.http,"_build_opener",return_value=Opener()))

    def invoke(self,m):
        self.prompt=self.ae.decision_prompt(m)
        need(len(self.prompt)<=2500 and len(self.prompt.encode())<=4000)
        return self.at.invoke(m,m["director"],self.prompt,True)


class GeminiTests(unittest.TestCase):
    def test_01_actual_first_turn(self):
        with ExitStack() as stack:
            f=Fixture(stack);ae,at=f.ae,f.at
            m=f.prepare();mid=m["id"];f.response()
            answer,usage=f.invoke(m)
            self.assertEqual(usage,dict(USAGE,requests=1,finishReason="STOP",modelVersion=MODEL))
            self.assertEqual(len(f.requests),1);self.assertEqual(len(f.sent),1)
            row=f.rows()[0];eid,sha,effect=f.effects[0]
            self.assertEqual(row[:10],(eid,"director",ROUTE,"started",1,32768,None,None,None,1))
            self.assertEqual(row[10],hashlib.sha256(sc._json(effect).encode("ascii")).hexdigest())
            self.assertEqual(effect["prompt_sha256"],sha)
            q=f.quota_rows();self.assertEqual(q[0][1:],(MODEL,190,mid,eid,"calls"))
            self.assertEqual(row[11],"gemini:"+str(q[0][0]))
            # Actual duplicate admission refuses while the same durable
            # decision is still inflight. No new reservation/transport.
            with self.assertRaises((sc.SecurityDenied,RuntimeError,ValueError)):f.invoke(m)
            self.assertEqual(f.rows(),[row]);self.assertEqual(f.quota_rows(),q)
            self.assertEqual(len(f.requests),1);self.assertEqual(len(f.sent),1)
            action=ae.validate(m,json.loads(answer));self.assertEqual(action["args"],ACTION["args"])
            m=ae.begin_action(mid,action,usage)
            aid=m["inflight"]["id"];root=ae.workspace(mid)
            with ae.safe.capture_result(root,mid,aid) as capture:
                folder=at.safe_path(root,"steps/"+aid)
                ae.safe.write_text(root,"steps/"+aid+"/action.json",ae.dump(ae.journal.action_summary(action)),exclusive=True)
                result=at.execute(m,action,root,folder)
            m=ae.finish_action(mid,aid,result=result,capture=capture)
            self.assertEqual(m["used"],{"steps":1,"local":0,"cloud":1,"tool":1})
            self.assertEqual(m["uncertain"],[]);self.assertIsNone(m["inflight"])
            item=m["evidence"][0];snapshots=at.verified_record(m,item,"evidence",root)
            data=json.loads(next(v for k,v in snapshots.items() if k.endswith("/result.txt")))
            self.assertEqual(data["value"],4.0)
            receipt=auth.control().result_receipt(mid,item["execution_id"],aid,"evidence")
            rows=f.rows()
            self.assertEqual(rows[0][1:10],("director",ROUTE,"succeeded",1,32768,1,232,1,1))
            self.assertEqual(rows[1][1:10],("calculate","","succeeded",0,0,0,0,1,0))
            self.assertEqual(receipt,json.loads(rows[1][12]))
            self.assertEqual(receipt["record_sha256"],sc.result_record_digest(item))
            self.assertIsNotNone(ae.can_run(m));ae.terminate(mid,"paused","Synthetic one-turn cutoff")
            with host.read_transaction(f.path) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM execution_activity").fetchone(),(0,))
            self.assertEqual(f.rows(),rows);self.assertEqual(f.quota_rows(),q)
            with self.assertRaises((sc.SecurityDenied,RuntimeError,ValueError)):f.invoke(m)
            self.assertEqual(len(f.requests),1);self.assertEqual(len(f.sent),1)
            print("ACTUAL_SYNTHETIC_GEMINI",m["used"],"LEDGER",[r[1:10] for r in rows],
                  "QUOTA_RESERVED",f.q.estimate_input(f.requests[0]["contents"][0]["parts"][0]["text"]),
                  "QUOTA_SETTLED",q[0][2],"PROMPT_SHA256",sha,"CALCULATOR",data["value"])

    def rejected(self,kind):
        with ExitStack() as stack:
            f=Fixture(stack);m=f.prepare();mid=m["id"];f.response(kind)
            expected={"429":f.g.ModelUnavailable,"loss":f.g.ModelUnavailable,"stop":sc.SecurityDenied,
                      "bad_json":(json.JSONDecodeError,f.g.ModelUnavailable),"wire_truncated":sc.SecurityDenied}.get(kind,f.g.ModelUnavailable)
            with self.assertRaises(expected) as heard:f.invoke(m)
            reserved=f.q.estimate_input(f.prompt)
            print("ACTUAL_REJECTION",kind,type(heard.exception).__name__,"RESERVED",reserved)
            self.assertEqual(len(f.requests),1);self.assertEqual(len(f.sent),1)
            f.ae.decision_failure(mid,f.ae.errors.invocation(heard.exception),usage=getattr(heard.exception,"usage",None))
            row=f.rows()[0]
            self.assertEqual(row[1:6],("director",ROUTE,"uncertain",1,32768))
            self.assertEqual(row[8:10],(0,1))
            q=f.quota_rows();self.assertEqual(len(q),1);self.assertEqual(q[0][1:],(MODEL,reserved,mid,row[0],"calls"))
            self.assertEqual(row[11],"gemini:"+str(q[0][0]))
            if kind=="429":
                with host.read_transaction(f.quota_path) as db:
                    self.assertEqual(db.execute("SELECT model,reason FROM cooldown").fetchall(),[(MODEL,"HTTP 429")])
            if kind=="stop":self.assertTrue(auth.is_stopped())
            with self.assertRaises((sc.SecurityDenied,RuntimeError,ValueError)):f.invoke(m)
            self.assertEqual(f.quota_rows(),q);self.assertEqual(len(f.rows()),1)
            self.assertEqual(len(f.requests),1);self.assertEqual(f.ae.get(mid)["status"],"paused")

    def test_02_model_identity(self):
        for kind in ("wrong_model","missing_model"):
            with self.subTest(kind=kind):self.rejected(kind)

    def test_03_strict_usage(self):
        for kind in ("missing_usage","bad_usage","overflow","inconsistent"):
            with self.subTest(kind=kind):self.rejected(kind)

    def test_04_blocked_truncated_malformed(self):
        for kind in ("blocked","blocked_candidate","truncated","wire_truncated","bad_json","duplicate","bad_action_json"):
            with self.subTest(kind=kind):self.rejected(kind)

    def test_05_429(self):self.rejected("429")
    def test_06_loss(self):self.rejected("loss")
    def test_07_stop(self):self.rejected("stop")

    def test_08_quota_exhausted_before_transport(self):
        with ExitStack() as stack:
            f=Fixture(stack);m=f.prepare();f.response();mid=m["id"]
            # Actual quota store, synthetic prior reservations only (no
            # inference or transport). Insert after advisory preview, before
            # actual Gemini reserve, to exercise race and actual reserve denial.
            real=f.q.reserve
            def raced(model,tokens,mission,cap,*,execution_id=None):
                need(model==MODEL and mission==mid and cap==1 and execution_id is not None)
                for _ in range(f.q.LIMITS[MODEL][0]):real(MODEL,100,"synthetic-other",cap=60)
                return real(model,tokens,mission,cap,execution_id=execution_id)
            with patch.object(f.q,"reserve",side_effect=raced):
                with self.assertRaises(f.q.QuotaError) as heard:f.invoke(m)
            self.assertEqual(f.requests,[]);self.assertEqual(f.sent,[])
            row=f.rows()[0];self.assertEqual(row[1:6],("director",ROUTE,"started",1,32768))
            self.assertEqual(row[9],0);self.assertIsNone(row[11])
            q=f.quota_rows();self.assertEqual(len(q),f.q.LIMITS[MODEL][0])
            self.assertTrue(all(r[1:]==(MODEL,100,"synthetic-other",None,None) for r in q))
            f.ae.decision_failure(mid,f.ae.errors.invocation(heard.exception))
            self.assertEqual(f.rows()[0][3],"uncertain")
            with self.assertRaises((sc.SecurityDenied,RuntimeError,ValueError)):f.invoke(m)
            self.assertEqual(f.quota_rows(),q);self.assertEqual(f.sent,[])
            print("ACTUAL_QUOTA_DENIED_PRETRANSPORT",len(q),"prior synthetic reservations")
