"""Actual guarded router and separate quota fixture rehearsal."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools"/"operator_rehearsal"/"provider_router_walkthrough.py"
EXPECTED=(
    "NAZERA · ROUTER MODELE FREE DEMO SINTETIC · HOLD_CURRENT_START",
    "PUBLIC explicit, export aprobat: gemini:gemini-4-hydrogen (exemplu sintetic).",
    "  Estimare: 1 apel / 5824 tokeni / 180s timeout; grant fix: 1 apel / 32768 tokeni.",
    "Același export cu date PRIVATE: HOLD, fără cloud.",
    "Pool aprobat, PRIVATE sau offline: LOCAL, fără export.",
    "Pool PUBLIC, înainte de orice efect: Gemini selectat din dovezile fixe.",
    "Gemini indisponibil înainte de apel: alt model FREE aprobat poate fi ales (Groq sintetic).",
    "Ruta unică, preț necunoscut: HOLD.",
    "Ruta unică, preț nenul: HOLD.",
    "Ruta unică, indisponibil: HOLD.",
    "Ruta unică, dovadă expirată: HOLD.",
    "Aprobarea întregului pool expirată: HOLD.",
    "După rezultat UNCERTAIN: evaluatorul refuză altă rută; fără fallback/replay.",
    "SQLite quota: primul model Gemini rezervat sintetic; al doilea pe același cont: HOLD.",
    "  Fereastră comună/cont: 1/1 consumat; două modele NU înseamnă două cote.",
    "  Groq independent: rezervare sintetică permisă; proiect total 2/2 apeluri.",
    "  Limite: Gemini input 100, Groq input+output 300; proiect total superior 600/600.",
    "  Cont separat cu cotă disponibilă: HOLD la plafonul global 2/2.",
    "  Repetarea primei rezervări: HOLD, fără rând suplimentar.",
    "Date, prețuri și ferestre strict sintetice; nicio eligibilitate de producție dovedită.",
    "PASS_PROVIDER_ROUTER | TEMP_FIXTURE_CLOSED | OPERATIONAL_AUTHORITY_FALSE",
)


@unittest.skipUnless(os.name=="posix" and os.geteuid()!=0,"POSIX non-root fixture")
class Tests(unittest.TestCase):
    def command(self,cwd,*args,script=SCRIPT,flags=("-I","-S","-B"),env=None):
        return subprocess.run([sys.executable,*flags,str(script),*args],cwd=cwd,
                              capture_output=True,timeout=20,stdin=subprocess.DEVNULL,
                              env={"PATH":os.defpath,**(env or {})})

    def test_exact_walkthrough_repeat_and_external_cwd(self):
        with tempfile.TemporaryDirectory() as td:
            for cwd,script in ((ROOT,Path("tools/operator_rehearsal/provider_router_walkthrough.py")),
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
                self.assertEqual(result.stderr,b"HOLD_PROVIDER_ROUTER\n")


if __name__=="__main__":
    unittest.main()
