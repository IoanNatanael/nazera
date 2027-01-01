"""NZ723 actual synthetic bundle/refusal tests; no Windows command execution."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

from tools.operator_rehearsal import build_windows_preflight_bundle as bundle
from tools.operator_rehearsal import current_install_preflight as check,stage_portable_source as stage

ROOT=Path(__file__).resolve().parents[1]
COMMIT="a"*40
TREE="b"*40
SCRIPT=ROOT/"tools/operator_rehearsal/build_windows_preflight_bundle.py"


@unittest.skipUnless(sys.platform=="linux" and os.geteuid()!=0,"nonroot Linux fixture")
class BundleTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nz723-")))
        self.archive=self.root/"source.zip";self.manifest=self.root/"manifest.json"
        self.output=self.root/"bundle.zip"
        self.original={"README.md":b"Synthetic source", "nested/leaf.txt":b"synthetic\n"}
        self.package(self.original)

    def package(self,files,entries=None):
        self.manifest.write_bytes(json.dumps({"version":1,"commit":COMMIT,"tree":TREE,"files":[
            {"path":k,"size":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in files.items()]},
            separators=(",",":")).encode())
        self.digest=hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            with zipfile.ZipFile(self.archive,"w") as z:
                for name,raw,mode,extra in entries or [(k,v,0o100644,b"") for k,v in files.items()]:
                    info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=mode<<16
                    info.extra=extra;z.writestr(info,raw)

    def command(self,**changes):
        params={"archive":str(self.archive),"manifest":str(self.manifest),"commit":COMMIT,"tree":TREE,
                "manifest-sha256":self.digest,"verifier-root":str(ROOT),"output":str(self.output)}
        params.update(changes)
        args=[sys.executable,"-I","-S","-B",str(SCRIPT)]
        for k,v in params.items():args.extend(["--"+k,v])
        process=subprocess.run(args,env={"PATH":os.defpath},capture_output=True,timeout=20)
        return process,json.loads(process.stdout)

    def hold(self,**changes):
        process,result=self.command(**changes)
        self.assertEqual(process.returncode,3,process.stderr)
        self.assertEqual(result["status"],"HOLD_NO_OUTPUT_CREATED")
        self.assertFalse(result["operational_authority"])
        return result

    def test_exact_bundle_actual_extract_and_readonly_verifier(self):
        before=self.archive.read_bytes(),self.manifest.read_bytes()
        p,r=self.command();self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual((r["source_files"],r["verifier_files"],r["bundle_files"]),(2,10,15))
        self.assertEqual(r["start"],"HOLD_CURRENT_START");self.assertFalse(r["operational_authority"])
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode),0o600)
        self.assertEqual(r["bundle_sha256"],hashlib.sha256(self.output.read_bytes()).hexdigest())
        target=self.root/"extracted";target.mkdir(mode=0o700)
        with zipfile.ZipFile(self.output) as z:
            expected={"source/"+k for k in self.original}|{"verifier/"+k for k in bundle.VERIFIER_PINS}|{
                bundle.CMD_NAME,bundle.README_NAME,bundle.MANIFEST_NAME}
            self.assertEqual(set(z.namelist()),expected);self.assertEqual(len(z.namelist()),len(expected))
            for k,v in self.original.items():self.assertEqual(z.read("source/"+k),v)
            for k,v in bundle.VERIFIER_PINS.items():self.assertEqual(hashlib.sha256(z.read("verifier/"+k)).hexdigest(),v)
            self.assertEqual(z.read(bundle.MANIFEST_NAME),before[1]);z.extractall(target)
        verify=target/"verifier/tools/operator_rehearsal/independent_windows_target_preflight.py"
        p=subprocess.run([sys.executable,"-I","-S","-B",str(verify),"--distribution",str(target/"source"),
                          "--manifest",str(target/bundle.MANIFEST_NAME),"--commit",COMMIT,"--tree",TREE,
                          "--manifest-sha256",self.digest],env={"PATH":os.defpath},capture_output=True,timeout=10)
        self.assertEqual(p.returncode,3,p.stderr);v=json.loads(p.stdout)
        self.assertEqual((v["source"],v["source_files"],v["windows_target"]),
                         ("MATCH_INDEPENDENT_PINNED_SOURCE",2,"NOT_RUN_WINDOWS_NATIVE_TARGET_REQUIRED"))
        self.assertFalse(v["operational_authority"])
        self.assertEqual((self.archive.read_bytes(),self.manifest.read_bytes()),before)
        old=self.output.read_bytes();self.hold();self.assertEqual(self.output.read_bytes(),old)

    def test_wrong_hash_commit_tree_and_missing_pins_no_output(self):
        for changes in ({"manifest-sha256":"0"*64},{"manifest-sha256":"1"*64},
                        {"commit":"c"*40},{"tree":"d"*40},{"commit":"bad path"}):
            self.hold(**changes);self.assertFalse(self.output.exists())

    def test_changed_bytes_and_actual_unsafe_zip_entries_refused(self):
        valid=[(k,v,0o100644,b"") for k,v in self.original.items()]
        for entries in (valid+[("../escape.txt",b"x",0o100644,b"")],valid+[valid[0]],
                        valid+[("unexpected.txt",b"x",0o100644,b"")],
                        [(k,v,0o120777 if k=="README.md" else m,e) for k,v,m,e in valid],
                        [(k,b"X"*len(v) if k=="README.md" else v,m,e) for k,v,m,e in valid]):
            self.package(self.original,entries);self.hold();self.assertFalse(self.output.exists())
            self.assertFalse((self.root/"escape.txt").exists())

    def test_case_collision_and_manifest_path_traversal_refused(self):
        for files in ({"a.txt":b"x","A.txt":b"y"},{"../escape.txt":b"x"}):
            self.package(files);self.hold();self.assertFalse(self.output.exists())

    def test_existing_link_output_and_source_alias_never_adopted(self):
        outside=self.root/"outside";outside.write_bytes(b"untouched")
        self.output.symlink_to(outside);self.hold();self.assertTrue(self.output.is_symlink())
        self.assertEqual(outside.read_bytes(),b"untouched");self.output.unlink()
        alias=self.root/"source-link.zip";alias.symlink_to(self.archive)
        self.hold(archive=str(alias));self.assertFalse(self.output.exists());alias.unlink()
        os.link(self.archive,alias);self.hold(archive=str(alias));self.assertFalse(self.output.exists())

    def test_verifier_byte_drift_and_symlink_refused(self):
        vr=self.root/"reviewed";vr.mkdir()
        for name in bundle.VERIFIER_PINS:
            dest=vr/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dest)
        leaf=vr/"app.py";leaf.write_bytes(b"not reviewed")
        self.hold(**{"verifier-root":str(vr)});self.assertFalse(self.output.exists())
        leaf.unlink();leaf.symlink_to(ROOT/"app.py")
        self.hold(**{"verifier-root":str(vr)});self.assertFalse(self.output.exists())

    def test_cmd_explicit_preinstalled_path_and_fixed_quoted_arguments(self):
        text=bundle._cmd(COMMIT,TREE,self.digest).decode("ascii")
        self.assertIn("DisableDelayedExpansion",text)
        self.assertIn('if /I not "%~f1"=="%~1" goto usage',text)
        self.assertIn('if /I not "%~nx1"=="python.exe" goto usage',text)
        self.assertIn('if not exist "%NAZERA_VERIFY_PYTHON%" goto usage',text)
        line=next(x for x in text.splitlines() if x.startswith('"%NAZERA_VERIFY_PYTHON%"'))
        self.assertIn(' -I -S -B "%~dp0verifier\\tools\\operator_rehearsal\\independent_windows_target_preflight.py"',line)
        self.assertIn('--distribution "%~dp0source" --manifest "%~dp0NAZERA-source-manifest.json"',line)
        self.assertTrue(line.endswith(f"--commit {COMMIT} --tree {TREE} --manifest-sha256 {self.digest}"))
        self.assertNotIn("py -3",text);self.assertNotIn("runas",text)
        self.assertIn("exit /b %errorlevel%",text)
        with self.assertRaises(bundle.Hold):bundle._cmd('" & start',TREE,self.digest)


if __name__=="__main__":unittest.main()
