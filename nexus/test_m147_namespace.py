"""Real bubblewrap + synthetic executable qualification; no real inference."""
import base64
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import threading
import time
import unittest
from unittest.mock import patch

from nexus_opencode_project import execute
import test_m147_project_adapter as fixture

HAS_NAMESPACE = os.name == "posix" and Path("/usr/bin/bwrap").is_file()


@unittest.skipUnless(HAS_NAMESPACE, "NOT_RUN: bubblewrap unavailable")
class NamespaceTests(unittest.TestCase):
    setUp = fixture.ProjectAdapterTests.setUp
    git = fixture.ProjectAdapterTests.git

    def write_cli(self, text):
        self.cli.write_text("#!/usr/bin/python3\n" + text, encoding="utf-8")
        self.cli.chmod(0o700)
        return replace(self.auth, cli_sha256=hashlib.sha256(self.cli.read_bytes()).hexdigest(),
                       relay=lambda *_: {"status": 200, "body": base64.b64encode(
                           b"data: [DONE]\n\n").decode("ascii")})

    def test_actual_namespace_fake_cli(self):
        outside = self.root / "host-only.txt"
        outside.write_text("synthetic host marker", encoding="utf-8")
        script = (
            "import json,os,sys,socket,subprocess,urllib.request\n"
            "from pathlib import Path\n"
            "if '--version' in sys.argv:\n print('fixture'); sys.exit(0)\n"
            "assert not Path(" + repr(str(outside)) + ").exists()\n"
            "assert 'M147_HOST_SECRET' not in os.environ\n"
            "assert socket.if_nameindex()==[(1,'lo')]\n"
            "assert (Path('/project')/'other.py').read_text()=='other = 2\\n'\n"
            "cfg=json.loads(Path('/tmp/.config/opencode/opencode.json').read_text())\n"
            "provider=cfg['providers']['nx']; model=next(iter(provider['models']))\n"
            "req=urllib.request.Request(provider['settings']['baseURL']+'/chat/completions',"
            "json.dumps({'model':model,'stream':True,'messages':[]}).encode(),"
            "{'Content-Type':'application/json'})\n"
            "with urllib.request.urlopen(req,timeout=5) as r: assert b'[DONE]' in r.read()\n"
            "Path('nexus/code.py').write_text('value = 9\\n')\n"
            "subprocess.run(['/usr/bin/python3','-B','-c','import ast; ast.parse(open(\"nexus/code.py\").read())'],check=True)\n"
            "subprocess.run(['git','add','nexus/code.py'],check=True)\n"
            "subprocess.run(['git','commit','-m','namespace fixture'],check=True)\n"
        )
        auth = self.write_cli(script)
        with patch.dict(os.environ, {"M147_HOST_SECRET": "fixture-marker"}):
            result = execute(self.req, auth, self.cancel)
        self.assertEqual((result.status, result.effect), ("SUCCESS", "CONFIRMED"))
        self.assertEqual(result.evidence["changed_files"], 1)
        self.assertEqual(self.git("ls-remote", "--heads", str(self.remote)),
                         result.commit + "\trefs/heads/" + self.branch)

    def test_cancel_namespace_child(self):
        script = (
            "import sys,time,subprocess\n"
            "from pathlib import Path\n"
            "if '--version' in sys.argv:\n print('fixture'); sys.exit(0)\n"
            "subprocess.Popen(['/usr/bin/python3','-c',"
            "'import time; from pathlib import Path; time.sleep(2); Path(\"child-survived\").touch()'])\n"
            "Path('child-started').touch()\n"
            "time.sleep(30)\n"
        )
        auth = self.write_cli(script)
        observed = threading.Event()
        def stop():
            end = time.monotonic()+8
            while time.monotonic() < end:
                if (self.repo / "child-started").exists():
                    observed.set()
                    self.cancel.set()
                    return
                time.sleep(.05)
            self.cancel.set()
        watcher = threading.Thread(target=stop)
        watcher.start()
        try:
            result = execute(self.req, auth, self.cancel)
        finally:
            watcher.join(timeout=9)
        self.assertTrue(observed.is_set(), "fake CLI child never started")
        self.assertEqual((result.status, result.effect, result.fallback_safe),
                         ("CANCELLED", "UNKNOWN", False))
        time.sleep(2.2)
        self.assertFalse((self.repo / "child-survived").exists())


if __name__ == "__main__":
    unittest.main()
