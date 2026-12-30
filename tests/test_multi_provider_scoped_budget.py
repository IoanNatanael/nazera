"""Fresh nonroot anchored SQLite fixtures; no model/SDK/transport."""
from contextlib import ExitStack
from dataclasses import replace,asdict
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import threading
import time
import unittest
from unittest.mock import patch

import adaptive_resource_budget as b
import scoped_cloud_budget as old
import multi_provider_scoped_budget as multi
import security_state as host
from security_control import SecurityDenied
import stop_signal
import profile_guard
import storage_paths
from test_scoped_cloud_budget import fixture,state,binding as old_binding
from test_adaptive_resource_budget import h,ident

G1="gemini:gemini-4-hydrogen"
G2="gemini:gemini-3.8-flash"
Q1="groq:openai/gpt-oss-20b"
Q2="groq:openai/gpt-oss-120b"
Q3="groq:qwen/qwen3.8-27b"

def windows(now,provider,*,rpm=10,tpm=8000,rpd=100,tpd=200000,used=None,reset=None,day=None):
    dims={"rpm":rpm,"tpm":tpm,"rpd":rpd}
    if provider=="groq":dims["tpd"]=tpd
    reset=now+30 if reset is None else reset
    day=now+3600 if day is None else day
    return b.Quotas(now,True,tuple(b.Window(k,"LIMITED",dims[k],(used or {}).get(k,0),
         (reset-60 if k in ("rpm","tpm") else day-86400),reset if k in ("rpm","tpm") else day)
         if k in dims else b.Window(k,"NOT_APPLICABLE",None,None,None,None) for k in b.METRICS))

def intent(now,label,*,route=Q1,project="P",mission="M",account=None,group=None,
           project_calls=4,project_tokens=4000,mission_calls=4,mission_tokens=4000,
           iu=100,tu=300,shared=None,account_windows=None,model=None,reset=None):
    provider=route.split(":")[0]
    account=provider+"A" if account is None else account
    group=provider+"G" if group is None else group
    a=b.Account(provider,ident(account),h(account+" cfg"),"FREE",True,True,now,now+30,
                windows(now,provider,reset=reset,**(shared or {})),windows(now,provider,reset=reset,**(account_windows or {})))
    r=b.Route(route,ident(route+" family"),a.account_id,a.config_sha256,True,"FREE",True,True,
              now,now+30,0,32768,32768,200,windows(now,provider,reset=reset,**(model or {})),None,None,None)
    p=b.ProjectLimit(40,0,project_calls,20,80,project_calls,project_tokens,600,now+600)
    return old.Intent(ident(project),ident(mission),ident(label),ident(group),mission_calls,mission_tokens,p,a,r,iu,tu)

def policy(a):
    # Independent canonical serializer, no use of product digest builder.
    return hashlib.sha256(json.dumps(asdict(a),ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")).hexdigest()

class Owner(multi.Owner):
    def __init__(self,a):
        self.a=a;self.digest=policy(a);self.drift=False
    def approved(self):return self.a
    def observe(self):
        def pin(path):
            s=Path(path).lstat();return (s.st_dev,s.st_ino,s.st_uid)
        i=self.a.identity
        identity=old.Identity(i.profile,i.database,pin(i.profile),pin(i.database))
        at=max(e.at for e in self.a.epochs if e.at<=int(time.time()))
        return multi.Observation(identity,self.a.generation,self.a.source_sha256,
                      h("wrong scope") if self.drift else self.digest,at,True)

def make(identity,now,rows,*,second=None,at=None,initial=None):
    modes=tuple(multi.Accounting(*x) for x in sorted({(i.account.provider,i.account.account_id,
           "COMBINED_TPM_NO_SPLIT" if i.account.provider=="groq" else "INPUT_TPM") for i in rows}))
    a=multi.Approval(multi.SCOPE,ident("independent generation"),h("independent source pin"),
          identity,initial or hashlib.sha256(host.anchor_path(identity.database).read_bytes()).hexdigest(),
          now,now+30,modes,(multi.Epoch(now,tuple(rows)),) if second is None else
          (multi.Epoch(now,tuple(rows)),multi.Epoch(at,tuple(second))),True)
    return multi.Binding(Owner(a),a)

def reserve(bd,i):return multi.reserve(bd,i.execution_id,enabled=True)

def assert_rows(test,identity,expected):
    snap=state(identity)
    test.assertEqual(len(snap[1]),len(expected));test.assertEqual(len(snap[2]),len(expected))
    for n,(i,charge) in enumerate(expected,1):
        test.assertEqual(snap[1][n-1],(n,i.route.route_id.split(":",1)[1],charge,i.mission_id))
        eid,tag,row=snap[2][n-1]
        test.assertEqual((eid,row),(i.execution_id,n))
        test.assertTrue(tag.startswith("synthetic_multi_provider_v1:"))
        meta=json.loads(tag.split(":",1)[1])
        test.assertEqual((meta["input_upper"],meta["total_upper"],meta["provider"],meta["route"]),
                         (i.input_upper,i.total_upper,i.account.provider,i.route.route_id))
        test.assertEqual(meta["accounting"],"INPUT_TPM" if i.account.provider=="gemini" else "COMBINED_TPM_NO_SPLIT")
    print("ROWS",[(i.route.route_id,charge) for i,charge in expected],"PAIRS",len(expected),"ANCHOR",snap[0])
    return snap

class MultiTests(unittest.TestCase):
    def test_01_mixed_project_mission(self):
        with fixture() as (identity,q,now):
            rows=[intent(now,n,route=r,project_calls=2,project_tokens=600,mission_calls=2,mission_tokens=600)
                  for n,r in zip(("g","q","third"),(G1,Q1,G2))]
            bd=make(identity,now,rows)
            for i in rows[:2]:self.assertEqual(reserve(bd,i).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(rows[0],100),(rows[1],300)])
            self.assertEqual(reserve(bd,rows[2]).status,"HOLD");self.assertEqual(state(identity),snap)
            for n,i in enumerate(rows[:2],1):
                self.assertFalse(q.reservation_matches(i.execution_id,i.route.route_id.split(":",1)[1],n))
            # Actual old selected verification rejects a new tagged Gemini row.
            ob=old_binding(identity,now,(rows[0],))
            self.assertIsNone(old.verify_reservation(ob,rows[0].execution_id,1))
            self.assertFalse(old.reference_matches(multi.Receipt("SYNTHETIC_RESERVED",1)))
            self.assertEqual(old.reserve(ob,rows[0].execution_id,enabled=True).status,"HOLD")
            self.assertEqual(state(identity),snap)

    def test_02_shared_org_three_models(self):
        with fixture() as (identity,q,now):
            rows=[intent(now,str(n),route=r,project="P"+str(n),mission="M"+str(n),
                         account="A" if n<2 else "B",group="org",shared={"rpm":2})
                  for n,r in enumerate((Q1,Q2,Q3))]
            bd=make(identity,now,rows)
            for i in rows[:2]:self.assertEqual(reserve(bd,i).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(i,300) for i in rows[:2]])
            self.assertEqual(reserve(bd,rows[2]).status,"HOLD");self.assertEqual(state(identity),snap)

    def test_03_full_tpm_output(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one",iu=100,tu=300,model={"tpm":299})
            bd=make(identity,now,(a,));snap=state(identity)
            self.assertEqual(reserve(bd,a).status,"HOLD");self.assertEqual(state(identity),snap)
            print("INPUT",100,"TOTAL",300,"TPM",299,"DENIED")

    def test_04_tpd_exact_and_one_over(self):
        with fixture() as (identity,q,now):
            rows=[intent(now,str(n),route=r,mission="M"+str(n),project="P"+str(n),
                         shared={"tpd":900,"used":{"tpd":300}}) for n,r in enumerate((Q1,Q2,Q3))]
            bd=make(identity,now,rows)
            for i in rows[:2]:self.assertEqual(reserve(bd,i).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(i,300) for i in rows[:2]])
            self.assertEqual(reserve(bd,rows[2]).status,"HOLD");self.assertEqual(state(identity),snap)
            print("TPD",300+300+300,"LIMIT",900,"NEXT",300)

    def test_05_real_minute_reset_tpd_retained(self):
        # Wait before issuing approval until there is a real upcoming wall
        # minute boundary. No patched clock, no stored timestamp alteration.
        target=(int(time.time())//60+1)*60
        time.sleep(max(0,target-time.time()-5))
        with fixture() as (identity,q,now):
            self.assertTrue(now<target<now+30)
            rows=[intent(now,str(n),route=Q1,mission="M"+str(n),reset=target,
                         shared={"rpm":2,"tpd":600,"used":{"rpm":1}},account_windows={"rpm":2,"used":{"rpm":1}},model={"rpm":2,"used":{"rpm":1}}) for n in range(3)]
            def nextq(q):
                return b.Quotas(target,True,tuple(replace(w,start=target,reset=target+60,used=0)
                       if w.metric in ("rpm","tpm") else w for w in q.windows))
            later=tuple(replace(i,account=replace(i.account,shared=nextq(i.account.shared),account=nextq(i.account.account)),
                         route=replace(i.route,model=nextq(i.route.model))) for i in rows)
            bd=make(identity,now,rows,second=later,at=target)
            self.assertEqual(reserve(bd,rows[0]).status,"SYNTHETIC_RESERVED")
            with host.read_transaction(identity.database) as db:
                before=db.execute("SELECT ts FROM calls").fetchone()[0]
            self.assertLess(before,target)
            time.sleep(max(0,target-time.time()+.05))
            self.assertEqual(reserve(bd,rows[1]).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(rows[0],300),(rows[1],300)])
            with host.read_transaction(identity.database) as db:
                timestamps=[x[0] for x in db.execute("SELECT ts FROM calls ORDER BY id")]
            self.assertLess(timestamps[0],target);self.assertGreaterEqual(timestamps[1],target)
            self.assertNotEqual(int(timestamps[0])//60,int(timestamps[1])//60)
            self.assertEqual(reserve(bd,rows[2]).status,"HOLD");self.assertEqual(state(identity),snap)
            print("REAL_MINUTE_RESET",target,"ACTUAL_TS",timestamps,"TPD_RETAINED",600)

    def test_06_account_cap(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,route=r,project=n,mission=n,account_windows={"rpm":1}) for n,r in (("one",Q1),("two",Q2))]
            bd=make(identity,now,(a,z));self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(a,300)])
            self.assertEqual(reserve(bd,z).status,"HOLD");self.assertEqual(state(identity),snap)

    def test_07_independent_groups_and_model_equality(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,route=r,project=n,mission=n,account=n,group=n,
                 shared={"rpm":1},account_windows={"rpm":1},model={"tpm":300}) for n,r in (("one",Q1),("two",Q3))]
            bd=make(identity,now,(a,z))
            for i in (a,z):self.assertEqual(reserve(bd,i).status,"SYNTHETIC_RESERVED")
            assert_rows(self,identity,[(a,300),(z,300)])

    def test_08_project_total_one_over(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,route=r,project_tokens=599,mission=n) for n,r in (("g",G2),("q",Q2))]
            bd=make(identity,now,(a,z));self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(a,100)])
            self.assertEqual(reserve(bd,z).status,"HOLD");self.assertEqual(state(identity),snap)

    def test_09_admission_negatives(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one");bd=make(identity,now,(a,));snap=state(identity)
            cases=[replace(a,route=replace(a.route,tier="PAID")),replace(a,route=replace(a.route,zero_price=None)),
                   replace(a,route=replace(a.route,route_id=Q1+":free")),replace(a,route=replace(a.route,no_fallback=False)),
                   replace(a,account=replace(a.account,entitlement_verified=False)),
                   replace(a,account=replace(a.account,shared=replace(a.account.shared,complete=False))),
                   replace(a,route=replace(a.route,model=windows(now,"groq",tpm=8001))),
                   replace(a,route=replace(a.route,model=windows(now,"gemini")))]
            for val in cases:
                self.assertEqual(reserve(make(identity,now,(val,)),val).status,"HOLD")
            for mode in ("UNKNOWN","SPLIT_ITPM_OTPM"):
                ap=replace(bd.approval,accounting=(replace(bd.approval.accounting[0],mode=mode),))
                self.assertEqual(reserve(multi.Binding(Owner(ap),ap),a).status,"HOLD")
            for ap in (replace(bd.approval,scope=old.SCOPE),replace(bd.approval,expires=now),
                       replace(bd.approval,synthetic_grant_free=False)):
                self.assertEqual(reserve(multi.Binding(Owner(ap),ap),a).status,"HOLD")
            self.assertEqual(multi.reserve(bd,a.execution_id).status,"HOLD")
            self.assertEqual(multi.reserve(bd,ident("foreign"),enabled=True).status,"HOLD")
            self.assertEqual(reserve(multi.Binding(bd.owner,replace(bd.approval)),a).status,"HOLD")
            bd.owner.drift=True;self.assertEqual(reserve(bd,a).status,"HOLD")
            bd.owner.drift=False;stop_signal.request(Path(identity.profile))
            self.assertEqual(reserve(bd,a).status,"HOLD");self.assertEqual(state(identity),snap)

    def test_10_identity_inflation(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one");snap=state(identity)
            z=intent(now,"two",route=Q2,group="different")
            self.assertEqual(reserve(make(identity,now,(a,z)),a).status,"HOLD")
            z=intent(now,"two",route=G1,account="groqA")
            self.assertEqual(reserve(make(identity,now,(a,z)),a).status,"HOLD")
            z=intent(now,"two",route=Q2,project="P",mission="other",project_calls=3)
            self.assertEqual(reserve(make(identity,now,(a,z)),a).status,"HOLD")
            self.assertEqual(state(identity),snap)

    def test_11_rollback_actual_after_calls(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,mission=n) for n in ("one","two")]
            bd=make(identity,now,(a,z));snap=state(identity)
            actual=host.HostConnection.execute;hit=[]
            def fail(db,sql,parameters=()):
                if sql.startswith("INSERT INTO quota_execution_links"):
                    hit.append(db.execute("SELECT COUNT(*) FROM calls").fetchone()[0])
                    raise sqlite3.IntegrityError("synthetic link failure")
                return actual(db,sql,parameters)
            with patch.object(host.HostConnection,"execute",fail):
                self.assertEqual(reserve(bd,a).status,"HOLD")
            self.assertEqual(hit,[1]);self.assertEqual(state(identity),snap)
            self.assertEqual(reserve(bd,a).status,"HOLD")
            self.assertEqual(reserve(bd,z).status,"SYNTHETIC_RESERVED")
            assert_rows(self,identity,[(z,300)])

    def test_12_uncertain_real_commit(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,project_calls=1,mission=n) for n in ("one","two")]
            bd=make(identity,now,(a,z))
            actual=host.HostConnection.commit
            def lost(db):
                actual(db);raise OSError("synthetic lost commit return")
            with patch.object(host.HostConnection,"commit",lost):
                self.assertEqual(reserve(bd,a).status,"HOLD_UNCERTAIN")
            snap=assert_rows(self,identity,[(a,300)])
            self.assertEqual(reserve(bd,a).status,"HOLD")
            self.assertEqual(reserve(bd,z).status,"HOLD")
            self.assertEqual(state(identity),snap)

    def test_13_legacy_row_rejected(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one",route=G1);bd=make(identity,now,(a,))
            q.reserve(G1.split(":")[1],100,"legacy-unclassified",cap=1)
            snap=state(identity);self.assertEqual(reserve(bd,a).status,"HOLD")
            self.assertEqual(state(identity),snap)

    def test_14_old_anchor_tamper(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,mission=n) for n in ("one","two")]
            bd=make(identity,now,(a,z))
            self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            raw=host.anchor_path(identity.database).read_bytes()
            db=sqlite3.connect(identity.database)
            try:db.execute("UPDATE quota_execution_links SET ledger='tampered'");db.commit()
            finally:db.close()
            self.assertEqual(reserve(bd,z).status,"HOLD")
            self.assertEqual(host.anchor_path(identity.database).read_bytes(),raw)

    def test_15_actual_race(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,route=r,project_calls=1,mission=n) for n,r in (("one",G1),("two",Q1))]
            bd=make(identity,now,(a,z));gate=threading.Barrier(2);results=[]
            def worker(i):
                gate.wait(2);results.append((i,reserve(bd,i).status))
            ts=[threading.Thread(target=worker,args=(i,)) for i in (a,z)]
            for t in ts:t.start()
            for t in ts:t.join(4)
            self.assertFalse(any(t.is_alive() for t in ts))
            self.assertEqual(sorted(s for i,s in results),["HOLD","SYNTHETIC_RESERVED"])
            win=next(i for i,s in results if s=="SYNTHETIC_RESERVED")
            assert_rows(self,identity,[(win,100 if win.account.provider=="gemini" else 300)])

    def test_16_anchored_policy_drift(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,mission=n) for n in ("one","two")]
            bd=make(identity,now,(a,z));self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(a,300)])
            # Actual anchored mutation in this test fixture, not a bypass of
            # product guards: new scope rejects validly anchored wrong tag.
            db=host.connect(identity.database,must_exist=True)
            try:
                db.execute("BEGIN IMMEDIATE");db.execute("UPDATE quota_execution_links SET ledger=?",
                    (snap[2][0][1].replace(multi._digest(bd.approval),h("other policy")),));db.commit()
            finally:db.close()
            altered=state(identity)
            self.assertEqual(reserve(bd,z).status,"HOLD");self.assertEqual(state(identity),altered)

    def test_17_lost_readback(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one");bd=make(identity,now,(a,))
            with patch.object(host,"read_transaction",side_effect=SecurityDenied("readback lost")):
                self.assertEqual(reserve(bd,a).status,"HOLD_UNCERTAIN")
            snap=assert_rows(self,identity,[(a,300)])
            self.assertEqual(reserve(bd,a).status,"HOLD");self.assertEqual(state(identity),snap)

    def test_18_mission_total_one_over(self):
        with fixture() as (identity,q,now):
            rows=[intent(now,n,route=r,mission_tokens=599) for n,r in (("gem",G1),("groq",Q1))]
            bd=make(identity,now,rows)
            self.assertEqual(reserve(bd,rows[0]).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(rows[0],100)])
            self.assertEqual(reserve(bd,rows[1]).status,"HOLD");self.assertEqual(state(identity),snap)
            print("MISSION_TOTAL",300+300,"CAP",599)

    def test_19_model_rpd_baseline(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,mission=n,model={"rpd":2,"used":{"rpd":1}}) for n in ("one","two")]
            bd=make(identity,now,(a,z));self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(a,300)])
            self.assertEqual(reserve(bd,z).status,"HOLD");self.assertEqual(state(identity),snap)

    def test_20_model_tpd_one_over(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,mission=n,model={"tpd":599}) for n in ("one","two")]
            bd=make(identity,now,(a,z));self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(a,300)])
            self.assertEqual(reserve(bd,z).status,"HOLD");self.assertEqual(state(identity),snap)
            print("MODEL_TPD",300+300,"CAP",599)

    def test_21_exact_old_selected_rejects_new_single(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one",route=G1)
            bd=make(identity,now,(a,));self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            snap=assert_rows(self,identity,[(a,100)])
            ob=old_binding(identity,now,(a,))
            self.assertIsNone(old.verify_reservation(ob,a.execution_id,1))
            self.assertEqual(old.reserve(ob,a.execution_id,enabled=True).status,"HOLD")
            self.assertFalse(q.reservation_matches(a.execution_id,a.route.route_id.split(":",1)[1],1))
            self.assertEqual(state(identity),snap)

    def test_22_new_rejects_old_exact_tag(self):
        with fixture() as (identity,q,now):
            a,z=[intent(now,n,route=G1,mission=n) for n in ("one","two")]
            bd=make(identity,now,(a,z))
            ob=old_binding(identity,now,(a,z))
            self.assertEqual(old.reserve(ob,a.execution_id,enabled=True).status,"SYNTHETIC_RESERVED")
            self.assertTrue(old.reference_matches(old.verify_reservation(ob,a.execution_id,1)))
            snap=state(identity)
            self.assertEqual(reserve(bd,z).status,"HOLD");self.assertEqual(state(identity),snap)

    def test_23_stale_lock_handle_denied(self):
        import fcntl
        with fixture() as (identity,q,now):
            a=intent(now,"one");bd=make(identity,now,(a,));snap=state(identity)
            fd=profile_guard._HANDLES[identity.profile]
            fcntl.flock(fd,fcntl.LOCK_UN)
            self.assertEqual(reserve(bd,a).status,"HOLD")
            self.assertEqual(state(identity),snap)
            print("ACTUAL_LOCK_RELEASE","NO_WRITE")

    def test_24_owner_loss_after_calls(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one");bd=make(identity,now,(a,));snap=state(identity)
            actual=host.HostConnection.execute;hit=[]
            def drift(db,sql,parameters=()):
                out=actual(db,sql,parameters)
                if sql.startswith("INSERT INTO calls"):
                    hit.append(out.lastrowid);bd.owner.drift=True
                return out
            with patch.object(host.HostConnection,"execute",drift):
                self.assertEqual(reserve(bd,a).status,"HOLD_UNCERTAIN")
            self.assertEqual(hit,[1]);self.assertEqual(state(identity),snap)
            bd.owner.drift=False
            self.assertEqual(reserve(bd,a).status,"HOLD");self.assertEqual(state(identity),snap)

    def test_25_rotation_cannot_refund_daily(self):
        with fixture() as (identity,q,now):
            at=now+5
            a=intent(now,"one",reset=at,shared={"tpd":600,"used":{"tpd":300}})
            def nextq(q):
                return b.Quotas(at,True,tuple(replace(w,start=at,reset=at+60,used=0)
                       if w.metric in ("rpm","tpm") else replace(w,used=0) if w.metric=="tpd" else w for w in q.windows))
            later=replace(a,account=replace(a.account,shared=nextq(a.account.shared),account=nextq(a.account.account)),
                         route=replace(a.route,model=nextq(a.route.model)))
            bd=make(identity,now,(a,),second=(later,),at=at);snap=state(identity)
            self.assertEqual(reserve(bd,a).status,"HOLD");self.assertEqual(state(identity),snap)


class RestartTests(unittest.TestCase):
    def test_restart(self):
        phase=os.environ["MULTI_RESTART_PHASE"];root=Path(os.environ["TMPDIR"]).parent
        profile=root/"scoped-quota-restart";proof=root/"independent-restart-proof.json"
        if phase=="A":profile.mkdir(mode=0o700)
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,{"RSA_DATA":str(profile)}))
            stack.enter_context(patch.object(storage_paths,"_session_paths",None))
            self.assertEqual(storage_paths.workspace_data(),profile)
            path=profile/"quota.sqlite"
            if phase=="A":
                import importlib,sys
                from types import ModuleType
                registry=ModuleType("model_registry");registry.load=lambda:{"catalog":{}}
                stack.enter_context(patch.dict(sys.modules,{"model_registry":registry}))
                q=importlib.import_module("quotas")
                with q.connection() as db:self.assertEqual(db.execute("SELECT COUNT(*) FROM calls").fetchone(),(0,))
                now=int(time.time())
                initial=hashlib.sha256(host.anchor_path(path).read_bytes()).hexdigest()
            else:
                rec=json.loads(proof.read_text());self.assertNotEqual(rec["pid"],os.getpid())
                now=rec["now"];initial=rec["initial"]
            def pin(p):
                s=p.lstat();return (s.st_dev,s.st_ino,s.st_uid)
            identity=old.Identity(str(profile),str(path),pin(profile),pin(path))
            a,z=[intent(now,n,project_calls=1,mission=n) for n in ("one","two")]
            bd=make(identity,now,(a,z),initial=initial)
            if phase=="A":
                with proof.open("x") as f:json.dump({"pid":os.getpid(),"now":now,"initial":initial,"policy":policy(bd.approval)},f)
                with patch.object(host,"read_transaction",side_effect=SecurityDenied("lost readback")):
                    self.assertEqual(reserve(bd,a).status,"HOLD_UNCERTAIN")
                assert_rows(self,identity,[(a,300)])
            else:
                self.assertEqual(rec["policy"],policy(bd.approval))
                snap=assert_rows(self,identity,[(a,300)])
                for i in (a,z):self.assertEqual(reserve(bd,i).status,"HOLD")
                self.assertEqual(state(identity),snap)
            print("RESTART",phase,"PID",os.getpid())
