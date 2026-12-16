"""M159 focused offline tests; explicit Windows/WSL fixture is a separate gate."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PureWindowsPath
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from aml import provider_budget as budget
from nexus_ledger_bridge import WindowsLedger, native_operation, digest, require_native_ledger

MODEL = "gemini-3.5-flash-lite"
ARGS = dict(model=MODEL, tokens=8193, remaining=10, reserve=0, cap=1)


def request(op, **args):
    return dict(version=1, nonce=os.urandom(16).hex(), op=op, args=args)


def op(db, operation, **args):
    return native_operation(db, request(operation, **args))["value"]


def seed(root):
    db = root/"aml-data"/"provider_probe_budget.sqlite3"
    result = budget.ProbeBudget(db).authorize(confirmed_free_project=True, remaining=10, reserve=0, limit=1)
    if result["status"] != "BUDGET_AUTHORIZED":
        raise RuntimeError("fixture budget unavailable")
    return db.resolve()


def binding(db):
    helper = Path(__file__).with_name("nexus_ledger_bridge.py").resolve()
    python = Path(sys.executable).resolve()
    return dict(db=str(db), python=str(python), helper=str(helper),
                python_sha256=digest(python), helper_sha256=digest(helper),
                budget_sha256=digest(helper.parent/"aml"/"provider_budget.py"))


class LedgerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # Deterministic local limits, never modify tracked/user configuration.
        policy = self.root/"limits.json"
        policy.write_text(json.dumps(dict(daily_attempts={p:30 for p in ("groq","openrouter","cohere","cloudflare","nvidia")},
            gemini={name:dict(rpd=20,rpm=5,tpm=250000) for name in budget.PROBE_NAMES.values()})))
        p = patch.object(budget, "LIMITS_PATH", policy)
        p.start()
        self.addCleanup(p.stop)
        self.db = seed(self.root)

    def test_existing_operations_and_concurrent_native_reservations(self):
        self.assertEqual(op(self.db,"snapshot")["ledger"],"NO_ATTEMPT_TABLE")
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: op(self.db,"reserve",job="M-159",**ARGS),range(2)))
        self.assertCountEqual(outcomes,["ATTEMPT_RESERVED","AGENT_LIMIT"])
        self.assertEqual(budget.agent_call(budget.ProbeBudget(self.db),"M-159",MODEL,8193,10,0,1),"AGENT_LIMIT")
        self.assertEqual(op(self.db,"observe",model=MODEL,seconds=60),"RECORDED")
        self.assertGreater(op(self.db,"cooldown",model=MODEL),time.time())
        self.assertEqual(op(self.db,"reserve",job="M-160",**ARGS),"QUOTA_COOLDOWN")
        self.assertEqual(op(self.db,"daily",model=MODEL),"RECORDED")
        row=next(r for r in op(self.db,"snapshot")["models"] if r["model"]==MODEL)
        self.assertEqual((row["used"],row["state"]),(1,"DAILY_LIMIT_OBSERVED"))
        self.assertEqual(budget.ProbeBudget(self.db).status()["used"],0)
        self.assertEqual(list(self.root.rglob("*.sqlite3")),[self.db])
        client=self.client()
        client._exchange=lambda req: native_operation(self.db,req)
        self.assertEqual(client.call("snapshot")["models"],op(self.db,"snapshot")["models"])
        self.assertGreater(client.call("cooldown",model=MODEL),time.time())

    def test_invalid_operation_and_missing_db(self):
        for req in (request("sql",sql="SELECT 1"),request("reserve",job="M-159",**dict(ARGS,cap=41)),
                    request("reserve",job="../path",**ARGS),request("daily",model=MODEL,path=str(self.db)),
                    dict(request("snapshot"),version=True)):
            with self.assertRaises((ValueError,TypeError)):
                native_operation(self.db,req)
        missing=self.root/"missing.sqlite3"
        with self.assertRaises(ValueError):
            op(missing,"reserve",job="M-159",**ARGS)
        self.assertFalse(missing.exists())

    def test_mounted_ledger_never_opened_directly(self):
        # Simulate the WSL mount table for a real disposable file.
        mount=str(self.root).replace(" ",r"\040")
        info=f"1 0 0:1 / / rw - ext4 /dev/root rw\n2 1 0:2 / {mount} rw - 9p C: rw\n"
        with patch("nexus_ledger_bridge.is_wsl",return_value=True), \
             patch("nexus_ledger_bridge.Path.read_text",return_value=info), \
             patch("aml.provider_budget.sqlite3.connect") as connect:
            for fn in (lambda: require_native_ledger(self.db),lambda: budget.usage(self.db,time.time()),
                       lambda: budget.gemini_quota_snapshot(self.db,time.time()),
                       lambda: budget.cooldown_until(self.db,MODEL),
                       lambda: budget.agent_call(budget.ProbeBudget(self.db),"M-159",MODEL,8193,10,0,1),
                       lambda: budget.mark_daily_limit(budget.ProbeBudget(self.db),MODEL),
                       lambda: budget.observe_cooldown(budget.ProbeBudget(self.db),MODEL,60)):
                with self.assertRaises(OSError):
                    fn()
            self.assertEqual(budget.ProbeBudget(self.db).status()["status"],"BUDGET_UNAVAILABLE")
            connect.assert_not_called()

    def client(self):
        client=WindowsLedger.__new__(WindowsLedger)
        client.cancel=threading.Event()
        client.deadline=time.time()+15
        return client

    def test_binding_path_and_hash_validation(self):
        import shutil
        from nexus_ledger_bridge import __file__ as source
        root=self.root/"trusted"
        (root/"aml").mkdir(parents=True)
        helper=root/"nexus_ledger_bridge.py"
        shutil.copyfile(source,helper)
        shutil.copyfile(budget.__file__,root/"aml"/"provider_budget.py")
        exe=root/"python.exe"
        exe.write_bytes(b"synthetic interpreter")
        db_win=r"C:\fixture\aml-data\provider_probe_budget.sqlite3"
        py_win=r"C:\trusted\python.exe"
        helper_win=r"C:\trusted\nexus_ledger_bridge.py"
        b=dict(db=db_win,python=py_win,helper=helper_win,python_sha256=digest(exe),
               helper_sha256=digest(helper),budget_sha256=digest(root/"aml"/"provider_budget.py"))
        paths={py_win:str(exe),helper_win:str(helper)}
        def translate(flag,path):
            return paths[str(path)] if flag=="-u" else db_win
        with patch("nexus_ledger_bridge._translate",side_effect=translate):
            c=WindowsLedger(b,self.db,threading.Event(),time.time()+10)
            self.assertEqual(c.budget,self.db)
            with self.assertRaises(ValueError):
                WindowsLedger(dict(b,db=r"D:\other\aml-data\provider_probe_budget.sqlite3"),
                              self.db,threading.Event(),time.time()+10)
            with self.assertRaises(ValueError):
                WindowsLedger(b,self.db,threading.Event(),time.time()+10,(root,))
            helper.write_bytes(b"changed")
            with self.assertRaises(OSError):
                c._verify()

    def test_reply_identity_and_ambiguous_reservation(self):
        client=self.client()
        def valid(req):
            return dict(version=1,nonce=req["nonce"],op=req["op"],value="ATTEMPT_RESERVED")
        client._exchange=Mock(side_effect=valid)
        self.assertEqual(client.call("reserve",job="M-159",**ARGS),"ATTEMPT_RESERVED")
        for bad in (None,{},{"version":1,"nonce":"wrong","op":"reserve","value":"ATTEMPT_RESERVED"}):
            client._exchange=Mock(return_value=bad)
            with self.assertRaises(OSError):
                client.call("reserve",job="M-159",**ARGS)
            client._exchange.assert_called_once()
        def lost(req):
            native_operation(self.db,req)  # actual committed reservation, response lost
            raise OSError("lost response after commit")
        client._exchange=Mock(side_effect=lost)
        with self.assertRaises(OSError):
            client.call("reserve",job="M-159",**ARGS)
        client._exchange.assert_called_once()
        self.assertEqual(op(self.db,"reserve",job="M-159",**ARGS),"AGENT_LIMIT")
        client.cancel.set()
        with self.assertRaises(OSError):
            client.call("reserve",job="M-159",**ARGS)
        client._exchange.assert_called_once()

    def test_bounded_transport_timeout_and_bad_json(self):
        client=self.client()
        client.binding={"helper":r"C:\trusted\nexus_ledger_bridge.py"}
        client.python=Path(sys.executable)
        client.db=PureWindowsPath(r"C:\fixture\aml-data\provider_probe_budget.sqlite3")
        client._verify=Mock()
        original=subprocess.Popen
        launched=[]
        def launch(argv,**kwargs):
            proc=original([sys.executable,"-c",script],**kwargs)
            launched.append(proc)
            return proc
        for script,window in (("import sys; sys.stdin.read(); print('invalid json')",5),
                              ('import sys; sys.stdin.read(); print(\'{"value":1,"value":2}\')',5),
                              ("import time; time.sleep(20)",.4)):
            client.deadline=time.time()+window
            started=time.monotonic()
            with patch("nexus_ledger_bridge.subprocess.Popen",side_effect=launch):
                with self.assertRaises(OSError):
                    client.call("reserve",job="M-159",**ARGS)
            self.assertLess(time.monotonic()-started,4)
            self.assertIsNotNone(launched[-1].poll())
        self.assertEqual(len(launched),3)

    def test_ambiguous_reservation_never_sends_or_falls_back(self):
        from nexus_opencode_gemini_relay import gemini_relay
        from nexus_opencode_project import RelayFailure
        bridge=Mock()
        bridge.call.side_effect=OSError("ambiguous")
        send=gemini_relay(budget=None,ledger=bridge,mission_key="M-159",model=MODEL,
                          remaining=10,reserve=0,cap=1,free_ready=lambda:True,
                          data_allowed=lambda _:True,credential=lambda:"fixture-key",
                          cancel=threading.Event())
        with patch("nexus_opencode_gemini_relay.urllib.request.build_opener") as network, \
             patch("nexus_opencode_gemini_relay.agent_call") as local:
            with self.assertRaisesRegex(RelayFailure,"QUOTA_UNAVAILABLE"):
                send(dict(model=MODEL,stream=True,messages=[]),time.time()+5)
            network.assert_not_called()
            local.assert_not_called()
            bridge.call.assert_called_once()


# Native Windows -> WSL host -> native Windows. No production config/DB writes.
def windows_wsl(nexus_dir,distro):
    if os.name!="nt" or not nexus_dir.startswith("/"):
        raise RuntimeError("Run from native Windows with trusted WSL nexus directory")
    import shutil
    wsl=shutil.which("wsl.exe")
    if not wsl:
        raise RuntimeError("WSL unavailable")
    with tempfile.TemporaryDirectory(prefix="m159-ledger-") as tmp:
        db=seed(Path(tmp))
        bind=binding(db)
        cap=budget.limits()["gemini"][budget.PROBE_NAMES[MODEL]]
        if cap["rpd"]<2 or cap["rpm"]<2 or cap["tpm"]<16386:
            raise RuntimeError("Configured local caps insufficient for fixture; do not change production limits")
        def native_client(_):
            req=request("reserve",job="M-159-WIN",**ARGS)
            result=subprocess.run([sys.executable,"-I","-B",bind["helper"],"--native",str(db)],
                                  input=json.dumps(req),text=True,capture_output=True,timeout=12,check=True)
            response=json.loads(result.stdout)
            assert response["nonce"]==req["nonce"] and response["op"]=="reserve"
            return response["value"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes=list(pool.map(native_client,range(2)))
        assert sorted(outcomes)==["AGENT_LIMIT","ATTEMPT_RESERVED"],outcomes
        code="""import json,sys,threading,time
sys.path.insert(0,sys.argv[1])
from pathlib import Path
from nexus_ledger_bridge import WindowsLedger,_translate,require_native_ledger
b=json.loads(sys.argv[2]); path=Path(_translate('-u',b['db']))
try:
    require_native_ledger(path)
except OSError:
    pass
else:
    raise RuntimeError('direct WSL ledger access not fenced')
c=WindowsLedger(b,path,threading.Event(),time.time()+90)
a=dict(model='gemini-3.5-flash-lite',tokens=8193,remaining=10,reserve=0,cap=1)
assert c.call('reserve',job='M-159-WIN',**a)=='AGENT_LIMIT'
assert c.call('reserve',job='M-159-WSL',**a)=='ATTEMPT_RESERVED'
assert c.call('observe',model=a['model'],seconds=60)=='RECORDED'
assert c.call('cooldown',model=a['model'])>time.time()
assert c.call('daily',model=a['model'])=='RECORDED'
row=next(r for r in c.call('snapshot')['models'] if r['model']==a['model'])
assert (row['used'],row['state'])==(2,'DAILY_LIMIT_OBSERVED')
print('WSL_BRIDGE_PASS',flush=True)
"""
        result=subprocess.run([wsl,"--distribution",distro,"--exec","/usr/bin/python3","-I","-B","-c",code,nexus_dir,json.dumps(bind,ensure_ascii=True)],
                              stdin=subprocess.DEVNULL,text=True,capture_output=True,timeout=120,check=True)
        assert result.stdout.strip()=="WSL_BRIDGE_PASS",result.stdout
        row=next(r for r in op(db,"snapshot")["models"] if r["model"]==MODEL)
        assert (row["used"],row["state"])==(2,"DAILY_LIMIT_OBSERVED")
        assert op(db,"cooldown",model=MODEL)>time.time()
        assert budget.ProbeBudget(db).status()["used"]==0
        from contextlib import closing
        with closing(sqlite3.connect(str(db))) as conn:
            assert conn.execute("PRAGMA integrity_check").fetchone()==("ok",)
        print("PASS: native Windows concurrency 1 RESERVED / 1 AGENT_LIMIT; WSL duplicate denied; WSL fresh reservation; Windows readback 2; cooldown/daily shared; original manual batch retained; integrity ok",flush=True)


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--windows-wsl":
        windows_wsl(sys.argv[2],sys.argv[3])
    else:
        unittest.main()
