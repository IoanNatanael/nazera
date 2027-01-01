"""NZ743 existing scoped CSV refusal and pinned R2 source boundary.

No product change, no altered pin or new route is executed. All file bytes
are fixed synthetic fixtures; existing .txt/.md contracts remain unchanged.
"""
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import http_routes
import project_file_import_fixture as imp
import project_file_text_preview_fixture as text
import project_file_import_r2_dispatch_fence as r2
import security_state as host

CSV=b"time_s,flow_m3_h\n0,0\n1,2.0\n"


class CsvIntakeBoundaryTests(unittest.TestCase):
    def test_exact_pinned_r2_parser_refuses_even_single_extension_change(self):
        self.assertTrue(r2.pre._seam_parity())
        self.assertTrue(r2._parser_parity())
        old=(r2.ROOT/"http_routes.py").read_bytes()
        original=hashlib.sha256(old).hexdigest()
        self.assertEqual(original,r2.PINS["http_routes.py"])
        needle=b'endswith((".txt",".md"))'
        self.assertEqual(old.count(needle),1)
        altered=old.replace(needle,b'endswith((".txt",".md",".csv"))',1)
        self.assertNotEqual(hashlib.sha256(altered).hexdigest(),original)
        # Actual parity function against exact private disposable copies;
        # the changed file is never imported or executed, only hashed.
        with tempfile.TemporaryDirectory(prefix="nz743-pin-") as temp:
            root=Path(temp)
            for name in r2.PINS:(root/name).write_bytes((r2.ROOT/name).read_bytes())
            with patch.object(r2,"ROOT",root):
                self.assertTrue(r2._parser_parity())
                (root/"http_routes.py").write_bytes(altered)
                self.assertFalse(r2._parser_parity())
        self.assertTrue(r2._parser_parity())
        self.assertEqual((r2.ROOT/"http_routes.py").read_bytes(),old)

    def test_actual_csv_import_and_literal_read_hold_before_owner_or_content(self):
        import test_project_file_import_fixture as it
        import test_project_file_text_preview_fixture as pt
        c=it.ImportTests("test_i17_invalid_intake_names_and_permissions_before_content")
        self.addCleanup(c.doCleanups);c.setUp()
        with c.prepared(CSV,"measurements.csv",bind=False) as (f,o,s,args):
            before=f.parity()
            with ExitStack() as stack:
                spies=[stack.enter_context(patch.object(obj,key,side_effect=AssertionError("early boundary")))
                       for obj,key in ((o,"approved_slot"),(os,"open"),(os,"read"),(host,"read_transaction"))]
                with self.assertRaises(ValueError):imp._bind_import_fixture(o,s)
                self.assertIs(type(imp.preview_import(o,s,*args)),imp.ImportHold)
                for spy in spies:spy.assert_not_called()
            self.assertEqual(f.parity(),before)
            self.assertFalse(f.destination.exists());self.assertEqual(list(f.stage.iterdir()),[])
        c.doCleanups()
        t=pt.TextPreviewTests("test_t06_unsupported_names_paths_extensions_before_io")
        self.addCleanup(t.doCleanups);t.setUp()
        with t.fixture() as f:
            path=t.provision(f,"measurements.csv",CSV);args=t.issue(f,"measurements.csv");before=f.state()
            with ExitStack() as stack:
                spies=[stack.enter_context(patch.object(obj,key,side_effect=AssertionError("early boundary")))
                       for obj,key in ((args[0],"approved_file"),(os,"open"),(os,"read"),(host,"read_transaction"))]
                self.assertIs(type(text.preview(*args)),text.FileTextHold)
                for spy in spies:spy.assert_not_called()
            self.assertEqual(f.state(),before);self.assertEqual(path.read_bytes(),CSV)

    def test_socketless_csv_route_refused_before_owner_while_text_still_valid(self):
        import test_project_file_text_preview_http as prior
        c=prior.TextHTTPTests("test_x06_scope_route_auth_before_owner")
        self.addCleanup(c.doCleanups);c.setUp()
        with c.file_bound(name="notes.txt",raw=b"literal text\n") as (f,b,args,path,tb):
            before=f.state();base=c.path.rsplit("/",1)[0]+"/"
            for name in ("notes.txt","child.md"):
                self.assertEqual(http_routes.parse("GET",base+name).parts[-1],name)
            with c.no_io(f),patch.object(args[0],"approved_file",side_effect=AssertionError("owner entered")) as owner:
                for name in ("measurements.csv","measurements.CSV",".hidden.csv","CON.csv","x.csv.exe"):
                    with self.assertRaises(ValueError):http_routes.parse("GET",base+name)
                    self.assertEqual(c.get(base+name)[0],400)
                owner.assert_not_called()
            status,body=c.get()
            self.assertEqual(status,200)
            self.assertEqual(body["text"],"literal text\n")
            self.assertFalse(body["operational_authority"])
            self.assertEqual(f.state(),before)
