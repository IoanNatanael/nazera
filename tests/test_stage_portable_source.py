"""Actual local source staging: adversarial ZIPs and no overwrite."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

from tools.operator_rehearsal import stage_portable_source as stage
from tools.operator_rehearsal import current_install_preflight as check

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/operator_rehearsal/stage_portable_source.py"


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "nonroot Linux fixture")
class StageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="nz666-test-", dir="/tmp")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / "source.zip"
        self.manifest = self.root / "manifest.json"
        self.dest = self.root / "new-source"
        self.original = {"README.md": b"Demo source only", "nested/main.py": b"pass\n",
                         "nested/empty.txt": b""}
        self.package(self.original)

    def metadata(self, files):
        raw = json.dumps({"version":1,"commit":"a"*40,"tree":"b"*40,
                          "files":[{"path":name,"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}
                                   for name,data in files.items()]}, separators=(",",":")).encode()
        self.manifest.write_bytes(raw)
        self.digest = hashlib.sha256(raw).hexdigest()

    def package(self, files, entries=None):
        self.metadata(files)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
                for name, data, mode, extra in entries or [(k,v,0o100644,b"") for k,v in files.items()]:
                    entry = zipfile.ZipInfo(name)
                    entry.create_system = 3
                    entry.external_attr = mode << 16
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    entry.extra = extra
                    z.writestr(entry, data)

    def command(self, *, archive=None, manifest=None, digest=None, dest=None):
        result = subprocess.run([sys.executable, "-I", "-S", "-B", str(SCRIPT),
                                 "--archive", str(archive or self.archive),
                                 "--manifest", str(manifest or self.manifest),
                                 "--manifest-sha256", digest or self.digest,
                                 "--destination", str(dest or self.dest)],
                                cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=15, env={"PATH": os.defpath})
        return result, json.loads(result.stdout)

    def assert_hold(self, **args):
        process, result = self.command(**args)
        self.assertEqual(process.returncode, 3, process.stderr)
        self.assertEqual(result["status"], "HOLD_NO_DESTINATION_CREATED")
        self.assertFalse(result["operational_authority"])

    def test_actual_staging_private_readback_and_no_overwrite(self):
        before = (self.archive.read_bytes(), self.manifest.read_bytes())
        result, record = self.command()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((record["status"], record["files"]), ("STAGED_SOURCE_BYTES_MATCH", 3))
        self.assertEqual(record["start"], "HOLD_CURRENT_START")
        self.assertFalse(record["operational_authority"])
        self.assertTrue(check.inspect_distribution(str(self.dest), str(self.manifest), self.digest))
        self.assertEqual(stat.S_IMODE(self.dest.stat().st_mode), 0o700)
        for name, raw in self.original.items():
            path = self.dest / name
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(path.stat().st_nlink, 1)
        self.assertEqual((self.archive.read_bytes(), self.manifest.read_bytes()), before)
        self.assert_hold()
        self.assertTrue(check.inspect_distribution(str(self.dest), str(self.manifest), self.digest))

    def test_existing_empty_and_link_never_adopted(self):
        self.dest.mkdir()
        self.assert_hold()
        self.assertEqual(list(self.dest.iterdir()), [])
        other = self.root / "outside"
        other.mkdir()
        link = self.root / "link"
        link.symlink_to(other, target_is_directory=True)
        self.assert_hold(dest=link)
        self.assertEqual(list(other.iterdir()), [])

    def test_wrong_digest_and_same_length_payload_tamper_no_destination(self):
        self.assert_hold(digest="0"*64)
        self.assertFalse(self.dest.exists())
        wrong = dict(self.original, **{"README.md": b"X"*len(self.original["README.md"])})
        self.package(self.original, [(k,v,0o100644,b"") for k,v in wrong.items()])
        self.assert_hold()
        self.assertFalse(self.dest.exists())

    def test_duplicate_traversal_extra_symlink_and_hardlink_metadata(self):
        valid = [(k,v,0o100644,b"") for k,v in self.original.items()]
        for entries in (
            valid + [valid[0]],
            valid + [("../escape.txt", b"no", 0o100644, b"")],
            valid + [("unexpected.txt", b"no", 0o100644, b"")],
            [(k,v,0o120777 if k == "README.md" else m,e) for k,v,m,e in valid],
            [(k,v,m,b"\x01\x99\x00\x00" if k == "README.md" else e) for k,v,m,e in valid],
            valid + [("nested/", b"", 0o040755, b"")],
        ):
            with self.subTest(entries=len(entries)):
                self.package(self.original, entries)
                self.assert_hold()
                self.assertFalse(self.dest.exists())
                self.assertFalse((self.root / "escape.txt").exists())

    def test_manifest_case_collision_path_collision_and_ratio(self):
        for files in (
            {"a.txt":b"x","A.txt":b"y"},
            {"a":b"x","a/b":b"y"},
            {"../outside.txt":b"x"},
            {"bomb.txt":b"0"*1000000},
        ):
            with self.subTest(names=tuple(files)):
                self.package(files)
                self.assert_hold()
                self.assertFalse(self.dest.exists())

    def test_input_symlink_hardlink_and_parent_alias(self):
        link = self.root / "zip-link"
        link.symlink_to(self.archive)
        self.assert_hold(archive=link)
        link.unlink()
        os.link(self.archive, link)
        self.assert_hold(archive=link)
        link.unlink()
        other = self.root / "parent"
        other.mkdir()
        link.symlink_to(other, target_is_directory=True)
        self.assert_hold(dest=link/"new")
        self.assertFalse((other/"new").exists())
        self.assertFalse(self.dest.exists())

    def test_trailing_data_or_prefix_not_canonical_zip(self):
        raw = self.archive.read_bytes()
        for bad in (raw+b"trailing", b"prefix"+raw):
            self.archive.write_bytes(bad)
            self.assert_hold()
            self.assertFalse(self.dest.exists())

    def test_interrupted_write_retains_only_own_partial_no_replay(self):
        marker = self.root / "untouched"
        marker.write_bytes(b"untouched")
        original = stage._verify_member
        def fail(zf, entry, expected, output=None):
            if output is not None:
                raise KeyboardInterrupt()
            return original(zf, entry, expected, output)
        # Test-only bypass existing import guard because unrelated test modules
        # can already be imported in this process. No runtime is called.
        with patch.object(stage, "_platform", return_value=True), \
             patch.object(stage, "_verify_member", side_effect=fail):
            record = stage.stage(str(self.archive), str(self.manifest), self.digest, str(self.dest))
        self.assertEqual(record["status"], "HOLD_PARTIAL_DESTINATION_RETAINED_NO_RETRY")
        self.assertEqual(record["cleanup"], "NO_AUTOMATIC_DELETION")
        self.assertTrue(self.dest.is_dir())
        self.assertEqual(marker.read_bytes(), b"untouched")
        self.assert_hold()

    def creation_boundary(self, mode):
        # Isolated real stage entry: no patched platform or mkdir. Python's
        # line tracer injects an interruption or competing mkdir at the exact
        # boundary of the actual exclusive syscall in our own temp fixture.
        child = r'''import inspect,json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from tools.operator_rehearsal import stage_portable_source as stage
archive,manifest,digest,dest,mode=sys.argv[2:];dest=Path(dest)
assert stage._platform()
lines,start=inspect.getsourcelines(stage._stage)
line=next(start+i for i,v in enumerate(lines) if (v.strip()=='on_created()' if mode=='interrupt' else v.strip().startswith('os.mkdir(dest.name')))
hits=[]
def trace(frame,event,arg):
    if frame.f_code is stage._stage.__code__ and event=='line' and frame.f_lineno==line:
        hits.append(True)
        if mode=='interrupt':
            assert dest.is_dir() and not list(dest.iterdir())
            raise KeyboardInterrupt
        dest.mkdir(mode=0o700)
        (dest/'other-owner.txt').write_bytes(b'leave intact')
    return trace
sys.addaudithook(stage._audit)
try:
    sys.settrace(trace)
    record=stage.stage(archive,manifest,digest,str(dest))
finally:sys.settrace(None)
assert hits==[True]
print(json.dumps(record,sort_keys=True))
sys.exit(0 if record['status']=='STAGED_SOURCE_BYTES_MATCH' else 3)
'''
        result=subprocess.run([sys.executable,"-I","-S","-B","-c",child,str(ROOT),
                               str(self.archive),str(self.manifest),self.digest,str(self.dest),mode],
                              capture_output=True,text=True,timeout=15,env={"PATH":os.defpath})
        self.assertEqual(result.returncode,3,result.stderr)
        return json.loads(result.stdout)

    def test_interrupt_after_actual_mkdir_before_success_callback_is_unknown_no_retry(self):
        before=self.archive.read_bytes(),self.manifest.read_bytes()
        record=self.creation_boundary("interrupt")
        self.assertEqual(record["status"],"HOLD_DESTINATION_CREATION_UNCONFIRMED_NO_RETRY")
        self.assertEqual(record["reason"],"CREATION_OUTCOME_UNCONFIRMED")
        self.assertEqual(record["cleanup"],"NO_AUTOMATIC_DELETION")
        self.assertFalse(record["operational_authority"])
        self.assertTrue(self.dest.is_dir());self.assertEqual(list(self.dest.iterdir()),[])
        self.assertEqual((self.archive.read_bytes(),self.manifest.read_bytes()),before)
        self.assert_hold();self.assertEqual(list(self.dest.iterdir()),[])

    def test_late_competing_directory_is_existing_conflict_never_adopted(self):
        record=self.creation_boundary("conflict")
        self.assertEqual(record["status"],"HOLD_NO_DESTINATION_CREATED")
        self.assertEqual(record["reason"],"DESTINATION_EXISTS")
        self.assertFalse(record["operational_authority"])
        self.assertEqual([p.name for p in self.dest.iterdir()],["other-owner.txt"])
        self.assertEqual((self.dest/"other-owner.txt").read_bytes(),b"leave intact")
        self.assert_hold();self.assertEqual((self.dest/"other-owner.txt").read_bytes(),b"leave intact")

    def test_private_parent_and_known_profile_exclusion(self):
        unsafe = self.root / "shared"
        unsafe.mkdir(mode=0o777)
        unsafe.chmod(0o777)
        self.assert_hold(dest=unsafe/"new")
        profile = self.root / "NAZERA"
        profile.mkdir()
        self.assert_hold(dest=profile/"new")
        self.assertFalse((profile/"new").exists())

    def test_platform_hold_before_any_archive_or_write(self):
        with patch.object(stage, "_platform", return_value=False), \
             patch.object(stage, "_paths", side_effect=AssertionError("paths")) as path:
            result = stage.stage("a", "m", "d", "output")
        path.assert_not_called()
        self.assertTrue(result["status"].startswith("HOLD_"))
        self.assertFalse(result["operational_authority"])


if __name__ == "__main__":
    unittest.main()
