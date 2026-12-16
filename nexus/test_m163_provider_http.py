"""M163 HTTP diagnostics: synthetic HTTP replies only, no live provider."""
from contextlib import closing
from email.message import Message
import io
import json
import os
from pathlib import Path
import sqlite3
import threading
import time
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

from aml.provider_budget import PROBE_NAMES
from nexus_opencode_gemini_relay import gemini_relay, MAX_ERROR_BODY
from nexus_opencode_project import RelayFailure

MODEL = next(iter(PROBE_NAMES))
SECRET = "fixture-secret-never-export"
HEADER = "fixture-header-never-export"


def error_body(status, enum, *, reason=None, array=False, message=SECRET):
    error = {"code": status, "status": enum, "message": message,
             "prompt": SECRET, "details": [{"metadata": {"secret": SECRET}}]}
    if reason is not None:
        error["details"].append({"@type": "type.googleapis.com/google.rpc.ErrorInfo",
                                 "reason": reason, "metadata": {"secret": SECRET}})
    body = {"error": error}
    return json.dumps([body] if array else body).encode()


def http_error(status, body, retry=None):
    headers = Message()
    headers["X-Diagnostic"] = HEADER
    if retry is not None:
        headers["Retry-After"] = str(retry)
    return HTTPError("https://fixture.invalid/"+SECRET, status, SECRET, headers, io.BytesIO(body))


def expected(status, enum=None, reason=None):
    result = {"phase": "GEMINI_HTTP_RESPONSE", "http_status": status}
    if enum:
        result["google_status"] = enum
    if reason:
        result["google_reason"] = reason
    return result


class RelayHttpTests(unittest.TestCase):
    def relay_error(self, exc, code, diag, writes=(), *, write_failure=False, native=False):
        cancel = threading.Event()
        ledger = Mock()
        ledger.call.side_effect = lambda op, **kw: (
            "ATTEMPT_RESERVED" if op == "reserve" else "RECORDED")
        if write_failure:
            ledger.call.side_effect = ["ATTEMPT_RESERVED", OSError("fixture")]
        budget = Mock()
        budget.clock.return_value = time.time()
        opener = Mock()
        opener.open.side_effect = exc
        with patch("nexus_opencode_gemini_relay.urllib.request.build_opener", return_value=opener), \
             patch("nexus_opencode_gemini_relay.cooldown_until", return_value=0) as cooldown, \
             patch("nexus_opencode_gemini_relay.agent_call", return_value="ATTEMPT_RESERVED") as reserve, \
             patch("nexus_opencode_gemini_relay.mark_daily_limit") as daily, \
             patch("nexus_opencode_gemini_relay.observe_cooldown") as observe:
            send = gemini_relay(budget=budget if native else None, ledger=None if native else ledger,
                                mission_key="M-163", model=MODEL, remaining=10, reserve=0, cap=1,
                                free_ready=lambda: True, data_allowed=lambda _: True,
                                credential=lambda: SECRET, cancel=cancel)
            with self.assertRaises(RelayFailure) as caught:
                send({"model": MODEL, "stream": True, "messages": []}, time.time()+10)
            failure = caught.exception
            self.assertEqual(failure.code, code)
            self.assertEqual(failure.diagnostic, diag)
            exported = json.dumps(failure.diagnostic)+str(failure)
            for value in (SECRET, HEADER, "fixture.invalid"):
                self.assertNotIn(value, exported)
            opener.open.assert_called_once()
            if native:
                ledger.call.assert_not_called()
                cooldown.assert_called_once()
                reserve.assert_called_once()
                if writes and writes[0][0] == "daily":
                    daily.assert_called_once_with(budget, MODEL)
                else:
                    daily.assert_not_called()
                if writes and writes[0][0] == "observe":
                    observe.assert_called_once_with(budget, MODEL, writes[0][1])
                else:
                    observe.assert_not_called()
            else:
                cooldown.assert_not_called()
                reserve.assert_not_called()
                daily.assert_not_called()
                observe.assert_not_called()
                calls = ledger.call.call_args_list
                self.assertEqual(len(calls), 1+len(writes))
                self.assertEqual(calls[0].args, ("reserve",))
                self.assertEqual(calls[0].kwargs["cap"], 1)
                for call, (op, seconds) in zip(calls[1:], writes):
                    self.assertEqual(call.args, (op,))
                    self.assertEqual(call.kwargs, {"model": MODEL, **({"seconds": seconds} if seconds else {})})

    def test_request_model_and_transient_errors(self):
        for status, enum in ((400, "INVALID_ARGUMENT"), (404, "NOT_FOUND"),
                             (500, "INTERNAL"), (503, "UNAVAILABLE")):
            with self.subTest(status=status):
                self.relay_error(http_error(status, error_body(status, enum, array=status==404)),
                                 "PROVIDER_HTTP", expected(status, enum))

    def test_existing_auth_and_quota_semantics(self):
        for status, enum in ((401,"UNAUTHENTICATED"), (402,"FAILED_PRECONDITION"), (403,"PERMISSION_DENIED")):
            for native in (False, True):
                with self.subTest(status=status, native=native):
                    self.relay_error(http_error(status,error_body(status,enum,reason="CREDENTIALS_MISSING")),
                                     "AUTH_REJECTED",expected(status,enum,"CREDENTIALS_MISSING"),
                                     (("observe",300),),native=native)
        for native in (False,True):
            self.relay_error(http_error(429,error_body(429,"RESOURCE_EXHAUSTED",message="requests/day "+SECRET)),
                             "DAILY_LIMIT",expected(429,"RESOURCE_EXHAUSTED"),(("daily",None),),native=native)
            self.relay_error(http_error(429,error_body(429,"RESOURCE_EXHAUSTED"),retry=120),
                             "PROVIDER_RATE_LIMIT",expected(429,"RESOURCE_EXHAUSTED"),
                             (("observe",120),),native=native)

    def test_invalid_or_oversized_body_and_unknown_enum(self):
        for body in (b"{broken", b"\xff", b"["+b"["*2000, b"x"*(MAX_ERROR_BODY+1),
                     error_body(400,SECRET,reason=HEADER),
                     error_body(404,"NOT_FOUND"), b'{"error":{"details":"malformed"}}'):
            with self.subTest(size=len(body)):
                self.relay_error(http_error(400,body),"PROVIDER_HTTP",expected(400))

    def test_unreadable_body_and_quota_write_failure(self):
        class Broken(io.BytesIO):
            def read1(self, *args):
                raise OSError("fixture read")
            def read(self, *args):
                raise OSError("fixture read")
        for status in (400,429):
            exc = HTTPError("https://fixture.invalid",status,SECRET,Message(),Broken())
            self.relay_error(exc,"PROVIDER_HTTP",expected(status))
        self.relay_error(http_error(429,error_body(429,"RESOURCE_EXHAUSTED"),retry=120),
                         "QUOTA_UNAVAILABLE",expected(429,"RESOURCE_EXHAUSTED"),
                         (("observe",120),),write_failure=True)

    def test_transport_error_has_no_invented_http_status(self):
        self.relay_error(URLError(SECRET),"PROVIDER_TRANSPORT",{})
        self.assertEqual(RelayFailure("OLD_CODE").diagnostic, {})


@unittest.skipUnless(os.name=="posix","POSIX journal ownership")
class TextEvidenceTests(unittest.TestCase):
    def test_text_consumer_sealed_recovery_and_redacted_report(self):
        from nexus_opencode_host import _execute_text
        from nexus_opencode_recovery import recover
        from nexus_redaction import redact_obj
        from dataclasses import asdict
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            evidence=root/"evidence"
            workspaces=root/"workspaces"
            evidence.mkdir()
            workspaces.mkdir()
            cfg=root/"config.json"
            cfg.write_text(json.dumps(dict(repo="IoanNatanael/nazera",
                           evidence_root=str(evidence),workspace_root=str(workspaces))))
            cfg.chmod(0o600)
            job=dict(mission_id="M-163-TEXT",attempt_id="M-163-TEST",
                     mode="TEXT",model="default",prompt="Synthetic.",deadline=time.time()+30)
            state=SimpleNamespace(quota_source="FIXTURE",availability_source="FIXTURE",
                expires=time.time()+30,free_only=True,authenticated=True,model_verified=True,
                reachable=True,cooldown_until=0,remaining=10,reserve=0)
            ledger=Mock()
            ledger.call.return_value="ATTEMPT_RESERVED"
            conf=SimpleNamespace(evidence_root=evidence,quota_bridge=ledger,model=MODEL,
                provider_state=lambda:state,authorized=lambda:True,credential=lambda:SECRET,
                data_allowed=lambda _:True,expires=time.time()+30,provider_send_ready=None)
            opener=Mock()
            opener.open.side_effect=http_error(403,error_body(403,"PERMISSION_DENIED",
                                              reason="API_KEY_INVALID"))
            with patch("nexus_opencode_host.readiness",return_value=None), \
                 patch("nexus_opencode_gemini_relay.urllib.request.build_opener",return_value=opener):
                result=_execute_text(job,conf,threading.Event(),str(cfg))
                self.assertEqual((result.status,result.effect,result.reason_code,result.fallback_safe),
                                 ("UNCERTAIN","UNKNOWN","AUTH_REJECTED",False))
                diag=expected(403,"PERMISSION_DENIED","API_KEY_INVALID")
                self.assertEqual(result.evidence["provider_error"],diag)
                recovered=recover(job,str(cfg))
                self.assertEqual(recovered.evidence["recovery"],"PARTIAL")
                self.assertEqual(recovered.evidence["provider_error"],diag)
                duplicate=_execute_text(job,conf,threading.Event(),str(cfg))
                self.assertEqual(duplicate.evidence["provider_error"],diag)
                opener.open.assert_called_once()
            self.assertEqual([x.args[0] for x in ledger.call.call_args_list],["reserve","observe"])
            final=Path(result.evidence["evidence_path"],"final.json")
            for output in (final.read_text(),json.dumps(redact_obj(asdict(result))),
                           json.dumps(asdict(recovered))):
                self.assertNotIn(SECRET,output)
                self.assertNotIn(HEADER,output)
            # A corrupted final is still rejected, never trusted or replayed.
            final.write_text(final.read_text()+" ")
            self.assertEqual(recover(job,str(cfg)).reason_code,"RECOVERY_FINAL_HASH_MISMATCH")


@unittest.skipUnless(os.name=="posix","POSIX host fixture")
class HostHttpTests(unittest.TestCase):
    def setUp(self):
        import test_m151_host as fixture
        self.git = fixture.HostTests.git.__get__(self)
        self.job = fixture.HostTests.job.__get__(self)
        fixture.HostTests.setUp(self)

    def verify_host_failure(self, job):
        from nexus_opencode_host import execute_host
        from nexus_opencode_recovery import recover
        from nexus_redaction import redact_obj
        from dataclasses import asdict
        self.opener.open.side_effect = http_error(400,error_body(400,"INVALID_ARGUMENT",
                                                   message="fixture-key "+SECRET))
        result = execute_host(job,str(self.config_path),self.cancel)
        self.assertEqual((result.effect,result.fallback_safe,result.reason_code,result.calls),
                         ("UNKNOWN",False,"PROVIDER_HTTP",1),result)
        self.assertEqual(result.status,"UNCERTAIN" if job["mode"]=="TEXT" else "BLOCKED")
        self.assertEqual(result.evidence["provider_error"],expected(400,"INVALID_ARGUMENT"))
        journal = Path(result.evidence["evidence_path"])
        final = (journal/"final.json").read_text()
        saved = json.loads(final)
        self.assertEqual(saved["evidence"]["provider_error"],result.evidence["provider_error"])
        self.assertTrue((journal/"final.seal.json").is_file())
        recovered = recover(job,str(self.config_path))
        self.assertEqual(recovered.evidence["recovery"],"PARTIAL")
        self.assertEqual(recovered.evidence["provider_error"],result.evidence["provider_error"])
        self.assertFalse(recovered.fallback_safe)
        duplicate = execute_host(job,str(self.config_path),self.cancel)
        self.assertEqual(duplicate.evidence["provider_error"],result.evidence["provider_error"])
        for blob in (final,json.dumps(redact_obj(asdict(result))),json.dumps(asdict(recovered))):
            for secret in (SECRET,HEADER,"fixture-key"):
                self.assertNotIn(secret,blob)
        self.opener.open.assert_called_once()
        with closing(sqlite3.connect(self.db)) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM local_attempts").fetchone()[0],1)
        return result

    def test_engineering_journal_and_recovery(self):
        result = self.verify_host_failure(self.job(163))
        self.assertTrue(result.evidence["workspace_retained"])
        self.assertTrue(any(e["kind"]=="test" and e["phase"]=="baseline"
                            for e in result.evidence["observations"]))
        self.launch.assert_called_once()

    def test_text_journal_and_recovery(self):
        self.verify_host_failure(dict(mission_id="M-163-TEXT",attempt_id="M-163-TEXT-1",
            scope="REVIEW",prompt="Explain fixture.",deadline=time.time()+60,mode="TEXT",model="default"))
        self.launch.assert_not_called()


if __name__=="__main__":
    unittest.main()
