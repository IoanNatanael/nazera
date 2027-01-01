"""Actual project Store/schema + legacy anchor routine on disposable memory.

Synthetic reviewed ports here test denial semantics only; no OS lock or
production owner, profile, database, model, provider or grant is created.
"""
from dataclasses import replace
from pathlib import Path
import json
import sqlite3
import unittest
from unittest.mock import patch

import security_control
import security_state
from project_scope import Store
from project_scope_adapter import LEGACY_TABLES
from project_native_transaction_owner import _FULL
from storage_paths import StoragePaths
from project_session_preflight import (Selection, ProfileObservation, MetadataObservation,
    ReviewedProfilePort, ReviewedMetadataPort, preflight)
from tests.test_project_scope import SyntheticVerifier, A, B, EXCLUSION


class Owner(ReviewedProfilePort):
    def __init__(self,*observations):
        self.items=list(observations); self.calls=0
    def observe(self):
        self.calls+=1
        return self.items[min(self.calls-1,len(self.items)-1)]


class Reader(ReviewedMetadataPort):
    def __init__(self,observation):
        self.result=observation;self.calls=[]
    def observe(self,owner,project_id,conversation_id):
        self.calls.append((owner,project_id,conversation_id))
        return self.result


class SnapshotQuery:
    """Read-only bridge for the real legacy hash over this in-memory DB."""
    host_path=Path("/synthetic/studio.sqlite")
    def __init__(self,db):self.db=db
    def execute(self,sql,*params):
        if not sql.startswith("SELECT "):raise AssertionError(sql)
        return self.db.execute(sql,*params)


class Tests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        v=SyntheticVerifier()
        store=Store(self.db,v,(EXCLUSION,));store.initialize()
        p=store.create_project("A","a");q=store.create_project("B","b")
        c=store.create_conversation(p.id,"Chat");other=store.create_conversation(q.id,"Chat")
        store.append_message(p.id,c.id,0,"private note must not be read")
        self.db.execute(LEGACY_TABLES["missions"])
        self.db.executescript(security_control._SCHEMA)
        self.catalog=frozenset(self.db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema"))
        self.assertEqual(self.catalog,_FULL)
        self.other=(q.id,other.id)
        paths=StoragePaths(Path("/synthetic/profile"),Path("/synthetic/profile/workspace"))
        self.selection=Selection(paths,"a"*32,p.id,c.id,1,A)
        self.owner=ProfileObservation("PRODUCTION_HOST",paths,"a"*32,(1,1),(1,2),(1,3),(1,4),(1,5),False)
        digest=security_state.snapshot(SnapshotQuery(self.db))
        self.assertIs(type(digest),str)
        self.meta=MetadataObservation(self.owner,paths.workspace/"studio.sqlite",True,True,self.catalog,1,
              json.dumps({"schema":1,"sha256":digest}).encode("ascii"),digest,
              tuple(self.db.execute("SELECT id,root_path,root_key,root_identity FROM projects WHERE id=?",(p.id,)))+
              tuple(self.db.execute("SELECT id,root_path,root_key,root_identity FROM projects WHERE id=?",(q.id,))),
              (A,B),(EXCLUSION,),self.db.execute("SELECT * FROM projects WHERE id=?",(p.id,)).fetchone(),
              self.db.execute("SELECT id,project_id,name,revision,name_key FROM conversations WHERE project_id=? AND id=?",(p.id,c.id)).fetchone())

    def run_status(self,expected,*,sel=None,owner=None,reader=None,enabled=True):
        owner=owner if owner is not None else Owner(self.owner)
        reader=reader if reader is not None else Reader(self.meta)
        result=preflight(sel or self.selection,enabled=enabled,profile=owner,metadata=reader)
        self.assertEqual(result.status,expected)
        self.assertTrue(result.read_only)
        self.assertFalse(result.operational_authority)
        self.assertFalse(result.memory_enabled)
        self.assertFalse(result.native_start_authorized)
        return owner,reader

    def test_default_off_no_port_calls(self):
        owner,reader=self.run_status("OFF",enabled=False)
        self.assertEqual(owner.calls,0);self.assertEqual(reader.calls,[])
        self.assertEqual(preflight().status,"OFF")

    def test_missing_ports(self):
        self.assertEqual(preflight(self.selection,enabled=True).status,"HOLD_OWNER_UNAVAILABLE")
        self.assertEqual(preflight(self.selection,enabled=True,profile=Owner(self.owner)).status,"HOLD_METADATA_PORT_UNAVAILABLE")

    def test_actual_classic_catalog_legacy_anchor_is_not_production_metadata_authority(self):
        owner,reader=self.run_status("HOLD_PRODUCTION_METADATA_ANCHOR_UNAVAILABLE")
        self.assertEqual(owner.calls,2)
        self.assertEqual(reader.calls,[(self.owner,self.selection.project_id,self.selection.conversation_id)])
        # Actual legacy digest ignores project metadata, including modified text.
        self.db.execute("UPDATE conversation_messages SET text='different' WHERE project_id=?",(self.selection.project_id,))
        self.assertEqual(security_state.snapshot(SnapshotQuery(self.db)),self.meta.validated_anchor)

    def test_fixture_and_legacy_owner_no_metadata_read(self):
        for kind in ("FIXTURE","LEGACY","unknown"):
            owner,reader=self.run_status("HOLD_NONPRODUCTION_OWNER",owner=Owner(replace(self.owner,provenance=kind)))
            self.assertEqual(reader.calls,[])

    def test_stop_before_and_after_read(self):
        stopped=replace(self.owner,stop=True)
        owner,reader=self.run_status("HOLD_STOP",owner=Owner(stopped))
        self.assertEqual(reader.calls,[])
        owner,reader=self.run_status("HOLD_STOP",owner=Owner(self.owner,stopped))
        self.assertEqual(len(reader.calls),1)

    def test_profile_generation_identity_change(self):
        for changed in (replace(self.owner,generation="b"*32),
                        replace(self.owner,database_identity=(1,8)),
                        replace(self.owner,profile_lock_identity=(1,8))):
            self.run_status("HOLD_CHANGED",owner=Owner(self.owner,changed))
        owner,reader=self.run_status("HOLD_CHANGED",owner=Owner(replace(self.owner,generation="b"*32)))
        self.assertEqual(reader.calls,[])

    def test_invalid_missing_lock(self):
        owner,reader=self.run_status("HOLD_OWNER",owner=Owner(replace(self.owner,workspace_lock_identity=(0,0))))
        self.assertEqual(reader.calls,[])

    def test_cross_scope_and_revision(self):
        for sel in (replace(self.selection,project_id=self.other[0]),
                    replace(self.selection,conversation_id=self.other[1]),
                    replace(self.selection,revision=2)):
            self.run_status("HOLD_CHANGED",sel=sel)

    def test_root_change_overlap_exclusion(self):
        self.run_status("HOLD_ROOT",sel=replace(self.selection,root=B))
        self.run_status("HOLD_ROOT",reader=Reader(replace(self.meta,root_proofs=(B,A))))
        self.run_status("HOLD_ROOT",reader=Reader(replace(self.meta,exclusions=(A,))))
        self.run_status("HOLD_ROOT",reader=Reader(replace(self.meta,roots=(self.meta.roots[1],),root_proofs=(B,))))

    def test_exact_unknown_catalog_and_version(self):
        for meta in (replace(self.meta,catalog=self.catalog|{("table","extra","extra","CREATE TABLE extra(x)")}),
                     replace(self.meta,catalog=frozenset()),replace(self.meta,schema_version=2)):
            self.run_status("HOLD_UNKNOWN_SCHEMA",reader=Reader(meta))

    def test_anchor_unknown_mismatch_and_fixture_v2(self):
        for raw in (b"",b"{}",b'{"schema":1,"schema":1,"sha256":"'+b"a"*64+b'"}'):
            self.run_status("HOLD_UNKNOWN_ANCHOR",reader=Reader(replace(self.meta,anchor_raw=raw)))
        self.run_status("HOLD_UNKNOWN_ANCHOR",reader=Reader(replace(self.meta,validated_anchor="f"*64)))
        raw=json.dumps({"schema":2,"ledger_sha256":"a"*64,"metadata_sha256":"b"*64}).encode()
        self.run_status("HOLD_FIXTURE_ANCHOR",reader=Reader(replace(self.meta,anchor_raw=raw)))

    def test_readback_db_binding_and_clean_read_only_exit(self):
        self.run_status("HOLD_CHANGED",reader=Reader(replace(self.meta,database_path=Path("/foreign/studio.sqlite"))))
        for meta in (replace(self.meta,query_only=False),replace(self.meta,clean_exit=False)):
            self.run_status("HOLD_READBACK",reader=Reader(meta))

    def test_metadata_observation_owner_mismatch(self):
        self.run_status("HOLD_CHANGED",reader=Reader(replace(self.meta,owner=replace(self.owner,generation="b"*32))))

    def test_no_bootstrap_connection_or_native_lock_acquisition(self):
        with patch("storage_paths.session_paths",side_effect=AssertionError("forbidden")) as resolver, \
             patch("profile_guard.acquire",side_effect=AssertionError("forbidden")) as acquire, \
             patch("sqlite3.connect",side_effect=AssertionError("forbidden")) as connect, \
             patch("security_state.read_transaction",side_effect=AssertionError("forbidden")) as reader:
            self.run_status("HOLD_PRODUCTION_METADATA_ANCHOR_UNAVAILABLE")
            for call in (resolver,acquire,connect,reader):call.assert_not_called()

    def test_bad_input_and_callback_failures_sanitized(self):
        result=preflight({},enabled=True,profile=Owner(self.owner))
        self.assertEqual(result.status,"HOLD_SELECTION")
        class Broken(ReviewedProfilePort):
            def observe(self):raise RuntimeError("secret not echoed")
        result=preflight(self.selection,enabled=True,profile=Broken())
        self.assertEqual(result.status,"HOLD_OBSERVATION_FAILED")
        self.assertNotIn("secret",repr(result))


if __name__=="__main__":unittest.main()
