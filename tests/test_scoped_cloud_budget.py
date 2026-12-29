"""Actual guarded quota.sqlite transactions; no inference or runtime scope."""
from contextlib import ExitStack, contextmanager
from dataclasses import replace,asdict
import importlib
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time
from types import ModuleType
import unittest
from unittest.mock import patch

import adaptive_resource_budget as b
import scoped_cloud_budget as scoped
import security_state as host
from security_control import SecurityDenied
import profile_guard
import storage_paths
import stop_signal
from test_adaptive_resource_budget import h,ident

MODEL1="gemini:gemini-4-hydrogen"
MODEL2="gemini:gemini-3.8-flash"


def windows(now,*,rpm=10,tpm=10000,rpd=20,used=0):
    dims={"rpm":rpm,"tpm":tpm,"rpd":rpd}
    return b.Quotas(now,True,tuple(b.Window(k,"LIMITED",dims[k],used if k=="rpm" else 0,
        now-10,now+60) if k in dims else b.Window(k,"NOT_APPLICABLE",None,None,None,None)
        for k in b.METRICS))


def intent(now,label,*,project="P",mission=None,account="A",group="G",model=MODEL1,
           project_calls=4,project_tokens=4000,shared_rpm=10,account_rpm=10,
           model_rpm=10,model_tpm=10000,input_upper=100,total_upper=300,shared_used=0):
    a=b.Account("gemini",ident(account),h(account+" cfg"),"FREE",True,True,now,now+30,
                windows(now,rpm=shared_rpm,used=shared_used),windows(now,rpm=account_rpm))
    r=b.Route(model,ident(model+" family"),a.account_id,a.config_sha256,True,"FREE",True,True,
              now,now+30,0,8192,4800,200,windows(now,rpm=model_rpm,tpm=model_tpm),None,None,None)
    p=b.ProjectLimit(40,0,project_calls,20,80,project_calls,project_tokens,600,now+600)
    return scoped.Intent(ident(project),ident(mission or label+" mission"),ident(label+" execution"),
                         ident(group),4,4000,p,a,r,input_upper,total_upper)


class Owner(scoped.Owner):
    def __init__(self,a):
        self.a=a
    def approved(self):return self.a
    def observe(self):
        def pin(path):
            s=Path(path).lstat();return (s.st_dev,s.st_ino,s.st_uid)
        i=self.a.identity
        return scoped.Identity(i.profile,i.database,pin(i.profile),pin(i.database))


@contextmanager
def fixture():
    with ExitStack() as stack:
        assert os.geteuid()!=0
        profile=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="scoped-quota-"))).resolve()
        stack.enter_context(patch.dict(os.environ,{"RSA_DATA":str(profile)}))
        stack.enter_context(patch.object(storage_paths,"_session_paths",None))
        assert storage_paths.workspace_data()==profile
        def close_lock():
            with profile_guard._LOCK:os.close(profile_guard._HANDLES.pop(str(profile)))
        stack.callback(close_lock)
        registry=ModuleType("model_registry");registry.load=lambda:{"catalog":{}}
        stack.enter_context(patch.dict(sys.modules,{"model_registry":registry}))
        assert "quotas" not in sys.modules
        quotas=importlib.import_module("quotas")
        path=profile/"quota.sqlite";assert not path.exists()
        with quotas.connection() as db:assert db.execute("SELECT count(*) FROM calls").fetchone()==(0,)
        def pin(p):
            s=p.lstat();return (s.st_dev,s.st_ino,s.st_uid)
        identity=scoped.Identity(str(profile),str(path),pin(profile),pin(path))
        yield identity,quotas,int(time.time())


def binding(identity,now,intents):
    a=scoped.Approval(scoped.SCOPE,ident("independent fixture generation"),h("trusted observation"),
                      identity,now,now+30,tuple(intents))
    return scoped.Binding(Owner(a),a)


def reserve(bd,i):
    return scoped.reserve(bd,i.execution_id,enabled=True)


def state(identity):
    with host.read_transaction(identity.database) as db:
        return (db._before,db.execute("SELECT id,model,tokens,mission FROM calls ORDER BY id").fetchall(),
                db.execute("SELECT execution_id,ledger,row_id FROM quota_execution_links ORDER BY row_id").fetchall())


class ScopedTests(unittest.TestCase):
    def test_01_project_calls_across_mids(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one",project_calls=1)
            z=intent(now,"two",project_calls=1)
            bd=binding(identity,now,(a,z))
            got=reserve(bd,a);self.assertEqual(got,scoped.Receipt("SYNTHETIC_RESERVED",1))
            snap=state(identity)
            self.assertEqual(len(snap[1]),1);self.assertEqual(len(snap[2]),1)
            self.assertEqual(snap[1][0],(1,MODEL1.split(":")[1],100,a.mission_id))
            self.assertEqual(snap[2][0][0],a.execution_id)
            self.assertTrue(snap[2][0][1].startswith(scoped.LINK))
            self.assertFalse(q.reservation_matches(a.execution_id,MODEL1.split(":")[1],1))
            self.assertEqual(reserve(bd,z).status,"HOLD");self.assertEqual(state(identity),snap)
            print("PROJECT_CALLS",len(snap[1]),"SECOND_MID_HOLD","ANCHOR",snap[0])

    def test_02_project_total_not_input(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one",project_tokens=599)
            z=intent(now,"two",project_tokens=599)
            bd=binding(identity,now,(a,z))
            self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            snap=state(identity)
            self.assertEqual(reserve(bd,z).status,"HOLD")
            self.assertEqual(state(identity),snap)
            self.assertEqual(snap[1][0][2],100)
            print("PROJECT_TOTAL_UPPER",300,"NEXT_300_DENIED_CAP",599,"INPUT_ONLY",100)

    def test_03_account_and_shared_across_models_projects(self):
        for kind in ("account","shared","shared_across_accounts","external_baseline","model_tpm"):
            with self.subTest(kind=kind),fixture() as (identity,q,now):
                changes={"account_rpm":1} if kind=="account" else {"shared_rpm":1} if kind in ("shared","shared_across_accounts") else {"shared_rpm":2,"shared_used":1} if kind=="external_baseline" else {"model_tpm":199}
                a=intent(now,"one",project="P1",**changes)
                z=intent(now,"two",project="P2",model=MODEL1 if kind=="model_tpm" else MODEL2,
                         account="B" if kind=="shared_across_accounts" else "A",**changes)
                bd=binding(identity,now,(a,z))
                self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
                snap=state(identity);self.assertEqual(reserve(bd,z).status,"HOLD")
                self.assertEqual(state(identity),snap)
                print("SHARED_OR_MODEL_BOUND",kind,"1 retained")

    def test_04_independent_scopes_positive_count_once(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one",project="P1",project_calls=1,shared_rpm=1,account_rpm=1)
            z=intent(now,"two",project="P2",project_calls=1,account="B",group="G2",
                     model=MODEL2,shared_rpm=1,account_rpm=1)
            bd=binding(identity,now,(a,z))
            self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            self.assertEqual(reserve(bd,z).status,"SYNTHETIC_RESERVED")
            snap=state(identity);self.assertEqual(len(snap[1]),2);self.assertEqual(len(snap[2]),2)
            self.assertEqual({row[2] for row in snap[2]},{1,2})
            print("INDEPENDENT_ISOLATED_SCOPES",len(snap[1]),"ONE_LINK_PER_ROW")

    def test_05_default_unknown_stale_contradictory_and_stop(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one")
            bd=binding(identity,now,(a,))
            initial=state(identity)
            self.assertEqual(scoped.reserve(bd,a.execution_id).status,"HOLD")
            self.assertEqual(scoped.reserve(bd,ident("unapproved"),enabled=True).status,"HOLD")
            stale=replace(bd.approval,as_of=now-60,expires=now-30)
            self.assertEqual(reserve(scoped.Binding(Owner(stale),stale),a).status,"HOLD")
            for bad in (replace(a,route=replace(a.route,zero_price=None)),
                        replace(a,route=replace(a.route,account_id=ident("foreign"))),
                        replace(a,account=replace(a.account,shared=replace(a.account.shared,complete=False))),
                        replace(a,total_upper=299)):
                self.assertEqual(reserve(binding(identity,now,(bad,)),bad).status,"HOLD")
            z=intent(now,"two",project_calls=1)
            self.assertEqual(reserve(binding(identity,now,(a,z)),a).status,"HOLD")
            self.assertEqual(reserve(scoped.Binding(Owner(bd.approval),replace(bd.approval)),a).status,"HOLD")
            self.assertEqual(state(identity),initial)
            stop_signal.request(Path(identity.profile))
            self.assertEqual(reserve(bd,a).status,"HOLD")
            self.assertEqual(state(identity),initial)

    def test_06_duplicate_and_atomic_rollback(self):
        with fixture() as (identity,q,now):
            a,z=intent(now,"one"),intent(now,"two")
            bd=binding(identity,now,(a,z));initial=state(identity)
            actual=host.HostConnection.execute
            hit=[]
            def fail_link(db,sql,parameters=()):
                if sql.startswith("INSERT INTO quota_execution_links"):
                    hit.append(db.execute("SELECT count(*) FROM calls").fetchone()[0])
                    raise sqlite3.IntegrityError("synthetic insertion conflict after call row")
                return actual(db,sql,parameters)
            with patch.object(host.HostConnection,"execute",fail_link):
                self.assertEqual(reserve(bd,a).status,"HOLD")
            self.assertEqual(hit,[1]);self.assertEqual(state(identity),initial)
            # New independent execution identity, never replay the first one.
            self.assertEqual(reserve(bd,z).status,"SYNTHETIC_RESERVED")
            snap=state(identity);self.assertEqual(reserve(bd,z).status,"HOLD")
            self.assertEqual(state(identity),snap);self.assertEqual(len(snap[1]),1)
            print("ROLLBACK_AT_LINK",hit,"NO_ORPHAN_DUPLICATE")

    def test_07_uncertain_commit_readback_fresh_owner_no_replay(self):
        with fixture() as (identity,q,now):
            a,z=intent(now,"one",project_calls=1),intent(now,"two",project_calls=1)
            bd=binding(identity,now,(a,z))
            with patch.object(host,"read_transaction",side_effect=SecurityDenied("synthetic positive readback loss")):
                self.assertEqual(reserve(bd,a),scoped.Receipt("HOLD_UNCERTAIN"))
            snap=state(identity);self.assertEqual(len(snap[1]),1)
            new_approval=replace(bd.approval)
            fresh=scoped.Binding(Owner(new_approval),new_approval)
            self.assertEqual(reserve(fresh,a).status,"HOLD")
            self.assertEqual(reserve(fresh,z).status,"HOLD")
            # A different policy/cap/identity cannot classify durable rows.
            alt=(replace(a,project=replace(a.project,calls=2,cloud=2)),
                 replace(z,project=replace(z.project,calls=2,cloud=2)))
            self.assertEqual(reserve(binding(identity,now,alt),alt[1]).status,"HOLD")
            self.assertEqual(state(identity),snap)
            print("READBACK_LOST",snap[0],"FRESH_OWNER_NO_REPLAY")

    def test_08_legacy_or_settlement_drift_hold(self):
        with fixture() as (identity,q,now):
            a=intent(now,"one");bd=binding(identity,now,(a,))
            q.reserve(MODEL1.split(":")[1],100,"legacy-unclassified",cap=1)
            snap=state(identity)
            self.assertEqual(reserve(bd,a).status,"HOLD");self.assertEqual(state(identity),snap)
        with fixture() as (identity,q,now):
            a,z=intent(now,"one"),intent(now,"two");bd=binding(identity,now,(a,z))
            got=reserve(bd,a);self.assertEqual(got.status,"SYNTHETIC_RESERVED")
            # Legacy settle remains unchanged. It cannot authorize/reclassify
            # this detached fixture, and a mismatch with immutable bound holds.
            q.settle(got.row_id,1)
            snap=state(identity);self.assertEqual(reserve(bd,z).status,"HOLD")
            self.assertEqual(state(identity),snap)
        # Direct synthetic tamper of linked metadata: existing anchor covers
        # the tagged link, no unanchored association table can be changed.
        with fixture() as (identity,q,now):
            a,z=intent(now,"one"),intent(now,"two");bd=binding(identity,now,(a,z))
            self.assertEqual(reserve(bd,a).status,"SYNTHETIC_RESERVED")
            marker=host.anchor_path(identity.database);before=marker.read_bytes()
            db=sqlite3.connect(identity.database)
            try:
                db.execute("UPDATE quota_execution_links SET ledger='tampered'");db.commit()
            finally:db.close()
            self.assertEqual(reserve(bd,z).status,"HOLD")
            self.assertEqual(marker.read_bytes(),before)
            with self.assertRaises(SecurityDenied):
                with host.read_transaction(identity.database):pass

    def test_09_actual_serialized_race(self):
        with fixture() as (identity,q,now):
            a,z=intent(now,"one",project_calls=1),intent(now,"two",project_calls=1)
            bd=binding(identity,now,(a,z));gate=threading.Barrier(2);results=[]
            def worker(i):
                gate.wait(2)
                results.append(reserve(bd,i).status)
            threads=[threading.Thread(target=worker,args=(i,)) for i in (a,z)]
            for t in threads:t.start()
            for t in threads:t.join(4)
            self.assertFalse(any(t.is_alive() for t in threads))
            self.assertEqual(sorted(results),["HOLD","SYNTHETIC_RESERVED"])
            snap=state(identity);self.assertEqual((len(snap[1]),len(snap[2])),(1,1))
            print("SERIALIZED_RACE",sorted(results),"1 durable row/link")


class RestartTests(unittest.TestCase):
    def test_10_restart_guarded_two_processes(self):
        # External coordinator executes this single selector twice, phase A/B,
        # in distinct env-i bounded processes. No test creates a process.
        phase=os.environ.get("SCOPED_RESTART_PHASE")
        self.assertIn(phase,("A","B"))
        root=Path(os.environ["TMPDIR"]).parent
        profile=root/"scoped-quota-restart";oracle=root/"independent-restart-proof.json"
        if phase=="A":profile.mkdir(mode=0o700)
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,{"RSA_DATA":str(profile)}))
            stack.enter_context(patch.object(storage_paths,"_session_paths",None))
            self.assertEqual(storage_paths.workspace_data(),profile)
            def close_lock():
                with profile_guard._LOCK:os.close(profile_guard._HANDLES.pop(str(profile)))
            stack.callback(close_lock)
            path=profile/"quota.sqlite"
            def pin(p):
                s=p.lstat();return (s.st_dev,s.st_ino,s.st_uid)
            if phase=="A":
                registry=ModuleType("model_registry");registry.load=lambda:{"catalog":{}}
                stack.enter_context(patch.dict(sys.modules,{"model_registry":registry}))
                q=importlib.import_module("quotas")
                with q.connection() as db:assert db.execute("SELECT COUNT(*) FROM calls").fetchone()==(0,)
                now=int(time.time())
            else:
                record=json.loads(oracle.read_text())
                self.assertNotEqual(record["pid"],os.getpid())
                now=record["now"]
            identity=scoped.Identity(str(profile),str(path),pin(profile),pin(path))
            a,z=intent(now,"restart-one",project_calls=1),intent(now,"restart-two",project_calls=1)
            bd=binding(identity,now,(a,z))
            digest=hashlib.sha256(scoped._canonical(asdict(bd.approval)).encode("ascii")).hexdigest()
            if phase=="A":
                # Persist test-side independent approval digest BEFORE effect.
                # This is not a ledger, counter, or runtime configuration.
                with oracle.open("x") as f:json.dump({"pid":os.getpid(),"now":now,"approval_sha256":digest},f)
                with patch.object(host,"read_transaction",side_effect=SecurityDenied("synthetic readback loss")):
                    self.assertEqual(reserve(bd,a),scoped.Receipt("HOLD_UNCERTAIN"))
                self.assertEqual(len(state(identity)[1]),1)
                print("RESTART_PHASE_A_UNCERTAIN_DURABLE",state(identity)[0])
            else:
                self.assertEqual(record["approval_sha256"],digest)
                snap=state(identity);self.assertEqual(len(snap[1]),1)
                self.assertEqual(reserve(bd,a).status,"HOLD");self.assertEqual(reserve(bd,z).status,"HOLD")
                self.assertEqual(state(identity),snap)
                print("RESTART_PHASE_B_DISTINCT_PROCESS",snap[0],"NO_REPLAY_NO_CAP_REFUND")
