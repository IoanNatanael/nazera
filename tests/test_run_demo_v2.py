"""Private source/consent preflight; no product import or native activation."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.restricted_demo import run_demo_v2 as d


class LaunchPreflightTests(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nz847-"))).resolve()
        self.source = self.parent / "source"
        self.source.mkdir()
        self.leaf = self.source / "app.py"
        self.leaf.write_bytes(b'raise AssertionError("unverified product executed")\n')
        self.manifest = self.parent / "manifest.json"
        self.commit, self.tree = "a"*40, "b"*40
        self.meta = {"version":1,"commit":self.commit,"tree":self.tree,
                     "files":[{"path":"app.py","size":self.leaf.stat().st_size,
                               "sha256":hashlib.sha256(self.leaf.read_bytes()).hexdigest()}]}
        self.digest = self.write_manifest()

    def write_manifest(self):
        raw = json.dumps(self.meta,separators=(",",":")).encode()
        self.manifest.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def owner(self, source=None, manifest=None, commit=None, tree=None, digest=None):
        return d._source_owner(str(source or self.source), str(manifest or self.manifest),
                               commit or self.commit, tree or self.tree, digest or self.digest)

    def test_exact_pins_concrete_owner_same_identity(self):
        source = self.owner()
        _, receipt, retained = d._load_ports()
        self.assertIsInstance(source, retained._ReviewedSourceOwner)
        pin = source.observe_source()
        self.assertIs(type(pin), receipt._SourcePin)
        self.assertEqual((pin.commit,pin.tree,pin.manifest_sha256),(self.commit,self.tree,self.digest))
        self.assertIs(source.observe_source(),pin)
        self.assertEqual(source._files,1)

    def test_pin_mismatch_no_inventory_and_poison(self):
        for kwargs in ({"commit":"c"*40},{"tree":"d"*40},{"digest":"e"*64}):
            source=self.owner(**kwargs)
            checker,_,_=d._load_ports()
            with patch.object(checker,"_inventory",side_effect=AssertionError("inventory not allowed")) as scan:
                with self.assertRaises(d.Hold):
                    source.observe_source()
                scan.assert_not_called()
            with self.assertRaisesRegex(d.Hold,"HOLD_SOURCE_OWNER_POISONED"):
                source.observe_source()

    def test_inventory_mismatch_and_same_bytes_replacement(self):
        source=self.owner()
        source.observe_source()
        original=self.leaf.read_bytes()
        replacement=self.source/"other.py"
        replacement.write_bytes(original)
        replacement.replace(self.leaf)
        with self.assertRaisesRegex(d.Hold,"HOLD_SOURCE_IDENTITY_CHANGED"):
            source.observe_source()
        self.leaf.write_bytes(b"changed")
        with self.assertRaises(Exception):
            self.owner().observe_source()
        self.leaf.write_bytes(original)
        (self.source/"extra").write_bytes(b"x")
        with self.assertRaises(Exception):
            self.owner().observe_source()

    def test_path_traversal_links_and_verifier_overlap(self):
        self.meta["files"][0]["path"]="../app.py"
        with self.assertRaises(Exception):
            self.owner(digest=self.write_manifest()).observe_source()
        self.meta["files"][0]["path"]="app.py"
        self.digest=self.write_manifest()
        with self.assertRaises(Exception):
            self.owner(source=str(self.source)+"/../source")
        alias=self.parent/"alias"
        alias.symlink_to(self.source,target_is_directory=True)
        with self.assertRaises(Exception):
            self.owner(source=alias)
        with self.assertRaises(d.Hold):
            self.owner(source=d.ROOT)
        with self.assertRaises(Exception):
            self.owner(manifest=self.leaf)

    def test_actual_challenge_then_same_source_and_one_use(self):
        source=self.owner()
        initial=source.observe_source()
        queue=[]
        def prompt(text):
            queue.extend(text+"\r")
        result=d._confirm_source(source,lambda:queue.pop(0),prompt)
        self.assertIs(result,initial)
        with self.assertRaisesRegex(d.Hold,"HOLD_CONSENT_SPENT"):
            d._confirm_source(source,lambda:None,prompt)

    def test_challenge_timeout_and_source_change_after_input(self):
        source=self.owner()
        now=[0]
        def sleep(_):
            now[0]+=100_000_000_000
        with self.assertRaisesRegex(d.Hold,"HOLD_CONSOLE_TIMEOUT"):
            d._confirm_source(source,lambda:None,lambda _:None,clock=lambda:now[0],sleep=sleep)
        with self.assertRaisesRegex(d.Hold,"HOLD_SOURCE_OWNER_POISONED"):
            source.observe_source()
        source=self.owner()
        queue=[]
        def prompt(text):
            queue.extend(text+"\r")
        def poll():
            ch=queue.pop(0)
            if ch=="\r":
                self.leaf.write_bytes(b"changed")
            return ch
        with self.assertRaises(Exception):
            d._confirm_source(source,poll,prompt)
        with self.assertRaisesRegex(d.Hold,"HOLD_SOURCE_OWNER_POISONED"):
            source.observe_source()

    def test_console_invalid_and_overlong_refuse(self):
        for chars in ("x\x00", "x"*65+"\r", "xă\r"):
            iterator=iter(chars)
            with self.assertRaisesRegex(d.Hold,"HOLD_CONSOLE_INPUT"):
                d._bounded_line(lambda:next(iterator),d.time.monotonic_ns()+1_000_000_000)
        if os.name!="nt":
            with self.assertRaisesRegex(d.Hold,"HOLD_WINDOWS_CONSOLE_REQUIRED"):
                d._WindowsConsole()

    def test_exact_verifier_pin_and_loaded_module_refusal(self):
        checker,_,_=d._load_ports()
        first=next(iter(d._PINS))
        with patch.dict(d._PINS,{first:"f"*64}):
            with self.assertRaisesRegex(d.Hold,"HOLD_VERIFIER_HASH"):
                self.owner()
        with patch.dict(d.sys.modules,{checker.__name__:None}):
            with self.assertRaisesRegex(d.Hold,"HOLD_VERIFIER_MODULE"):
                self.owner()

    def test_manifest_owner_replaced_same_bytes_refused(self):
        source=self.owner()
        source.observe_source()
        copy=self.manifest.with_suffix(".replacement")
        copy.write_bytes(self.manifest.read_bytes())
        copy.replace(self.manifest)
        with self.assertRaisesRegex(d.Hold,"HOLD_SOURCE_IDENTITY_CHANGED"):
            source.observe_source()
