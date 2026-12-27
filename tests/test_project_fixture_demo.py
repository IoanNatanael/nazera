"""Actual fixed setup/Handler/owner and failure oracles, no live server."""
from contextlib import contextmanager,redirect_stdout
from io import StringIO
import json
import sys
import unittest
from unittest.mock import patch

from tools import project_fixture_demo as demo
import execution_authority as authority
import profile_guard
import project_read_only_http as read_http
from project_native_transaction_owner import ProtectedFixtureStore
import security_control as sc
import security_state as host
import storage_paths
import stop_signal


class ProjectFixtureDemoTests(unittest.TestCase):
    def assert_clean(self):
        self.assertFalse(profile_guard._HANDLES)
        self.assertFalse(host._BOUNDED_FIXTURES)
        self.assertNotIn("app",sys.modules)

    def test_D01_fixed_offline_checker_actual_scope_stop_cleanup(self):
        original=authority._STOP
        result=demo.run_demo()
        self.assertEqual(result["status"],"FIXTURE_DEMO_OFFLINE_PASS")
        self.assertEqual(result["counts"],[2,3,4])
        self.assertEqual(result["projects"],["Proiect Atlas · Demo","Proiect Lumen · Demo"])
        self.assertEqual(result["same_conversation_name"],"Jurnal de lucru")
        self.assertEqual(result["empty_conversation"],"Conversație goală")
        self.assertEqual(result["default_off"],"403_HOLD_DENIED")
        self.assertEqual(result["cross_project"],"404_NOT_FOUND")
        self.assertEqual(result["root_loss"],"409_HOLD_MISSING")
        self.assertEqual(result["stop"],"PERSISTENCE_RECORDED")
        self.assertEqual(result["cleanup_effects"],"UNCONFIRMED")
        self.assertEqual(result["fixture_cleanup"],"VERIFIED_REMOVED")
        self.assertFalse(result["operational_authority"])
        self.assertEqual(result["native_windows"],"NOT_RUN")
        self.assertEqual(result["browser"],"NOT_RUN")
        self.assertNotEqual(result["ledger_before_stop_sha256"],result["ledger_after_stop_sha256"])
        self.assertIs(authority._STOP,original);self.assertFalse(original.is_set())
        self.assertNotIn(demo._TOKEN,json.dumps(result));self.assert_clean()

    def test_D02_actual_protected_mode2_one_spent_approval_and_exact_bounds(self):
        with demo._fixture_demo() as (s,empty,seeded,root):
            self.assertEqual(empty.counts,(0,0,0));self.assertEqual(seeded.counts,(2,3,4))
            self.assertEqual(s.f.pin.mode,2);self.assertTrue(s.f.owner.spent)
            self.assertEqual(s.f.owner.calls,1);self.assertTrue(s.f.pin._enable_spent)
            self.assertEqual(s.f.pin.metadata_policy,host.PROJECT_METADATA_BOUNDS_V1)
            self.assertIs(host._BOUNDED_FIXTURES[str(s.f.path)],s.f.pin)
            self.assertEqual(empty.ledger_sha256,seeded.ledger_sha256)
            self.assertNotEqual(empty.metadata_sha256,seeded.metadata_sha256)
            self.assertEqual(seeded.text_bytes,sum(len(x.encode("utf-8")) for group in demo._MESSAGES for x in group))
            self.assertLessEqual(seeded.canonical_bytes,4812154)
            self.assertEqual(demo._snapshot(s.f,s.data),seeded)
            self.assertFalse(hasattr(s.server,"socket"))
            self.assertEqual(list(root.rglob("*.sqlite")),[s.f.path])
        self.assertFalse(root.exists());self.assert_clean()

    def test_D03_default_off_wrong_token_fake_binding_denied_before_any_read(self):
        with demo._fixture_demo() as (s,_,seeded,_):
            s.verify_off()
            with patch.object(host,"read_transaction",side_effect=AssertionError("unexpected read")) as read:
                self.assertEqual(s._response("projects",auth="missing"),(403,{"error":"Token invalid"}))
                s.server._project_read_only_fixture=s.store
                self.assertEqual(s._response("projects"),(409,{"error":"HOLD_DENIED"}))
                del s.server._project_read_only_fixture
                read.assert_not_called()
            s.bind()
            self.assertIs(type(s.server._project_read_only_fixture),read_http._FixtureReadBinding)
            self.assertIs(s.server._project_read_only_fixture.pin,s.f.pin)
            self.assertEqual(demo._snapshot(s.f,s.data),seeded)

    def test_D04_distinct_same_named_actual_histories_empty_and_export_spy(self):
        with demo._fixture_demo() as (s,_,seeded,_):
            s.verify_off();s.bind();s.guard.reset_mock()
            self.assertEqual(s._response("atlas"),(200,s.data.detail("atlas")))
            s.guard.assert_called_once_with(demo._json(s.data.detail("atlas")),extra=(demo._TOKEN,))
            self.assertEqual(s._response("lumen"),(200,s.data.detail("lumen")))
            self.assertEqual(s._response("empty"),(200,s.data.detail("empty")))
            self.assertNotEqual(s.data.detail("atlas")["messages"],s.data.detail("lumen")["messages"])
            self.assertEqual(s.data.conversation("atlas")["name"],s.data.conversation("lumen")["name"])
            self.assertNotEqual(s.data.p,s.data.q);self.assertNotEqual(s.data.c,s.data.d)
            s.verify_reads();self.assertEqual(demo._snapshot(s.f,s.data),seeded)

    def test_D05_wrong_composite_owner_denied_before_root_or_content(self):
        with demo._fixture_demo() as (s,_,seeded,_):
            s.bind()
            with patch.object(s.roots,"recheck",side_effect=AssertionError("wrong owner root oracle")) as root, \
                 patch.object(ProtectedFixtureStore,"_messages",side_effect=AssertionError("foreign content")) as content:
                for label in ("cross_atlas","cross_lumen","unknown_chat"):
                    self.assertEqual(s._response(label),(404,{"error":"NOT_FOUND"}))
                root.assert_not_called();content.assert_not_called()
            self.assertEqual(demo._snapshot(s.f,s.data),seeded)

    def test_D06_root_missing_and_read_exit_ambiguity_no_content_no_write(self):
        with demo._fixture_demo() as (s,_,seeded,_):
            s.bind();s.verify_root_hold();real=host.read_transaction
            @contextmanager
            def ambiguous(*a,**kw):
                with real(*a,**kw) as db:yield db
                raise sc.SecurityDenied("SYNTHETIC_RAW_ERROR_NEVER_ECHO")
            with patch.object(host,"read_transaction",ambiguous):
                status,body=s._response("atlas")
                self.assertEqual((status,body),(503,{"error":"HOLD_DENIED"}))
            self.assertEqual(demo._snapshot(s.f,s.data),seeded)

    def test_D07_actual_owner_lock_loss_refused_and_poisoned_no_read(self):
        with demo._fixture_demo() as (s,_,_,root):
            s.bind();key=str(s.f.profile)
            with profile_guard._LOCK:fd=profile_guard._HANDLES.pop(key)
            try:
                with patch.object(host,"read_transaction",side_effect=AssertionError("owner lost")) as read:
                    self.assertEqual(s._response("atlas"),(503,{"error":"HOLD_DENIED"}))
                    read.assert_not_called()
                self.assertTrue(s.f.pin._failed)
            finally:
                with profile_guard._LOCK:profile_guard._HANDLES[key]=fd
        self.assertFalse(root.exists());self.assert_clean()

    def test_D08_actual_anchor_drift_fails_closed_no_repair(self):
        with demo._fixture_demo() as (s,_,_,root):
            s.bind()
            anchor=json.loads(s.f.marker.read_bytes());anchor["metadata_sha256"]="0"*64
            s.f.marker.write_bytes(json.dumps(anchor,sort_keys=True).encode("ascii"));before=s.f.marker.read_bytes()
            with patch.object(host,"write_anchor",side_effect=AssertionError("repair forbidden")) as repair:
                self.assertEqual(s._response("atlas"),(503,{"error":"HOLD_DENIED"}))
                repair.assert_not_called()
            self.assertEqual(s.f.marker.read_bytes(),before)
        self.assertFalse(root.exists());self.assert_clean()

    def test_D09_actual_stop_same_db_metadata_preserved_no_replay(self):
        with demo._fixture_demo() as (s,_,seeded,_):
            s.bind();after=s.verify_stop()
            self.assertTrue(after.stopped)
            self.assertEqual(after.metadata_sha256,seeded.metadata_sha256)
            self.assertNotEqual(after.ledger_sha256,seeded.ledger_sha256)
            self.assertTrue(s.f.latch.is_set())
            self.assertTrue(stop_signal.requested(s.f.workspace))
            self.assertEqual(s._response("lumen"),(200,s.data.detail("lumen")))
            with self.assertRaises(demo.DemoHold):s._response("stop")
            self.assertEqual(demo._snapshot(s.f,s.data),after)

    def test_D10_failed_setup_after_owner_registered_disposes_without_binding(self):
        captured=[];real=demo.BoundedFixture.__init__
        def fail(f,root):
            real(f,root);captured.append((root,f.pin));raise RuntimeError("synthetic setup failure")
        with patch.object(demo.BoundedFixture,"__init__",fail),patch.object(read_http,"_bind_fixture",side_effect=AssertionError("must not bind")) as bind:
            with self.assertRaisesRegex(demo.DemoHold,"^HOLD_PROJECT_FIXTURE_DEMO$"):demo.run_demo()
            bind.assert_not_called()
        self.assertEqual(len(captured),1);root,pin=captured[0]
        self.assertFalse(root.exists());self.assertTrue(pin._failed);self.assert_clean()

    def test_D11_failed_setup_before_pin_releases_existing_owner_handles(self):
        captured=[];real=demo.BoundedFixture.__init__
        def observe(f,root):
            captured.append(root)
            return real(f,root)
        with patch.object(demo.BoundedFixture,"__init__",observe),patch.object(host,"FixturePin",side_effect=RuntimeError("synthetic pin unavailable")):
            with self.assertRaisesRegex(demo.DemoHold,"^HOLD_PROJECT_FIXTURE_DEMO$"):demo.run_demo()
        self.assertEqual(len(captured),1);self.assertFalse(captured[0].exists());self.assert_clean()

    def test_D12_refuse_arguments_and_existing_app_without_provisioning(self):
        with patch.object(sys,"argv",["project_fixture_demo.py","--some-path"]),patch.object(demo,"run_demo",side_effect=AssertionError("unexpected provision")) as run:
            out=StringIO()
            with redirect_stdout(out):self.assertEqual(demo.main(),2)
            run.assert_not_called();self.assertEqual(json.loads(out.getvalue())["reason"],"NO_ARGUMENTS")
        with patch.dict(sys.modules,{"app":object()}),patch.object(demo.BoundedFixture,"__init__",side_effect=AssertionError("existing app")) as create:
            with self.assertRaises(demo.DemoHold):demo.run_demo()
            create.assert_not_called()
        with patch.object(authority,"RESTRICTED_SESSION",False),patch.object(demo.BoundedFixture,"__init__",side_effect=AssertionError("not restricted")) as create:
            with self.assertRaises(demo.DemoHold):demo.run_demo()
            create.assert_not_called()
        self.assert_clean()

    def test_D13_teardown_invalidates_retained_session_and_binding(self):
        with demo._fixture_demo() as (s,_,_,root):
            s.bind();pin=s.f.pin
            self.assertEqual(s._response("atlas"),(200,s.data.detail("atlas")))
        self.assertTrue(s.closed);self.assertTrue(pin._failed)
        self.assertIsNone(s.app._session_token);self.assertFalse(hasattr(s.server,"_project_read_only_fixture"))
        self.assertFalse(root.exists())
        with self.assertRaises(demo.DemoHold):s._response("atlas")
        self.assert_clean()

    def test_D14_stop_marker_failure_remains_uncertain_no_retry_cleanup(self):
        with demo._fixture_demo() as (s,_,seeded,root):
            s.bind()
            with patch.object(stop_signal,"request",side_effect=OSError("synthetic marker failure")) as marker:
                with self.assertRaises(demo.DemoHold):s.verify_stop()
                marker.assert_called_once_with(s.f.workspace)
            result=authority._STOP_RESULT
            self.assertTrue(s.f.latch.is_set())
            self.assertEqual(result["persistence"],"PERSISTENCE_UNCONFIRMED")
            self.assertFalse(result["marker_requested"]);self.assertTrue(result["persisted"])
            self.assertFalse(stop_signal.requested(s.f.workspace))
            after=demo._snapshot(s.f,s.data)
            self.assertTrue(after.stopped);self.assertEqual(after.metadata_sha256,seeded.metadata_sha256)
            with self.assertRaises(demo.DemoHold):s._response("stop")
            self.assertEqual(demo._snapshot(s.f,s.data),after)
        self.assertFalse(root.exists());self.assert_clean()
