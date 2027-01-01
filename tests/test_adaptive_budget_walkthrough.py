"""Actual guarded offline adaptive budget walkthrough, no mocked steps."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools"/"operator_rehearsal"/"adaptive_budget_walkthrough.py"
EXPECTED=(
    "NAZERA · BUGET ADAPTIV DEMO SINTETIC · HOLD_CURRENT_START",
    "Buget fix: 8 apeluri totale, 262144 tokeni rezervați; FREE-only sintetic.",
    "Specialist: plafon inițial 2 apeluri; Directorul are cost separat.",
    "După 2 rezultate parțiale: 2 Director + 2 specialist = 4/8 apeluri.",
    "Fără propunere explicită de continuare: HOLD.",
    "Dacă proiectul are plafon 4: HARD_CAP, extensia refuzată.",
    "Propunere de continuare: două rezultate parțiale păstrate; fără restart.",
    "Același cont, 2 modele: fereastra comună epuizată le blochează pe ambele.",
    "Fereastră disponibilă: comună 2, cont 4; NU se adună la 6.",
    "Rută fără preț zero dovedit: FREE_UNKNOWN, fără fallback plătit.",
    "Extensie admisă de evaluator: +2 specialist; 4 Director + 4 specialist = 8/8.",
    "Tokeni: 262144 rezervați, 800 observați sintetic; diferența nu se restituie automat.",
    "Al 5-lea apel specialist: SOFT_LIMIT. +3/+4 suplimentare NU sunt încă implementate.",
    "Rezervare SQLite peste plafonul global: budget_exhausted.",
    "STOP activ: evaluator și rezervare refuzate.",
    "Rezultat incert în alt fixture: UNCERTAIN, rezerva rămâne, fără reluare.",
    "Decizii strict consultative; observații quota și rezultate sintetice, nu apeluri reale.",
    "PASS_ADAPTIVE_BUDGET | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE",
)


@unittest.skipUnless(os.name=="posix" and os.geteuid()!=0,"POSIX non-root fixture")
class Tests(unittest.TestCase):
    def command(self,cwd,*args,script=SCRIPT,flags=("-I","-S","-B"),env=None):
        return subprocess.run([sys.executable,*flags,str(script),*args],cwd=cwd,
                              capture_output=True,timeout=20,stdin=subprocess.DEVNULL,
                              env={"PATH":os.defpath,**(env or {})})

    def test_exact_walkthrough_repeat_and_external_cwd(self):
        with tempfile.TemporaryDirectory() as td:
            for cwd,script in ((ROOT,Path("tools/operator_rehearsal/adaptive_budget_walkthrough.py")),
                               (Path(td),SCRIPT)):
                result=self.command(cwd,"--walkthrough",script=script)
                self.assertEqual(result.returncode,0,result.stderr.decode("utf-8","replace"))
                self.assertEqual(tuple(result.stdout.decode().splitlines()),EXPECTED)
                self.assertEqual(result.stderr,b"")
            self.assertEqual(list(Path(td).iterdir()),[])

    def test_entry_fail_closed(self):
        for args,flags,env in (
                ((),("-I","-S","-B"),{}),
                (("--preview",),("-I","-S","-B"),{}),
                (("--walkthrough","--walkthrough"),("-I","-S","-B"),{}),
                (("--walkthrough",),("-I","-B"),{}),
                (("--walkthrough",),("-I","-S","-B"),{"RSA_DATA":"fixture"}),
                (("--walkthrough",),("-I","-S","-B"),{"NAZERA_SESSION_POLICY":"standard"})):
            with self.subTest(args=args,flags=flags,env=env):
                result=self.command(ROOT,*args,flags=flags,env=env)
                self.assertEqual(result.returncode,3)
                self.assertEqual(result.stdout,b"")
                self.assertEqual(result.stderr,b"HOLD_ADAPTIVE_BUDGET\n")


if __name__=="__main__":
    unittest.main()
