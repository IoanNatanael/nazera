"""Actual comprehensive command and strict end-to-end failure boundary."""
from dataclasses import replace
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.operator_rehearsal import complete_operator_trial as trial

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'tools/operator_rehearsal/complete_operator_trial.py'


def base_output():
    step=trial.STEPS[0]
    return ('\n'.join([*[f'[{i}/6] {label}: PASS (0.01 s) | probă'
                      for i,label in enumerate(trial.BASE_LABELS,1)],
                      'Rezultat: 6/6; durată totală 0.06 s.',step.terminal])+'\n').encode()


class Tests(unittest.TestCase):
    def execute(self,script=SCRIPT,cwd=None,extra=(),env=None):
        return subprocess.run([sys.executable,'-I','-S','-B',str(script),*extra],
                              cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)

    def test_actual_complete_command_external_cwd_minimal_env(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name)
            env={'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','NAZERA_SESSION_POLICY':'restricted',
                 'HOME':str(path/'ambient-home'),'TMPDIR':str(path/'ambient-temp'),
                 'PYTHONPATH':str(path/'ambient-imports'),'FIXTURE_PRIVATE_ENV':'fixture-not-forwarded'}
            p=self.execute(cwd=path,env=env)
            self.assertEqual(p.returncode,0)
            self.assertEqual(p.stderr,b'')
            out=p.stdout.decode('utf-8')
            self.assertEqual(out.splitlines()[-1],trial.FINAL)
            self.assertEqual(out.splitlines().count(trial.FINAL),1)
            for i,step in enumerate(trial.STEPS,1):self.assertIn(f'[{i}/5] {step.label}: PASS (',out)
            self.assertIn('Rezultat: 5/5 etape (prima include 6 probe)',out)
            self.assertIn('V1 rămâne limitat, producție neadmisă.',out)
            self.assertIn('fără AI/API real',out)
            for private in (str(path),'fixture-not-forwarded','proof_advisory','"messages"'):
                self.assertNotIn(private,out)
            self.assertEqual(list(path.iterdir()),[])

    def test_pins_all_before_any_child(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)/'tools/operator_rehearsal'
            folder.mkdir(parents=True)
            shutil.copyfile(SCRIPT,folder/SCRIPT.name)
            for step in trial.STEPS:shutil.copyfile(SCRIPT.parent/step.file,folder/step.file)
            with (folder/trial.STEPS[-1].file).open('ab') as stream:stream.write(b'\n# fixture tamper\n')
            p=self.execute(folder/SCRIPT.name,cwd=Path(name))
            self.assertEqual(p.returncode,3)
            out=p.stdout.decode()
            self.assertIn('Rezultat: 0/5',out)
            self.assertEqual(out.splitlines()[-1],trial.HOLD)
            self.assertNotIn(': PASS (',out)

    def test_nested_marker_and_all_six_observations_required(self):
        s=trial.STEPS[0]
        good=base_output()
        trial._validate(s,0,good,b'')
        for bad in ((s.terminal+'\n').encode(),
                    good.replace(b'[3/6]',b'[2/6]'),
                    good.replace(b'PASS (0.01 s)',b'HOLD (0.01 s)',1),
                    good.replace(b'Rezultat: 6/6',b'Rezultat: 5/6'),
                    good+b'additional\n',good+b'\n',b'PASS_OTHER\n'+good):
            with self.assertRaises(trial.TrialHold):trial._validate(s,0,bad,b'')
        for code,err in ((3,b''),(0,b'warning')):
            with self.assertRaises(trial.TrialHold):trial._validate(s,code,good,err)

    def test_budget_v2_must_report_both_v1_limits_and_two_extensions(self):
        step=trial.STEPS[-1]
        v1='  V1: tentativa pentru specialist 5 rămâne SOFT_LIMIT.'
        good=('\n'.join((*step.required,v1,v1,step.terminal))+'\n').encode()
        trial._validate(step,0,good,b'')
        with self.assertRaises(trial.TrialHold):
            trial._validate(step,0,good.replace((v1+'\n').encode(),b'',1),b'')
        with self.assertRaises(trial.TrialHold):
            trial._validate(step,0,good.replace((step.required[1]+'\n').encode(),b'',1),b'')

    def test_failure_does_not_run_remaining_commands_or_leak_raw_output(self):
        secret=b'fixture-private-output'
        with patch.object(trial,'_capture',side_effect=[
                (0,base_output(),b'',0.01),(3,secret,secret,0.01)]) as launch:
            with patch.object(sys,'stdout',io.StringIO()) as out:
                self.assertEqual(trial.main([]),3)
                text=out.getvalue()
        self.assertEqual(launch.call_count,2)
        self.assertIn('Rezultat: 1/5',text)
        self.assertNotIn('[3/5]',text)
        self.assertNotIn(secret.decode(),text)
        self.assertNotIn(trial.FINAL,text)

    def test_timeout_output_and_unknown_step_fail_closed(self):
        real=subprocess.Popen
        # Test-only harmless subprocess replacement, no change to CLI.
        def spawn(code):
            def launch(argv,**kw):
                return real([sys.executable,'-I','-S','-B','-c',code],**kw)
            return launch
        step=replace(trial.STEPS[1],timeout=.1)
        with patch.object(trial,'STEPS',(trial.STEPS[0],step,*trial.STEPS[2:])),              patch.object(subprocess,'Popen',side_effect=spawn('import time; time.sleep(10)')):
            with self.assertRaisesRegex(trial.TrialHold,'TIMEOUT'):
                trial._capture(step)
        with patch.object(trial,'MAX_OUTPUT',4096),              patch.object(subprocess,'Popen',side_effect=spawn('import sys; sys.stdout.write("x"*1000000); sys.stdout.flush()')):
            with self.assertRaisesRegex(trial.TrialHold,'OUTPUT_LIMIT'):
                trial._capture(trial.STEPS[1])
        with patch.object(subprocess,'Popen') as popen:
            with self.assertRaisesRegex(trial.TrialHold,'UNKNOWN_STEP'):
                trial._capture(replace(trial.STEPS[1],file='other.py'))
            popen.assert_not_called()

    def test_wrong_entry_and_live_policy_refused(self):
        for extra,env in ((('--walkthrough',),None),((),{'RSA_DATA':'fixture-do-not-read'}),
                          ((),{'NAZERA_SESSION_POLICY':'unrestricted'})):
            p=self.execute(extra=extra,env=env)
            self.assertEqual(p.returncode,3)
            self.assertEqual(p.stdout.decode().splitlines()[-1],trial.HOLD)
            self.assertNotIn(': PASS (',p.stdout.decode())


if __name__=='__main__':
    unittest.main()
