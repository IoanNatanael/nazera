"""Real child process lock/exit tests; no models, no personal data."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class ProfileOwnershipTests(unittest.TestCase):
    def test_second_process_cannot_recover_live_profile(self):
        with tempfile.TemporaryDirectory() as td:
            env={**os.environ,'RSA_DATA':td,'LOCALAPPDATA':td,'GEMINI_API_KEY':''}
            code=("import execution_authority as a\n"
                  "from pathlib import Path\n"
                  "import storage_paths as s\n"
                  "with a.operator_session({'calculate'},set(),1,0) as owner:\n"
                  " print(owner.owner,flush=True)\n"
                  " input()\n")
            p=subprocess.Popen([sys.executable,'-B','-X','utf8','-c',code],env=env,
                               stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                owner=p.stdout.readline().strip()
                self.assertTrue(owner.startswith('operator:'),owner)
                contender="import execution_authority as a; a.startup_recover(); print('RECOVERED')"
                blocked=subprocess.run([sys.executable,'-B','-X','utf8','-c',contender],env=env,capture_output=True,text=True,timeout=20)
                self.assertNotEqual(blocked.returncode,0)
                self.assertNotIn('RECOVERED',blocked.stdout)
                self.assertIn('Profile',blocked.stderr+blocked.stdout) if 'Profile' in blocked.stderr+blocked.stdout else self.assertIn('ocupat',blocked.stderr)
                p.stdin.write('\n');p.stdin.flush()
                stdout,stderr=p.communicate(timeout=20)
                self.assertEqual(p.returncode,0,stderr)
                reopened=subprocess.run([sys.executable,'-B','-X','utf8','-c',contender],env=env,capture_output=True,text=True,timeout=20)
                self.assertEqual(reopened.returncode,0,reopened.stderr)
                self.assertIn('RECOVERED',reopened.stdout)
            finally:
                if p.poll() is None:p.kill();p.wait()
                for stream in (p.stdin,p.stdout,p.stderr):
                    if stream:stream.close()
