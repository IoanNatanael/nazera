"""Offline compile and synthetic OS only. Never run the guest entrypoint."""
import ast
import ctypes
import errno
import hashlib
import json
import stat
import struct
import unittest
from dataclasses import replace
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from tools import wsl_pf02_staging_probe as p
from tools import wsl_pf02_diagnostic as d


def namespace():
    # Standalone definition load only: __main__ intentionally never invoked.
    module=ModuleType("nz098_mock")
    import sys
    sys.modules[module.__name__]=module
    exec(compile(p.build_script(),"<nz098-test>","exec"),module.__dict__)
    return module.__dict__


class FakeOS:
    name="posix"
    O_RDONLY=0
    O_DIRECTORY=0o200000
    O_NOFOLLOW=0o400000
    O_CLOEXEC=0o2000000
    O_NONBLOCK=0o4000
    O_PATH=0o10000000
    MFD_CLOEXEC=1
    MFD_ALLOW_SEALING=2
    F_ADD_SEALS=1
    F_GET_SEALS=2
    F_GETFD=3
    FD_CLOEXEC=1
    F_SEAL_SEAL=1
    F_SEAL_SHRINK=2
    F_SEAL_GROW=4
    F_SEAL_WRITE=8

    def __init__(self, g):
        self.g=g
        self.euid=self.egid=65534
        self.next=100
        self.fds={}
        self.closed=[]
        self.memory={}
        self.seals={}
        self.read_paths=[]
        self.created=[]
        self.events=[]
        self.fault=None
        self.fail_path=None
        self.source_bytes={}
        for i,row in enumerate(g["PROFILE"]):
            if row.kind=="PY_SOURCE":
                data=("fixture = "+str(i)+"\n").encode()
            else:
                h=bytearray(64)
                h[:7]=b"\x7fELF\x02\x01\x01"
                struct.pack_into("<HHI",h,16,3,62,1)
                data=bytes(h)+bytes([i])
            self.source_bytes[row.path[1:]]=data
        # Test-only alteration of generated namespace constants; never real
        # runtime bytes or a public configurable profile/launch entrypoint.
        rows=tuple((row.path,len(self.source_bytes[row.path[1:]]),
                    hashlib.sha256(self.source_bytes[row.path[1:]]).hexdigest(),row.kind)
                   for row in g["PROFILE"])
        g["PROFILE_ROWS"]=rows
        g["PROFILE"]=tuple(g["ProfileObject"](*row) for row in rows)
        g["EXPECTED_BYTES"]=sum(r[1] for r in rows)
        self.ids={path:i+1000 for i,path in enumerate(sorted(g["_PREFIXES"]))}

    def geteuid(self):
        return self.euid

    def getegid(self):
        return self.egid

    def alloc(self,path):
        fd=self.next
        self.next+=1
        self.fds[fd]=[path,0]
        return fd

    def open(self,path,flags):
        if path!="/" or flags!=self.O_DIRECTORY|self.O_NOFOLLOW|self.O_CLOEXEC:
            raise AssertionError("unexpected ordinary open")
        self.events.append(("root",path))
        return self.alloc("/")

    def syscall(self,number,root,path,how,size):
        relative=path.value.decode("ascii")
        h=ctypes.cast(how,ctypes.POINTER(self.g["_OpenHow"])).contents
        if number.value!=437 or size.value!=24 or h.mode!=0 or h.resolve!=13:
            raise AssertionError("unexpected ABI")
        if self.fds[root.value][0]!="/" or relative not in self.g["_PREFIXES"]:
            raise AssertionError("unapproved resolution")
        self.events.append(("resolve",relative))
        if self.fault=="mount" and relative==self.fail_path:
            ctypes.set_errno(errno.EXDEV)
            return -1
        if self.fault=="symlink" and relative==self.fail_path:
            ctypes.set_errno(errno.ELOOP)
            return -1
        return self.alloc(relative)

    def fstat(self,fd):
        path,_=self.fds[fd]
        if fd in self.memory:
            return self.metadata(2,fd,stat.S_IFREG|0o600,len(self.memory[fd]),1)
        if path in self.source_bytes:
            mode=stat.S_IFREG|0o755
            nlink=2 if self.fault=="link" and path==self.fail_path else 1
            r=self.metadata(1,self.ids[path],mode,len(self.source_bytes[path]),nlink)
            if self.fault=="owner" and path==self.fail_path:
                r.st_uid=65534
            if self.fault=="metadata" and path==self.fail_path and path in self.read_paths:
                r.st_ctime_ns+=1
            return r
        return self.metadata(1,self.ids.get(path,1),stat.S_IFDIR|0o755,0,2)

    @staticmethod
    def metadata(dev,ino,mode,size,nlink):
        return SimpleNamespace(st_dev=dev,st_ino=ino,st_mode=mode,st_uid=0,st_gid=0,
            st_nlink=nlink,st_size=size,st_mtime_ns=1,st_ctime_ns=1)

    def read(self,fd,count):
        path,offset=self.fds[fd]
        data=self.source_bytes[path]
        if offset==0:
            self.read_paths.append(path)
        chunk=data[offset:offset+count]
        self.fds[fd][1]+=len(chunk)
        if self.fault=="hash" and path==self.fail_path and chunk:
            return bytes([chunk[0]^1])+chunk[1:]
        if self.fault=="short" and path==self.fail_path:
            return b""
        return chunk

    def memfd_create(self,name,flags):
        if len(self.read_paths)!=13 or any(fd not in self.memory for fd in self.fds):
            raise AssertionError("staging before complete source cleanup")
        if flags!=self.MFD_CLOEXEC|self.MFD_ALLOW_SEALING:
            raise AssertionError("unexpected flags")
        if self.fault=="create" and len(self.created)==1:
            raise OSError(errno.ENOSPC,"no space")
        fd=self.alloc("memfd")
        self.memory[fd]=bytearray()
        self.created.append(fd)
        return fd

    def pwrite(self,fd,data,offset):
        if offset!=len(self.memory[fd]):
            raise AssertionError("nonsequential write")
        self.memory[fd].extend(data)
        return len(data)

    def pread(self,fd,count,offset):
        return bytes(self.memory[fd][offset:offset+count])

    def fcntl(self,fd,command,argument=None):
        if command==self.F_GETFD:
            return self.FD_CLOEXEC
        if command==self.F_ADD_SEALS:
            self.seals[fd]=argument
            return 0
        if command==self.F_GET_SEALS:
            return 0 if self.fault=="seal" else self.seals[fd]
        raise AssertionError("unexpected fcntl")

    def close(self,fd):
        if fd in self.closed:
            raise AssertionError("repeated close")
        self.closed.append(fd)
        self.fds.pop(fd)
        if self.fault=="close" and fd in self.memory and fd==self.created[0]:
            raise OSError(errno.EIO,"uncertain close")
        if self.fault=="source_close" and not self.created:
            raise OSError(errno.EIO,"uncertain source close")


class ProbeTests(unittest.TestCase):
    def fake(self):
        g=namespace()
        fake=FakeOS(g)
        g["os"]=fake
        g["_supported"]=lambda:True
        g["_syscall"]=lambda:fake.syscall
        g["_fcntl_module"]=lambda:fake
        return g,fake

    def test_fixed_ascii_compile_and_exact_profile_concordance(self):
        script=p.build_script()
        self.assertEqual(script,p.build_script())
        self.assertTrue(script.isascii())
        compile(script,"<fixed>","exec")
        rows=p._fixed_rows()
        self.assertEqual(tuple(r[0] for r in rows),tuple(r.path for r in d.PROFILE))
        self.assertEqual(len(rows),13)
        self.assertEqual(sum(r[1] for r in rows),11590679)
        imports=[a.name for node in ast.walk(ast.parse(script)) if isinstance(node,ast.Import)
                 for a in node.names]
        self.assertNotIn("subprocess",imports)
        self.assertNotIn("socket",imports)

    def test_tuple_allowlist_all_13_and_extra_rejected(self):
        g,f=self.fake()
        self.assertEqual(g["ALLOWED"],frozenset(r[0] for r in g["PROFILE_ROWS"]))
        self.assertTrue(all(r[0][1:] in g["_PREFIXES"] for r in g["PROFILE_ROWS"]))
        root=f.open("/",f.O_DIRECTORY|f.O_NOFOLLOW|f.O_CLOEXEC)
        for path in ("etc/passwd","usr/bin/true","usr/bin/../bin/gnutrue","/usr/bin/gnutrue"):
            with self.assertRaises(g["_Refused"]):
                g["_openat2"](root,path,f.O_PATH|f.O_CLOEXEC)
        self.assertEqual(f.events,[("root","/")])
        fake_owned=g["Owned"]()
        wrong=replace(g["PROFILE"][0],path="/etc/passwd")
        with self.assertRaises(g["ProbeError"]):
            g["read_source"](root,f.fstat(root),wrong,fake_owned)
        self.assertEqual(f.events,[("root","/")])
        f.close(root)

    def test_drift_rejected_at_builder_and_incomplete_zero_effect(self):
        with patch.object(d,"PROFILE",d.PROFILE[:-1]):
            with self.assertRaisesRegex(ValueError,"fixed_profile_drift"):
                p.build_script()
        g,f=self.fake()
        g["PROFILE"]=g["PROFILE"][:-1]
        report,rc=g["run_probe"]()
        self.assertEqual((rc,report["effects"]),(20,"ZERO_STAGING_EFFECTS"))
        self.assertEqual(f.events,[])

    def test_complete_ordered_profile_then_exact_seal_cleanup(self):
        g,f=self.fake()
        report,rc=g["run_probe"]()
        self.assertEqual((rc,report["status"]),(0,"DIAGNOSTIC_ONLY"))
        self.assertEqual(f.read_paths,[r.path[1:] for r in g["PROFILE"]])
        self.assertEqual(report["validated"],[r.path for r in g["PROFILE"]])
        self.assertEqual((report["attempted"],report["created"],report["sealed"]),(13,13,13))
        self.assertEqual(set(f.seals.values()),{15})
        self.assertEqual(report["cleanup"],"CLEAN")
        self.assertEqual((report["euid"],report["egid"]),(65534,65534))
        self.assertEqual(len(report["objects"]),13)
        for row,spec,fd in zip(report["objects"],g["PROFILE"],f.created):
            data=f.source_bytes[spec.path[1:]]
            self.assertEqual(row,{"path":spec.path,"size":len(data),
                "sha256":hashlib.sha256(data).hexdigest(),
                "source":[1,f.ids[spec.path[1:]]],"source_cleanup":"CLEAN",
                "memfd":[2,fd],"seals":15,"readback":True,"memfd_cleanup":"CLEAN"})
        self.assertFalse(f.fds)
        self.assertEqual(len(f.closed),len(set(f.closed)))
        with patch.object(p,"_fixed_rows",return_value=g["PROFILE_ROWS"]), \
                patch.object(p,"EXPECTED_BYTES",g["EXPECTED_BYTES"]):
            observed=p.inspect_capture(self.encode(report),b"",rc)
        self.assertEqual(observed["status"],"DIAGNOSTIC_ONLY")
        self.assertEqual(observed["objects"],report["objects"])

    def test_source_failures_never_begin_staging(self):
        for fault in ("hash","mount","symlink","link","owner","metadata","short"):
            with self.subTest(fault=fault):
                g,f=self.fake()
                f.fault=fault
                f.fail_path=g["PROFILE"][-1].path[1:]
                report,rc=g["run_probe"]()
                self.assertEqual((rc,report["attempted"],report["effects"]),(20,0,"ZERO_STAGING_EFFECTS"))
                self.assertEqual(report["error"]["object"],12)
                if fault=="mount":
                    self.assertEqual(report["error"]["errno"],errno.EXDEV)
                self.assertEqual(f.created,[])
                self.assertFalse(f.fds)

    def test_partial_create_and_seal_failure_no_success(self):
        for fault in ("create","seal"):
            g,f=self.fake()
            f.fault=fault
            report,rc=g["run_probe"]()
            self.assertEqual((rc,report["effects"],report["status"]),(21,"PARTIAL_OR_UNCERTAIN","HOLD"))
            self.assertEqual(report["created"],1)
            self.assertFalse(f.fds)

    def test_uncertain_cleanup_sticky_no_retry(self):
        for fault in ("close","source_close"):
            g,f=self.fake()
            f.fault=fault
            report,rc=g["run_probe"]()
            self.assertEqual((rc,report["cleanup"],report["status"]),(22,"UNCERTAIN","HOLD"))
            self.assertEqual(report["error"]["errno"],errno.EIO)
            self.assertEqual(len(f.closed),len(set(f.closed)))
            self.assertFalse(f.fds)
            if fault=="source_close":
                self.assertFalse(f.created)
            else:
                self.assertEqual(report["objects"][0]["memfd_cleanup"],"UNCERTAIN")
                self.assertTrue(all(row["memfd_cleanup"]=="CLEAN"
                                    for row in report["objects"][1:]))

    @staticmethod
    def complete_capture():
        good={"status":"DIAGNOSTIC_ONLY","root_trust":"UNQUALIFIED","native_admission":"HOLD_NATIVE",
              "validated":[r.path for r in d.PROFILE],"bytes":11590679,"created":13,"attempted":13,
              "sealed":13,"cleanup":"CLEAN","effects":"ALL_STAGED","error":None,"exit":0,
              "euid":65534,"egid":65534,
              "objects":[{"path":r.path,"size":r.size,"sha256":r.sha256,
                          "source":[2**64-1,2**64-1-i],"source_cleanup":"CLEAN",
                          "memfd":[2**64-2,2**64-1-i],"seals":15,
                          "readback":True,"memfd_cleanup":"CLEAN"}
                         for i,r in enumerate(d.PROFILE)]}
        return good

    @staticmethod
    def encode(report):
        return (p.START+"\n"+json.dumps(report,separators=(",",":"))+"\n"+p.END+"\n").encode()

    def test_capture_requires_exact_markers_and_data(self):
        good=self.complete_capture()
        encode=self.encode
        raw=encode(good)
        self.assertEqual(p.classify_capture(raw,b"",0),"DIAGNOSTIC_ONLY")
        for bad in (raw[:-1],raw.replace(p.START.encode(),b""),raw.replace(p.END.encode(),b""),
                    encode(dict(good,validated=good["validated"][:-1])),
                    encode(dict(good,cleanup="UNCERTAIN")),encode(dict(good,root_trust="TRUSTED")),
                    encode(dict(good,exit=False)),raw.replace(b'"bytes":',b'"bytes": 0, "bytes":'),
                    b"x"*(p.CAPTURE_LIMIT+1)):
            self.assertEqual(p.classify_capture(bad,b"",0),"HOLD")
        self.assertEqual(p.classify_capture(raw,b"warning",0),"HOLD")
        self.assertEqual(p.classify_capture(raw,b"",21),"HOLD")

    def test_effective_uid_gid_refused_before_any_open(self):
        for uid,gid in ((0,65534),(65534,0),(0,0),(65533,65534),
                        (65534,65533),(True,65534),(65534,False)):
            with self.subTest(uid=uid,gid=gid):
                g,f=self.fake()
                f.euid,f.egid=uid,gid
                report,rc=g["run_probe"]()
                self.assertEqual((rc,report["status"],report["effects"]),
                                 (20,"HOLD","ZERO_STAGING_EFFECTS"))
                self.assertEqual(report["error"]["stage"],"identity")
                self.assertEqual(report["error"]["code"],"effective_identity_refused")
                self.assertEqual(report["objects"],[])
                self.assertEqual(f.events,[])
                self.assertEqual(f.fds,{})
                self.assertEqual(f.created,[])

    def test_capture_object_schema_exact_and_concordance(self):
        # A complete capture fits even at maximal representable dev/ino lengths.
        good=self.complete_capture()
        raw=self.encode(good)
        self.assertLessEqual(len(raw),p.CAPTURE_LIMIT)
        self.assertEqual(p.inspect_capture(raw,b"",0),
            {"status":"DIAGNOSTIC_ONLY","components":"OBSERVED","objects":good["objects"]})
        for key,value in (("path","/etc/passwd"),("size",True),("size",1),
                          ("sha256","0"*64),("seals",True),("seals",7),
                          ("readback",1),("readback",False),
                          ("source_cleanup","UNCERTAIN"),("memfd_cleanup","UNCERTAIN"),
                          ("source",[True,1]),("source",[1,0]),("source",[1,2**64]),
                          ("memfd",[2.0,1]),("memfd",[2,-1]),
                          ("source",good["objects"][1]["source"]),
                          ("memfd",good["objects"][1]["memfd"]),
                          ("memfd",good["objects"][0]["source"])):
            with self.subTest(key=key,value=value):
                changed=json.loads(json.dumps(good))
                changed["objects"][0][key]=value
                self.assertEqual(p.classify_capture(self.encode(changed),b"",0),"HOLD")
        for mutation in ("missing","extra","swap","missing_field","unknown_field","wrong_dev"):
            changed=json.loads(json.dumps(good))
            rows=changed["objects"]
            if mutation=="missing":
                rows.pop()
            elif mutation=="extra":
                rows.append(rows[0])
            elif mutation=="swap":
                rows[0],rows[1]=rows[1],rows[0]
            elif mutation=="missing_field":
                del rows[0]["memfd"]
            elif mutation=="unknown_field":
                rows[0]["extra"]=1
            else:
                rows[0]["source"][0]=123
            self.assertEqual(p.classify_capture(self.encode(changed),b"",0),"HOLD")
        duplicate=raw.replace(b'"readback":true',b'"readback":false,"readback":true',1)
        self.assertEqual(p.classify_capture(duplicate,b"",0),"HOLD")
        for key,value in (("euid",0),("egid",0),("euid",True),("egid",65534.0),
                          ("bytes",11590679.0),("sealed",13.0)):
            self.assertEqual(p.classify_capture(self.encode(dict(good,**{key:value})),b"",0),"HOLD")

    def test_stderr_components_observed_but_global_hold(self):
        good=self.complete_capture()
        raw=self.encode(good)
        warning=b"synthetic warning"
        result=p.inspect_capture(raw,warning,0)
        self.assertEqual(result,{"status":"HOLD","components":"OBSERVED_WITH_STDERR",
                                 "objects":good["objects"]})
        for stdout,stderr,rc in ((raw[:-1],warning,0),(raw,warning,21),
                                 (raw,b"x"*p.CAPTURE_LIMIT,0),
                                 (self.encode(dict(good,objects=[])),warning,0)):
            self.assertEqual(p.inspect_capture(stdout,stderr,rc),
                             {"status":"HOLD","components":"UNCONFIRMED","objects":[]})

    def test_partial_evidence_never_claims_unperformed_readback(self):
        for fault in ("create","seal","close"):
            g,f=self.fake()
            f.fault=fault
            report,rc=g["run_probe"]()
            self.assertEqual(report["status"],"HOLD")
            self.assertEqual(len(report["objects"]),13)
            if fault=="create":
                self.assertTrue(report["objects"][0]["readback"])
                self.assertEqual(report["objects"][1]["memfd_cleanup"],"UNCONFIRMED")
                self.assertFalse(report["objects"][1]["readback"])
                self.assertIsNone(report["objects"][1]["memfd"])
            elif fault=="seal":
                self.assertEqual(report["objects"][0]["seals"],0)
                self.assertFalse(report["objects"][0]["readback"])
            else:
                self.assertTrue(report["objects"][0]["readback"])
                self.assertEqual(report["objects"][0]["memfd_cleanup"],"UNCERTAIN")
            self.assertEqual(p.inspect_capture(self.encode(report),b"",rc)["status"],"HOLD")


if __name__=="__main__":
    unittest.main()
