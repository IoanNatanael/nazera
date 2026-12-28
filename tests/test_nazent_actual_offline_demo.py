"""Actual classic NAZENT demo core; never project READY_ONLY or live admission.

Run the positive and STOP selectors in independently isolated processes.
CAPTURE_DIR is set only by an explicit disposable capture harness; default
tests never overwrite a checked-in sample.
"""
from contextlib import ExitStack
import csv
import hashlib
import importlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import execution_authority as auth
import profile_guard
import restricted_policy
import security_control as sc
import security_state as host
import stop_signal
import storage_paths

GOAL="DEMO offline: calculează densitatea ISA la 0, 1000 și 2000 m; demonstrează recuperarea după o operație numerică invalidă. Nu sunt date măsurate."
LIMITS={"steps":4,"local":0,"cloud":0,"tool":3,"seconds":180}
USED={"steps":3,"local":0,"cloud":0,"tool":2}
PARAMS={"altitudes_m":[0,1000,2000],"wind_ms":None,"area_m2":None,"cp":None}
NAMES=("parameters.json","wind.csv","report.md")
HEADER=("altitude_m","temperature_k","pressure_pa","density_kg_m3","wind_ms","gross_power_kw","data_type")
REFERENCE=((0,288.15,101325,1.22500),(1000,281.65,89874.56,1.11164),(2000,275.15,79495.20,1.00649))
TOL=(0,.02,1,.00002)
STATES=(("calculate","failed","diagnostic"),("isa","succeeded","evidence"),("finish","succeeded","report"))
CAPTURE_DIR=None

def need(ok):
    if not ok:raise ValueError("offline_demo_receipt_or_numeric_mismatch")

def sha(raw):return hashlib.sha256(raw).hexdigest()

def exact_json(raw):
    def pairs(xs):
        result={}
        for k,v in xs:
            need(k not in result);result[k]=v
        return result
    def reject(_):raise ValueError("nonfinite")
    return json.loads(raw.decode("utf-8","strict"),object_pairs_hook=pairs,parse_constant=reject)

def numeric(files):
    need(type(files) is dict and set(files)==set(NAMES))
    need(all(type(v) is bytes and 0<len(v)<=65536 for v in files.values()))
    need(exact_json(files["parameters.json"])==PARAMS)
    need(files["parameters.json"]==json.dumps(PARAMS,indent=2).encode())
    rows=list(csv.DictReader(io.StringIO(files["wind.csv"].decode("utf-8","strict"),newline=""),strict=True))
    need(len(rows)==3 and all(tuple(r)==HEADER for r in rows))
    observed=[];deltas=[]
    for row,ref in zip(rows,REFERENCE,strict=True):
        need(row["wind_ms"]==row["gross_power_kw"]=="" and row["data_type"]=="ISA_only")
        values=tuple(float(row[k]) for k in HEADER[:4])
        need(all(math.isfinite(x) for x in values))
        delta=tuple(a-b for a,b in zip(values,ref,strict=True))
        need(all(abs(x)<=t for x,t in zip(delta,TOL,strict=True)))
        h=values[0];T=288.15-.0065*h;p=101325*(T/288.15)**(9.80665/(287.05287*.0065))
        need(abs(values[1]-T)<1e-8 and abs(values[2]-p)<1e-6 and abs(values[3]-p/(287.05287*T))<1e-9)
        observed.append(list(values));deltas.append(list(delta))
    report=files["report.md"].decode("utf-8","strict")
    for literal in (GOAL,"MODEL_ASSUMPTIONS_NOT_MEASURED","ISA_ONLY",
                    "vânt, arie, Cp și putere lipsă","UNCONFIRMED. Fără verdict pass eligibil.",
                    "nu sunt măsurători","Rânduri totale: 3 · afișate: 3 · omise: 0"):
        need(literal in report)
    need("UNSUPPORTED_" not in report)
    for name in NAMES[:2]:need(name+" · SHA-256 "+sha(files[name]) in report)
    return observed,deltas

def manifest(files,mission,receipts,events,ledger):
    observed,deltas=numeric(files)
    return {"schema":"nazent_actual_offline_demo_v1","scope":"SYNTHETIC_OFFLINE_CLASSIC_FIXTURE",
        "operational_authority":False,"selected_project_mission":False,"mission_id":mission,
        "terminal_status":"completed_unreviewed","review":"UNCONFIRMED","evidence_status":"MODEL_ASSUMPTIONS_NOT_MEASURED",
        "limits":LIMITS,"used":USED,"model_calls":0,"actual_measurements":False,"uncertain":0,
        "parameters":PARAMS,"reference":{"columns":list(HEADER[:4]),"literal_rows":[list(r) for r in REFERENCE],
        "absolute_tolerances":list(TOL),"constants":{"T0_K":288.15,"p0_Pa":101325,"g_m_s2":9.80665,"R_J_kg_K":287.05287,"lapse_K_m":.0065}},
        "observed_rows":observed,"observed_minus_reference":deltas,
        "files":{name:{"bytes":len(files[name]),"sha256":sha(files[name])} for name in NAMES},
        "synthetic_receipts":receipts,"action_events":events,"ledger":ledger,
        "verification_scope":"Actual engine claim/run_loop and anchored result receipts verified at generation; portable verification checks bytes, bindings presented in this manifest and arithmetic, not a persistent independent ledger or scientific review."}

def check_bundle(files,m):
    need(type(m) is dict and re.fullmatch("[a-f0-9]{32}",m["mission_id"]) is not None)
    receipts=m["synthetic_receipts"];events=m["action_events"];ledger=m["ledger"]
    need(type(receipts) is list and len(receipts)==3 and type(events) is list and len(events)==6)
    ids=set();eids=set()
    expected_files=(("action.json",),("action.json","parameters.json","result.txt","wind.csv"),("action.json","report.md"))
    for i,(r,(kind,state,role),names) in enumerate(zip(receipts,STATES,expected_files,strict=True)):
        need(set(r)=={"action_id","execution_id","kind","terminal_state","role","record_sha256","checkpoint_sha256",
                    "all_file_identities_verified","files","calls","tokens","observed_calls","observed_tokens","cleanup","transport_started"})
        aid=r["action_id"];eid=r["execution_id"]
        need(re.fullmatch("[a-f0-9]{32}",aid) is not None and re.fullmatch("[a-f0-9]{32}",eid) is not None)
        need(aid not in ids and eid not in eids);ids.add(aid);eids.add(eid)
        need((r["kind"],r["terminal_state"],r["role"])==(kind,state,role))
        need(r["all_file_identities_verified"] is True)
        need(all(type(r[k]) is int and r[k]==0 for k in ("calls","tokens","observed_calls","observed_tokens","transport_started")))
        need(type(r["cleanup"]) is int and r["cleanup"]==1)
        need(all(re.fullmatch("[a-f0-9]{64}",r[k]) is not None for k in ("record_sha256","checkpoint_sha256")))
        need([x["path"] for x in r["files"]]==["steps/"+aid+"/"+n for n in names])
        for row in r["files"]:
            need(set(row)=={"path","bytes","sha256"} and type(row["bytes"]) is int and 0<row["bytes"]<=65536)
            need(re.fullmatch("[a-f0-9]{64}",row["sha256"]) is not None)
            n=row["path"].rsplit("/",1)[1]
            if n in files:need(row["bytes"]==len(files[n]) and row["sha256"]==sha(files[n]))
        for ev,evkind in zip(events[i*2:i*2+2],("action_started","action_failed" if i==0 else "action_finished"),strict=True):
            need(set(ev)=={"seq","event","kind","action_id","payload_sha256"})
            need(ev["event"]==evkind and ev["kind"]==kind and ev["action_id"]==aid
                 and type(ev["seq"]) is int and ev["seq"]>0 and re.fullmatch("[a-f0-9]{64}",ev["payload_sha256"]) is not None)
    need([v["seq"] for v in events]==sorted(set(v["seq"] for v in events)))
    need(set(ledger)=={"anchor_sha256","execution_count","active_count","classic_missions","grant_calls","grant_tokens","grant_routes","grant_capabilities"})
    need(re.fullmatch("[a-f0-9]{64}",ledger["anchor_sha256"]) is not None and ledger["execution_count"]==3
         and ledger["active_count"]==ledger["classic_missions"]==ledger["grant_calls"]==ledger["grant_tokens"]==0
         and ledger["grant_routes"]==[] and ledger["grant_capabilities"]==["calculate","finish","isa","stop"])
    need(json.dumps(m,sort_keys=True,allow_nan=False)==json.dumps(manifest(files,m["mission_id"],receipts,events,ledger),sort_keys=True,allow_nan=False))

class EngineeringFailure(Exception):pass

class ActualFixture:
    def __init__(self,test):
        self.test=test
        self.stack=test.enterContext(ExitStack())
        assert os.geteuid()!=0 and auth.RESTRICTED_SESSION and restricted_policy.RESTRICTED_SESSION
        # The process latch must be fresh. Never replace, reset, or patch STOP.
        assert not auth._STOP.is_set()
        self.profile=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="nazent-demo-"))).resolve()
        assert self.profile.is_dir() and self.profile.stat().st_uid==os.geteuid() and self.profile.stat().st_mode&0o077==0
        self.stack.enter_context(patch.dict(os.environ,{"RSA_DATA":str(self.profile)}))
        self.stack.enter_context(patch.object(storage_paths,"_session_paths",None))
        assert storage_paths.workspace_data()==self.profile
        self.path=self.profile/"studio.sqlite"
        assert not self.path.exists() and not stop_signal.requested(self.profile)
        assert not auth.is_stopped()
        # Real POSIX cooperating profile lock; close only our disposable lock
        # after all calls. No physical Windows or hostile-process claim.
        def close_lock():
            with profile_guard._LOCK:
                os.close(profile_guard._HANDLES.pop(str(self.profile)))
        self.stack.callback(close_lock)
        assert str(self.profile) not in host._BOUNDED_FIXTURES and str(self.path) not in host._BOUNDED_FIXTURES
        names=("benchmark_policy","engineering_execution","data_engine","external_providers","gemini_api",
               "intelligence_lab","python_lab","quotas","tool_ecosystem","engine","capacity","export_guard")
        stubs={n:ModuleType(n) for n in names}
        # Only inert unrelated imports. Anything invoked in these subsystems
        # raises; no favorable tool/model/authority substitutions.
        def forbidden(*args,**kwargs):raise AssertionError("unrelated side effect forbidden")
        stubs["benchmark_policy"].delivery=forbidden
        stubs["engineering_execution"].runtime=SimpleNamespace(EngineeringFailure=EngineeringFailure)
        stubs["engine"].MODEL="fixture-inert"
        stubs["capacity"].group=forbidden
        stubs["quotas"].QuotaError=type("QuotaError",(Exception,),{})
        for name,attrs in {"data_engine":("fetch",),"external_providers":("invoke",),
                "gemini_api":("generate",),"intelligence_lab":("parse",),"python_lab":("status","run"),
                "tool_ecosystem":("route_preview",)}.items():
            for attr in attrs:setattr(stubs[name],attr,forbidden)
        # Exact synthetic export seam: no registry, only bounded local fixture
        # text/bytes, no local absolute path or control characters in wire.
        def checked(raw):
            need(type(raw) in (str,bytes))
            b=raw.encode("utf-8") if type(raw) is str else raw
            need(0<len(b)<=65536 and str(self.profile).encode() not in b and b"\x00" not in b)
            b.decode("utf-8","strict");return raw
        guard=stubs["export_guard"]
        guard.checked_bytes=checked;guard.checked_text=checked
        guard.permitted=lambda raw: checked(raw) is raw
        guard.diagnostic=checked
        self.stack.enter_context(patch.dict(sys.modules,stubs))
        for name in ("autonomous_engine","autonomous_tools","experience_errors","research_tools"):
            assert name not in sys.modules
        self.ae=importlib.import_module("autonomous_engine")
        self.at=self.ae.tools
        self.rt=self.at.research_tools
        for module in (self.ae,self.at,self.rt,auth,sc,host):
            assert Path(module.__file__).resolve().parent==Path(__file__).resolve().parents[1]
        self.denied=[self.stack.enter_context(patch.object(obj,key,side_effect=forbidden))
                     for obj,key in ((self.at,"invoke"),(self.rt,"literature"),(self.rt,"urlopen"))]
        for spy in self.denied:self.stack.callback(spy.assert_not_called)

    def create(self):
        ae=self.ae
        assert ae.DEMO_GOAL==GOAL and not self.path.exists()
        m=ae.create(GOAL,mode="demo",limits=dict(LIMITS))
        assert m["goal"]==GOAL and m["status"]=="ready" and m["limits"]==LIMITS
        assert m["used"]==dict.fromkeys(USED,0) and m["routes"]==[] and m["director"]=="local"
        assert not any(m[k] for k in ("cloud_confirmed","public_network","lab","require_review","engineering_models"))
        assert (ae.workspace(m["id"])/"mission.md").read_bytes()==GOAL.encode()
        return m

class OfflineDemoTests(unittest.TestCase):
    def test_01_actual_claim_loop_receipts_download_tamper(self):
        f=ActualFixture(self);ae,at=f.ae,f.at
        m=f.create();mid=m["id"]
        ae.claim(mid)
        trace=[]
        def observe(frame,event,arg):
            if event=="exception" and frame.f_code is ae.run_loop.__code__:
                et,err,_=arg
                trace.append((et.__name__,str(err).replace(str(f.profile),"<fixture>")[:160]))
            return observe
        # Read-only exception observation, no replacement of the actual
        # deterministic loop or its decision/tool/finish functions.
        sys.settrace(observe)
        try:ae.run_loop(mid)
        finally:sys.settrace(None)
        m=ae.get(mid)
        print("ACTUAL_TERMINAL",m["status"],"USED",m["used"],"REASON",m["reason"],"LOOP_EXCEPTIONS",trace,flush=True)
        with host.read_transaction(f.path) as db:
            events=[(seq,k,raw) for seq,k,raw in db.execute("SELECT seq,kind,payload FROM agent_events WHERE mission=? ORDER BY seq",(mid,))]
            rows=db.execute("SELECT id,mission,action,destination,state,calls,tokens,cleanup,observed_calls,observed_tokens,transport_started,result_binding FROM executions ORDER BY rowid").fetchall()
            active=db.execute("SELECT * FROM execution_activity").fetchall()
            grant=db.execute("SELECT mission,capabilities,routes,actions,calls,tokens,seconds FROM grants").fetchall()
            classic=db.execute("SELECT count(*) FROM missions").fetchone()[0]
            print("ACTUAL_EVENTS",[(seq,k) for seq,k,_ in events],"ACTUAL_EXECUTIONS",[(r[2],r[4]) for r in rows],flush=True)
            self.assertEqual(db.execute("SELECT count(*) FROM agent_missions").fetchone(),(1,))
            self.assertEqual(db.execute("SELECT stopped FROM control").fetchall(),[(0,)])
            self.assertIs(type(db._before),str)
            ledger_sha=db._before
        self.assertEqual(m["status"],"completed_unreviewed")
        self.assertEqual(m["used"],USED);self.assertEqual(m["uncertain"],[]);self.assertIsNone(m["inflight"])
        self.assertEqual(m["reviews"],[]);self.assertEqual([x["kind"] for x in m["evidence"]],["isa"])
        self.assertEqual(len(m["diagnostics"]),1)
        self.assertEqual(sorted(x[0] for x in m["attempts"].values()),["failed","success","success"])
        self.assertEqual([len(x) for x in m["attempts"].values()],[1,1,1])
        self.assertTrue(any(x[0]=="ZeroDivisionError" for x in trace))
        self.assertEqual(active,[]);self.assertEqual(classic,0)
        self.assertEqual(len(grant),1)
        g=grant[0];self.assertEqual((g[0],json.loads(g[1]),json.loads(g[2]),*g[3:]),(mid,["calculate","finish","isa","stop"],[],8,0,0,180))
        self.assertEqual([(r[2],r[4]) for r in rows],[(kind,state) for kind,state,_ in STATES])
        self.assertEqual(len([v for v in events if v[1]=="decision_started"]),3)
        self.assertEqual(len([v for v in events if v[1]=="decision_accepted"]),3)
        action_events=[(seq,k,json.loads(raw),raw) for seq,k,raw in events if k in ("action_started","action_failed","action_finished")]
        self.assertEqual([(k,v["kind"]) for _,k,v,_ in action_events],
            [("action_started","calculate"),("action_failed","calculate"),("action_started","isa"),
             ("action_finished","isa"),("action_started","finish"),("action_finished","finish")])
        self.assertEqual(action_events[0][2]["action"]["args"],{"expression":"1/0"})
        self.assertIn("division_by_zero",json.dumps(action_events[1][2]["journal"]["causes"]))
        self.assertEqual(action_events[2][2]["action"]["args"],PARAMS)
        self.assertEqual(action_events[4][2]["evidence"],[m["evidence"][0]["id"]])
        self.assertEqual([x["kind"] for x in m["observations"]],["action_failed","action_success"])
        self.assertEqual(ae.detail(mid)["status"],"completed_unreviewed")
        records=(m["diagnostics"][0],m["evidence"][0],m["report"])
        self.assertEqual(m["report"]["evidence"],[m["evidence"][0]["id"]])
        receipts=[];files={};event_rows=[]
        for i,(row,record,(kind,state,role)) in enumerate(zip(rows,records,STATES,strict=True)):
            eid,owner,action,destination,terminal,calls,tokens,cleanup,oc,ot,transport,binding=row
            aid=record["id"]
            self.assertEqual((owner,action,destination,terminal,calls,tokens,cleanup,oc,ot,transport),
                             (mid,kind,"",state,0,0,1,0,0,0))
            self.assertEqual(record["execution_id"],eid)
            self.assertEqual([v[2]["id"] for v in action_events[2*i:2*i+2]],[aid,aid])
            receipt=auth.control().result_receipt(mid,eid,aid,role)
            self.assertEqual(receipt,json.loads(binding))
            self.assertEqual(receipt["record_sha256"],sc.result_record_digest(record))
            self.assertEqual((receipt["mission_id"],receipt["action_id"],receipt["role"],receipt["kind"],receipt["terminal_state"]),
                             (mid,aid,role,kind,state))
            snapshots=at.verified_record(m,record,role,ae.workspace(mid))
            rr=[]
            for entry in receipt["files"]:
                raw=snapshots[entry["path"]]
                self.assertEqual((len(raw),sha(raw)),(entry["size"],entry["sha256"]))
                rr.append({"path":entry["path"],"bytes":len(raw),"sha256":sha(raw)})
                name=entry["path"].rsplit("/",1)[1]
                if name in NAMES:
                    self.assertNotIn(name,files)
                    downloaded=ae.download(mid,entry["path"])
                    self.assertEqual(downloaded,raw);files[name]=downloaded
            receipts.append({"action_id":aid,"execution_id":eid,"kind":kind,"terminal_state":state,"role":role,
                "record_sha256":receipt["record_sha256"],"checkpoint_sha256":receipt["checkpoint_sha256"],
                "all_file_identities_verified":True,"files":rr,"calls":calls,"tokens":tokens,
                "observed_calls":oc,"observed_tokens":ot,"cleanup":cleanup,"transport_started":transport})
            event_rows.extend({"seq":seq,"event":k,"kind":v["kind"],"action_id":v["id"],"payload_sha256":sha(raw.encode())}
                              for seq,k,v,raw in action_events[2*i:2*i+2])
        with host.read_transaction(f.path) as db:self.assertEqual(db._before,ledger_sha)
        ledger={"anchor_sha256":ledger_sha,"execution_count":len(rows),"active_count":len(active),
                "classic_missions":classic,"grant_calls":g[4],"grant_tokens":g[5],"grant_routes":json.loads(g[2]),
                "grant_capabilities":json.loads(g[1])}
        bundle=manifest(files,mid,receipts,event_rows,ledger);check_bundle(files,bundle)
        # Actual tamper, not a second run: both original evidence and its
        # dependent report now fail closed; no reissue or restore of bytes.
        evidence=m["evidence"][0];wind=next(r for r in evidence["files"] if r["path"].endswith("/wind.csv"))
        (ae.workspace(mid)/wind["path"]).write_bytes(b"synthetic tamper")
        for path in (wind["path"],m["report"]["path"]):
            with self.assertRaises((ValueError,sc.SecurityDenied,OSError)):ae.download(mid,path)
        self.assertEqual(ae.detail(mid)["status"],"interrupted")
        with host.read_transaction(f.path) as db:self.assertEqual(db._before,ledger_sha)
        for spy in f.denied:spy.assert_not_called()
        if CAPTURE_DIR is not None:
            out=Path(CAPTURE_DIR);need(out.is_absolute() and not out.exists() and out.parent.is_dir())
            out.mkdir(mode=0o700)
            for name in NAMES:
                with (out/name).open("xb") as stream:stream.write(files[name])
            with (out/"manifest.json").open("xb") as stream:stream.write((json.dumps(bundle,ensure_ascii=False,allow_nan=False,indent=2)+"\n").encode())
        print("VERIFIED_ARTIFACTS",bundle["files"],"MODEL_CALLS",0,"TAMPER_DENIED",True,flush=True)

    def test_03_fresh_actual_stop_before_claim(self):
        f=ActualFixture(self);ae=f.ae;m=f.create();mid=m["id"]
        raw=f.path.read_bytes();anchor=host._anchor_bytes(f.path)
        # Real fixture marker and real shared process latch, never patched.
        stop_signal.request(f.profile)
        self.assertTrue(stop_signal.requested(f.profile));self.assertFalse(auth._STOP.is_set())
        self.assertTrue(auth.is_stopped())
        reply=auth.request_emergency_stop()
        self.assertEqual(reply["state"],"STOP_REQUESTED");self.assertTrue(auth._STOP.is_set())
        with self.assertRaisesRegex(sc.SecurityDenied,"emergency_stop"):ae.claim(mid)
        self.assertEqual(f.path.read_bytes(),raw);self.assertEqual(host._anchor_bytes(f.path),anchor)
        with host.read_transaction(f.path) as db:
            names={r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
            self.assertTrue({"grants","executions","execution_activity"}.isdisjoint(names))
            self.assertEqual(db.execute("SELECT kind FROM agent_events WHERE mission=?",(mid,)).fetchall(),[("created",)])
        self.assertEqual(ae.get(mid)["used"],dict.fromkeys(USED,0))
        self.assertFalse((ae.workspace(mid)/"steps").exists())
        print("STOP actual marker+latch; claim denied; no grant/execution/action",flush=True)
