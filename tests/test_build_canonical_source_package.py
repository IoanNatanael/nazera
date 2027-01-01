"""Actual synthetic Git objects, canonical ZIP and NZ666 staging."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from tools.operator_rehearsal import current_install_preflight as check

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools/operator_rehearsal/build_canonical_source_package.py"
STAGE=ROOT/"tools/operator_rehearsal/stage_portable_source.py"


@unittest.skipUnless(sys.platform=="linux" and os.geteuid()!=0,"Linux nonroot")
class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="nz691-test-",dir="/tmp");self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.repo=self.root/"repo";self.repo.mkdir()
        self.output=self.root/"output"
        self.env={"HOME":str(self.root),"PATH":os.defpath,"GIT_CONFIG_NOSYSTEM":"1",
                  "GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","LC_ALL":"C"}
        self.git("init","-q")
        (self.repo/"README.md").write_bytes(b"synthetic\n")
        (self.repo/"nested").mkdir()
        (self.repo/"nested"/"empty.txt").write_bytes(b"")
        (self.repo/"nested"/"file.py").write_bytes(b"pass\n")
        (self.repo/"nested"/"file.py").chmod(0o700)
        self.git("add",".")
        self.git("-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","fixture")
        self.commit=self.git("rev-parse","HEAD").decode().strip()
        self.tree=self.git("rev-parse","HEAD^{tree}").decode().strip()

    def git(self,*args):
        return subprocess.check_output(["/usr/bin/git","-C",str(self.repo),*args],env=self.env,stderr=subprocess.DEVNULL)

    def invoke(self,*,commit=None,tree=None,output=None,authorized=True):
        args=[sys.executable,"-I","-S","-B",str(SCRIPT),"--repo",str(self.repo),
              "--commit",commit or self.commit,"--tree",tree or self.tree,
              "--output",str(output or self.output)]
        if authorized:args.append("--public-or-synthetic")
        result=subprocess.run(args,cwd=ROOT,env={"PATH":os.defpath},stdin=subprocess.DEVNULL,
                              capture_output=True,text=True,timeout=20)
        return result,json.loads(result.stdout)

    def hold(self,**kwargs):
        process,result=self.invoke(**kwargs)
        self.assertEqual(process.returncode,3,process.stderr)
        self.assertEqual(result["status"],"HOLD_NO_OUTPUT_CREATED")
        self.assertFalse(result["operational_authority"])

    def test_exact_commit_not_worktree_head_or_repo_config(self):
        (self.repo/"README.md").write_bytes(b"changed uncommitted")
        (self.repo/"untracked.txt").write_bytes(b"not in commit")
        self.git("config","core.fsmonitor","untrusted-ignored-fixture")
        process,result=self.invoke()
        self.assertEqual(process.returncode,0,process.stderr)
        self.assertEqual(result["files"],3)
        self.assertEqual(result["commit"],self.commit)
        self.assertEqual(result["tree"],self.tree)
        self.assertEqual(result["start"],"HOLD_CURRENT_START")
        with zipfile.ZipFile(self.output/"NAZERA-source-preview.zip") as z:
            self.assertEqual(set(z.namelist()),{"README.md","nested/empty.txt","nested/file.py"})
            self.assertEqual(z.read("README.md"),b"synthetic\n")
            self.assertEqual(z.getinfo("nested/file.py").external_attr>>16,0o100755)

    def test_repeatable_package_and_nz666_readback(self):
        p,a=self.invoke()
        self.assertEqual(p.returncode,0)
        second=self.root/"second"
        p,b=self.invoke(output=second)
        self.assertEqual(p.returncode,0)
        self.assertEqual((a["archive_sha256"],a["manifest_sha256"]),(b["archive_sha256"],b["manifest_sha256"]))
        staged=self.root/"staged"
        manifest=self.output/"NAZERA-source-manifest.json"
        process=subprocess.run([sys.executable,"-I","-S","-B",str(STAGE),
                                 "--archive",str(self.output/"NAZERA-source-preview.zip"),
                                 "--manifest",str(manifest),"--manifest-sha256",a["manifest_sha256"],
                                 "--destination",str(staged)],cwd=ROOT,env={"PATH":os.defpath},
                               capture_output=True,text=True,timeout=20)
        self.assertEqual(process.returncode,0,process.stdout+process.stderr)
        self.assertTrue(check.inspect_distribution(str(staged),str(manifest),a["manifest_sha256"]))

    def test_wrong_commit_tree_or_no_ack_never_creates_output(self):
        self.hold(tree="1"*40)
        self.hold(commit="1"*40)
        self.hold(commit="HEAD")
        self.hold(authorized=False)
        self.assertFalse(self.output.exists())

    def test_existing_output_empty_or_sentinel_not_overwritten(self):
        self.output.mkdir()
        self.hold()
        self.assertEqual(list(self.output.iterdir()),[])
        marker=self.output/"marker";marker.write_bytes(b"preserve")
        self.hold()
        self.assertEqual(marker.read_bytes(),b"preserve")

    def test_alternate_store_refused(self):
        alternate=self.repo/".git"/"objects"/"info"/"alternates"
        alternate.write_text(str(self.root/"unrelated"))
        self.hold()
        self.assertFalse(self.output.exists())

    def commit_again(self):
        self.git("add",".")
        self.git("-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","fixture2")
        self.commit=self.git("rev-parse","HEAD").decode().strip()
        self.tree=self.git("rev-parse","HEAD^{tree}").decode().strip()

    def test_case_collision_and_symlink_tree_modes_refused(self):
        (self.repo/"Other.txt").write_bytes(b"x")
        (self.repo/"other.txt").write_bytes(b"y")
        self.commit_again();self.hold()
        self.assertFalse(self.output.exists())
        (self.repo/"other.txt").unlink()
        (self.repo/"link").symlink_to("README.md")
        self.commit_again();self.hold()
        self.assertFalse(self.output.exists())

    def test_high_compression_ratio_stored_to_match_stage_limits(self):
        (self.repo/"repeated.txt").write_bytes(b"0"*1000000)
        self.commit_again()
        p,result=self.invoke()
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        with zipfile.ZipFile(self.output/"NAZERA-source-preview.zip") as z:
            self.assertEqual(z.getinfo("repeated.txt").compress_type,zipfile.ZIP_STORED)
            self.assertEqual(len(z.read("repeated.txt")),1000000)

    def test_corrupted_exact_object_holds(self):
        # Actual synthetic loose object, not any other Git checkout.
        path=self.repo/".git"/"objects"/self.commit[:2]/self.commit[2:]
        path.chmod(0o600);path.write_bytes(b"corrupted")
        self.hold()
        self.assertFalse(self.output.exists())


if __name__=="__main__":
    unittest.main()
