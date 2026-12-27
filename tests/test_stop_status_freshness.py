"""NZ453 actual protected STOP status, no provider, listener or real profile.

The original STOP and recovery test bodies stay unchanged. Compose their
already isolated fixtures, not a favorable replacement of the read boundary.
"""
from contextlib import closing,contextmanager
import json
import sqlite3
import threading
import unittest
from unittest.mock import patch

import execution_authority as auth
import security_control as sc
import security_state as host
import stop_signal
import storage_paths
import test_stop_admission as h02
import test_project_scope_adapter as adapter
from tools import project_fixture_demo as demo


class StatusFreshnessTests(unittest.TestCase):
    def setUp(self):
        self.f=h02.StopAdmission()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.root=self.f.root;self.path=self.root/"studio.sqlite"
        self.anchor=host.anchor_path(self.path)
        self.marker=self.root/stop_signal.NAME

    def bytes(self):
        return tuple(p.read_bytes() if p.exists() else None for p in (self.path,self.anchor,self.marker))

    def stop(self):
        result=auth.emergency_stop()
        self.assertTrue(result["persisted"])
        self.assertEqual(result["persistence"],"PERSISTENCE_RECORDED")
        return result

    def unknown(self,value):
        self.assertEqual((value["state"],value["stopped"],value["persisted"],value["available"],
                          value["persistence"],value["pending"],value["cleanup"]),
                         ("STOP_REQUESTED",True,False,False,"PERSISTENCE_UNCONFIRMED",None,"UNCONFIRMED"))

    def test_F01_normal_persisted_status_uses_one_protected_read_no_writer_or_effect(self):
        historical=self.stop();before=self.bytes();real=host.read_transaction
        observed=[]
        @contextmanager
        def read(*a,**kw):
            observed.append((a,kw))
            with real(*a,**kw) as db:
                self.assertEqual(db.execute("PRAGMA query_only").fetchone(),(1,))
                self.assertTrue(db._checked)
                yield db
        with patch.object(host,"read_transaction",side_effect=read) as spy, \
             patch.object(host,"connect",side_effect=AssertionError("writer forbidden")) as writer, \
             patch.object(stop_signal,"request",side_effect=AssertionError("no repeat marker")) as marker, \
             patch.object(host,"write_anchor",side_effect=AssertionError("no reanchor")) as publish:
            value=auth.status()
            spy.assert_called_once_with(self.path,timeout=.1,fixture=None)
            writer.assert_not_called();marker.assert_not_called();publish.assert_not_called()
        self.assertEqual(value,{**historical,"available":True})
        self.assertEqual(self.bytes(),before)
        self.assertEqual(dict(auth._STOP_RESULT),historical)
        self.assertNotIn("_read_witness",json.dumps(value))

    def test_F02_immediate_latch_no_read_or_creation_when_ledger_absent(self):
        self.path.unlink();self.anchor.unlink()
        with patch.object(host,"read_transaction",side_effect=AssertionError("no status read")) as read, \
             patch.object(host,"connect",side_effect=AssertionError("no writer")) as writer, \
             patch.object(stop_signal,"request",side_effect=AssertionError("no marker")) as marker:
            ack=auth.request_emergency_stop()
            self.assertFalse(ack["persisted"])
            self.unknown(auth.status())
            read.assert_not_called();writer.assert_not_called();marker.assert_not_called()
        self.assertEqual(self.bytes(),(None,None,None))
        self.assertTrue(auth.is_stopped())

    def test_F03_actual_stale_restore_same_latch_current_anchor_denied(self):
        backup=self.root/"old.sqlite"
        with closing(sqlite3.connect(self.path)) as src,closing(sqlite3.connect(backup)) as dst:src.backup(dst)
        historical=self.stop();anchor=self.anchor.read_bytes()
        with closing(sqlite3.connect(backup)) as src,closing(sqlite3.connect(self.path)) as dst:src.backup(dst)
        before=self.bytes();self.assertEqual(before[1],anchor)
        with patch.object(host,"read_transaction",wraps=host.read_transaction) as read:
            self.unknown(auth.status())
            read.assert_called_once_with(self.path,timeout=.1,fixture=None)
        with self.assertRaises(sc.SecurityDenied):auth.control()
        self.assertTrue(auth.is_stopped());self.assertEqual(self.bytes(),before)
        self.assertEqual(dict(auth._STOP_RESULT),historical)

    def test_F04_missing_anchor_does_not_repair_or_write(self):
        self.stop();self.anchor.unlink();before=self.bytes()
        with patch.object(host,"write_anchor",side_effect=AssertionError("repair forbidden")) as write:
            self.unknown(auth.status());write.assert_not_called()
        self.assertEqual(self.bytes(),before);self.assertFalse(self.anchor.exists())

    def test_F05_missing_database_no_creation(self):
        self.stop();self.path.unlink();before=self.bytes()
        self.unknown(auth.status())
        self.assertEqual(self.bytes(),before);self.assertFalse(self.path.exists())

    def test_F06_corrupt_anchor_fixed_unconfirmed_no_raw_echo(self):
        self.stop();self.anchor.write_text("SYNTHETICRAWERROR")
        before=self.bytes()
        result=auth.status();self.unknown(result)
        self.assertNotIn("SYNTHETICRAWERROR",json.dumps(result))
        self.assertEqual(self.bytes(),before)

    def test_F07_current_valid_but_unstopped_ledger_cannot_override_latch(self):
        # Paired rollback of BOTH database and anchor to the old, coherent
        # fixture: no physical antirollback claim. Latch must still dominate.
        backup=self.root/"old.sqlite";anchor=self.anchor.read_bytes()
        with closing(sqlite3.connect(self.path)) as src,closing(sqlite3.connect(backup)) as dst:src.backup(dst)
        self.stop()
        with closing(sqlite3.connect(backup)) as src,closing(sqlite3.connect(self.path)) as dst:src.backup(dst)
        self.anchor.write_bytes(anchor)
        before=self.bytes()
        with host.read_transaction(self.path) as db:
            self.assertEqual(db.execute("SELECT stopped FROM control").fetchone(),(0,))
        self.unknown(auth.status())
        self.assertTrue(auth.is_stopped());self.assertEqual(self.bytes(),before)

    def test_F08_marker_loss_preserves_stopped_ledger_but_not_overall_confirmation(self):
        self.stop();self.marker.unlink();before=self.bytes()
        result=auth.status()
        self.assertTrue(result["stopped"]);self.assertTrue(result["available"])
        self.assertTrue(result["persisted"])  # protected ledger still stopped
        self.assertEqual(result["persistence"],"PERSISTENCE_UNCONFIRMED")
        self.assertFalse(result["marker_requested"])
        self.assertEqual(self.bytes(),before)

    def test_F09_lost_reader_exit_withholds_positive_and_never_retries(self):
        self.stop();before=self.bytes();real=host.read_transaction
        @contextmanager
        def lost(*a,**kw):
            with real(*a,**kw) as db:yield db
            raise sc.SecurityDenied("SYNTHETIC_POSSIBLE_DRIFT")
        with patch.object(host,"read_transaction",side_effect=lost) as read:
            result=auth.status();self.unknown(result)
            read.assert_called_once_with(self.path,timeout=.1,fixture=None)
        self.assertNotIn("SYNTHETIC_POSSIBLE_DRIFT",json.dumps(result));self.assertEqual(self.bytes(),before)

    def test_F10_exclusive_writer_read_refused_once_short_timeout(self):
        self.stop();before=self.bytes()
        with closing(sqlite3.connect(self.path,timeout=.05)) as db:
            db.execute("BEGIN EXCLUSIVE")
            try:
                with patch.object(host,"read_transaction",wraps=host.read_transaction) as read:
                    self.unknown(auth.status())
                    read.assert_called_once_with(self.path,timeout=.1,fixture=None)
                self.assertTrue(db.in_transaction)
            finally:db.rollback()
        self.assertEqual(self.bytes(),before)

    def test_F11_changed_workspace_or_unbound_cache_no_ambient_read(self):
        historical=self.stop();before=self.bytes()
        with patch.object(storage_paths,"workspace_data",return_value=self.root/"other"), \
             patch.object(host,"read_transaction",side_effect=AssertionError("other path")) as read:
            self.unknown(auth.status());read.assert_not_called()
        with patch.object(auth,"_STOP_RESULT",dict(historical)), \
             patch.object(host,"read_transaction",side_effect=AssertionError("unbound cache")) as read:
            self.unknown(auth.status());read.assert_not_called()
        self.assertEqual(self.bytes(),before)

    def test_F12_worker_marker_failure_never_promoted_by_later_status(self):
        with patch.object(stop_signal,"request",side_effect=OSError("synthetic marker failure")) as request:
            historical=auth.emergency_stop()
            request.assert_called_once()
        self.assertTrue(historical["persisted"])
        self.assertEqual(historical["persistence"],"PERSISTENCE_UNCONFIRMED")
        # A subsequently observed marker cannot rewrite historical flight
        # result into a newly approved persistence operation.
        stop_signal.request(self.root);before=self.bytes()
        result=auth.status()
        self.assertTrue(result["stopped"]);self.assertTrue(result["persisted"])
        self.assertEqual(result["persistence"],"PERSISTENCE_UNCONFIRMED")
        self.assertFalse(result["marker_requested"]);self.assertEqual(self.bytes(),before)

    def test_F13_concurrent_cache_change_withholds_projection(self):
        historical=self.stop();before=self.bytes();real=host.read_transaction
        @contextmanager
        def change(*a,**kw):
            with real(*a,**kw) as db:yield db
            # Explicit synthetic observation of worker/cache change after
            # exit, not a new flight or a reused trust proof.
            auth._STOP_RESULT=dict(historical)
        with patch.object(host,"read_transaction",side_effect=change) as read:
            self.unknown(auth.status());read.assert_called_once()
        self.assertEqual(self.bytes(),before)


    def test_F15_no_added_ledger_read_in_stop_request_or_worker(self):
        with patch.object(host,"read_transaction",wraps=host.read_transaction) as read:
            ack=auth.request_emergency_stop()
            self.assertFalse(ack["persisted"])
            historical=self.stop()
            self.assertTrue(historical["persisted"])
            read.assert_not_called()  # legacy worker unchanged
            self.assertTrue(auth.status()["persisted"])
            read.assert_called_once_with(self.path,timeout=.1,fixture=None)

    def test_F16_socketless_authenticated_status_stale_anchor_refuses(self):
        self.stop();self.anchor.write_text("STALE_SYNTHETIC")
        before=self.bytes()
        wire=self.f.wire(b"",method=b"GET",path=b"/api/security/status")
        _,response=self.f.handler(wire)
        self.assertIn(b"200 OK",response)
        body=json.loads(response.split(b"\r\n\r\n",1)[1])
        self.unknown(body)
        self.assertEqual(self.bytes(),before)

    def test_F17_actual_anchor_drift_during_protected_read_exit(self):
        self.stop()
        real=sc.SecurityControl.status
        def drift(ledger):
            value=real(ledger)
            self.anchor.write_text("SYNTHETIC_DRIFT_DURING_READ")
            return value
        with patch.object(sc.SecurityControl,"status",autospec=True,side_effect=drift) as state, \
             patch.object(host,"write_anchor",side_effect=AssertionError("no repair")) as write:
            result=auth.status()
            self.unknown(result);state.assert_called_once();write.assert_not_called()
        self.assertEqual(self.anchor.read_text(),"SYNTHETIC_DRIFT_DURING_READ")


    def test_F18_status_does_not_reselect_or_initialize_workspace(self):
        calls=[]
        def workspace():
            calls.append("selection")
            return self.root
        with patch.object(storage_paths,"workspace_data",workspace), \
             patch.object(storage_paths,"session_paths",side_effect=AssertionError("profile selection")) as select:
            self.stop()
            count=len(calls)
            self.assertTrue(auth.status()["available"])
            self.assertEqual(len(calls),count)
            select.assert_not_called()


class ProtectedStatusFixtureTests(unittest.TestCase):
    def test_F14_mode2_actual_writer_pin_only_current_read_and_tamper_hold(self):
        with demo._fixture_demo() as (session,_,_,root):
            session.bind();session.verify_stop()
            before=demo._snapshot(session.f,session.data)
            with patch.object(host,"read_transaction",wraps=host.read_transaction) as read:
                result=auth.status()
                read.assert_called_once_with(session.f.path,timeout=.1,fixture=session.f.pin)
            self.assertTrue(result["available"]);self.assertEqual(result["persistence"],"PERSISTENCE_RECORDED")
            self.assertEqual(demo._snapshot(session.f,session.data),before)
            marker=session.f.marker
            obj=json.loads(marker.read_bytes());obj["metadata_sha256"]="0"*64
            marker.write_bytes(json.dumps(obj,sort_keys=True).encode("ascii"));corrupt=marker.read_bytes()
            with patch.object(host,"write_anchor",side_effect=AssertionError("no reanchor")) as write:
                result=auth.status();write.assert_not_called()
            self.assertTrue(result["stopped"]);self.assertFalse(result["available"])
            self.assertFalse(result["persisted"]);self.assertEqual(result["persistence"],"PERSISTENCE_UNCONFIRMED")
            self.assertEqual(marker.read_bytes(),corrupt)
        self.assertFalse(root.exists())


class SerializedAdapterTests(unittest.TestCase):
    """Separate deterministic controls, not replacements of the raw race."""
    def setUp(self):
        self.f=adapter.Tests()
        self.addCleanup(self.f.doCleanups);self.f.setUp()

    def test_A_serialized_duplicate_root_is_conflict_with_one_winner(self):
        f=self.f;f.s.initialize()
        first=f.s.create_project("First","a")
        _,other=f.reopen();other.initialize()
        before=f.owner.db.read_bytes();legacy=adapter.legacy_snapshot(f.c)
        f.deny("CONFLICT",other.create_project,"Duplicate","a")
        self.assertEqual(f.s.list_projects(),(first,))
        self.assertEqual(f.owner.db.read_bytes(),before)
        self.assertEqual(adapter.legacy_snapshot(f.c),legacy)

    def test_B_serialized_stale_cas_conflict_keeps_committed_message(self):
        f=self.f;a,b,c,d=f.seed_scope()
        f.s.save_draft(a.id,c.id,0,"pending")
        view,message=f.s.append_message(a.id,c.id,1,"committed")
        _,other=f.reopen();other.initialize()
        before=f.owner.db.read_bytes();legacy=adapter.legacy_snapshot(f.c)
        f.deny("CONFLICT",other.append_message,a.id,c.id,1,"duplicate")
        self.assertEqual(f.s.read_conversation(a.id,c.id),(view,(message,)))
        self.assertEqual(f.owner.db.read_bytes(),before)
        self.assertEqual(adapter.legacy_snapshot(f.c),legacy)
