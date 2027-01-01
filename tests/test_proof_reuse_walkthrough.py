"""Actual guarded offline proof reuse command, not mocked steps."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools"/"operator_rehearsal"/"proof_reuse_walkthrough.py"
EXPECTED=(
    "NAZERA · REUTILIZARE DOVEZI DEMO SINTETICĂ · HOLD_CURRENT_START",
    "Cont sintetic A · proiect Atlas · eligibilitate Free-tier (NU facturare).",
    "Conversația 1: observator sintetic A, 2027-01-01 00:00 UTC; o dovadă nu este suficientă.",
    "Conversația 2: observator sintetic B, 2027-01-02 00:00 UTC; dovadă independentă stocată.",
    "Conversația 3, după redeschidere și 3 zile simulate: REUSE_FACT.",
    "Același cont A / Atlas: Free-tier confirmat în exemplul sintetic; fără o a treia întrebare.",
    "  fixture-observer-b: 2027-01-02 00:00 UTC; valabil până la 2027-01-08 00:00 UTC.",
    "  fixture-observer-a: 2027-01-01 00:00 UTC; valabil până la 2027-01-08 00:00 UTC.",
    "Cont nou B: REVERIFY_SPECIFIC — nicio dovadă pentru acest cont.",
    "Proiect Lumen: REVERIFY_SPECIFIC — dovada Atlas nu se transferă.",
    "Expirare: REVERIFY_SPECIFIC — data de valabilitate a trecut.",
    "Două observații noi, independente: reutilizare restabilită.",
    "Contradicție: REVERIFY_SPECIFIC — dovada veche nu este folosită.",
    "OFF / STOP: blocat; nu se cere și nu se execută verificarea acum.",
    "5 observații istorice păstrate; fără deducții de facturare și fără autoritate operațională.",
    "PASS_PROOF_REUSE | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE",
)


@unittest.skipUnless(os.name=="posix" and os.geteuid()!=0,"POSIX non-root fixture")
class Tests(unittest.TestCase):
    def command(self,cwd,*args,script=SCRIPT,flags=("-I","-S","-B"),env=None):
        return subprocess.run([sys.executable,*flags,str(script),*args],cwd=cwd,
                              capture_output=True,timeout=20,stdin=subprocess.DEVNULL,
                              env={"PATH":os.defpath,**(env or {})})

    def test_exact_walkthrough_repeat_and_external_cwd(self):
        with tempfile.TemporaryDirectory() as td:
            for cwd,script in ((ROOT,Path("tools/operator_rehearsal/proof_reuse_walkthrough.py")),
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
                self.assertEqual(result.stderr,b"HOLD_PROOF_WALKTHROUGH\n")


if __name__=="__main__":
    unittest.main()
