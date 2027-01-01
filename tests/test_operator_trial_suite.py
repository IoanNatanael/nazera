"""One real fixed command and strict failure boundaries; no live app."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.operator_rehearsal import operator_trial_suite as trial

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'tools/operator_rehearsal/operator_trial_suite.py'


class Tests(unittest.TestCase):
    def execute(self,script=SCRIPT,cwd=None,extra=(),env=None):
        return subprocess.run([sys.executable,'-I','-S','-B',str(script),*extra],
                              cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)

    def test_actual_one_command_external_cwd_minimal_env(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name)
            # Dummy ambient values are not real credentials, never forwarded.
            env={'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','NAZERA_SESSION_POLICY':'restricted',
                 'HOME':str(path/'hostile-home'),'PYTHONPATH':str(path/'hostile-modules'),
                 'FIXTURE_PRIVATE_ENV':'fixture-sentinel-not-for-child'}
            p=self.execute(cwd=path,env=env)
            self.assertEqual(p.returncode,0)
            self.assertEqual(p.stderr,b'')
            out=p.stdout.decode('utf-8')
            self.assertEqual(out.splitlines()[-1],trial.FINAL)
            self.assertIn('Rezultat: 6/6',out)
            for i,step in enumerate(trial.STEPS,1):
                self.assertIn(f'[{i}/6] {step.label}: PASS (',out)
            self.assertNotIn('fixture-sentinel-not-for-child',out)
            self.assertFalse((path/'hostile-home').exists())
            self.assertEqual(set(trial._environment(path)),{
                'LANG','LC_ALL','TZ','NAZERA_SESSION_POLICY','HOME',
                'XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','TMPDIR'})

    def test_tampered_fixed_child_preflight_no_workflow_runs(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)/'tools/operator_rehearsal'
            folder.mkdir(parents=True)
            shutil.copyfile(SCRIPT,folder/SCRIPT.name)
            for step in trial.STEPS:
                shutil.copyfile(SCRIPT.parent/step.file,folder/step.file)
            with (folder/trial.STEPS[-1].file).open('ab') as stream:
                stream.write(b'\n# fixture tamper\n')
            p=self.execute(folder/SCRIPT.name,cwd=Path(name))
            self.assertEqual(p.returncode,3)
            out=p.stdout.decode()
            self.assertEqual(out.splitlines()[-1],trial.HOLD)
            self.assertIn('Rezultat: 0/6',out)
            self.assertNotIn(': PASS (',out)

    def test_refuse_arbitrary_arguments_and_ambient_live_policy(self):
        p=self.execute(extra=('--walkthrough',))
        self.assertEqual(p.returncode,3)
        self.assertNotIn(b': PASS (',p.stdout)
        for env in ({'RSA_DATA':'fixture-do-not-read'},
                    {'NAZERA_SESSION_POLICY':'unrestricted'}):
            p=self.execute(env=env)
            self.assertEqual(p.returncode,3)
            self.assertNotIn(b': PASS (',p.stdout)

    def test_terminal_marker_not_substring_duplicate_or_fake_pass(self):
        s=trial.STEPS[0]
        good=('\n'.join((*s.observations,s.terminal))+'\n').encode()
        trial._validate(s,0,good,b'')
        for code,out,err in (
            (1,good,b''),(0,good,b'warning'),(0,(s.terminal+'\n').encode(),b''),
            (0,good+b'other\n',b''),(0,good+b'\n',b''),
            (0,(s.terminal+'\n').encode()+good,b''),
            (0,b'PASS_OTHER\n'+good,b''),(0,b'HOLD_OTHER\n'+good,b''),
            (0,good.replace(s.terminal.encode(),b'prefix '+s.terminal.encode()),b''),
            (0,b'\xff'+good,b''),(0,b'x'*(trial.MAX_OUTPUT+1),b'')):
            with self.subTest(code=code,out_length=len(out),err=bool(err)):
                with self.assertRaises(trial.TrialHold):
                    trial._validate(s,code,out,err)

    def test_timeout_and_output_cap_kill_child_group(self):
        # Test-only harmless bootstrap replacement. Production launcher
        # retains the fixed script path/argv and its deny-effect fence.
        with patch.object(trial,'STEP_TIMEOUT',0.15),              patch.object(trial,'_BOOTSTRAP','import time; time.sleep(10)'):
            with self.assertRaisesRegex(trial.TrialHold,'TIMEOUT'):
                trial._capture(trial.STEPS[0])
        with patch.object(trial,'MAX_OUTPUT',4096),              patch.object(trial,'_BOOTSTRAP','import sys; sys.stdout.write("x"*1000000); sys.stdout.flush()'):
            with self.assertRaisesRegex(trial.TrialHold,'OUTPUT_LIMIT'):
                trial._capture(trial.STEPS[0])

    def test_failure_stops_next_steps_and_never_relays_child_text(self):
        first=trial.STEPS[0]
        good=('\n'.join((*first.observations,first.terminal))+'\n').encode()
        secret=b'fixture-output-not-for-user'
        with patch.object(trial,'_capture',side_effect=[
                (0,good,b'',0.01),(3,secret,secret,0.01)]) as launch:
            with patch.object(sys,'stdout',io.StringIO()) as output:
                self.assertEqual(trial.main([]),3)
                text=output.getvalue()
        self.assertEqual(launch.call_count,2)
        self.assertIn('Rezultat: 1/6',text)
        self.assertNotIn(secret.decode(),text)
        self.assertNotIn('[3/6]',text)
        self.assertNotIn(trial.FINAL,text)

    def test_unknown_step_refused_before_process(self):
        forged=trial.Step('different','other.py','0'*64,(),'',(),'')
        with patch.object(subprocess,'Popen') as popen:
            with self.assertRaisesRegex(trial.TrialHold,'UNKNOWN_STEP'):
                trial._capture(forged)
            popen.assert_not_called()


if __name__=='__main__':
    unittest.main()
