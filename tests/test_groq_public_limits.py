"""Public limits and actual local synthetic reservation, no provider transport."""
from contextlib import contextmanager, ExitStack
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import external_providers as xp
import security_state as host
import profile_guard
import storage_paths

# Independent literal oracle; not derived from product table.
FIELDS=("rpm","rpd","tpm","tpd")
EXPECTED={
    "openai/gpt-oss-20b":(10,100,8000,200000),
    "openai/gpt-oss-120b":(10,100,8000,200000),
    "qwen/qwen3.8-27b":(10,100,8000,200000),
    "openai/gpt-oss-safeguard-20b":(3,100,2000,200000),
    "meta-llama/llama-prompt-guard-2-22m":(10,100,15000,500000),
    "meta-llama/llama-prompt-guard-2-86m":(10,100,15000,500000),
    "canopylabs/orpheus-arabic-saudi":(10,100,1200,3600),
    "canopylabs/orpheus-v1-english":(10,100,1200,3600),
}
TEXT=frozenset(("openai/gpt-oss-20b","openai/gpt-oss-120b","qwen/qwen3.8-27b"))
MODEL="openai/gpt-oss-20b"
P="groq"
HIGH={"rpm":30,"rpd":3000,"tpm":100000,"tpd":900000,"monthly":0,"neurons":0}
# For literal one-byte prompt: ceil(1/2.5)+64=65; output reserve 235 => 300.
PROMPT="x"
OUTPUT=235
EID="5"*32
SECOND="6"*32

def caps(model):return dict(zip(FIELDS,EXPECTED[model]))

@contextmanager
def fixture(raw=None, *, model=MODEL, forged_candidate=False, earlier=(), recent=()):
    """Only original providers.sqlite DDL/write, real timestamps and lock."""
    assert os.name=="posix" and os.geteuid()!=0
    with ExitStack() as stack:
        profile=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="nz578-"))).resolve()
        stack.enter_context(patch.dict(os.environ,{"RSA_DATA":str(profile)}))
        stack.enter_context(patch.object(storage_paths,"_session_paths",None))
        assert storage_paths.user_data_root()==profile
        def close_lock():
            with profile_guard._LOCK:os.close(profile_guard._HANDLES.pop(str(profile)))
        stack.callback(close_lock)
        # Restricted fake credential only in memory. No configure(), discovery,
        # generate(), _generate_impl(), request() or actual credential file.
        stack.enter_context(patch.dict(xp.SESSION,{P:"synthetic-in-memory-only"},clear=True))
        def forbidden(*args,**kwargs):raise AssertionError("prohibited effect")
        for method in ("request","_request_impl","generate","_generate_impl","discover","_discover_impl","configure","build_opener"):
            stack.enter_context(patch.object(xp,method,side_effect=forbidden))
        _,row=xp.classify(P,{"id":model})
        row.update(enabled=True,limits=deepcopy(HIGH if raw is None else raw))
        if forged_candidate:row["candidate"]=True
        config={"models":{model:row},"shared":{},"confirmed":True,"account":"","updated":None}
        with xp.db() as db:
            db.execute("BEGIN IMMEDIATE");xp.write(db,P,config)
            now=time.time()
            # Explicit old rows occur outside the rolling minute but within
            # 24 h; stored timestamps are real relative to the fixture clock.
            for n,tokens in enumerate(earlier):
                db.execute("INSERT INTO usage VALUES (?,?,?,?,?)",(P,model,now-120-61*n,tokens,0))
            for tokens in recent:
                db.execute("INSERT INTO usage VALUES (?,?,?,?,?)",(P,model,now-2,tokens,0))
        path=profile/"providers"/"providers.sqlite"
        assert path.is_file()
        yield path,config

def snapshot(path):
    with host.read_transaction(path) as db:
        return (db._before,
                db.execute("SELECT payload FROM config WHERE provider=?",(P,)).fetchone()[0],
                db.execute("SELECT rowid,provider,model,ts,tokens,neurons FROM usage ORDER BY rowid").fetchall(),
                db.execute("SELECT execution_id,usage_id FROM usage_execution_links ORDER BY usage_id").fetchall(),
                db.execute("SELECT * FROM telemetry").fetchall())

def unchanged(test,path,before,raw_before):
    test.assertEqual(snapshot(path),before)
    test.assertEqual((path.read_bytes(),host.anchor_path(path).read_bytes()),raw_before)

def reserve(model=MODEL,eid=EID):return xp.reserve(P,model,PROMPT,OUTPUT,execution_id=eid)

def verify_commit(test,path,before,eid=EID):
    after=snapshot(path)
    test.assertEqual(after[1],before[1]);test.assertEqual(after[4],before[4])
    test.assertEqual(after[2][:-1],before[2]);test.assertEqual(after[3][:-1],before[3])
    test.assertEqual(len(after[2]),len(before[2])+1);test.assertEqual(len(after[3]),len(before[3])+1)
    row=after[2][-1]
    test.assertEqual((row[1],row[2],row[4],row[5]),(P,MODEL,300,0))
    test.assertEqual(after[3][-1],(eid,row[0]))
    test.assertTrue(xp.reservation_matches(eid,P,MODEL,row[0]))
    test.assertNotEqual(after[0],before[0])
    print("ACTUAL_ROWS",len(before[2]),"->",len(after[2]),"LINKS",len(before[3]),"->",len(after[3]),
          "ROW_ID",row[0],"TOKENS",row[4],"ANCHOR",after[0])
    return after

class GroqPublicTests(unittest.TestCase):
    def test_01_all_eight_defaults_and_candidate_set(self):
        self.assertEqual(set(xp.GROQ_PUBLIC_LIMITS),set(EXPECTED))
        self.assertEqual(xp.GROQ_DEFAULT,TEXT)
        for model in EXPECTED:
            with self.subTest(model=model):
                mid,row=xp.classify(P,{"id":model})
                self.assertEqual(mid,model)
                self.assertEqual(row["limits"],caps(model))
                self.assertEqual(xp.model_limits(P,model,{}),caps(model))
                self.assertIs(row["candidate"],model in TEXT)
                self.assertIs(row["enabled"],False)
                self.assertIsNone(row["zero_price"])
                self.assertEqual(xp.is_text_candidate(P,model,{"candidate":True}),model in TEXT)
                print(model,EXPECTED[model],"TEXT",row["candidate"])
        with self.assertRaises(TypeError):xp.GROQ_PUBLIC_LIMITS[MODEL]=(1,1,1,1)

    def test_02_stale_high_all_eight_raw_unchanged(self):
        high={"rpm":30,"rpd":3000,"tpm":100000,"tpd":999999,"monthly":17,"neurons":2}
        before=deepcopy(high)
        for model in EXPECTED:
            self.assertEqual(xp.model_limits(P,model,high),{**caps(model),"monthly":17,"neurons":2})
            expected=caps(model)
            self.assertEqual(xp.model_limits(P,model,expected),expected)
            self.assertEqual(high,before)
        print("EIGHT_READ_CLAMPS","RAW_UNCHANGED")

    def test_03_lower_zero_missing_and_isolated_copy(self):
        for model in EXPECTED:
            low={k:max(1,n-1) for k,n in caps(model).items()}
            self.assertEqual(xp.model_limits(P,model,low),low)
            self.assertEqual(xp.model_limits(P,model,{"rpm":0,"rpd":1}),{**caps(model),"rpd":1})
            self.assertEqual(xp.model_limits(P,model,dict.fromkeys(FIELDS,0)),caps(model))
        a=xp.model_limits(P,MODEL,{})
        a["rpm"]=100000
        self.assertEqual(xp.model_limits(P,MODEL,{})["rpm"],10)

    def test_04_unknown_alias_non_groq_unchanged(self):
        raw={"rpm":30,"rpd":3000,"tpm":99999,"tpd":999999,"neurons":7}
        for mid in ("openai/gpt-oss-20b:free","openai/gpt-oss-20b-extra","unknown/text","OPENAI/GPT-OSS-20B","whisper-large-v3"):
            self.assertEqual(xp.model_limits(P,mid,raw),raw)
            _,row=xp.classify(P,{"id":mid})
            self.assertEqual(row["limits"],{})
            self.assertFalse(row["enabled"])
        for provider in ("nvidia","openrouter","cohere","cloudflare"):
            self.assertEqual(xp.model_limits(provider,MODEL,raw),raw)
        # Other providers' original classification rules unchanged.
        self.assertEqual(xp.classify("cohere",{"id":"chat","endpoints":["chat"]})[1]["limits"],{"rpm":20})
        print("UNKNOWN_AND_NON_GROQ_UNCHANGED")

    def test_05_invalid_exact_capped_fields(self):
        for field in FIELDS:
            for value in (True,False,-1,1.0,"1",None,[],{}):
                with self.subTest(field=field,value=type(value).__name__):
                    raw={field:value}
                    with self.assertRaises(ValueError):xp.model_limits(P,MODEL,raw)
                    self.assertEqual(raw,{field:value})
        with self.assertRaises(ValueError):xp.model_limits(P,MODEL,[( "rpm",1)])
        print("32_INVALID_VALUES_AND_NON_DICT_REFUSED")

    def test_06_actual_status_inventory_forecast(self):
        import capacity
        with fixture() as (path,config):
            before=snapshot(path);raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            status=xp.status(P)
            self.assertEqual(status["models"][MODEL]["limits"],{**caps(MODEL),"monthly":0,"neurons":0})
            self.assertTrue(status["configured"])  # exclusively synthetic key
            self.assertEqual(status["shared"],{})
            with patch.object(capacity.g,"status",return_value={"configured":False}),                 patch.object(capacity,"local_inventory",return_value={"models":[]}),                 patch.object(capacity.shutil,"which",return_value=None):
                rows=capacity.inventory()
            self.assertEqual(len(rows),1)
            self.assertEqual((rows[0]["provider"],rows[0]["model"]), (P,MODEL))
            self.assertEqual(rows[0]["limits"],status["models"][MODEL]["limits"])
            plan=capacity.forecast(rows,headroom=0,completed=set())
            self.assertEqual(plan["rows"][0]["max_calls_per_minute"],1)
            self.assertLessEqual(plan["rows"][0]["max_calls_budget"],100)
            unchanged(self,path,before,raw)
            print("STATUS_INVENTORY",rows[0]["limits"],"FORECAST",plan["planned"],
                  "RAW_CONFIG_AND_DB_UNCHANGED")

    def test_07_actual_rpm_rpd_equality_and_denial(self):
        with fixture(earlier=[300]*90,recent=[300]*9) as (path,config):
            before=snapshot(path)
            s=xp.status(P)["models"][MODEL]
            self.assertEqual((s["usage"]["rpm"],s["usage"]["rpd"]),(9,99))
            r=reserve();self.assertEqual(r["_reservation_id"],100)
            after=verify_commit(self,path,before)
            s=xp.status(P)["models"][MODEL]
            self.assertEqual((s["usage"]["rpm"],s["usage"]["rpd"]),(10,100))
            raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            with self.assertRaisesRegex(RuntimeError,"Limită locală (rpm|rpd)"):reserve(eid=SECOND)
            unchanged(self,path,after,raw)
            print("ACTUAL_RPM_RPD",9,99,"->",10,100,"NEXT_HOLD")

    def test_08_actual_rpd_independent_of_minute(self):
        with fixture(earlier=[300]*99) as (path,config):
            before=snapshot(path)
            s=xp.status(P)["models"][MODEL]["usage"]
            self.assertEqual((s["rpm"],s["rpd"]),(0,99))
            reserve();after=verify_commit(self,path,before)
            raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            with self.assertRaisesRegex(RuntimeError,"Limită locală rpd"):reserve(eid=SECOND)
            unchanged(self,path,after,raw)
            print("RPD",99,"->",100,"RPM",1,"NEXT_HOLD")

    def test_09_actual_tpm_equality(self):
        with fixture(recent=[7700]) as (path,config):
            before=snapshot(path);reserve();after=verify_commit(self,path,before)
            self.assertEqual(xp.status(P)["models"][MODEL]["usage"]["tpm"],8000)
            raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            with self.assertRaisesRegex(RuntimeError,"Limită locală tpm"):reserve(eid=SECOND)
            unchanged(self,path,after,raw)
            print("TPM",7700,"+",300,"=",8000,"NEXT_HOLD")

    def test_10_actual_tpd_equality(self):
        with fixture(earlier=[7988]*25) as (path,config):
            before=snapshot(path);reserve();after=verify_commit(self,path,before)
            self.assertEqual(xp.status(P)["models"][MODEL]["usage"]["tpd"],200000)
            raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            with self.assertRaisesRegex(RuntimeError,"Limită locală tpd"):reserve(eid=SECOND)
            unchanged(self,path,after,raw)
            print("TPD",25*7988,"+",300,"=",200000,"NEXT_HOLD")

    def test_11_actual_tighter_user_limit(self):
        low={"rpm":2,"rpd":8,"tpm":600,"tpd":2400}
        with fixture(low,recent=[300]) as (path,config):
            before=snapshot(path)
            self.assertEqual(xp.status(P)["models"][MODEL]["limits"],low)
            reserve();after=verify_commit(self,path,before)
            raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            with self.assertRaisesRegex(RuntimeError,"Limită locală (rpm|tpm)"):reserve(eid=SECOND)
            unchanged(self,path,after,raw)
            print("TIGHTER_RPM",2,"TPM",600,"NEXT_HOLD")

    def test_12_actual_malformed_persisted_cap(self):
        with fixture({**HIGH,"rpd":True}) as (path,config):
            before=snapshot(path);raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            with self.assertRaises(ValueError):xp.status(P)
            with self.assertRaises(ValueError):reserve()
            unchanged(self,path,before,raw)
            print("MALFORMED_PERSISTED_CAP","NO_USAGE_NO_LINK")

    def test_13_specialized_existing_enabled_never_admitted(self):
        mid="openai/gpt-oss-safeguard-20b"
        with fixture(model=mid,forged_candidate=True) as (path,config):
            before=snapshot(path);raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            self.assertFalse(xp.status(P)["models"][mid]["candidate"])
            with self.assertRaisesRegex(ValueError,"Model neautorizat"):reserve(mid)
            unchanged(self,path,before,raw)
            print("SPECIALIZED_DENIED_EVEN_WITH_LEGACY_ENABLED")

    def test_14_unspecified_does_not_mint_finite_budget(self):
        with fixture(dict.fromkeys(FIELDS,0)) as (path,config):
            before=snapshot(path);raw=(path.read_bytes(),host.anchor_path(path).read_bytes())
            self.assertEqual(xp.status(P)["models"][MODEL]["limits"],caps(MODEL))
            with self.assertRaisesRegex(ValueError,"Buget finit"):reserve()
            unchanged(self,path,before,raw)
            print("ZERO_DISPLAY_CEILING","NO_FINITE_USER_BUDGET_NO_RESERVE")
