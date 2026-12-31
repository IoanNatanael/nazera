"""Exercise the actual portable operator command, not mocked rehearsal stages."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT/'tools'/'operator_rehearsal'/'factual_memory_rehearsal.py'
EXPECTED = [
    'REHEARSAL_OFFLINE_SYNTHETIC',
    'PIN_UTF16_STORED_RETRY_UNCHANGED',
    'AUTOMATIC_CANDIDATE_STORED_PENDING',
    'REOPEN_DAY3_EXACT: mașină roșie cu jante aurii',
    'CONTEXT_V2_ACCEPTED_1_PENDING_1_READONLY',
    'PROJECT_ISOLATION_OK',
    'APPROVAL_REQUIRED_THEN_ACCEPTED_AND_RETIRED_NO_REPEAT',
    'CORRECTION_REV2_EXACT: mașină albastră cu jante argintii',
    'DELETE_REV3_NO_REPLAY_NO_LITERAL',
    'STOP_AND_OFF_HOLD',
    'TEMP_FIXTURE_REMOVED',
    'PASS_OFFLINE_ONLY_NO_OPERATIONAL_AUTHORITY',
]


class RehearsalTests(unittest.TestCase):
    def test_command_is_deterministic_portable_and_cleans_fixture(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            temp = root/'temporary'
            cwd = root/'other-working-directory'
            temp.mkdir()
            cwd.mkdir()
            env = dict(os.environ, TMPDIR=str(temp), TEMP=str(temp), TMP=str(temp),
                       PYTHONDONTWRITEBYTECODE='1')
            # Repeat with no persistent profile or reusable database. First
            # invocation is the normal command; second proves absolute script
            # location portability and no implicit dependence on current cwd.
            commands = ((ROOT, Path('tools/operator_rehearsal/factual_memory_rehearsal.py')),
                        (cwd, SCRIPT))
            for working_dir, script in commands:
                run = subprocess.run([sys.executable, '-B', str(script)], cwd=working_dir,
                                     env=env, capture_output=True, timeout=30)
                self.assertEqual(run.returncode, 0, run.stderr.decode('utf-8','replace'))
                self.assertEqual(run.stdout.decode('utf-8').splitlines(), EXPECTED)
                self.assertEqual(run.stderr, b'')
                self.assertEqual(list(temp.iterdir()), [])
                self.assertEqual(list(cwd.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
