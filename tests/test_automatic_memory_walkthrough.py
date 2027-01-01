"""Actual guarded one-command offline memory walkthrough."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT/"tools"/"operator_rehearsal"/"automatic_memory_walkthrough.py"
EXPECTED = (
    "NAZERA · MEMORIE AUTOMATĂ DEMO SINTETICĂ · HOLD_CURRENT_START",
    "OFF: nota rămâne în istoric; nicio propunere de memorie.",
    "Notă utilizator: Prefer o mașină roșie cu jante aurii.",
    "Operator demo: ACTIVEAZĂ capturarea automată.",
    "PENDING: preferință 6/10; NU este fapt acceptat.",
    "În proiectul Lumen: nicio propunere și nicio memorie Atlas.",
    "După 3 zile simulate și redeschidere: propunerea exactă persistă; confirmare necesară.",
    "Operator demo: CONFIRMĂ literalul exact.",
    "Acceptat atomic, propunerea retrasă; repetarea nu dublează.",
    "Conversație nouă Atlas: contextul factual recuperează exact: Prefer o mașină roșie cu jante aurii.",
    "Lumen: niciun fapt din Atlas.",
    "OFF și STOP: context refuzat, fără reluare.",
    "PASS_AUTOMATIC_MEMORY | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE",
)


@unittest.skipUnless(os.name=="posix" and os.geteuid()!=0,"POSIX non-root fixture")
class Tests(unittest.TestCase):
    def command(self,cwd,*args,flags=("-I","-S","-B"),env=None,script=SCRIPT):
        return subprocess.run([sys.executable,*flags,str(script),*args],cwd=cwd,
                              capture_output=True,timeout=20,stdin=subprocess.DEVNULL,
                              env={"PATH":os.defpath,**(env or {})})

    def test_exact_walkthrough_repeat_and_external_cwd(self):
        with tempfile.TemporaryDirectory() as td:
            for cwd, script in ((ROOT, Path("tools/operator_rehearsal/automatic_memory_walkthrough.py")),
                                (Path(td), SCRIPT)):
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
                self.assertEqual(result.stderr,b"HOLD_AUTOMATIC_MEMORY\n")


if __name__=="__main__":
    unittest.main()
