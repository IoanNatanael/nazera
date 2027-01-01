"""Actual offline dashboard build, bounded relative artifacts, no live UI."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools/operator_rehearsal"))
import operator_dashboard_index as dash
import current_readiness_view as readiness


class Tests(unittest.TestCase):
    def run_dashboard(self,supplied=None):
        cmd=[sys.executable,"-I","-S","-B","tools/operator_rehearsal/operator_dashboard_index.py"]
        if supplied is not None:cmd.append("--readiness-json")
        p=subprocess.run(cmd,cwd=ROOT,input=json.dumps(supplied) if supplied is not None else "",text=True,
            capture_output=True,timeout=40)
        self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(p.stderr,"")
        lines=p.stdout.splitlines();self.assertEqual(lines[0],"PASS_OPERATOR_DASHBOARD | START_HOLD | OPERATIONAL_AUTHORITY_FALSE")
        directory=Path(lines[1].removeprefix("Index: ")).parent
        self.addCleanup(shutil.rmtree,directory)
        archive=Path(lines[2].removeprefix("Arhivă: "))
        self.assertEqual(archive.parent,directory)
        self.assertEqual(lines[3].removeprefix("SHA256: "),sha256(archive.read_bytes()).hexdigest())
        return directory,archive

    def test_real_dashboard_pages_zip_index_relative_and_manifest(self):
        directory,archive=self.run_dashboard()
        self.assertEqual(stat.S_IMODE(directory.stat().st_mode),0o700)
        manifest=json.loads((directory/"manifest.json").read_bytes())
        self.assertEqual(manifest["start"],"HOLD_CURRENT_START")
        self.assertFalse(manifest["operational_authority"])
        self.assertEqual(tuple(f["name"] for f in manifest["files"]),dash.PAGES)
        for f in manifest["files"]:
            raw=(directory/f["name"]).read_bytes()
            self.assertEqual((len(raw),sha256(raw).hexdigest()),(f["size"],f["sha256"]))
            self.assertEqual(stat.S_IMODE((directory/f["name"]).stat().st_mode),0o600)
            dash.validate_page(raw,f["name"])
        with zipfile.ZipFile(archive) as z:
            self.assertEqual(z.namelist(),[*dash.PAGES,"manifest.json"])
            self.assertIsNone(z.testzip())
            self.assertTrue(all(z.read(n)==(directory/n).read_bytes() for n in z.namelist()))
        index=(directory/"index.html").read_text()
        for n in dash.PAGES[1:]:self.assertIn("href='"+n+"'",index)
        self.assertIn("DEMO · NOT_RUN",index)
        director=(directory/"director.html").read_text()
        self.assertIn("PREPARED_NOT_SENT",director);self.assertIn("Tokeni reali",director)
        for denied in ("mașină roșie","request_body","source_sha256","proof_advisory","session_token"):
            self.assertNotIn(denied,director)
        self.assertIn("NECONFIRMAT",(directory/"diagnostic.html").read_text())
        self.assertIn("global_cap",(directory/"buget.html").read_text())
        self.assertIn("DEMO SINTETIC",(directory/"pornire.html").read_text())

    def test_supplied_readiness_schema_is_rendered_without_raw_text(self):
        vals={k:readiness.demo_report(k) for k in ("linux","windows")}
        vals["linux"].pop("disposable_profile");vals["linux"].pop("isolation")
        vals["linux"].pop("policy");vals["linux"].pop("host_port")
        vals["linux"]["source"]="HOLD_EXACT_PACKAGE_BYTES"
        directory,_=self.run_dashboard(vals)
        text=(directory/"pornire.html").read_text()
        self.assertIn("JSON-uri furnizate",text)
        self.assertIn("Octeții pachetului nu coincid",text)
        self.assertNotIn("DEMO SINTETIC — NU ESTE MĂSURARE",text)
        self.assertIn("NOT_RUN: necesită Windows",text)

    def test_malformed_readiness_refused_before_any_fixture_child(self):
        with patch.object(dash,"capture",side_effect=AssertionError("must not execute")) as c:
            with self.assertRaises((ValueError,TypeError)):dash.build({"linux":{"secret":"private"}})
            c.assert_not_called()

    def test_html_validator_rejects_external_resources_and_csp_drift(self):
        raw=dash.index(False)
        for changed in (raw.replace(b"href='proiecte.html'",b"href='https://invalid.example/'"),
                        raw.replace(b"connect-src 'none'",b"connect-src *"),
                        raw.replace(b"<h1>",b'<h1 onclick="fetch(1)">'),
                        raw.replace(b"<h1>",b'<meta http-equiv="refresh" content="0;url=https://invalid.example"><h1>')):
            with self.assertRaises(ValueError):dash.validate_page(changed,"index.html")


if __name__=="__main__":unittest.main()
