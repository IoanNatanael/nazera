"""Actual guarded one-command NZ677 V2 fixture walkthrough."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools"/"operator_rehearsal"/"adaptive_budget_v2_walkthrough.py"
EXPECTED=(
    "NAZERA · EXTENSIE BUGET V2 DEMO SINTETIC · HOLD_CURRENT_START",
    "Scenariu +3: plafon inițial FIX 10 apeluri totale, 327680 tokeni rezervați.",
    "  Inițial: 2 Director + 2 specialist = 4 apeluri; 2 dovezi parțiale.",
    "  Operator demo aprobă planul +3; plafonul global rămâne 10.",
    "  V2 fixture: specialist 3, Director 3; SQLite 6/10 apeluri, 196608 tokeni rezervați.",
    "  V2 fixture: specialist 4, Director 4; SQLite 8/10 apeluri, 262144 tokeni rezervați.",
    "  V1: tentativa pentru specialist 5 rămâne SOFT_LIMIT.",
    "  V2 fixture: specialist 5, Director 5; SQLite 10/10 apeluri, 327680 tokeni rezervați.",
    "  Rezultat: 2→5 specialist; 10/10 apeluri, 327680 rezervați / 1000 tokeni observați sintetic.",
    "  Încă un apel: HOLD; nicio depășire și nicio restituire implicită.",
    "Scenariu +4: plafon inițial FIX 12 apeluri totale, 393216 tokeni rezervați.",
    "  Inițial: 2 Director + 2 specialist = 4 apeluri; 2 dovezi parțiale.",
    "  Operator demo aprobă planul +4; plafonul global rămâne 12.",
    "  V2 fixture: specialist 3, Director 3; SQLite 6/12 apeluri, 196608 tokeni rezervați.",
    "  V2 fixture: specialist 4, Director 4; SQLite 8/12 apeluri, 262144 tokeni rezervați.",
    "  V1: tentativa pentru specialist 5 rămâne SOFT_LIMIT.",
    "  V2 fixture: specialist 5, Director 5; SQLite 10/12 apeluri, 327680 tokeni rezervați.",
    "  V2 fixture: specialist 6, Director 6; SQLite 12/12 apeluri, 393216 tokeni rezervați.",
    "  Rezultat: 2→6 specialist; 12/12 apeluri, 393216 rezervați / 1200 tokeni observați sintetic.",
    "  Încă un apel: HOLD; nicio depășire și nicio restituire implicită.",
    "Plafon global 10: +4 ar cere 12 apeluri totale. HOLD; rămân 4 rezervări.",
    "Fereastră comună: 10/10 consumate în observația sintetică. HOLD; nu se adaugă alte cote și nu se schimbă modelul/contul.",
    "STOP activ: HOLD; nicio rezervare nouă.",
    "Rezultat incert: UNCERTAIN; rămân 5 apeluri și 163840 tokeni rezervați. Continuare automată refuzată.",
    "Fără model, furnizor, facturare, fallback plătit sau admitere în producție.",
    "PASS_BUDGET_V2_FIXTURE | SQLITE_MEMORY_CLOSED | PRODUCTION_ADMISSION_FALSE",
)


@unittest.skipUnless(os.name=="posix" and os.geteuid()!=0,"POSIX non-root fixture")
class Tests(unittest.TestCase):
    def command(self,cwd,*args,script=SCRIPT,flags=("-I","-S","-B"),env=None):
        return subprocess.run([sys.executable,*flags,str(script),*args],cwd=cwd,
                              capture_output=True,timeout=20,stdin=subprocess.DEVNULL,
                              env={"PATH":os.defpath,**(env or {})})

    def test_exact_walkthrough_repeat_and_external_cwd(self):
        with tempfile.TemporaryDirectory() as td:
            for cwd,script in ((ROOT,Path("tools/operator_rehearsal/adaptive_budget_v2_walkthrough.py")),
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
                self.assertEqual(result.stderr,b"HOLD_BUDGET_V2_WALKTHROUGH\n")


if __name__=="__main__":
    unittest.main()
