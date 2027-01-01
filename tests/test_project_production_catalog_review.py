"""NZ745: exact current DDL on disposable synthetic SQLite only.

No real profile, no production owner, no provider/transport, no authority.
Actual HostConnection read_transaction/_catalog/metadata_digest are reused
only on the existing disposable legacy fixture; no protected policy changed.
"""
import ast
import hashlib
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

import cle_budget
import cle_shadow_profile
import cle_active_manifest
import experience_journal
import security_control
import security_state as host
from project_scope import SCHEMA
from project_production_catalog_review import (review_catalog,CANDIDATES,
    OPTIONAL_COMPONENT_FINGERPRINTS,CLASSIC,AUTONOMOUS,CLASSIC_RESULT,AUTONOMOUS_RESULT,
    CONTINUATION_EXECUTION_ROWS,MAX_CATALOG_ROWS)
from tests.test_project_metadata_integrity import Fixture


def _source_ddl(filename,function):
    """Use actual current literal CREATE/ALTER SQL, no application entry."""
    tree=ast.parse((Path(__file__).resolve().parents[1]/filename).read_text(encoding="utf-8"))
    fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==function)
    return tuple(n.args[0].value for n in ast.walk(fn)
                 if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
                 and n.func.attr=="execute" and n.args and isinstance(n.args[0],ast.Constant)
                 and type(n.args[0].value) is str
                 and n.args[0].value.startswith(("CREATE TABLE","CREATE INDEX","ALTER TABLE")))


class Tests(unittest.TestCase):
    def assert_hold(self,status,rows=None,expected=CLASSIC,**kwargs):
        result=review_catalog(rows,expected=expected,enabled=True,
                              stopped=kwargs.pop("stopped",False),**kwargs)
        self.assertEqual(result.status,status)
        self.assertFalse(result.production_authority)
        self.assertFalse(result.metadata_anchor_verified)
        self.assertTrue(result.read_only)

    def fixture(self,*,autonomous=False,result=False):
        root=Path(self.enterContext(tempfile.TemporaryDirectory(prefix="nz745-")))
        f=Fixture(root)
        self.addCleanup(f.close)
        with closing(host.connect(f.path,must_exist=True)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            for sql in SCHEMA:db.execute(sql)
            db.execute("INSERT INTO project_scope_version VALUES(1)")
            if autonomous:
                ddls=_source_ddl("autonomous_engine.py","db")
                self.assertEqual(len(ddls),4)
                for sql in ddls:db.execute(sql)
            if result:
                alter=_source_ddl("security_control.py","bind_autonomous_action")
                self.assertEqual(alter,("ALTER TABLE executions ADD COLUMN result_binding TEXT",))
                self.assertEqual(alter,_source_ddl("security_control.py","bind_classic_leaf"))
                db.execute(alter[0])
        if autonomous:
            with closing(host.connect(f.path,must_exist=True)) as db:
                experience_journal.initialize(db)
        return f

    def test_exact_four_candidate_catalogs_from_actual_ddl(self):
        for variant,autonomous,result in ((CLASSIC,False,False),(AUTONOMOUS,True,False),
                                     (CLASSIC_RESULT,False,True),(AUTONOMOUS_RESULT,True,True)):
            with self.subTest(variant=variant):
                f=self.fixture(autonomous=autonomous,result=result)
                marker=f.marker.read_bytes()
                with host.read_transaction(f.path) as db:
                    self.assertIs(type(db),host.HostConnection)
                    self.assertEqual(db.execute("PRAGMA query_only").fetchone(),(1,))
                    self.assertIs(type(db._before),str)  # legacy ledger anchor only
                    self.assertEqual(host._decode_anchor(marker),db._before)
                    self.assertEqual(db._before!=f.ledger,result)  # ledger schema ALTER is anchored
                    rows=tuple(db.execute("SELECT type,name,tbl_name,sql FROM main.sqlite_schema"))
                    self.assertEqual(frozenset(rows),CANDIDATES[variant])
                    # Existing exact host catalog validation, not new digest code.
                    host._catalog(db,CANDIDATES[variant])
                    self.assert_hold("HOLD_CATALOG_CANDIDATE_MATCH",rows,variant)
                    if variant==CLASSIC:
                        self.assertRegex(host.metadata_digest(db),r"^[a-f0-9]{64}$")
                    else:
                        # Current digest refuses even reviewed catalog shapes;
                        # no override or fixture-mode bypass is introduced.
                        with self.assertRaises(security_control.SecurityDenied):
                            host.metadata_digest(db)
                self.assertEqual(f.marker.read_bytes(),marker)

    def _optional_components(self):
        components={}
        with closing(sqlite3.connect(":memory:")) as db:
            prior=set()
            for group,stmts in (("CLE_ENVELOPE",cle_budget.SCHEMA),
                               ("CLE_SHADOW",(cle_shadow_profile.SCHEMA,)),
                               ("CLE_ACTIVE",cle_active_manifest.SCHEMA),
                               ("CLASSIC_REVISION",(host.REVISION_SCHEMA,))):
                for stmt in stmts:db.execute(stmt)
                now=set(db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema"))
                components[group]=frozenset(now-prior)
                prior=now
        return components

    def test_optional_source_components_exact_sqlite_catalog_inventory(self):
        components=self._optional_components()
        self.assertEqual({k:len(v) for k,v in components.items()},
                         {"CLE_ENVELOPE":20,"CLE_SHADOW":1,"CLE_ACTIVE":3,"CLASSIC_REVISION":6})
        # Independent actual SQLite materialization and canonical row hash
        # framing; no production import of optional executable modules.
        expected={k:frozenset(hashlib.sha256(json.dumps(r,ensure_ascii=True,
                 separators=(',',':'),allow_nan=False).encode('ascii')).hexdigest()
                 for r in v) for k,v in components.items()}
        self.assertEqual(expected,OPTIONAL_COMPONENT_FINGERPRINTS)

    def test_optional_runtime_imports_remain_absent(self):
        source=Path(__file__).resolve().parents[1]/"project_production_catalog_review.py"
        tree=ast.parse(source.read_text(encoding="utf-8"))
        imports={n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)}
        imports.update(alias.name for n in ast.walk(tree) if isinstance(n,ast.Import) for alias in n.names)
        self.assertFalse(imports & {"cle_budget","cle_shadow_profile","cle_active_manifest"})
        # Also evaluate the exact repository-wide OFF import scanner for this
        # module, rather than altering its whitelist or expected assertions.
        from tests.test_learning_off_boundary import _scan_off_import_boundary
        _scan_off_import_boundary(source.name,source.read_text(encoding="utf-8"))

    def test_no_default_enable_or_implicit_stop_clear(self):
        self.assertEqual(review_catalog().status,"OFF")
        for value in (True,None,0,"safe"):
            self.assert_hold("HOLD_STOP",tuple(CANDIDATES[CLASSIC]),stopped=value)
        self.assertEqual(review_catalog(tuple(CANDIDATES[CLASSIC]),expected=CLASSIC,enabled=True).status,
                         "HOLD_STOP")

    def test_explicit_variant_and_wrong_variant(self):
        self.assert_hold("HOLD_UNKNOWN_VARIANT",tuple(CANDIDATES[CLASSIC]),"unknown")
        self.assert_hold("HOLD_VARIANT_CHANGED",tuple(CANDIDATES[AUTONOMOUS]))
        self.assert_hold("HOLD_VARIANT_CHANGED",tuple(CANDIDATES[CLASSIC_RESULT]))
        self.assert_hold("HOLD_CATALOG_CANDIDATE_MATCH",tuple(reversed(tuple(CANDIDATES[CLASSIC]))))

    def test_optional_groups_complete_partial_and_extra_never_accepted(self):
        for component in self._optional_components().values():
            self.assert_hold("HOLD_OPTIONAL_VARIANT_UNREVIEWED",tuple(CANDIDATES[CLASSIC]|component))
            self.assert_hold("HOLD_OPTIONAL_VARIANT_UNREVIEWED",tuple(CANDIDATES[CLASSIC]|{next(iter(component))}))
        self.assert_hold("HOLD_UNKNOWN_CATALOG",tuple(CANDIDATES[CLASSIC]|{
            ("trigger","extra","projects","CREATE TRIGGER extra AFTER INSERT ON projects BEGIN SELECT 1; END")}))
        self.assert_hold("HOLD_UNKNOWN_CATALOG",tuple(CANDIDATES[CLASSIC]-{next(iter(CANDIDATES[CLASSIC]))}))

    def test_continuation_project_incompatibility_actual_host_source(self):
        for order in (("continuation_binding",),("result_binding","continuation_binding"),
                      ("continuation_binding","result_binding")):
            with closing(sqlite3.connect(":memory:")) as db:
                db.executescript(security_control._SCHEMA)
                for sql in SCHEMA:db.execute(sql)
                for name in order:db.execute("ALTER TABLE executions ADD COLUMN "+name+" TEXT")
                row=db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE name='executions'").fetchone()
                self.assertIn(row,CONTINUATION_EXECUTION_ROWS)
                observed={r for r in CANDIDATES[CLASSIC] if r[1]!="executions"}|{row}
                self.assert_hold("HOLD_CONTINUATION_PROJECT_INCOMPATIBLE",tuple(observed))
                # Actual source explicitly forbids project metadata presence.
                with self.assertRaises(security_control.SecurityDenied):host._continuation_schema(db)

    def test_reject_duplicate_malformed_oversized_catalog(self):
        rows=tuple(CANDIDATES[CLASSIC])
        for bad in (rows+(rows[0],),[],frozenset(rows),(),rows+((1,"x","x","x"),),
                    rows+(("table","x","x","x"*8193),),
                    rows+(("table","x","x","ñ"*5000),),
                    rows+(("table","x","x","\ud800"),),
                    rows*MAX_CATALOG_ROWS):
            self.assert_hold("HOLD_INVALID_CATALOG",bad)

    def test_review_module_does_not_open_or_read_external_connection(self):
        from unittest.mock import patch
        with patch("sqlite3.connect",side_effect=AssertionError("forbidden")) as connect, \
             patch("security_state.read_transaction",side_effect=AssertionError("forbidden")) as reader, \
             patch("security_state.metadata_digest",side_effect=AssertionError("forbidden")) as digest:
            self.assert_hold("HOLD_CATALOG_CANDIDATE_MATCH",tuple(CANDIDATES[CLASSIC]))
            for fn in (connect,reader,digest):fn.assert_not_called()


if __name__=="__main__":unittest.main()
