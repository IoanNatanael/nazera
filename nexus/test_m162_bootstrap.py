"""M162 Q4 startup/shutdown regressions; no inference or production state."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace

from qualification.nx_project_worker import write_config

HERE = Path(__file__).resolve().parent
JOB = {"mission_id": "invalid/id", "attempt_id": "M162-fixture", "deadline": 0}


class ConfigTests(unittest.TestCase):
    def test_version_created_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)/".config"/"opencode"
            # Actual subprocess stands in for CLI --version's filesystem effect.
            version = subprocess.check_output([sys.executable, "-B", "-c",
                "from pathlib import Path; import sys; p=Path(sys.argv[1]); "
                "p.mkdir(parents=True); (p/'opencode.json').write_text('{}'); print('fixture')",
                str(home)], timeout=5, text=True).strip()
            self.assertEqual(version, "fixture")
            cfg = {"providers": {"nx": {"name": "fixture"}}}
            write_config(home, cfg)
            self.assertEqual(json.loads((home/"opencode.json").read_text()), cfg)
            write_config(home, cfg)
            self.assertEqual(list(home.iterdir()), [home/"opencode.json"])

    @unittest.skipUnless(os.name == "posix", "POSIX ephemeral config")
    def test_reject_links_and_wrong_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root/"outside"
            outside.mkdir()
            sentinel = outside/"sentinel"
            sentinel.write_text("unchanged")
            parent = root/".config"
            parent.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(RuntimeError):
                write_config(parent/"opencode", {})
            self.assertFalse((outside/"opencode").exists())
            parent.unlink()
            parent.mkdir()
            home = parent/"opencode"
            home.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(RuntimeError):
                write_config(home, {})
            home.unlink()
            home.write_text("not a directory")
            with self.assertRaises(OSError):
                write_config(home, {})
            home.unlink()
            home.mkdir()
            target = home/"opencode.json"
            target.symlink_to(sentinel)
            with self.assertRaises(RuntimeError):
                write_config(home, {})
            target.unlink()
            target.mkdir()
            with self.assertRaises(RuntimeError):
                write_config(home, {})
            self.assertEqual(sentinel.read_text(), "unchanged")


@unittest.skipUnless(os.name == "posix", "POSIX/WSL host entrypoint")
class HostPipeTests(unittest.TestCase):
    def run_child(self, args, config, *, eof_marker=None, extra=b""):
        # Real Python process; keep stdin open until clean exit unless testing EOF.
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = subprocess.Popen([sys.executable, "-B", *args, "--host", str(config)],
                                    cwd=HERE, stdin=subprocess.PIPE, stdout=out, stderr=err)
            try:
                proc.stdin.write(json.dumps(JOB).encode()+b"\n"+extra)
                proc.stdin.flush()
                if eof_marker is not None:
                    end = time.monotonic()+5
                    while not eof_marker.exists() and proc.poll() is None and time.monotonic()<end:
                        time.sleep(.02)
                    self.assertTrue(eof_marker.exists(), "synthetic execution did not start")
                    proc.stdin.close()
                rc = proc.wait(timeout=8)
                if eof_marker is None:
                    self.assertFalse(proc.stdin.closed)
                out.seek(0)
                err.seek(0)
                stdout, stderr = out.read(65537), err.read(65537)
                self.assertEqual(rc, 0, "host did not exit cleanly")
                self.assertNotIn(b"Fatal Python error", stderr)
                self.assertNotIn(b"_enter_buffered_busy", stderr)
                self.assertLessEqual(len(stdout), 65536)
                return json.loads(stdout)
            finally:
                if not proc.stdin.closed:
                    proc.stdin.close()
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=3)

    def test_invalid_attempt_with_open_stdin(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)/"must-not-be-read.json"
            result = self.run_child([str(HERE/"nexus_opencode_host.py")], config)
            self.assertEqual((result["status"],result["effect"],result["reason_code"],result["fallback_safe"]),
                             ("BLOCKED","NONE","INVALID_ATTEMPT",False))
            self.assertFalse(config.exists())

    def test_eof_cancels_active_synthetic_execution(self):
        code = """import nexus_opencode_host as h
from pathlib import Path
def execute(job, config, cancel):
    Path(config).touch()
    return h.blocked('FIXTURE_EOF',status='CANCELLED') if cancel.wait(3) else h.blocked('FIXTURE_TIMEOUT')
h.execute_host=execute
h.main()
"""
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp)/"started"
            result = self.run_child(["-c",code], marker, eof_marker=marker)
            self.assertEqual((result["status"],result["reason_code"],result["fallback_safe"]),
                             ("CANCELLED","FIXTURE_EOF",False))

    def test_open_pipe_and_extra_bytes(self):
        code = """import nexus_opencode_host as h
def execute(job, config, cancel):
    return h.blocked('FIXTURE_CANCEL',status='CANCELLED') if cancel.wait(.4) else h.blocked('FIXTURE_OPEN')
h.execute_host=execute
h.main()
"""
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)/"unused"
            result = self.run_child(["-c",code], config)
            self.assertEqual(result["reason_code"],"FIXTURE_OPEN")
            result = self.run_child(["-c",code], config, extra=b"x")
            self.assertEqual((result["status"],result["reason_code"]),("CANCELLED","FIXTURE_CANCEL"))


def real_startup(cli, version):
    """Operator-only offline probe using the exact worker startup prefix."""
    from nexus_opencode_project import _command
    if os.name != "posix" or not Path("/usr/bin/bwrap").is_file():
        raise RuntimeError("actual POSIX Bubblewrap required")
    cli = Path(cli).resolve(strict=True)
    if not cli.is_file() or not os.access(cli, os.X_OK):
        raise RuntimeError("trusted installed CLI required")
    with tempfile.TemporaryDirectory(prefix="m162-startup-") as tmp:
        root = Path(tmp)
        repo, output = root/"project", root/"output"
        repo.mkdir(); output.mkdir()
        branch = "candidate/m162-offline"
        env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
        def git(*args):
            return subprocess.check_output(["git", "-c", "core.hooksPath="+os.devnull, *args],
                                           cwd=repo, env=env, stderr=subprocess.DEVNULL, timeout=10).decode().strip()
        git("init","-b",branch)
        (repo/"sample.py").write_text("value = 1\n")
        git("add","sample.py"); git("commit","-m","offline fixture")
        base = git("rev-parse","HEAD")
        source = (HERE/"qualification"/"nx_project_worker.py").read_text()
        fence = "    threading.Thread(target=server.serve_forever, daemon=True).start()"
        if source.count(fence) != 1:
            raise RuntimeError("worker startup boundary changed")
        probe = root/"startup.py"
        # Same exact prefix, stopped before relay thread, baseline or agent run.
        probe.write_text(source.split(fence)[0]+'''    server.server_close()
    assert json.loads((home / "opencode.json").read_text()) == cfg
    emit({"startup":"PASS","version":job["version"],"agent_invoked":False})

if __name__ == "__main__":
    main()
''')
        job = dict(base=base,branch=branch,version=version,model="fixture")
        argv = _command(SimpleNamespace(worktree=repo,cli=cli),output,probe)
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=out,stderr=err,
                                    env={},start_new_session=True)
            try:
                proc.communicate(json.dumps(job).encode()+b"\n",timeout=20)
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(timeout=5)
            out.seek(0)
            if proc.returncode != 0:
                raise RuntimeError(f"actual startup exit {proc.returncode}; no agent invoked")
            result = json.loads(out.read(65537))
            if result != {"startup":"PASS","version":version,"agent_invoked":False}:
                raise RuntimeError("startup proof missing")
        if git("rev-parse","HEAD") != base or git("status","--porcelain"):
            raise RuntimeError("fixture checkout unexpectedly changed")
        print(json.dumps(result),flush=True)


if __name__ == "__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--real-cli":
        real_startup(sys.argv[2],sys.argv[3])
    else:
        unittest.main()
