import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import managed_process as mp

@unittest.skipUnless(os.name=='nt','Windows Job Object runtime')
class JobTests(unittest.TestCase):
    def test_descendants_are_reaped(self):
        with tempfile.TemporaryDirectory() as d:
            env={k:os.environ[k] for k in ('SystemRoot','PATH','WINDIR') if k in os.environ}
            command=[sys.executable,'-I','-S','-c',
                     "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);print('READY',flush=True);time.sleep(60)"]
            p,job=mp.start_windows(command,cwd=d,env=env)
            try:
                self.assertEqual(p.stdout.readline().strip(),b'READY')
                self.assertGreaterEqual(job.active(),2)
                job.terminate()
                self.assertEqual(job.active(),0)
                p.wait(timeout=5)
            finally:
                job.close()
                if p.poll() is None:p.kill();p.wait(timeout=5)
                p.stdout.close()
