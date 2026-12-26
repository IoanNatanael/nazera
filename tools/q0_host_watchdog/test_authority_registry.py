"""Scoped NZ365 qualification: real isolated SQLite, synthetic verifier only.

Never imports or re-runs NZ361 tests, never invokes watch() or host backend.
"""
from contextlib import closing
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from watchdog import Plan, Fence, StopLatch, Hold, ProtectedAuthority, digest
from authority_registry import (Registry, IndependentVerifier, StorageAnchor,
    VerifiedReadiness, SCHEMA, Projection, MAX_ROWS)

S = 1_000_000_000
CH = "a"*32
CH2 = "b"*32


def h(s):
    return hashlib.sha256(s.encode("ascii")).hexdigest()


def identity(path):
    s=path.lstat()
    return s.st_dev,s.st_ino,s.st_uid


def plan():
    return Plan("880abdee-d1ba-4318-8edb-118c4b8c5c37","1"*32,"2"*32,
        h("approval"),h("source"),h("epoch"),h("controller"),h("observer"),
        h("backend"),h("watchdog"),101,2001,10*S,55*S,70*S,2*S,S)


class Clock:
    def __init__(self):
        self.now=11*S
    def __call__(self):
        return self.now


class SyntheticVerifier(IndependentVerifier):
    """Test-side oracle owns known approved plans, independently pinned anchor,
    and synthetic process observations. Not usable as a physical verifier."""
    def __init__(self,anchor,clock,approved):
        self.anchor=anchor
        self.clock=clock
        self.approved={digest(p):p for p in approved}
        self.requests=[]
        self.storage_calls=0
        self.bad_storage_at=set()
        self.transform=lambda proof:proof
        self.on_verify=lambda phase:None

    def protected_storage(self):
        self.storage_calls+=1
        if self.storage_calls in self.bad_storage_at:
            raise Hold("synthetic_storage_loss")
        return self.anchor

    def verify_readiness(self,p,challenge,phase,fence_pin):
        self.requests.append((digest(p),challenge,phase,fence_pin))
        if self.approved.get(digest(p))!=p:
            raise Hold("not_independently_approved")
        # Independent fixture identity (never p.controller_pid as sole proof).
        if (p.controller_pid,p.controller_creation_id,p.watchdog_identity_sha256)!=(101,2001,h("watchdog")):
            raise Hold("synthetic_process_mismatch")
        self.on_verify(phase)
        now=self.clock()
        return self.transform(VerifiedReadiness(phase,digest(p),digest(self.anchor),
            challenge,fence_pin,h("watchdog"),202,3002,101,2001,
            (now if phase=="BOOTSTRAP" else now-S//10),now+S//2,h("observation:"+phase+":"+challenge)))


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="nz365-")
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.db=self.root/"authority.sqlite"
        self.p=plan()
        self.clock=Clock()
        # Explicit test-only provisioning. Registry contains NO init path.
        with closing(sqlite3.connect(self.db)) as c:
            for sql in SCHEMA: c.execute(sql)
            c.execute("INSERT INTO header VALUES (?,?,?,?)",(h("registry"),h("config"),h("epoch"),h("authority")))
            c.commit()
        self.a=StorageAnchor(str(self.root),identity(self.root),identity(self.db),
             h("registry"),h("config"),h("epoch"),h("authority"))
        self.v=SyntheticVerifier(self.a,self.clock,[self.p])
        self.reg=Registry(self.v,clock=self.clock)

    def fresh(self,plans=None,verifier=None):
        v=verifier or SyntheticVerifier(self.a,self.clock,plans or [self.p])
        return Registry(v,clock=self.clock)

    def rows(self):
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=ro",uri=True)) as c:
            return (c.execute("SELECT * FROM spent ORDER BY run_id").fetchall(),
                    c.execute("SELECT * FROM stopped ORDER BY run_id").fetchall())

    def claim(self,read=True):
        f=self.reg.claim(self.p,CH)
        if read:
            self.assertEqual(self.reg.read_fence(self.p,CH),f)
        return f

    def latch(self,f,reason="STOP"):
        return StopLatch(digest(self.p),digest(f),self.p.vm_guid,self.p.run_id,reason,self.clock())

    def assertEmpty(self):
        self.assertEqual(self.rows(),([],[]))

    def test_exact_port_claim_independent_connection_and_projection(self):
        self.assertIsInstance(self.reg,ProtectedAuthority)
        f=self.claim()
        r,s=self.rows()
        self.assertEqual((len(r),len(s)),(1,0))
        self.assertEqual(r[0][:6],(self.p.run_id,self.p.fence_id,CH,self.p.vm_guid,
                    self.p.approval_sha256,digest(self.p)))
        self.assertEqual(f.registry_record_sha256,hashlib.sha256(r[0][6].encode("ascii")).hexdigest())
        self.assertEqual(f.registry_record_sha256,r[0][7])
        out=self.reg.preboot_projection(self.p)
        self.assertEqual(type(out),Projection)
        self.assertEqual((out.status,out.plan_pin,out.fence_pin),
                ("CONSISTENT_PREBOOT_EVIDENCE_ONLY",digest(self.p),digest(f)))
        self.assertFalse(out.operational_authority); self.assertFalse(out.native_qualified)
        self.assertEqual(len(self.v.requests),2)
        claim,boot=self.v.requests
        self.assertEqual(claim,(digest(self.p),CH,"CLAIM",None))
        self.assertEqual((boot[0],boot[2],boot[3]),(digest(self.p),"BOOTSTRAP",digest(f)))
        self.assertNotEqual(boot[1],CH)
        self.assertEqual(self.rows(),(r,s))
        with self.assertRaises(Hold): self.reg.preboot_projection(self.p)

    def test_default_and_untyped_verifier_refuse_before_io(self):
        for v in (None,True,object()):
            with self.assertRaisesRegex(Hold,"independent_verifier_required"):
                Registry(v,clock=self.clock).claim(self.p,CH)
        self.assertEmpty()

    def test_unapproved_exact_plan_source_drift(self):
        with self.assertRaisesRegex(Hold,"not_independently_approved"):
            self.reg.claim(replace(self.p,source_sha256=h("changed")),CH)
        self.assertEqual(len(self.v.requests),1)
        self.assertEmpty()

    def test_independent_controller_observation_not_caller_pid(self):
        p=replace(self.p,controller_pid=777)
        v=SyntheticVerifier(self.a,self.clock,[p])
        with self.assertRaisesRegex(Hold,"synthetic_process_mismatch"):
            self.fresh(verifier=v).claim(p,CH)
        self.assertEmpty()

    def test_missing_and_self_asserted_readiness(self):
        for invalid in (None,True,{"verified":True}):
            v=SyntheticVerifier(self.a,self.clock,[self.p])
            v.transform=lambda _,x=invalid:x
            with self.assertRaisesRegex(Hold,"readiness_binding"):
                self.fresh(verifier=v).claim(self.p,CH)
        self.assertEmpty()

    def test_mismatch_challenge_anchor_process_identity_and_phase(self):
        for change in ({"challenge":CH2},{"anchor_pin":h("wrong")},
                       {"controller_creation_id":2002},{"watchdog_pid":101},
                       {"watchdog_identity":h("fake")},{"watchdog_creation_id":True},
                       {"phase":"BOOTSTRAP"},{"plan_pin":h("wrong")},{"evidence_pin":"0"*64}):
            v=SyntheticVerifier(self.a,self.clock,[self.p])
            v.transform=lambda e,change=change:replace(e,**change)
            with self.subTest(change=change), self.assertRaisesRegex(Hold,"readiness_binding"):
                self.fresh(verifier=v).claim(self.p,CH)
        self.assertEmpty()

    def test_stale_expired_future_and_oversized_validity(self):
        for change in ({"observed_ns":9*S},{"expires_ns":self.clock.now},
                       {"observed_ns":self.clock.now+1},{"expires_ns":self.clock.now+3*S}):
            v=SyntheticVerifier(self.a,self.clock,[self.p])
            v.transform=lambda e,change=change:replace(e,**change)
            with self.subTest(change=change),self.assertRaisesRegex(Hold,"readiness_expired"):
                self.fresh(verifier=v).claim(self.p,CH)
        self.assertEmpty()

    def test_epoch_and_independence_binding(self):
        p=replace(self.p,host_epoch_sha256=h("other"))
        with self.assertRaisesRegex(Hold,"authority_binding"):
            self.fresh([p]).claim(p,CH)
        self.v.anchor=replace(self.a,authority_pin=self.p.watchdog_identity_sha256)
        with self.assertRaisesRegex(Hold,"authority_binding"):
            self.reg.claim(self.p,CH)
        self.assertEmpty()

    def test_missing_registry_never_created(self):
        self.db.unlink()
        with self.assertRaises(Hold):self.reg.claim(self.p,CH)
        self.assertFalse(self.db.exists())
        self.assertEqual(list(self.root.iterdir()),[])

    def test_stable_inode_and_noncanonical_root_refuse(self):
        self.v.anchor=replace(self.a,db_id=(self.a.db_id[0],self.a.db_id[1]+1,self.a.db_id[2]))
        with self.assertRaisesRegex(Hold,"storage_identity"):self.reg.claim(self.p,CH)
        v=SyntheticVerifier(replace(self.a,root=self.a.root+"/."),self.clock,[self.p])
        with self.assertRaisesRegex(Hold,"unsupported_root"):self.fresh(verifier=v).claim(self.p,CH)
        self.assertEmpty()

    def test_existing_journal_refused_not_recovered(self):
        side=Path(str(self.db)+"-journal")
        side.write_bytes(b"synthetic abandoned journal marker")
        with self.assertRaisesRegex(Hold,"journal_unresolved"):self.reg.claim(self.p,CH)
        self.assertEqual(side.read_bytes(),b"synthetic abandoned journal marker")
        side.unlink()
        self.assertEmpty()

    def test_header_config_drift_rejected(self):
        v=SyntheticVerifier(replace(self.a,config_pin=h("wrong")),self.clock,[self.p])
        with self.assertRaisesRegex(Hold,"registry_header"):self.fresh(verifier=v).claim(self.p,CH)
        self.assertEmpty()

    def test_spent_survives_fresh_registry_and_receipt_not_reissued(self):
        f=self.claim()
        before=self.rows()
        other=self.fresh()
        with self.assertRaisesRegex(Hold,"already_spent_or_unresolved"):other.claim(self.p,CH2)
        with self.assertRaisesRegex(Hold,"not_claim_winner"):other.read_fence(self.p,CH)
        with self.assertRaisesRegex(Hold,"not_claim_winner"):other.preboot_projection(self.p)
        with self.assertRaisesRegex(Hold,"claim_already_attempted"):self.reg.claim(self.p,CH2)
        self.assertEqual(self.rows(),before)
        self.assertIsInstance(f,Fence)

    def test_new_run_same_guid_new_approval_still_unresolved(self):
        self.claim()
        q=replace(self.p,run_id="3"*32,fence_id="4"*32,approval_sha256=h("new approval"))
        with self.assertRaisesRegex(Hold,"already_spent_or_unresolved"):
            self.fresh([q]).claim(q,CH2)
        self.assertEqual(len(self.rows()[0]),1)

    def test_cross_alias_run_fence_challenge_no_reuse(self):
        self.claim()
        base=replace(self.p,vm_guid="880abdee-d1ba-4318-8edb-118c4b8c5c38",
                     run_id="3"*32,fence_id="4"*32,approval_sha256=h("new approval"))
        for q,ch in ((replace(base,run_id=self.p.fence_id),CH2),
                     (replace(base,fence_id=CH),CH2),(base,CH),
                     (base,self.p.run_id),(replace(base,approval_sha256=self.p.approval_sha256),CH2)):
            with self.subTest(q=q,ch=ch),self.assertRaisesRegex(Hold,"already_spent_or_unresolved"):
                self.fresh([q]).claim(q,ch)
        self.assertEqual(len(self.rows()[0]),1)

    def test_malformed_challenge_and_plan_refuse_before_verifier(self):
        for ch in ("0"*32,"A"*32,self.p.run_id,True):
            with self.assertRaisesRegex(Hold,"challenge"):self.reg.claim(self.p,ch)
        with self.assertRaisesRegex(Hold,"plan_identity"):
            self.reg.claim(replace(self.p,vm_guid="x"),CH)
        self.assertEqual(self.v.storage_calls,0)
        self.assertEmpty()

    def test_distinct_approved_guid_still_blocked_by_prior_unresolved(self):
        self.claim()
        q=replace(self.p,vm_guid="880abdee-d1ba-4318-8edb-118c4b8c5c38",
                     run_id="3"*32,fence_id="4"*32,approval_sha256=h("other approval"))
        other=self.fresh([q])
        with self.assertRaisesRegex(Hold,"unresolved_prior_run"):other.claim(q,CH2)
        self.assertEqual(len(self.rows()[0]),1)

    def test_actual_sqlite_writer_contention_no_partial_record(self):
        with closing(sqlite3.connect(self.db,timeout=.05,isolation_level=None)) as c:
            c.execute("BEGIN IMMEDIATE")
            with self.assertRaises(Hold):self.reg.claim(self.p,CH)
            self.assertEqual(c.execute("SELECT count(*) FROM spent").fetchone(),(0,))
            c.execute("ROLLBACK")
        self.assertEmpty()
        with self.assertRaisesRegex(Hold,"claim_already_attempted"):self.reg.claim(self.p,CH)

    def test_concurrent_fresh_claimants_one_winner(self):
        barrier=threading.Barrier(2)
        results=[]
        def attempt(ch):
            v=SyntheticVerifier(self.a,self.clock,[self.p])
            v.on_verify=lambda _:barrier.wait(timeout=2)
            try:results.append(self.fresh(verifier=v).claim(self.p,ch))
            except Hold as exc:results.append(exc)
        threads=[threading.Thread(target=attempt,args=(ch,)) for ch in (CH,CH2)]
        for t in threads:t.start()
        for t in threads:t.join(3)
        self.assertFalse(any(t.is_alive() for t in threads))
        self.assertEqual(sum(type(x) is Fence for x in results),1)
        self.assertEqual(sum(isinstance(x,Hold) for x in results),1)
        self.assertEqual(len(self.rows()[0]),1)

    def test_failure_after_insert_before_commit_rolls_back_both(self):
        self.v.bad_storage_at={3}  # pre-COMMIT recheck, after INSERT
        with self.assertRaisesRegex(Hold,"synthetic_storage_loss"):self.reg.claim(self.p,CH)
        self.assertEqual(self.v.storage_calls,3)
        self.assertEmpty()
        self.assertFalse(Path(str(self.db)+"-journal").exists())
        with self.assertRaisesRegex(Hold,"claim_already_attempted"):self.reg.claim(self.p,CH2)

    def test_failure_after_commit_remains_spent_across_restart(self):
        self.v.bad_storage_at={4}  # after COMMIT/close, before receipt
        with self.assertRaisesRegex(Hold,"synthetic_storage_loss"):self.reg.claim(self.p,CH)
        self.assertEqual(len(self.rows()[0]),1)
        with self.assertRaisesRegex(Hold,"not_claim_winner"):self.reg.read_fence(self.p,CH)
        with self.assertRaisesRegex(Hold,"already_spent_or_unresolved"):self.fresh().claim(self.p,CH2)

    def test_expiry_during_precommit_no_receipt_or_row(self):
        original=self.v.protected_storage
        def advancing():
            a=original()
            if self.v.storage_calls==3:self.clock.now+=S
            return a
        self.v.protected_storage=advancing
        with self.assertRaisesRegex(Hold,"readiness_expired"):self.reg.claim(self.p,CH)
        self.assertEmpty()

    def test_readback_expiry_preserves_spent(self):
        self.claim(read=False)
        self.clock.now+=S
        with self.assertRaisesRegex(Hold,"fence_readback_expired"):self.reg.read_fence(self.p,CH)
        self.assertEqual(len(self.rows()[0]),1)
        with self.assertRaisesRegex(Hold,"not_claim_winner"):self.reg.preboot_projection(self.p)

    def test_corrupted_record_digest_refuses_fence_and_new_claim(self):
        self.claim(read=False)
        with closing(sqlite3.connect(self.db)) as c:
            c.execute("DROP TRIGGER spent_update")
            c.execute("UPDATE spent SET record_pin=?",(h("tampered"),))
            c.execute(next(s for s in SCHEMA if s.startswith("CREATE TRIGGER spent_update ")))
            c.commit()
        with self.assertRaisesRegex(Hold,"record_digest"):self.reg.read_fence(self.p,CH)
        with self.assertRaisesRegex(Hold,"record_digest"):self.fresh().claim(self.p,CH2)
        self.assertEqual(len(self.rows()[0]),1)

    def test_stop_append_sticky_exact_fence_and_fresh_connection(self):
        f=self.claim(); latch=self.latch(f)
        self.reg.latch_stop(latch)
        self.assertEqual(self.reg.read_stop(self.p),latch)
        self.assertEqual(self.fresh().read_stop(self.p),latch)
        before=self.rows()
        with self.assertRaisesRegex(Hold,"stop_already_latched"):
            self.reg.latch_stop(replace(latch,reason="DEADLINE"))
        with self.assertRaisesRegex(Hold,"not_preboot_ready"):self.reg.preboot_projection(self.p)
        self.assertEqual(self.rows(),before)

    def test_stop_wrong_guid_digest_and_missing_stop(self):
        f=self.claim(); latch=self.latch(f)
        for delta in ({"vm_guid":"880abdee-d1ba-4318-8edb-118c4b8c5c38"},
                      {"fence_sha256":h("other")},{"run_id":"3"*32},
                      {"plan_sha256":h("other")},{"latched_ns":True},{"reason":"CLEAR"}):
            with self.subTest(delta=delta),self.assertRaisesRegex(Hold,"stop_binding"):
                self.reg.latch_stop(replace(latch,**delta))
        with self.assertRaisesRegex(Hold,"stop_missing_or_mismatch"):self.reg.read_stop(self.p)
        self.assertEqual(self.rows()[1],[])

    def test_append_only_sql_triggers_no_update_or_delete(self):
        f=self.claim();self.reg.latch_stop(self.latch(f))
        before=self.rows()
        with closing(sqlite3.connect(self.db)) as c:
            for statement in ("DELETE FROM spent","DELETE FROM stopped",
                              "UPDATE spent SET payload='x'","UPDATE stopped SET payload='x'",
                              "DELETE FROM header","UPDATE header SET config_pin='x'"):
                with self.assertRaises(sqlite3.IntegrityError):c.execute(statement)
            c.rollback()
        self.assertEqual(self.rows(),before)

    def test_bootstrap_wrong_watchdog_creation_and_no_retry(self):
        self.claim()
        self.v.transform=lambda e:replace(e,watchdog_creation_id=3003)
        with self.assertRaisesRegex(Hold,"bootstrap_rebound"):self.reg.preboot_projection(self.p)
        self.v.transform=lambda e:e
        with self.assertRaisesRegex(Hold,"projection_attempted"):self.reg.preboot_projection(self.p)
        self.assertEqual(len(self.rows()[0]),1)

    def test_bootstrap_requires_independent_post_consume_proof(self):
        self.claim()
        self.v.transform=lambda _:None
        with self.assertRaisesRegex(Hold,"readiness_binding"):self.reg.preboot_projection(self.p)
        self.assertEqual(len(self.v.requests),2)
        self.assertEqual(len(self.rows()[0]),1)

    def test_stop_during_bootstrap_denies_projection(self):
        f=self.claim()
        self.v.on_verify=lambda phase:self.reg.latch_stop(self.latch(f)) if phase=="BOOTSTRAP" else None
        with self.assertRaisesRegex(Hold,"not_preboot_ready"):self.reg.preboot_projection(self.p)
        self.assertEqual(self.fresh().read_stop(self.p),self.latch(f))

    def test_no_projection_before_independent_readback(self):
        self.claim(read=False)
        with self.assertRaisesRegex(Hold,"not_claim_winner"):self.reg.preboot_projection(self.p)
        self.assertEqual(len(self.v.requests),1)

    def test_bootstrap_wrong_fence_refused(self):
        self.claim()
        self.v.transform=lambda e:replace(e,fence_pin=h("wrong"))
        with self.assertRaisesRegex(Hold,"readiness_binding"):
            self.reg.preboot_projection(self.p)
        self.assertEqual(len(self.rows()[0]),1)

    def test_bootstrap_preconsume_observation_refused(self):
        self.claim()
        self.v.transform=lambda e:replace(e,observed_ns=self.clock.now-1)
        with self.assertRaisesRegex(Hold,"bootstrap_rebound"):
            self.reg.preboot_projection(self.p)
        self.assertEqual(len(self.rows()[0]),1)

    def test_stop_commit_readback_failure_preserves_sticky_record(self):
        f=self.claim(); latch=self.latch(f)
        self.v.bad_storage_at={self.v.storage_calls+3}
        with self.assertRaisesRegex(Hold,"synthetic_storage_loss"):
            self.reg.latch_stop(latch)
        self.assertEqual(self.fresh().read_stop(self.p),latch)
        self.assertEqual(len(self.rows()[1]),1)
        with self.assertRaisesRegex(Hold,"stop_already_latched"):
            self.reg.latch_stop(replace(latch,reason="DEADLINE"))

    def test_valid_but_different_readback_record_refuses_original_winner(self):
        self.claim(read=False)
        # Controlled corruption with a correctly recomputed digest. The
        # retained winner still expects the original independently observed
        # record, not merely a self-consistent new record hash.
        import json
        with closing(sqlite3.connect(self.db)) as c:
            raw=c.execute("SELECT payload FROM spent").fetchone()[0]
            record=json.loads(raw)
            record["proof"]["evidence_pin"]=h("different_observation")
            raw=json.dumps(record,sort_keys=True,separators=(",",":"),ensure_ascii=True)
            c.execute("DROP TRIGGER spent_update")
            c.execute("UPDATE spent SET payload=?,record_pin=?",(raw,h(raw)))
            c.execute(next(s for s in SCHEMA if s.startswith("CREATE TRIGGER spent_update ")))
            c.commit()
        with self.assertRaisesRegex(Hold,"fence_readback_mismatch"):
            self.reg.read_fence(self.p,CH)
        self.assertEqual(len(self.rows()[0]),1)
        with self.assertRaisesRegex(Hold,"not_claim_winner"):
            self.reg.preboot_projection(self.p)

    def test_schema_drift_refused_no_repair(self):
        with closing(sqlite3.connect(self.db)) as c:
            c.execute("CREATE TABLE unrelated(x)")
            c.commit()
        with self.assertRaisesRegex(Hold,"registry_schema"):self.reg.claim(self.p,CH)
        with closing(sqlite3.connect(self.db)) as c:
            self.assertEqual(c.execute("SELECT name FROM sqlite_master WHERE name='unrelated'").fetchone(),("unrelated",))
        self.assertEmpty()


if __name__=="__main__":
    unittest.main()
