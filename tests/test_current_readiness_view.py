"""Exact preflight schema and fixed safe operator rendering."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools/operator_rehearsal"))
import current_readiness_view as view


def l_report():
    return {**view.LINUX_BASE,"status":"HOLD_CURRENT_START","next":next(iter(view.L_NEXT)),
       "prerequisites":view.L_FIELDS["prerequisites"][0],"verifier":view.L_FIELDS["verifier"][0],
       "source":view.L_FIELDS["source"][0],"policy":view.L_FIELDS["policy"][0],"host_port":view.L_FIELDS["host_port"][0],
       "disposable_profile":dict(view.PROFILE_OK),"isolation":dict(view.ISO_OK,loopback="HOLD_NO_CONFIGURED_LOOPBACK_ADDRESS_OBSERVED")}


def w_report():
    return {**view.WINDOWS_BASE,"status":"HOLD_CURRENT_START","next":"RUN_SAME_READ_ONLY_COMMAND_IN_NON_ELEVATED_WINDOWS_CMD",
      "runtime":view.W_FIELDS["runtime"][0],"verifier":view.W_FIELDS["verifier"][0],"source":view.W_FIELDS["source"][0],
      "windows_target":"NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED"}


class Tests(unittest.TestCase):
    def test_synthetic_linux_positive_bytes_and_transient_namespace_not_ready(self):
        rendered=view.render("linux",l_report(),synthetic=True)
        for text in ("DEMO SINTETIC","773/773","copilul a ieșit","fără adresă loopback","Windows native","HOLD_CURRENT_START"):
            self.assertIn(text,rendered)
        self.assertIn("Semnătură externă: NOT_VERIFIED",rendered)

    def test_windows_source_match_does_not_claim_native_measurement(self):
        rendered=view.render("windows",w_report())
        self.assertIn("782/782",rendered)
        self.assertIn("NOT_RUN: necesită Windows",rendered)
        self.assertIn("CMD obișnuit",rendered)
        self.assertIn("Profil nou de produs",rendered)

    def test_windows_native_synthetic_positive_still_hold_and_source_dacl_only(self):
        w=w_report();w["windows_target"]={**view.NATIVE_FIXED,
            "token_elevation":"CURRENT_PROCESS_NOT_ELEVATED","interactive_console":"ACTUAL_CONSOLE_HANDLES_MATCH",
            "source_handle_dacl":"EXACT_OWNER_PRIVATE_DACL_ON_SOURCE_ONLY","port":"TCP_8773_NOT_PRESENT_NUMERIC_SNAPSHOT"}
        rendered=view.render("windows",w,synthetic=True)
        self.assertIn("directorului sursă, nu ale profilului viitor",rendered)
        self.assertIn("niciun bind",rendered);self.assertIn("HOLD_CURRENT_START",rendered)

    def test_bad_values_extra_keys_wrong_pins_and_impossible_native_refused(self):
        for changed in ({"source_commit":"private"},{"status":"READY"},{"operational_authority":0},
                        {"source":"arbitrary raw path"},{"private_sid":"S-1-5-21-secret"},
                        {"windows_target":{"extra":"credential"}},{"source":"HOLD_EXACT_PACKAGE_BYTES"}):
            with self.assertRaises((ValueError,TypeError)):
                view.render("windows",{**w_report(),**changed})
        l=l_report();l["isolation"]["loopback"]="READY";self.assertRaises(ValueError,view.render,"linux",l)

    def test_early_source_mismatch_fixes_action_no_windows_claim(self):
        w=w_report();w.pop("windows_target");w["source"]="HOLD_EXACT_PACKAGE_BYTES"
        rendered=view.render("windows",w)
        self.assertIn("Octeții pachetului nu coincid",rendered)
        self.assertIn("Furnizează/reverifică pachetul istoric",rendered)
        self.assertNotIn("782/782",rendered)
        self.assertIn("Windows native: NOT_RUN",rendered)

    def test_invalid_cli_json_refuses_without_echoing_input(self):
        cmd=[sys.executable,"-I","-S","-B","tools/operator_rehearsal/current_readiness_view.py","--platform","windows"]
        for raw in ('{"status":"READY","private":"C:\\\\secret"}','{"status":"a","status":"b"}','x'*9000):
            p=subprocess.run(cmd,cwd=ROOT,input=raw,text=True,capture_output=True,timeout=5)
            self.assertEqual(p.returncode,3);self.assertEqual(p.stderr,"")
            self.assertIn("HOLD_READINESS_INPUT",p.stdout);self.assertNotIn("secret",p.stdout)

    def test_demo_cli_visibly_synthetic_and_hold(self):
        p=subprocess.run([sys.executable,"-I","-S","-B","tools/operator_rehearsal/current_readiness_view.py","--platform","windows","--demo"],
            cwd=ROOT,text=True,capture_output=True,timeout=5)
        self.assertEqual(p.returncode,3);self.assertEqual(p.stderr,"")
        self.assertIn("DEMO SINTETIC — NU ESTE MĂSURARE",p.stdout)
        self.assertIn("HOLD_CURRENT_START",p.stdout)

    def test_cli_valid_schema_same_no_ready_exit(self):
        p=subprocess.run([sys.executable,"-I","-S","-B","tools/operator_rehearsal/current_readiness_view.py","--platform","windows"],
            cwd=ROOT,input=json.dumps(w_report()),text=True,capture_output=True,timeout=5)
        self.assertEqual(p.returncode,3);self.assertEqual(p.stderr,"")
        self.assertIn("782/782",p.stdout);self.assertIn("HOLD_CURRENT_START",p.stdout)


if __name__=="__main__":unittest.main()
