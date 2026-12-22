"""Read-only diagnostic regressions on temporary owned fixture trees only."""
from dataclasses import replace
import hashlib
import ctypes
import errno
import fcntl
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
        self.original_open = os.open
        self.original_stat = os.stat
        self.syscalls = []
        self.failure = None
        self.before_open = None
        self.binding = patch.object(d, "_syscall", return_value=self.fake_syscall)
        self.binding.start()
        self.addCleanup(self.binding.stop)

    def fake_syscall(self, number, dirfd, path, how_pointer, size):
        # Model only Linux UAPI on our private tree. Real openat2 is exercised
        # exactly once in the separately labelled benign test below.
        self.assertIs(type(number), ctypes.c_long)
        self.assertIs(type(dirfd), ctypes.c_int)
        self.assertIs(type(path), ctypes.c_char_p)
        self.assertIs(type(size), ctypes.c_size_t)
        self.assertEqual((number.value,size.value),(437,24))
        self.assertEqual((d._OpenHow.flags.offset,d._OpenHow.mode.offset,d._OpenHow.resolve.offset),(0,8,16))
        how = ctypes.cast(how_pointer, ctypes.POINTER(d._OpenHow)).contents
        self.assertEqual((how.mode,how.resolve),(0,0x0d))
        relative = path.value.decode("ascii")
        self.assertIn(relative,d._PREFIXES)
        self.assertEqual(d._identity(os.fstat(dirfd.value)),d._identity(os.fstat(self.fd)))
        self.syscalls.append((relative,how.flags,how.resolve))
        if self.failure:
            failure = self.failure(relative,how.flags)
            if failure is not None:
                ctypes.set_errno(failure)
                return -1
        if self.before_open:
            self.before_open(relative,how.flags)
        # Test-only mock performs no-follow stat of every prefix before opening
        # on the private fixture. This is NOT a native mount-crossing proof.
        parts = relative.split("/")
        try:
            for i in range(1,len(parts)+1):
                info = self.original_stat("/".join(parts[:i]),dir_fd=dirfd.value,follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):
                    ctypes.set_errno(errno.ELOOP)
                    return -1
            return self.original_open(relative,how.flags,dir_fd=dirfd.value)
        except OSError as exc:
            ctypes.set_errno(exc.errno or errno.EIO)
            return -1

    def expected_root(self):
        return d._identity(os.fstat(self.fd))

    def inspect(self, spec):
        return d._inspect_at(self.fd,spec,self.expected_root())

    def specs(self, specs):
        return d._inspect_specs(self.fd,specs,self.expected_root())

    def write(self, entry, raw, executable=False):
        target = self.root / entry.path[1:]
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o700 if executable else 0o600)
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw)
        return target, spec_for(entry, raw)

    def hold(self, spec, reason=None):
        result = self.inspect(spec)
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

    def test_mock_resolver_real_descriptor_hash_of_private_elf_fixture(self):
        raw = elf()
        path, spec = self.write(PYTHON, raw, executable=True)
        obs = self.inspect(spec)
        self.assertEqual(obs.status,"OBSERVED_ONLY")
        self.assertEqual(obs.sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(obs.size,len(raw))
        self.assertEqual(obs.object_id, str(path.stat().st_dev)+":"+str(path.stat().st_ino))
        self.assertEqual(obs.link_count,1)
        self.assertEqual(path.read_bytes(),raw)

    def test_mock_resolver_real_descriptor_utf8_source_fixture(self):
        raw = "x = 'test \u00e9'\n".encode()
        path,spec = self.write(SOURCE,raw)
        obs = self.inspect(spec)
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
            self.hold(spec_for(SOURCE,b"x=1\n"),"openat2_refused_ELOOP")

    def test_ancestor_symlink_refused_no_follow(self):
        parent=self.root/"usr"
        parent.mkdir()
        substitute=self.root/"fixture-bin"
        substitute.mkdir()
        (substitute/"python3.14").write_bytes(elf())
        (parent/"bin").symlink_to(substitute,target_is_directory=True)
        self.hold(spec_for(PYTHON,elf()),"openat2_refused_ELOOP")

    def test_hardlink_rejected(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        os.link(target,self.root/"second-link")
        self.hold(spec,"file_type_owner_device_link_or_size_mismatch")

    def test_unknown_alias_and_path_refused_without_fd_access(self):
        for path in ("/usr/bin/true","/home/unnamed","/mnt/c/file","/usr/bin/../bin/python3.14","/etc/passwd"):
            with self.subTest(path=path), patch("tools.wsl_pf02_diagnostic._check_root",side_effect=AssertionError("no fd access")):
                self.hold(replace(PYTHON,path=path),"unknown_path_or_invalid_spec")

    def test_oversized_spec_refused_before_fd_access(self):
        with patch("tools.wsl_pf02_diagnostic._check_root",side_effect=AssertionError("no fd access")):
            self.hold(replace(PYTHON,size=d.MAX_FILE_BYTES+1),"unknown_path_or_invalid_spec")

    def test_aggregate_read_limit_and_duplicate_path_refused(self):
        specs=tuple(replace(row,size=d.MAX_FILE_BYTES) for row in d.PROFILE[:3])
        with patch("tools.wsl_pf02_diagnostic._inspect_at",side_effect=AssertionError("no read")):
            result=self.specs(specs)
            duplicate=self.specs((PYTHON,PYTHON))
        for report in (result,duplicate):
            self.assertEqual(report.status,"HOLD")
            self.assertEqual(report.plan.native_admission,"NO_NATIVE_ADMISSION")

    def test_file_replaced_between_stat_and_open_even_same_bytes(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        replacement=target.with_name("replacement")
        replacement.write_bytes(b"x=1\n")
        def swapped(relative,flags):
            if relative==spec.path[1:] and not flags & os.O_PATH:
                replacement.replace(target)
        self.before_open=swapped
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
            self.hold(spec,"openat2_refused_ENOENT") # rooted relookup detects missing leaf after ancestor replacement

    def test_exact_descriptor_mode_owner_and_link_mismatch(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        inode=target.stat().st_ino
        original=os.fstat
        names=("st_dev","st_ino","st_mode","st_uid","st_gid","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
        for field,value in (("st_mode",stat.S_IFREG|0o666),("st_uid",target.stat().st_uid+1),
                            ("st_gid",target.stat().st_gid+1),("st_nlink",2)):
            def changed(fd):
                actual=original(fd)
                if actual.st_ino!=inode or fcntl.fcntl(fd,fcntl.F_GETFL) & os.O_PATH:
                    return actual
                values={name:getattr(actual,name) for name in names}
                values[field]=value
                return SimpleNamespace(**values)
            with self.subTest(field=field),patch("tools.wsl_pf02_diagnostic.os.fstat",side_effect=changed):
                self.hold(spec,"file_replaced_before_read")

    def test_device_mismatch_refused_without_data_open(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        original=d._stat_at
        def other_device(parent,leaf):
            actual=original(parent,leaf)
            if leaf=="usr":
                return SimpleNamespace(st_mode=actual.st_mode,st_dev=actual.st_dev+1,st_uid=actual.st_uid)
            return actual
        with patch("tools.wsl_pf02_diagnostic._stat_at",side_effect=other_device):
            self.hold(spec,"directory_type_owner_or_device_mismatch")
        self.assertEqual(self.syscalls,[("usr",os.O_PATH|os.O_CLOEXEC,13)])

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
            self.assertEqual(self.inspect(spec).status,"OBSERVED_ONLY")
        self.assertEqual(counts,[d.CHUNK_BYTES,10,1])

    def test_abort_profile_after_first_refusal(self):
        _,spec=self.write(PYTHON,elf(),executable=True)
        first=replace(spec,sha256="0"*64)
        with patch("tools.wsl_pf02_diagnostic._inspect_at", wraps=d._inspect_at) as inspect:
            report=self.specs((first,SOURCE))
        self.assertEqual(inspect.call_count,1)
        self.assertEqual(report.status,"HOLD")
        self.assertEqual(len(report.objects),1)

    def test_partial_profile_not_admissible_even_matching_fixture(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        report=self.specs((spec,))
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

    def test_canonical_candidate_not_plan_and_no_closure(self):
        from tools import wsl_pf02_contract as c
        obs=tuple(d.ObjectObservation(row.path,"OBSERVED_ONLY","fixture-only",
                     row.size,row.sha256,"1:"+str(i+1),0o755,1)
                  for i,row in enumerate(d.PROFILE))
        plan=d._compatibility(d.PROFILE,obs)
        self.assertEqual(plan.canonical_layout,c.PF02_CANONICAL13)
        self.assertEqual(plan.canonical_status,"HOLD")
        self.assertEqual(len(plan.canonical_artifacts),13)
        self.assertEqual(plan.canonical_mount_targets,
                         tuple((row.path,"/"+row.path) for row in plan.canonical_artifacts))
        self.assertEqual(plan.canonical_alias_candidates,c.CANONICAL_ALIASES)
        self.assertTrue(plan.canonical_root_read_only_required)
        self.assertFalse(plan.closure_exhaustive)
        self.assertEqual(plan.native_admission,"NO_NATIVE_ADMISSION")
        self.assertNotIsInstance(plan,c.Plan)
        self.assertTrue(all(target.startswith("/runtime/") for _,target in plan.mount_targets))
        self.assertEqual(d._compatibility(d.PROFILE,obs[:-1]).canonical_artifacts,())
        wrong=(replace(obs[0],sha256="0"*64),)+obs[1:]
        self.assertEqual(d._compatibility(d.PROFILE,wrong).canonical_alias_candidates,())

    def test_duplicate_identity_not_a_complete_profile(self):
        obs=tuple(d.ObjectObservation(row.path,"OBSERVED_ONLY","fixture-only",
                    row.size,row.sha256,"1:1",0o755,1) for row in d.PROFILE)
        plan=d._compatibility(d.PROFILE,obs)
        self.assertEqual(plan.status,"HOLD")
        self.assertIn("PROFILE_INCOMPLETE_OR_MISMATCH",plan.blockers)
        self.assertFalse(plan.observed_artifacts)

    def test_every_prefix_and_leaf_rechecked_with_exact_resolve_and_no_fallback(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        with patch.object(d.os,"open",side_effect=AssertionError("no fallback")):
            self.assertEqual(self.inspect(spec).status,"OBSERVED_ONLY")
        leaf=spec.path[1:]
        prefixes=["/".join(leaf.split("/")[:i]) for i in range(1,len(leaf.split("/"))+1)]
        expected=[]
        for prefix in prefixes[:-1]:
            expected.extend([(prefix,os.O_PATH|os.O_CLOEXEC,13),
                (prefix,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,13)])
        expected.extend([(leaf,os.O_PATH|os.O_CLOEXEC,13),
                         (leaf,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,13)])
        expected.extend((p,os.O_PATH|os.O_CLOEXEC,13) for p in reversed(prefixes))
        self.assertEqual(self.syscalls,expected)

    def test_same_device_bind_model_denied_before_data_read(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        self.assertEqual(target.stat().st_dev,self.root.stat().st_dev)
        for prefix in ("usr","usr/lib",spec.path[1:]):
            with self.subTest(prefix=prefix):
                self.syscalls.clear()
                self.failure=lambda path,flags: errno.EXDEV if path==prefix else None
                with patch.object(d.os,"read",side_effect=AssertionError("no content")), \
                     patch.object(d.os,"open",side_effect=AssertionError("no fallback")):
                    self.hold(spec,"openat2_refused_EXDEV")
                self.assertEqual(self.syscalls[-1][0],prefix)

    def test_mount_crossing_between_metadata_and_data_open_denied(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        self.failure=lambda path,flags: errno.EXDEV if path==spec.path[1:] and not flags & os.O_PATH else None
        with patch.object(d.os,"read",side_effect=AssertionError("no content")), \
             patch.object(d.os,"open",side_effect=AssertionError("no fallback")):
            self.hold(spec,"openat2_refused_EXDEV")

    def test_all_kernel_errors_hold_without_retry_or_fallback(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        for code in (errno.ENOSYS,errno.EINVAL,errno.EROFS,errno.ELOOP,errno.EAGAIN,
                     errno.EPERM,errno.EIO,errno.E2BIG,0,9999):
            with self.subTest(code=code):
                self.syscalls.clear()
                self.failure=lambda path,flags: code
                label=errno.errorcode.get(code,"UNKNOWN")
                with patch.object(d.os,"read",side_effect=AssertionError("no content")), \
                     patch.object(d.os,"open",side_effect=AssertionError("no fallback")):
                    self.hold(spec,"openat2_refused_"+label)
                self.assertEqual(len(self.syscalls),1)

    def test_abi_incompatibility_and_missing_symbol_hold_before_read(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        for context,reason in (
            (patch.object(d.os,"uname",return_value=SimpleNamespace(machine="aarch64")),"openat2_unsupported_abi"),
            (patch.object(d.os,"O_NOFOLLOW",0),"openat2_unsupported_abi"),
            (patch.object(d,"_syscall",side_effect=AttributeError("missing")),"openat2_binding_unavailable")):
            with context, patch.object(d.os,"read",side_effect=AssertionError("no content")), \
                 patch.object(d.os,"open",side_effect=AssertionError("no fallback")):
                self.hold(spec,reason)
        self.assertEqual(self.syscalls,[])

    def test_unbound_and_stale_root_zero_resolution(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        before=self.expected_root()
        (self.root/"changed").mkdir()
        with patch.object(d.os,"read",side_effect=AssertionError("no content")), \
             patch.object(d.os,"open",side_effect=AssertionError("no fallback")):
            self.assertEqual(d.inspect_profile().status,"HOLD")
            self.assertEqual(d._inspect_at(self.fd,spec,None).reason,"independent_root_evidence_required")
            self.assertEqual(d._inspect_at(self.fd,spec,before).reason,"stale_or_untrusted_root")
            self.assertEqual(d._inspect_specs(self.fd,(spec,),before).status,"HOLD")
        self.assertEqual(self.syscalls,[])

    def test_root_changes_before_read_hold(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        def changed(relative,flags):
            if relative==spec.path[1:] and not flags & os.O_PATH:
                (self.root/"unexpected").mkdir()
        self.before_open=changed
        with patch.object(d.os,"read",side_effect=AssertionError("no content")):
            self.hold(spec,"stale_or_untrusted_root")

    def test_root_duplicate_pinned_for_profile(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        with patch.object(d,"_inspect_at",wraps=d._inspect_at) as inspect:
            report=self.specs((spec,))
        pinned,_,expected=inspect.call_args.args
        self.assertNotEqual(pinned,self.fd)
        self.assertEqual(expected,self.expected_root())
        self.assertEqual(report.objects[0].status,"OBSERVED_ONLY")
        with self.assertRaises(OSError):
            os.fstat(pinned)
        os.fstat(self.fd)

    def test_single_benign_native_openat2_private_fixture(self):
        target,spec=self.write(SOURCE,b"x=1\n")
        self.binding.stop()
        try:
            if not d._supported():
                self.skipTest("NOT_RUN: unsupported cloud ABI")
            try:
                fd=d._openat2(self.fd,spec.path[1:],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
            except d._Refused as exc:
                if str(exc) in ("openat2_refused_ENOSYS","openat2_refused_EPERM",
                                "openat2_refused_EACCES","openat2_refused_EINVAL",
                                "openat2_binding_unavailable"):
                    self.skipTest("NOT_RUN: "+str(exc))
                raise
            try:
                self.assertEqual(d._identity(os.fstat(fd)),d._identity(target.stat()))
                self.assertFalse(os.get_inheritable(fd))
                self.assertEqual(os.read(fd,5),b"x=1\n")
            finally:
                os.close(fd)
        finally:
            self.binding.start()

    def test_no_launch_port_or_workload_effect(self):
        _,spec=self.write(SOURCE,b"x=1\n")
        with patch("tools.wsl_pf02_diagnostic.os.system",side_effect=AssertionError("forbidden")) as execute:
            report=self.specs((spec,))
        execute.assert_not_called()
        self.assertEqual(report.mode,"PF02_DIAGNOSTIC_ONLY")
        self.assertEqual(report.physical_boundary,"HOLD_EXTERNAL_BOUNDARY")
        self.assertEqual(report.native_admission,"NO_NATIVE_ADMISSION")
        self.assertFalse(any(hasattr(d,name) for name in ("run","launch","OuterSupervisor","SessionAuthority","ProofVerifier")))


if __name__ == "__main__":
    unittest.main()
