"""Real bubblewrap + synthetic executable qualification; no real inference."""
import base64
from dataclasses import replace
import faulthandler
import hashlib
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from nexus_opencode_project import execute, _command
import test_m147_project_adapter as fixture

HAS_NAMESPACE = os.name == "posix" and Path("/usr/bin/bwrap").is_file()


@unittest.skipUnless(HAS_NAMESPACE, "NOT_RUN: bubblewrap unavailable")
class NamespaceTests(unittest.TestCase):
    setUp = fixture.ProjectAdapterTests.setUp
    git = fixture.ProjectAdapterTests.git

    def write_cli(self, text):
        self.cli.write_text("#!/usr/bin/python3\n" + text, encoding="utf-8")
        self.cli.chmod(0o700)
        def relay(*_):
            print("[namespace] synthetic relay received", flush=True)
            return {"status": 200, "body": base64.b64encode(b"data: [DONE]\n\n").decode("ascii")}
        return replace(self.auth, cli_sha256=hashlib.sha256(self.cli.read_bytes()).hexdigest(), relay=relay)

    def namespace_probe(self, auth):
        # Same real launcher, same namespace/mount flags; only the diagnostic
        # payload differs. A failed or unsupported probe is a FAIL, not PASS.
        out = self.root / "probe-output"
        out.mkdir()
        worker = Path(__file__).parent / "qualification" / "nx_project_worker.py"
        argv = _command(auth, out, worker)
        probe = ("import socket; from pathlib import Path; "
                 "assert socket.if_nameindex()==[(1,'lo')]; "
                 "assert not any(Path(p).exists() for p in ('/mnt/c','/home','/root','/run','/etc/passwd')); "
                 "print('namespace-probe-ok',flush=True)")
        with tempfile.TemporaryFile() as log:
            proc = subprocess.Popen(argv[:-1]+["-B", "-c", probe], stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT, env={}, start_new_session=True)
            timed_out = False
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                if proc.poll() is None:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait(timeout=5)
            tail = os.pread(log.fileno(), 4096, max(0, os.fstat(log.fileno()).st_size-4096))
            print(f"[namespace] probe exit={proc.returncode} timeout={timed_out} output={tail!r}", flush=True)
            self.assertFalse(timed_out, "NAMESPACE_PROBE_TIMEOUT: nested bubblewrap launch did not finish in 8s")
            self.assertEqual(proc.returncode, 0, "NAMESPACE_PROBE_FAILED: inspect nested namespace/mount diagnostic above")
            self.assertIn(b"namespace-probe-ok", tail)

    def diagnosed_execute(self, req, auth):
        # Capture only the synthetic namespace process's stderr, without
        # changing its command, stdin/stdout protocol or isolation settings.
        popen = subprocess.Popen
        started = time.monotonic()
        launches = []
        last_stages = {}
        last_snapshot = None
        last_print = 0.0
        finished = threading.Event()
        with tempfile.TemporaryFile() as log:
            def launch(argv, *args, **kwargs):
                is_namespace = isinstance(argv, (list, tuple)) and argv[0] == "/usr/bin/bwrap"
                if is_namespace:
                    kwargs["stderr"] = log
                proc = popen(argv, *args, **kwargs)
                if is_namespace:
                    stage = Path(argv[argv.index("/out")-1]) / "stage"
                    launches.append((proc, stage))
                    print(f"[namespace] launched pid={proc.pid}", flush=True)
                return proc
            def snapshot(force=False):
                nonlocal last_snapshot, last_print
                stages = []
                for proc, stage in launches:
                    try:
                        value = stage.read_text(encoding="utf-8")
                    except OSError:
                        value = last_stages.get(proc.pid, "not-observed")
                    last_stages[proc.pid] = value[:80]
                    stages.append((proc.pid, proc.returncode, value[:80]))
                now = time.monotonic()
                if not force and stages == last_snapshot and now-last_print < 10:
                    return
                last_snapshot, last_print = stages, now
                tail = os.pread(log.fileno(), 4096, max(0, os.fstat(log.fileno()).st_size-4096))
                print(f"[namespace] elapsed={time.monotonic()-started:.1f}s launches={stages} stderr={tail!r}", flush=True)
            def monitor():
                while not finished.wait(.25):
                    snapshot()
            thread = threading.Thread(target=monitor, daemon=True)
            thread.start()
            faulthandler.dump_traceback_later(15, repeat=True)
            try:
                with patch("nexus_opencode_project.subprocess.Popen", side_effect=launch):
                    result = execute(req, auth, self.cancel)
                print(f"[namespace] result={result.status}/{result.effect}/{result.reason_code}", flush=True)
            finally:
                faulthandler.cancel_dump_traceback_later()
                finished.set()
                thread.join(timeout=2)
                snapshot(force=True)
            self.assertEqual(len(launches), 1, "actual namespace launcher not observed")
            self.assertIsNotNone(launches[0][0].returncode, "namespace launcher not reaped")
            return result

    def test_actual_namespace_fake_cli(self):
        outside = self.root / "host-only.txt"
        outside.write_text("synthetic host marker", encoding="utf-8")
        script = (
            "import json,os,sys,socket,subprocess,urllib.request\n"
            "from pathlib import Path\n"
            "if '--version' in sys.argv:\n Path('/tmp/.config/opencode').mkdir(parents=True,exist_ok=True); Path('/out/stage').write_text('version'); print('fixture'); sys.exit(0)\n"
            "Path('/out/stage').write_text('cli-started')\n"
            "assert not Path(" + repr(str(outside)) + ").exists()\n"
            "assert 'M147_HOST_SECRET' not in os.environ\n"
            "assert socket.if_nameindex()==[(1,'lo')]\n"
            "assert (Path('/project')/'other.py').read_text()=='other = 2\\n'\n"
            "cfg=json.loads(Path('/tmp/.config/opencode/opencode.json').read_text())\n"
            "provider=cfg['providers']['nx']; model=next(iter(provider['models']))\n"
            "req=urllib.request.Request(provider['settings']['baseURL']+'/chat/completions',"
            "json.dumps({'model':model,'stream':True,'messages':[]}).encode(),"
            "{'Content-Type':'application/json'})\n"
            "Path('/out/stage').write_text('before-relay')\n"
            "with urllib.request.urlopen(req,timeout=5) as r: assert b'[DONE]' in r.read()\n"
            "Path('/out/stage').write_text('after-relay')\n"
            "Path('nexus/code.py').write_text('value = 9\\n')\n"
            "subprocess.run(['/usr/bin/python3','-B','-c','import ast; ast.parse(open(\"nexus/code.py\").read())'],check=True)\n"
            "Path('/out/stage').write_text('after-edit')\n"
            "subprocess.run(['git','add','nexus/code.py'],check=True)\n"
            "subprocess.run(['git','commit','-m','namespace fixture'],check=True)\n"
            "Path('/out/stage').write_text('after-git')\n"
        )
        auth = self.write_cli(script)
        self.namespace_probe(auth)
        with patch.dict(os.environ, {"M147_HOST_SECRET": "fixture-marker"}):
            result = self.diagnosed_execute(self.req, auth)
        self.assertEqual((result.status, result.effect), ("SUCCESS", "CONFIRMED"), result.reason_code)
        self.assertEqual(result.evidence["changed_files"], 1)
        self.assertEqual(self.git("ls-remote", "--heads", str(self.remote)),
                         result.commit + "\trefs/heads/" + self.branch)

    def test_cancel_namespace_child(self):
        from nexus_opencode_attempt import Attempt
        script = (
            "import sys,time,subprocess\n"
            "from pathlib import Path\n"
            "if '--version' in sys.argv:\n Path('/tmp/.config/opencode').mkdir(parents=True,exist_ok=True); Path('/out/stage').write_text('version'); print('fixture'); sys.exit(0)\n"
            "subprocess.Popen(['/usr/bin/python3','-c',"
            "'import time; from pathlib import Path; time.sleep(5); Path(\"child-survived\").touch()'])\n"
            "Path('child-started').touch()\n"
            "Path('/out/stage').write_text('child-started')\n"
            "print('fixture-child-started',flush=True)\n"
            "time.sleep(30)\n"
        )
        auth = self.write_cli(script)
        self.namespace_probe(auth)
        # Use the actual host journal sink for the synthetic cancellation
        # evidence; this is not a full run_task/restart qualification.
        journal = Attempt(self.root, self.req.mission_id, self.req.attempt_id)
        self.assertTrue(journal.claim({"fixture": "namespace-cancellation"}))
        seen_evidence = threading.Event()
        def sink(event):
            self.assertTrue(journal.record(event, lambda _: True))
            if event.get("kind") == "cli_output" and "fixture-child-started" in event.get("output", ""):
                seen_evidence.set()
        auth = replace(auth, evidence_sink=sink)
        req = replace(self.req, delivery="LOCAL")
        observed = threading.Event()
        def stop():
            end = time.monotonic()+8
            while time.monotonic() < end:
                if (self.repo / "child-started").exists() and seen_evidence.is_set():
                    observed.set()
                    self.cancel.set()
                    return
                time.sleep(.05)
            self.cancel.set()
        watcher = threading.Thread(target=stop)
        watcher.start()
        try:
            result = self.diagnosed_execute(req, auth)
        finally:
            watcher.join(timeout=9)
        self.assertTrue(observed.is_set(), "fake CLI child/evidence never observed before STOP")
        self.assertEqual((result.status, result.effect, result.fallback_safe),
                         ("CANCELLED", "UNKNOWN", False), result.reason_code)
        self.assertTrue(result.evidence["workspace_retained"])
        self.assertEqual(result.evidence["attempt_id"], req.attempt_id)
        time.sleep(5.2)
        self.assertFalse((self.repo / "child-survived").exists())
        events = (journal.path / "events.jsonl").read_bytes()
        self.assertIn(b"fixture-child-started", events)
        self.assertEqual(journal.evidence()["events_sha256"], hashlib.sha256(events).hexdigest())
        self.assertEqual(self.git("ls-remote", "--heads", str(self.remote)),
                         self.base + "\trefs/heads/" + self.branch)


if __name__ == "__main__":
    unittest.main()
