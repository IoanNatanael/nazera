"""Read-only diagnostic regressions on temporary owned fixture trees only."""
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import stat
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import wsl_pf02_diagnostic as d


PYTHON = d.PROFILE[0]
SOURCE = next(row for row in d.PROFILE if row.path.endswith("encodings/aliases.py"))


def elf(kind=3, machine=62):
    header = bytearray(64)
    header[:7] = b"\x7fELF\x02\x01\x01"
    struct.pack_into("<HHI", header, 16, kind, machine, 1)
    return bytes(header)


def spec_for(row, raw):
    return replace(row, size=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class InspectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        self.addCleanup(os.close, self.fd)

    def write(self, entry, raw, executable=False):
        target = self.root / entry.path[1:]
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o700 if executable else 0o600)
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw)
        return target, spec_for(entry, raw)

    def hold(self, spec, reason=None):
        result = d._inspect_at(self.fd, spec)
        self.assertEqual(result.status, "HOLD")
        if reason is not None:
            self.assertEqual(result.reason, reason)
        self.assertIsNone(result.sha256)
        return result

    def test_profile_exact_observed_13_paths_and_sizes(self):
        self.assertEqual(len(d.PROFILE), 13)
        self.assertEqual(sum(row.size for row in d.PROFILE),11590679)
        self.assertEqual(len({row.path for row in d.PROFILE}),13)
        self.assertTrue(all(d._valid_spec(row) for row in d.PROFILE))
        self.assertTrue(all(path not in {row.path for row in d.PROFILE}
                            for path,_ in d.OBSERVED_ALIASES))

    def test_real_descriptor_hash_of_private_elf_fixture(self):
        raw = elf()
        path, spec = self.write(PYTHON, raw, executable=True)
        obs = d._inspect_at(self.fd,spec)
        self.assertEqual(obs.status,"OBSERVED_ONLY")
        self.assertEqual(obs.sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(obs.size,len(raw))
        self.assertEqual(obs.object_id, str(path.stat().st_dev)+":"+str(path.stat().st_ino))
        self.assertEqual(obs.link_count,1)
        self.assertEqual(path.read_bytes(),raw)

    def test_real_descriptor_utf8_source_fixture(self):
        raw = "x = 'test \u00e9'\n".encode()
        path,spec = self.write(SOURCE,raw)
        obs = d._inspect_at(self.fd,spec)
        self.assertEqual(obs.status,"OBSERVED_ONLY")
        self.assertEqual(obs.sha256,spec.sha256)
        self.assertEqual(path.read_bytes(),raw)

    def test_mismatch_hash_same_size_holds(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        self.hold(replace(spec,sha256="0"*64),"sha256_mismatch")

    def test_mismatch_size_denied_before_read(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        with patch("tools.wsl_pf02_diagnostic.os.read",side_effect=AssertionError("must not read")):
            self.hold(replace(spec,size=spec.size+1),"file_type_owner_device_link_or_size_mismatch")

    def test_wrong_elf_format_and_machine(self):
        _,spec=self.write(PYTHON,elf(machine=183),executable=True)
        self.hold(spec,"unexpected_file_format")

    def test_nonexecutable_runtime_file_denied(self):
        _,spec=self.write(PYTHON,elf())
        self.hold(spec,"file_type_owner_device_link_or_size_mismatch")

    def test_python_source_binary_or_invalid_utf8(self):
        _,spec=self.write(SOURCE,b"\xff")
        self.hold(spec,"descriptor_or_read_uncertain")

    def test_python_source_nul_rejected(self):
        _,spec=self.write(SOURCE,b"x\0")
        self.hold(spec,"nontext_source")

    def test_directory_in_place_of_file_denied(self):
        target=self.root/SOURCE.path[1:]
        target.mkdir(parents=True)
        self.hold(spec_for(SOURCE,b"x"),"file_type_owner_device_link_or_size_mismatch")

    def test_file_symlink_refused_no_follow(self):
        target=self.root/SOURCE.path[1:]
        target.parent.mkdir(parents=True)
        other=self.root/"fixture-target"
        other.write_bytes(b"x=1\n")
        target.symlink_to(other)
        with patch("tools.wsl_pf02_diagnostic.os.read",side_effect=AssertionError("must not read")):
            self.hold(spec_for(SOURCE,b"x=1\n"),"file_type_owner_device_link_or_size_mismatch")

    def test_ancestor_symlink_refused_no_follow(self):
        parent=self.root/"usr"
        parent.mkdir()
        substitute=self.root/"fixture-bin"
        substitute.mkdir()
        (substitute/"python3.14").write_bytes(elf())
        (parent/"bin").symlink_to(substitute,target_is_directory=True)
        self.hold(spec_for(PYTHON,elf()),"directory_type_owner_or_device_mismatch")

    def test_hardlink_rejected(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        os.link(target,self.root/"second-link")
        self.hold(spec,"file_type_owner_device_link_or_size_mismatch")

    def test_unknown_alias_and_path_refused_without_fd_access(self):
        for path in ("/usr/bin/true","/home/unnamed","/mnt/c/file","/usr/bin/../bin/python3.14","/etc/passwd"):
            with self.subTest(path=path), patch("tools.wsl_pf02_diagnostic.os.fstat",side_effect=AssertionError("no fd access")):
                self.hold(replace(PYTHON,path=path),"unknown_path_or_invalid_spec")

    def test_oversized_spec_refused_before_fd_access(self):
        with patch("tools.wsl_pf02_diagnostic.os.fstat",side_effect=AssertionError("no fd access")):
            self.hold(replace(PYTHON,size=d.MAX_FILE_BYTES+1),"unknown_path_or_invalid_spec")

    def test_aggregate_read_limit_and_duplicate_path_refused(self):
        specs=tuple(replace(row,size=d.MAX_FILE_BYTES) for row in d.PROFILE[:3])
        with patch("tools.wsl_pf02_diagnostic._inspect_at",side_effect=AssertionError("no read")):
            result=d._inspect_specs(self.fd,specs)
            duplicate=d._inspect_specs(self.fd,(PYTHON,PYTHON))
        for report in (result,duplicate):
            self.assertEqual(report.status,"HOLD")
            self.assertEqual(report.plan.native_admission,"NO_NATIVE_ADMISSION")

    def test_file_replaced_between_stat_and_open_even_same_bytes(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        replacement=target.with_name("replacement")
        replacement.write_bytes(b"x=1\n")
        original=os.open
        def swapped(leaf,flags,*args,**kwargs):
            if leaf==target.name:
                replacement.replace(target)
            return original(leaf,flags,*args,**kwargs)
        with patch("tools.wsl_pf02_diagnostic.os.open",side_effect=swapped):
            self.hold(spec,"file_replaced_before_read")

    def test_file_mutated_during_hash_same_size(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        original=os.read
        changed=False
        def read(fd,count):
            nonlocal changed
            raw=original(fd,count)
            if raw and not changed:
                changed=True
                target.write_bytes(b"x=2\n")
            return raw
        with patch("tools.wsl_pf02_diagnostic.os.read",side_effect=read):
            self.hold(spec,"file_changed_during_read")

    def test_file_replaced_during_read_even_same_bytes(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        replacement=target.with_name("replacement")
        replacement.write_bytes(b"x=1\n")
        original=os.read
        changed=False
        def read(fd,count):
            nonlocal changed
            raw=original(fd,count)
            if raw and not changed:
                changed=True
                replacement.replace(target)
            return raw
        with patch("tools.wsl_pf02_diagnostic.os.read",side_effect=read):
            self.hold(spec,"file_changed_during_read")

    def test_ancestor_replaced_during_read(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        parent=target.parent
        original=os.read
        changed=False
        def read(fd,count):
            nonlocal changed
            raw=original(fd,count)
            if raw and not changed:
                changed=True
                parent.rename(parent.with_name("moved-fixture"))
                parent.mkdir()
            return raw
        with patch("tools.wsl_pf02_diagnostic.os.read",side_effect=read):
            self.hold(spec,"ancestor_changed_during_read")

    def test_exact_descriptor_mode_owner_and_link_mismatch(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        inode=target.stat().st_ino
        original=os.fstat
        names=("st_dev","st_ino","st_mode","st_uid","st_gid","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
        for field,value in (("st_mode",stat.S_IFREG|0o666),("st_uid",target.stat().st_uid+1),
                            ("st_gid",target.stat().st_gid+1),("st_nlink",2)):
            def changed(fd):
                actual=original(fd)
                if actual.st_ino!=inode:
                    return actual
                values={name:getattr(actual,name) for name in names}
                values[field]=value
                return SimpleNamespace(**values)
            with self.subTest(field=field),patch("tools.wsl_pf02_diagnostic.os.fstat",side_effect=changed):
                self.hold(spec,"file_replaced_before_read")

    def test_device_mismatch_refused_without_open(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        original=d._stat_at
        def other_device(parent,leaf):
            actual=original(parent,leaf)
            if leaf=="usr":
                return SimpleNamespace(st_mode=actual.st_mode,st_dev=actual.st_dev+1,st_uid=actual.st_uid)
            return actual
        with patch("tools.wsl_pf02_diagnostic._stat_at",side_effect=other_device):
            self.hold(spec,"directory_type_owner_or_device_mismatch")

    def test_file_growth_and_short_read_refused(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        original=os.read
        changed=False
        def grow(fd,count):
            nonlocal changed
            raw=original(fd,count)
            if raw and not changed:
                changed=True
                with target.open("ab") as stream:
                    stream.write(b"x")
            return raw
        with patch("tools.wsl_pf02_diagnostic.os.read",side_effect=grow):
            self.hold(spec,"file_grew")
        target.write_bytes(b"x=1\n")
        with patch("tools.wsl_pf02_diagnostic.os.read",return_value=b""):
            self.hold(spec,"short_or_excess_read")

    def test_chunk_reads_bounded_and_exact(self):
        raw=b"x"* (d.CHUNK_BYTES+10)
        _,spec=self.write(SOURCE,raw)
        original=os.read
        counts=[]
        def read(fd,count):
            counts.append(count)
            return original(fd,count)
        with patch("tools.wsl_pf02_diagnostic.os.read",side_effect=read):
            self.assertEqual(d._inspect_at(self.fd,spec).status,"OBSERVED_ONLY")
        self.assertEqual(counts,[d.CHUNK_BYTES,10,1])

    def test_abort_profile_after_first_refusal(self):
        _,spec=self.write(PYTHON,elf(),executable=True)
        first=replace(spec,sha256="0"*64)
        with patch("tools.wsl_pf02_diagnostic._inspect_at", wraps=d._inspect_at) as inspect:
            report=d._inspect_specs(self.fd,(first,SOURCE))
        self.assertEqual(inspect.call_count,1)
        self.assertEqual(report.status,"HOLD")
        self.assertEqual(len(report.objects),1)

    def test_partial_profile_not_admissible_even_matching_fixture(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        report=d._inspect_specs(self.fd,(spec,))
        self.assertEqual(report.objects[0].status,"OBSERVED_ONLY")
        self.assertEqual(report.status,"HOLD")
        self.assertEqual(report.plan.status,"HOLD")
        self.assertEqual(report.native_admission,"NO_NATIVE_ADMISSION")
        self.assertFalse(report.plan.observed_artifacts)

    def test_full_reported_matches_still_hold_alias_closure_perimeter(self):
        # Fabricated observation metadata ONLY for plan validation, not a
        # claimed read of the actual public runtime/profile.
        obs=tuple(d.ObjectObservation(row.path,"OBSERVED_ONLY","fixture-only",
                     row.size,row.sha256,"1:"+str(i+1),0o755,1)
                  for i,row in enumerate(d.PROFILE))
        plan=d._compatibility(d.PROFILE,obs)
        self.assertEqual(plan.status,"HOLD")
        self.assertEqual(len(plan.observed_artifacts),13)
        self.assertEqual(len(plan.mount_targets),13)
        for blocker in ("PT_INTERP_ABSOLUTE_LIB64_NOT_IN_RUNTIME_LAYOUT",
                        "SONAME_AND_TRUE_ALIASES_UNRESOLVED",
                        "PYTHON_STDLIB_PREFIX_AND_ABSOLUTE_LAYOUT_UNRESOLVED",
                        "TRANSITIVE_RUNTIME_AND_MODULE_CLOSURE_UNPROVEN","ISOLATION_PERIMETER_UNPROVEN"):
            self.assertIn(blocker,plan.blockers)
        self.assertFalse(plan.closure_exhaustive)
        self.assertEqual(plan.native_admission,"NO_NATIVE_ADMISSION")
        self.assertEqual((plan.supervisor,plan.authority,plan.verifier),("HOLD","HOLD","HOLD"))
        self.assertTrue(all(target.startswith("/runtime/usr/") for _,target in plan.mount_targets))

    def test_duplicate_identity_not_a_complete_profile(self):
        obs=tuple(d.ObjectObservation(row.path,"OBSERVED_ONLY","fixture-only",
                    row.size,row.sha256,"1:1",0o755,1) for row in d.PROFILE)
        plan=d._compatibility(d.PROFILE,obs)
        self.assertEqual(plan.status,"HOLD")
        self.assertIn("PROFILE_INCOMPLETE_OR_MISMATCH",plan.blockers)
        self.assertFalse(plan.observed_artifacts)

    def test_no_launch_port_or_workload_effect(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        with patch("tools.wsl_pf02_diagnostic.os.system",side_effect=AssertionError("forbidden")) as execute:
            report=d._inspect_specs(self.fd,(spec,))
        execute.assert_not_called()
        self.assertEqual(report.mode,"PF02_DIAGNOSTIC_ONLY")
        self.assertEqual(report.physical_boundary,"HOLD_EXTERNAL_BOUNDARY")
        self.assertEqual(report.native_admission,"NO_NATIVE_ADMISSION")
        self.assertFalse(any(hasattr(d,name) for name in ("run","launch","OuterSupervisor","SessionAuthority","ProofVerifier")))


if __name__ == "__main__":
    unittest.main()
