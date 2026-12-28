"""NZ456: socketless actual Handler, route parser and distinct project/STOP fixtures."""
from contextlib import contextmanager
import builtins
import json
from pathlib import Path
import unittest
from unittest.mock import patch, Mock

import test_project_read_only_http as p
import test_stop_admission as h
import project_read_only_http as project
import execution_authority as authority
import security_state as host
import storage_paths

ROOT=Path(__file__).resolve().parents[1]
TOKEN=p.TOKEN


class NoProjectBinding:
    def __init__(self,real):
        self.real=real
        self.touched=0
    def __getattr__(self,key):
        if key=="_project_read_only_fixture":
            self.touched+=1
            raise AssertionError("offline accessed private binding")
        return getattr(self.real,key)


class ShellProjectTests(unittest.TestCase):
    setUp=p.ProjectReadOnlyTests.setUp
    wire=p.ProjectReadOnlyTests.wire
    response=p.ProjectReadOnlyTests.response
    get=p.ProjectReadOnlyTests.get
    url=p.ProjectReadOnlyTests.url
    snapshot=p.ProjectReadOnlyTests.snapshot

    @contextmanager
    def offline(self):
        original=self.server
        proxy=NoProjectBinding(original)
        imports=[]
        real_import=builtins.__import__
        def watch(name,*args,**kwargs):
            if name=="project_read_only_http":
                imports.append(name)
                raise AssertionError("offline project import")
            return real_import(name,*args,**kwargs)
        self.server=proxy
        try:
            with patch.object(self.app,"OFFLINE_DEMO",True), \
                 patch.object(builtins,"__import__",side_effect=watch), \
                 patch.object(project,"fixture_get",side_effect=AssertionError("offline fixture access")) as store, \
                 patch.object(host,"read_transaction",side_effect=AssertionError("offline private read")) as read:
                yield
                self.assertEqual(imports,[])
                self.assertEqual(proxy.touched,0)
                store.assert_not_called();read.assert_not_called()
        finally:self.server=original

    def paths(self):
        return ("/api/projects","/api/projects/"+self.p,self.url(self.p),self.url(self.p,self.c))

    def test_I501_exact_four_offline_routes_refused_before_any_project_access(self):
        before=self.snapshot()
        with self.offline():
            for path in self.paths():
                self.assertEqual(self.get(path),(403,{"error":"Offline demo"}))
                for token in (None,b"wrong"):
                    self.assertEqual(self.get(path,token=token),(403,{"error":"Token invalid"}))
        self.assertEqual(self.snapshot(),before)

    def test_I502_alias_header_body_and_mutation_refusal_without_private_touch(self):
        before=self.snapshot()
        with self.offline():
            for path in ("/api/Projects","/api/projects/","/api/projects?x=1",
                         "/api/projects/"+self.p.upper(),"/api/projects//"+self.p,
                         "/api/%70rojects","/api/projects/"+self.p+"/chat"):
                self.assertEqual(self.response(path)[0],400,path)
            for path in self.paths():
                for extra,body in ((b"Content-Length: 1\r\n",b"x"),
                                   (b"Content-Length: 0\r\nContent-Length: 0\r\n",b""),
                                   (b"Transfer-Encoding: chunked\r\n",b"0\r\n\r\n"),
                                   (b"Host: localhost:8773\r\n",b""),
                                   (b"Origin: http://localhost:8773\r\nOrigin: http://localhost:8773\r\n",b"")):
                    self.assertIn(self.response(path,extra=extra,body=body)[0],(400,403))
                self.assertEqual(self.response(path,method=b"POST",extra=b"Content-Type: application/json\r\nContent-Length: 2\r\n",body=b"{}")[0],400)
                self.assertEqual(self.response(path,host_header=b"external.invalid")[0],400)
                self.assertEqual(self.response(path,extra=b"Origin: http://external.invalid\r\n")[0],400)
        self.assertEqual(self.snapshot(),before)

    def test_I503_distinct_non_demo_project_path_and_header_checks_unchanged(self):
        before=self.snapshot()
        with patch.object(self.app,"OFFLINE_DEMO",False):
            for path in self.paths():
                self.assertEqual(self.response(path)[0],200,path)
                self.assertEqual(self.response(path,extra=b"Content-Length: 0\r\nContent-Length: 0\r\n")[0],400)
                self.assertEqual(self.response(path,token=None)[0],403)
            status,obj=self.get(self.url(self.p,self.c));self.assertEqual(status,200)
            self.assertEqual([x["text"] for x in obj["messages"]],["FIRST selected ș🙂","SECOND selected"])
            self.assertNotIn("PRIVATE_DRAFT_A",json.dumps(obj))
        self.assertEqual(self.snapshot(),before)


class ShellStopTests(unittest.TestCase):
    setUp=h.StopAdmission.setUp
    wire=h.StopAdmission.wire
    handler=h.StopAdmission.handler
    ledger=h.StopAdmission.ledger

    def setup_shell(self):
        self.stubs["engine"].ROOT=ROOT
        self.enterContext(patch.object(self.app,"OFFLINE_DEMO",True))

    def get(self,path,token=TOKEN):
        _,raw=self.handler(self.wire(b"",method=b"GET",path=path.encode(),token=token))
        header,body=raw.split(b"\r\n\r\n",1)
        return int(header.split(b" ",2)[1]),body

    def test_I504_allowed_root_static_status_only_legacy_denied_before_services(self):
        self.setup_shell()
        self.stubs["engine"].available=Mock(side_effect=AssertionError("provider access"))
        self.stubs["engine"].public_missions=Mock(side_effect=AssertionError("legacy access"))
        for path in ("/","/style.css","/ui.js"):
            status,body=self.get(path,None)
            self.assertEqual(status,200,path)
            if path=="/":self.assertIn(b'data-offline-demo="1"',body)
        self.assertEqual(self.get("/api/security/status",None)[0],403)
        status,body=self.get("/api/security/status")
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)["stopped"],False)
        for path in ("/api/health","/api/providers","/api/missions","/api/external","/api/storage","/api/learning/status","/api/autonomous"):
            self.assertEqual(self.get(path)[0],403,path)
        self.stubs["engine"].available.assert_not_called()
        self.stubs["engine"].public_missions.assert_not_called()

    def test_I505_offline_pairing_and_canonical_stop_remain_reachable(self):
        self.setup_shell();self.app._session_token=None
        code="B"*22;session="C"*43
        with patch.object(self.app.secrets,"token_urlsafe",side_effect=[code,session]):
            self.assertEqual(self.app._issue_pair(),code)
            wire=self.wire(json.dumps({"code":code}).encode(),path=b"/api/security/pair",token=None,
                           extra=b"Origin: http://localhost:8773\r\n")
            _,raw=self.handler(wire)
            self.assertIn(b"200 OK",raw)
            self.assertEqual(json.loads(raw.split(b"\r\n\r\n",1)[1]),{"token":session})
            _,replay=self.handler(wire)
            self.assertIn(b"403 Forbidden",replay)
        _,bad=self.handler(self.wire(token=b"wrong"))
        self.assertIn(b"403 Forbidden",bad)
        self.assertFalse(authority.is_stopped())
        _,good=self.handler(self.wire(token=session.encode()))
        self.assertIn(b"202 Accepted",good)
        self.assertTrue(authority.is_stopped())
        self.assertIn(b"PERSISTENCE_UNCONFIRMED",good)
        done=Mock();done.wait.return_value=False
        authority.watch_stop(done,self.root)
        status,body=self.get("/api/security/status",session.encode())
        self.assertEqual(status,200);obs=json.loads(body)
        self.assertTrue(obs["stopped"]);self.assertTrue(obs["persisted"])
        self.assertEqual(obs["cleanup"],"UNCONFIRMED")
        self.assertTrue(self.ledger().status()["stopped"])

    def test_I511_offline_mock_shell_does_not_open_browser_or_serve_without_console(self):
        self.setup_shell()
        from types import SimpleNamespace
        server=Mock();paths=SimpleNamespace(workspace=self.root)
        with patch.object(self.app,"LocalServer",side_effect=AssertionError("no actual server")) as ctor, \
             patch.object(storage_paths,"session_paths",return_value=object()), \
             patch.object(self.stubs["engine"],"recover",create=True) as classic, \
             patch.object(self.stubs["autonomous_engine"],"recover",create=True) as auto, \
             patch.object(self.app.authority,"startup_recover") as recover, \
             patch.object(self.app.threading,"Thread") as thread, \
             patch.object(self.app.threading,"Timer",side_effect=AssertionError("browser timer")) as timer, \
             patch.object(self.app,"start_pair_console",return_value=False), \
             patch.object(self.app,"close_server") as close:
            with self.assertRaisesRegex(RuntimeError,"Offline handoff required"):
                self.app.run_offline_demo(paths)
            ctor.assert_not_called()
            # Pure fake shell seam: no LocalServer, watcher, actual console,
            # browser or recovery action. Existing function order is exercised.
            with self.assertRaisesRegex(RuntimeError,"Interactive pairing unavailable"):
                self.app._serve(server,paths)
            classic.assert_called_once();auto.assert_called_once();recover.assert_called_once()
            thread.return_value.start.assert_called_once();timer.assert_not_called()
            server.serve_forever.assert_not_called();close.assert_called_once()


class ShellPinTests(unittest.TestCase):
    def test_I512_standalone_launcher_rejects_combined_branch_and_parent(self):
        from tools.restricted_demo import run_demo as kit
        self.assertEqual(kit.BRANCH,"candidate/nz390-restricted-launch-pin")
        self.assertEqual(kit.BASE,"7da67d66252c17509acacb5a0e39147e76673be6")
        pin="a"*40
        git=Mock(return_value=b"refs/heads/candidate/nz456-integrated-i5-restricted-shell")
        with self.assertRaisesRegex(kit.Hold,"wrong branch"):kit.checkout(pin,git)
        git.assert_called_once_with("symbolic-ref","HEAD")
        git=Mock(side_effect=[("refs/heads/"+kit.BRANCH).encode(),
                              (pin+" 3910344abcfd38d2f6677d6b2a17aa3957ef86f3").encode()])
        with self.assertRaisesRegex(kit.Hold,"parent"):kit.checkout(pin,git)
        self.assertEqual(git.call_count,2)


class ShellImportTests(unittest.TestCase):
    def test_I513_offline_import_and_provider_registry_denial_in_fresh_fixture(self):
        # This is a deliberately synthetic offline flag for import testing on
        # Linux, not arm_offline_demo or native handoff/launch qualification.
        import os,sys,tempfile
        import restricted_policy as policy
        import credentials
        import model_registry
        self.assertFalse({"engine","gemini_api","quotas","export_guard"}&set(sys.modules))
        with tempfile.TemporaryDirectory() as td, \
             patch.dict(os.environ,{"RSA_DATA":td}), \
             patch.object(storage_paths,"_session_paths",None), \
             patch.object(policy,"OFFLINE_DEMO",True), \
             patch.object(credentials,"load",side_effect=AssertionError("credential access")) as load, \
             patch.object(model_registry,"load",side_effect=AssertionError("catalog refresh")) as catalog:
            import engine,gemini_api,quotas,export_guard,external_providers
            self.assertTrue(export_guard.OFFLINE_DEMO)
            self.assertFalse(gemini_api.KEY)
            self.assertEqual(external_providers.SESSION,{})
            with patch.object(external_providers,"db",side_effect=AssertionError("provider DB")) as db, \
                 patch.object(gemini_api,"status",side_effect=AssertionError("provider status")) as status:
                with self.assertRaisesRegex(PermissionError,"Offline demo"):
                    engine.available()
                status.assert_not_called()
                self.assertTrue(export_guard.permitted(b"safe synthetic"))
                export_guard.register_secret("synthetic-session-only")
                self.assertFalse(export_guard.permitted(b"synthetic-session-only"))
                root=Path(td);(root/"providers").mkdir()
                self.assertFalse(export_guard.permitted(b"safe synthetic"))
                db.assert_not_called()
            load.assert_not_called();catalog.assert_not_called()
