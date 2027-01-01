"""Actual fixed V2 operator command, clean repeat and failure fences."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'tools/operator_rehearsal/local_director_v2_walkthrough.py'
FINAL='PASS_LOCAL_DIRECTOR_V2 | SQLITE_MEMORY_CLOSED | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE | HOLD_CURRENT_START'
EXPECTED=(
    'Context: memorie semantică exactă și dovadă REUSE_FACT incluse în corpul LOCAL V2; SHA verificat, NOT_SENT.',
    'Răspuns: fixture sintetic independent, JSON strict validat; evaluator pur: 2+2 = 4.0, unitatea 1.',
    'Registru SQLite: Director local=1 sintetic, cloud=0, calcul=1 contabilizat; rezervat 32768 tokeni.',
    'Utilizare declarată de fixture: 2000 + 42 = 2042 tokeni. Utilizare AI reală: NECUNOSCUTĂ; apeluri reale 0.',
    'Grant sintetic revocat; chitanță fixture verificată. V1 READY neschimbat, fără grant sau acțiune reală.',
    'Repetarea aceleiași aprobări: HOLD, fără reluare.',
    'UNCERTAIN: rezervarea sintetică rămâne, calculul nu este contabilizat, grant revocat, fără reluare.',
    'STOP după dispatch sintetic: rollback atomic verificat; fără chitanță, acțiune, transport sau reluare.',
)


class Tests(unittest.TestCase):
    def invoke(self,*,cwd=None,argv=('--walkthrough',),env=None,flags=('-I','-S','-B')):
        return subprocess.run([sys.executable,*flags,str(SCRIPT),*argv],
                              cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)

    def test_external_cwd_repeat_exact_terminal_and_no_raw_body(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name)
            env={'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','NAZERA_SESSION_POLICY':'restricted',
                 'HOME':str(path/'ambient-home'),'TMPDIR':str(path/'ambient-temp'),
                 'FIXTURE_PRIVATE_ENV':'fixture-sentinel-not-forwarded'}
            first=self.invoke(cwd=path,env=env)
            second=self.invoke(cwd=path,env=env)
            self.assertEqual((first.returncode,second.returncode),(0,0))
            self.assertEqual(first.stderr,second.stderr)
            self.assertEqual(first.stderr,b'')
            self.assertEqual(first.stdout,second.stdout)
            lines=first.stdout.decode('utf-8').splitlines()
            self.assertEqual(lines[-1],FINAL)
            self.assertEqual(lines.count(FINAL),1)
            for item in EXPECTED:self.assertIn(item,lines)
            for secret in ('fixture-sentinel-not-forwarded','"messages"','proof_advisory',
                           'mașină roșie','fixture-observer-a',str(path)):
                self.assertNotIn(secret,first.stdout.decode())
            self.assertEqual(list(path.iterdir()),[])

    def test_wrong_entry_environment_no_pass(self):
        for argv,env,flags in (
            ((),None,('-I','-S','-B')),
            (('--preview',),None,('-I','-S','-B')),
            (('--walkthrough','extra'),None,('-I','-S','-B')),
            (('--walkthrough',),{'RSA_DATA':'fixture-do-not-read'},('-I','-S','-B')),
            (('--walkthrough',),{'NAZERA_SESSION_POLICY':'unrestricted'},('-I','-S','-B')),
            (('--walkthrough',),None,('-S','-B'))):
            with self.subTest(argv=argv,flags=flags):
                p=self.invoke(argv=argv,env=env,flags=flags)
                self.assertEqual(p.returncode,3)
                self.assertEqual(p.stdout,b'')
                self.assertEqual(p.stderr,b'HOLD_LOCAL_DIRECTOR_V2\n')

    def test_internal_failure_never_relays_private_diagnostic_or_pass(self):
        # Disposable process only, test diagnostic injection before any
        # fixture work; no production wiring is modified.
        code=("import sys;sys.path.insert(0,"+repr(str(ROOT))+");"
              "from tools.operator_rehearsal import local_director_v2_walkthrough as w;"
              "from unittest.mock import patch;"
              "p=patch.object(w,'run',side_effect=RuntimeError('fixture-private-diagnostic'));"
              "p.start();sys.exit(w.main(['--walkthrough']))")
        p=subprocess.run([sys.executable,'-I','-S','-B','-c',code],stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,timeout=15)
        self.assertEqual(p.returncode,3)
        self.assertEqual(p.stdout,b'')
        self.assertEqual(p.stderr,b'HOLD_LOCAL_DIRECTOR_V2\n')

    def test_audit_denies_socket_and_external_process(self):
        code=("import sys,socket;sys.path.insert(0,"+repr(str(ROOT))+");"
              "from tools.operator_rehearsal import local_director_v2_walkthrough as w;"
              "sys.addaudithook(w._deny_effects);"
              "socket.socket()")
        p=subprocess.run([sys.executable,'-I','-S','-B','-c',code],stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,timeout=15)
        self.assertNotEqual(p.returncode,0)
        self.assertIn(b'PermissionError: HOLD_LOCAL_DIRECTOR_V2',p.stderr)
        code=("import sys,subprocess;sys.path.insert(0,"+repr(str(ROOT))+");"
              "from tools.operator_rehearsal import local_director_v2_walkthrough as w;"
              "sys.addaudithook(w._deny_effects);"
              "subprocess.Popen([sys.executable,'-c','pass'])")
        p=subprocess.run([sys.executable,'-I','-S','-B','-c',code],stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,timeout=15)
        self.assertNotEqual(p.returncode,0)
        self.assertIn(b'PermissionError: HOLD_LOCAL_DIRECTOR_V2',p.stderr)


if __name__=='__main__':
    unittest.main()
