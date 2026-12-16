"""No provider calls. Windows fake child/descendant, portable argv tests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from nexus_antigravity_native import headless_argv, run_windows, MAX_STREAM


def verify_fixture(root):
    # Synthetic pilot oracle outside the agent's claims: exact file set and bytes.
    return sorted(p.name for p in root.iterdir()) == ['sample.py'] and (root/'sample.py').read_bytes() == b'good'


class ArgsTests(unittest.TestCase):
    def test_independent_fixture_oracle(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'sample.py').write_bytes(b'bad')
            self.assertFalse(verify_fixture(root))
            # Even a successful fake child's printed claim is not an edit.
            r=subprocess.run([sys.executable,'-I','-S','-c',"print('SUCCESS')"],cwd=root,capture_output=True,check=True)
            self.assertEqual(r.stdout.strip(),b'SUCCESS')
            self.assertFalse(verify_fixture(root))
            subprocess.run([sys.executable,'-I','-S','-c',"from pathlib import Path; Path('sample.py').write_bytes(b'good')"],cwd=root,check=True)
            self.assertTrue(verify_fixture(root))
            (root/'unexpected.py').touch()
            self.assertFalse(verify_fixture(root))

    def test_explicit_fixed_protocol(self):
        exe = Path.cwd()/'agy.exe'
        args = headless_argv(exe, 'fixture --dangerously-skip-permissions', 'fixture-model', 'medium', 30)
        self.assertEqual(args[-1], '--print=fixture --dangerously-skip-permissions')
        self.assertEqual(headless_argv(exe,'--continue','fixture-model','low',1)[-1],'--print=--continue')
        self.assertNotIn('--dangerously-skip-permissions',args)
        self.assertNotIn('--continue',args)
        self.assertEqual(json.loads(args[args.index('--settings')+1]),dict(agentMode='accept-edits',
                         enableTerminalSandbox=True,toolPermission='proceed-in-sandbox',useG1Credits=False,modelProvider=''))
        self.assertIn('--sandbox',args)
        self.assertEqual(args[args.index('--output-format')+1],'stream-json')

    def test_invalid_args(self):
        exe=Path.cwd()/'agy.exe'
        for model,effort,seconds,prompt in [('x','max',30,'p'),('--x','low',30,'p'),('x','low',0,'p'),
                                             ('x','low',True,'p'),('x','low',30,'a\0b'),('x','low',30,'x'*25000)]:
            with self.assertRaises(ValueError):
                headless_argv(exe,prompt,model,effort,seconds)
        with self.assertRaises(ValueError):
            headless_argv(Path('agy.exe'),'p','x','low',30)

    @unittest.skipIf(os.name=='nt','non-Windows assertion only')
    def test_non_windows_never_launches(self):
        r=run_windows([sys.executable],workspace=Path.cwd(),env={},deadline=time.time()+10,cancel=threading.Event())
        self.assertFalse(r.started)
        self.assertEqual(r.reason,'AGY_NATIVE_WINDOWS_REQUIRED')


@unittest.skipUnless(os.name=='nt','requires real Windows Job Object')
class WindowsTests(unittest.TestCase):
    def run_child(self, root, code, cancel=None, seconds=15):
        return run_windows([sys.executable,'-I','-S','-c',code],workspace=root,
                           env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','TEMP','TMP','PATH')},
                           deadline=time.time()+seconds,cancel=cancel or threading.Event())

    def test_fake_child_edit_and_capture(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'sample.py').write_bytes(b'bad')
            r=self.run_child(root,"from pathlib import Path; Path('sample.py').write_bytes(b'good'); print('fixture',flush=True)")
            self.assertTrue(r.started and r.tree_stopped)
            self.assertEqual((r.exit_code,r.reason),(0,'AGY_NATIVE_EXIT_OBSERVED'))
            self.assertEqual(r.stdout.strip(),b'fixture')
            self.assertTrue(verify_fixture(root))

    def test_pre_cancel_never_runs(self):
        with tempfile.TemporaryDirectory() as d:
            stop=threading.Event(); stop.set()
            r=self.run_child(Path(d),"raise AssertionError('not run')",stop)
            self.assertFalse(r.started); self.assertEqual(r.reason,'STOP_OR_PAUSE')

    def test_stop_pause_and_deadline_kill_descendant(self):
        for mode in ('STOP','PAUSE','deadline'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d:
                root=Path(d); stop=threading.Event()
                child="import time; from pathlib import Path; Path('grandchild').write_text('started'); time.sleep(8); Path('late').write_text('escaped')"
                parent="import sys,subprocess,time; subprocess.Popen([sys.executable,'-I','-S','-c',"+repr(child)+"]); print('partial',flush=True); time.sleep(30)"
                def cancel_after_marker():
                    until=time.monotonic()+10
                    while time.monotonic()<until and not (root/'grandchild').exists(): time.sleep(.025)
                    stop.set()
                thread=None
                if mode!='deadline':
                    thread=threading.Thread(target=cancel_after_marker); thread.start()
                r=self.run_child(root,parent,stop,seconds=4 if mode=='deadline' else 15)
                if thread: thread.join(12)
                self.assertTrue((root/'grandchild').exists(), 'descendant never started')
                self.assertTrue(r.started and r.tree_stopped)
                self.assertIn(b'partial',r.stdout)
                self.assertEqual(r.reason,'AGY_TIMEOUT' if mode=='deadline' else 'STOP_OR_PAUSE')
                self.assertFalse((root/'late').exists())

    def test_bounded_stream(self):
        with tempfile.TemporaryDirectory() as d:
            r=self.run_child(Path(d),f'import sys; sys.stdout.buffer.write(b"x"*{MAX_STREAM+8192}); sys.stdout.flush()')
            self.assertTrue(r.started and r.tree_stopped)
            self.assertEqual(r.reason,'AGY_STREAM_LIMIT')
            self.assertLessEqual(len(r.stdout),MAX_STREAM)


if __name__=='__main__': unittest.main()
