"""Actual guarded registry/bundle/context command with no model or script."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_skill_registry import CARD_PINS
from test_project_skill_bundle import CASES,CONTENT

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools"/"operator_rehearsal"/"skill_selection_walkthrough.py"


@unittest.skipUnless(os.name=="posix" and os.geteuid()!=0,"POSIX non-root fixture")
class Tests(unittest.TestCase):
    def command(self,cwd,*args,script=SCRIPT,flags=("-I","-S","-B"),env=None):
        return subprocess.run([sys.executable,*flags,str(script),*args],cwd=cwd,
                              capture_output=True,timeout=30,stdin=subprocess.DEVNULL,
                              env={"PATH":os.defpath,**(env or {})})

    def test_exact_metadata_and_scoped_context_repeat(self):
        with tempfile.TemporaryDirectory() as td:
            outputs=[]
            for cwd,script in ((ROOT,Path("tools/operator_rehearsal/skill_selection_walkthrough.py")),
                               (Path(td),SCRIPT)):
                result=self.command(cwd,"--walkthrough",script=script)
                self.assertEqual(result.returncode,0,result.stderr.decode("utf-8","replace"))
                self.assertEqual(result.stderr,b"")
                text=result.stdout.decode()
                outputs.append(text)
                for category,n in (("ENGINEERING",2),("SOFTWARE",3),("RESEARCH",3)):
                    self.assertIn(f"{category}: bundle {n} carduri",text)
                    self.assertIn(f"Context LOCAL selectat {category}: {n} carduri + 3 fragmente memorie",text)
                    for name,_ in CASES[category]:
                        self.assertIn(name+" v1.0.0",text)
                        self.assertIn(CARD_PINS[name],text)
                        self.assertIn(CONTENT[name],text)
                for marker in ("Catalog original: 10 carduri TEXT_ONLY","ORIGINAL_NZ449_CANDIDATE",
                               "REVIEW_REQUIRED","1 candidat, evidence-validation","Conversație străină: HOLD",
                               "STOP: HOLD","un slot insuficient: HOLD","Skill inexistent: NO_MATCH",
                               "Skill din alt domeniu: NO_MATCH","Manifest cu script neautorizat: HOLD",
                               "Licență necunoscută: HOLD","OPERATIONAL_AUTHORITY_FALSE"):
                    self.assertIn(marker,text)
                self.assertNotIn("PEER_DRAFT_SENTINEL",text)
                self.assertNotIn("PEER_MEMORY_SENTINEL",text)
                self.assertNotIn("synthetic-forbidden.py",text)
            self.assertEqual(outputs[0],outputs[1])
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
                self.assertEqual(result.stderr,b"HOLD_SKILL_WALKTHROUGH\n")


if __name__=="__main__":
    unittest.main()
