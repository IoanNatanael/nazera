"""Standalone synthetic fixture. No listener, HTTP client, browser or child."""
from email.message import Message
import io
import os
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch, call

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.restricted_demo import run_demo as kit


class Boundary(unittest.TestCase):
    def test_isolated_session(self):
        with tempfile.TemporaryDirectory(dir=kit.ROOT.parent) as tmp:
            root = kit.plan(Path(tmp), [])
            proposal, owned = kit.fresh_profile(root, kit.reserve(root))
            profile = proposal[0]
            output = Mock(isatty=lambda: True)
            pin = "a"*40
            with patch.dict(os.environ, kit.child_env(os.environ["SystemRoot"], profile), clear=True):
                import restricted_policy as policy
                self.assertFalse(policy.OFFLINE_DEMO)
                for tty, line in ((False, "CONFIRM OFFLINE\n"), (True, ""), (True, "yes\n")):
                    with self.assertRaises(kit.Hold):
                        policy.arm_offline_demo(proposal, owned, Mock(
                            isatty=lambda: tty, readline=lambda: line), output, pin)
                self.assertFalse(policy.OFFLINE_DEMO)
                outbound = []
                def observe(event, args):
                    try:
                        policy._deny_outbound(event, args)
                    except PermissionError:
                        outbound.append(event)
                sys.addaudithook(observe)
                seen = []
                forbidden = set("gemini_api credentials external_providers python_lab "
                                "model_registry autonomous_tools engineering_execution "
                                "specialist_tools tool_ecosystem secure_http research_tools "
                                "semantic_memory data_engine webbrowser".split())

                def spy(frame, event, arg):
                    if event != "call":return
                    module, name = frame.f_globals.get("__name__"), frame.f_code.co_name
                    if ((module in forbidden and name.islower() and not name.startswith("<"))
                            or name in ("_select_windows_profile", "migrate_workspace",
                                        "available", "ollama", "refresh_catalog")):
                        seen.append((module, name))

                sys.setprofile(spy)
                try:
                    with patch.object(kit.secrets, "token_hex", return_value="1"*16):
                        policy.arm_offline_demo(proposal, owned, Mock(
                            isatty=lambda: True, readline=lambda: "CONFIRM OFFLINE "+"1"*16+"\n"),
                            output, pin)
                    self.assertTrue(policy.RESTRICTED_SESSION)
                    with self.assertRaises(RuntimeError):
                        policy.arm_offline_demo(proposal, owned, None, output, pin)
                    self.assertEqual(outbound, [])
                    for event in ("socket.connect", "socket.sendto", "socket.getaddrinfo",
                                  "subprocess.Popen", "os.startfile", "urllib.Request"):
                        with self.assertRaises(PermissionError):
                            sys.audit(event)
                    self.assertEqual(len(outbound), 6)
                    outbound.clear()
                    import storage_paths
                    paths = storage_paths.session_paths()
                    self.assertEqual((paths.workspace, paths.profile), (profile, profile))
                    import app
                    self.bind_fixture(app)
                    app.e.recover()
                    app.ae.recover()
                    app.authority.startup_recover()
                    self.assertIn('data-offline-demo="1"', app.render_index())
                    self.routes(app)
                    self.close_fixture(app, paths)
                    self.assertEqual(list(Path(tmp).iterdir()), [profile.parent])
                    self.assertEqual(list(profile.parent.iterdir()), [profile])
                finally:
                    sys.setprofile(None)
                self.assertEqual(seen, [])
                self.assertEqual(outbound, [])
                with self.assertRaises(PermissionError):
                    app.e.available()

    def close_fixture(self, app, paths):
        # No real server, recovery, console reader or browser. Real STOP already latched.
        with patch.object(app, "LocalServer") as constructor, \
                patch.object(app, "start_pair_console", return_value=True), \
                patch.object(app.e, "recover") as recover, patch.object(app.ae, "recover"), \
                patch.object(app.authority, "startup_recover"), \
                patch.object(app.threading, "Timer", side_effect=AssertionError), \
                patch.object(app.authority, "request_emergency_stop",
                             wraps=app.authority.request_emergency_stop) as latch:
            server = constructor.return_value
            server.serve_forever.side_effect = KeyboardInterrupt
            with patch("builtins.print"):
                app.run_offline_demo(paths)
            constructor.assert_called_once_with(("127.0.0.1", 8773), app.Handler)
            latch.assert_called()
            server.server_close.assert_called_once()
            self.assertTrue(app._closing)
            self.assertIsNone(app._issue_pair())
            server.reset_mock()
            recover.side_effect = OSError
            with self.assertRaises(OSError):
                app.run_offline_demo(paths)
            server.server_close.assert_called_once()
            server.serve_forever.assert_not_called()
            server.reset_mock()
            recover.side_effect = None
            with patch.object(app, "start_pair_console", return_value=False), \
                    self.assertRaises(RuntimeError):
                app.run_offline_demo(paths)
            server.server_close.assert_called_once()
            server.serve_forever.assert_not_called()

    def bind_fixture(self, app):
        server = app.LocalServer.__new__(app.LocalServer)
        server.socket = Mock()
        for addr in [("0.0.0.0", app.PORT), ("127.0.0.1", 0)]:
            server.server_address = addr
            with self.assertRaises(OSError):server.server_bind()
        server.socket.bind.assert_not_called()
        addr = ("127.0.0.1", app.PORT)
        server.server_address = server.socket.getsockname.return_value = addr
        server.socket.bind.side_effect = OSError("occupied")
        with self.assertRaisesRegex(OSError, "occupied"):server.server_bind()
        self.assertEqual(server.socket.method_calls, [
            call.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1), call.bind(addr)])
        server.socket.bind.side_effect = None
        server.server_bind()
        self.assertEqual((server.server_name, server.server_port), addr)

        # Exercise only server_bind, never construct a listener or call listen/connect.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as first, \
                socket.socket(socket.AF_INET, socket.SOCK_STREAM) as second:
            server.socket = first
            server.server_address = ("127.0.0.1", 0)
            with patch.object(app, "PORT", 0):
                server.server_bind()
            endpoint = first.getsockname()
            self.assertEqual(endpoint[0], "127.0.0.1")
            self.assertNotIn(endpoint[1], (0, app.PORT))
            self.assertEqual(first.getsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE), 1)
            self.assertEqual(first.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN), 0)
            server.socket = second
            server.server_address = endpoint
            with patch.object(app, "PORT", endpoint[1]), self.assertRaises(OSError) as exc:
                server.server_bind()
            self.assertIn(exc.exception.winerror, (10013, 10048))
            self.assertEqual(second.getsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE), 1)
            self.assertEqual(first.getsockname(), endpoint)
            print("Exclusive IPv4 loopback, non-listening, collision", exc.exception.winerror)

    def routes(self, app):
        import http_routes
        code = app._issue_pair()
        token = app._consume_pair(code, time.monotonic()+2)
        self.assertTrue(app._valid_token(token))
        self.assertIsNone(app._consume_pair(code, time.monotonic()+2))

        def dispatch(method, path, session=token):
            h = app.Handler.__new__(app.Handler)
            h.command, h.path = method, path
            h.requestline = f"{method} {path} HTTP/1.1"
            h.headers = Message()
            h.headers["Host"] = "127.0.0.1:8773"
            h.headers["X-Studio-Token"] = session
            h.wfile = io.BytesIO()
            h.send_response, h.send_header, h.end_headers = Mock(), Mock(), Mock()
            getattr(h, "do_"+method)()
            return h.send_response.call_args.args[0]

        status = "/api/security/status"
        self.assertEqual(dispatch("GET", status, "bad"), 403)
        self.assertEqual(dispatch("GET", status), 200)
        for path in http_routes._GET - {"/", "/ui.js", "/style.css", status}:
            self.assertEqual(dispatch("GET", path), 403, path)
        for path in (http_routes._POST - {app.PAIR_PATH, app.STOP_PATH}) | {
                "/api/external/groq/discover", "/api/autonomous/"+"a"*32+"/start",
                "/api/missions/"+"a"*12+"/start"}:
            self.assertEqual(dispatch("POST", path), 403, path)
        self.assertFalse(app.export_guard.permitted(token.encode()))
        self.assertFalse(app.export_guard.permitted(code.encode()))
        self.assertFalse(app.authority.status()["stopped"])
        for session, expected in (("bad", 403), (token, 202)):
            reader = Mock(deadline=time.monotonic()+2)
            reader.line.side_effect = [app.STOP_PREFIX+b"HTTP/1.1\r\n",
                b"Host: 127.0.0.1:8773\r\n", b"X-Studio-Token: "+session.encode()+b"\r\n",
                b"Content-Type: application/json\r\n", b"Content-Length: 2\r\n", b"\r\n"]
            reader.body.return_value = b"{}"
            with patch.object(app, "_stop_reply") as reply:
                app._stop_exchange(reader, app.STOP_PREFIX)
                self.assertEqual(reply.call_args.args[2], expected)
            self.assertEqual(app.authority.is_stopped(), expected == 202)
        self.assertEqual(app.authority.emergency_stop()["persistence"], "PERSISTENCE_RECORDED")
        self.assertEqual(dispatch("GET", status), 200)
        root = app.storage_paths.user_data_root()
        with patch.object(Path, "lstat", side_effect=PermissionError):
            self.assertFalse(app.export_guard.permitted(b"synthetic"))
        (root/"gemini.json").touch()
        self.assertEqual(dispatch("GET", status), 403)
        (root/"gemini.json").rename(root/"synthetic")
        (root/"providers").mkdir()
        self.assertEqual(dispatch("GET", status), 403)


if __name__ == "__main__":
    unittest.main()
