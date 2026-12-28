"""Actual fixed sample and disposable negative CLI-entry checks."""
from contextlib import redirect_stdout, redirect_stderr
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools/portable_delivery_check/check_delivery.py"
spec=importlib.util.spec_from_file_location("portable_check",SCRIPT)
check=importlib.util.module_from_spec(spec);spec.loader.exec_module(check)
E=ROOT/"docs/examples/nz478-engineering-demo"
R=ROOT/"docs/examples/nz479-research-demo"


def sha(raw):return hashlib.sha256(raw).hexdigest()


class DeliveryCheckTests(unittest.TestCase):
    def known(self):
        return {str(p):sha(p.read_bytes()) for root,pins in ((E,check.ENGINEERING),(R,check.RESEARCH))
                for name in pins for p in (root/name,)}

    def setUp(self):
        self.before=self.known()

    def tearDown(self):
        self.assertEqual(self.known(),self.before)

    def copies(self):
        temp=tempfile.TemporaryDirectory(prefix="nz480-")
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        e=root/"engineering";r=root/"research"
        e.mkdir();r.mkdir()
        for source,target,pins in ((E,e,check.ENGINEERING),(R,r,check.RESEARCH)):
            for name in pins:shutil.copyfile(source/name,target/name)
        return root,e,r

    def cli(self,e,r):
        out=io.StringIO();err=io.StringIO()
        with redirect_stdout(out),redirect_stderr(err):
            code=check.main(["--engineering",str(e),"--research",str(r)])
        self.assertEqual(err.getvalue(),"")
        self.assertEqual(len(out.getvalue().splitlines()),1)
        return code,json.loads(out.getvalue()),out.getvalue()

    def refuse(self,e,r):
        code,body,raw=self.cli(e,r)
        self.assertEqual(code,1)
        self.assertEqual(body,{"status":"HOLD","reason":"DELIVERY_INVALID_OR_UNAVAILABLE","operational_authority":False})
        for v in (str(e),str(r),"engineering","bibliography","Power Curve","0.30625"):
            self.assertNotIn(v,raw)

    def test_exact_published_examples_and_useful_summary(self):
        code,body,_=self.cli(E,R)
        self.assertEqual(code,0)
        self.assertEqual(body,{"status":"MATCH","scope":"SYNTHETIC_OFFLINE_FIXTURE","operational_authority":False,
            "known_pinned_bytes":True,"manifest_consistency":True,"formula_consistency":True,
            "scientific_validation":"UNCONFIRMED","live_authentication":False,
            "engineering":[{"altitude_m":0,"gross_assumed_kw":.30625},
                           {"altitude_m":1000,"gross_assumed_kw":.76259},
                           {"altitude_m":2000,"gross_assumed_kw":1.46746}],
            "bibliography":[{"doi":"10.5194/wes-5-199-2020","year":2020},{"doi":"10.5194/wes-1-221-2016","year":2016}]})
        _,e,r=self.copies();self.assertEqual(self.cli(e,r)[1],body)

    def test_missing_and_wrong_role_no_partial_success(self):
        _,e,r=self.copies();(e/"wind.csv").unlink();self.refuse(e,r)
        _,e,r=self.copies();self.refuse(r,e)

    def test_same_length_artifact_tamper(self):
        for role,name,old,new in (("e","wind.csv",b"288.15",b"288.16"),
                                  ("r","report.md",b"Power Curve",b"POWER Curve")):
            with self.subTest(role=role):
                _,e,r=self.copies();p=(e if role=="e" else r)/name
                before=p.read_bytes();after=before.replace(old,new,1)
                self.assertNotEqual(before,after);self.assertEqual(len(before),len(after))
                p.write_bytes(after);self.refuse(e,r)

    def test_manifest_modified_even_with_recomputed_hash(self):
        _,e,r=self.copies()
        p=e/"wind.csv";old=p.read_bytes();new=old.replace(b"288.15",b"288.16",1);p.write_bytes(new)
        m=e/"verification.json";data=json.loads(m.read_bytes())
        data["files"]["wind.csv"]={"bytes":len(new),"sha256":sha(new)}
        m.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        self.refuse(e,r)
        _,e,r=self.copies();m=r/"verification.json";raw=m.read_bytes()
        changed=raw.replace(b'"completed_unreviewed"',b'"completed_UNreviewed"',1)
        self.assertEqual(len(raw),len(changed));self.assertNotEqual(raw,changed);m.write_bytes(changed);self.refuse(e,r)

    def test_oversize_and_nonregular(self):
        _,e,r=self.copies();(r/"sources.json").write_bytes(b"x"*(check.MAX_BYTES+1));self.refuse(e,r)
        _,e,r=self.copies();p=e/"report.md";p.unlink();p.mkdir();self.refuse(e,r)

    def test_same_bytes_symlink_file_and_directory_refused(self):
        root,e,r=self.copies();p=e/"wind.csv";p.unlink()
        try:p.symlink_to(E/"wind.csv")
        except (OSError,NotImplementedError):self.skipTest("symlink not available")
        self.refuse(e,r)
        alias=root/"alias";alias.symlink_to(R,target_is_directory=True)
        _,e2,_=self.copies();self.refuse(e2,alias)

    def test_wrong_bibliography_and_rehashed_mock_refused(self):
        _,e,r=self.copies();source=r/"sources.json";mock=r/"fixture-response.json"
        raw=mock.read_bytes().replace(b"wes-5-199-2020",b"wes-5-199-2021")
        mock.write_bytes(raw);s=json.loads(source.read_bytes())
        s["records"][0]["doi"]="10.5194/wes-5-199-2021"
        s["response_sha256"]=sha(raw);source.write_text(json.dumps(s,ensure_ascii=False),encoding="utf-8")
        m=r/"verification.json";data=json.loads(m.read_bytes());data["fixture_response_sha256"]=sha(raw)
        for name in ("fixture-response.json","sources.json"):
            content=(r/name).read_bytes();data["files"][name]={"bytes":len(content),"sha256":sha(content)}
        m.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8");self.refuse(e,r)

    def test_untrusted_manifest_paths_never_selected_and_argument_errors(self):
        _,e,r=self.copies();m=e/"verification.json";data=json.loads(m.read_bytes())
        data["files"]["../../outside"]={"bytes":1,"sha256":"0"*64}
        m.write_text(json.dumps(data),encoding="utf-8");self.refuse(e,r)
        self.refuse(e/".."/"engineering",r)
        out=io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(check.main(["--engineering","secret/untrusted/path"]),2)
        self.assertEqual(json.loads(out.getvalue()),{"status":"HOLD","reason":"INVALID_ARGUMENTS","operational_authority":False})
        self.assertNotIn("secret",out.getvalue())

    def test_independent_formula_and_manifest_checks_refute_consistent_wrong_power(self):
        # Even with arbitrary rehashed in-memory metadata, the independent
        # semantic check (beneath the exact pin gate) rejects wrong power.
        files={name:(E/name).read_bytes() for name in check.ENGINEERING}
        data=json.loads(files["verification.json"])
        files["wind.csv"]=files["wind.csv"].replace(b"0.306250004531072",b"0.906250004531072")
        data["files"]["wind.csv"]={"bytes":len(files["wind.csv"]),"sha256":sha(files["wind.csv"])}
        files["verification.json"]=json.dumps(data).encode()
        with self.assertRaises(check.InvalidDelivery):check.check_engineering(files)


if __name__=="__main__":
    unittest.main()
