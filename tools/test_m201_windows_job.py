"""M-201 disposable native Windows Job fixture. NOT_RUN, explicit opt-in.

Future, only under separate native validation authorization and externally
isolated Windows account: python -I -S -B tools/test_m201_windows_job.py
No application tests or provider calls. Uses unchanged M130 managed_process.py.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

RUNNER_DIR = Path(__file__).resolve().parent
PROJECT_DIR = RUNNER_DIR.parent
sys.path.insert(0, str(PROJECT_DIR))
import managed_process as mp


@unittest.skipUnless(os.name == "nt", "requires native Windows Job Objects")
class DisposableWindowsJob(unittest.TestCase):
    def test_descendant_reaped_before_following_stage(self):
        # The bootstrap must receive 'G' only after membership assignment.
        with tempfile.TemporaryDirectory(prefix="m201-native-") as tmp:
            env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
            child = (
                "import os,subprocess,sys,time;"
                "p=subprocess.Popen([sys.executable,'-I','-S','-c',"
                "'import time;time.sleep(30)'],"
                "stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,"
                "stderr=subprocess.DEVNULL);"
                "print('CHILD',p.pid,flush=True)"
            )
            # No production code is executed; synthetic parent exits quickly
            # while its descendant is still alive inside the Job.
            process, job = mp.start_windows(
                [sys.executable, "-I", "-S", "-c", child], cwd=tmp, env=env)
            try:
                line = process.stdout.readline().decode("ascii").strip()
                self.assertTrue(line.startswith("CHILD "))
                process.wait(timeout=10)
                self.assertGreaterEqual(job.active(), 1)
                job.terminate()
                self.assertEqual(job.active(), 0)
                self.assertIsNotNone(process.poll())
            finally:
                try:
                    job.terminate()
                finally:
                    job.close()
                    if process.poll() is None:
                        process.kill()
                        process.wait(timeout=5)
                    process.stdout.close()

    def test_pre_gate_assignment_failure_prevents_payload(self):
        with tempfile.TemporaryDirectory(prefix="m201-native-deny-") as tmp:
            marker = Path(tmp) / "should-not-exist"
            script = "from pathlib import Path;Path(" + repr(str(marker)) + ").write_text('BAD')"
            with patch.object(mp.WindowsJob, "assign", side_effect=mp.JobFailure("synthetic assignment")):
                with self.assertRaises(mp.JobFailure):
                    mp.start_windows([sys.executable, "-I", "-S", "-c", script],
                                     cwd=tmp, env={"SystemRoot": os.environ.get("SystemRoot", "")})
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
