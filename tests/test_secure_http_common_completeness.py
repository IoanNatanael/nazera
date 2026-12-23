"""NZ-111: finite JSON responses, actual HTTPResponse over BytesIO only."""
import ast
import http.client
from io import BytesIO
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request

import secure_http as net
from security_control import SecurityDenied

ROOT=Path(__file__).resolve().parents[1]
BODY=b'{"message":{"content":"fixture"}}'
RESEARCH=b'{"message":{"items":[{"title":["fixture"],"DOI":"synthetic"}]}}'


def wire(headers,body):
    return b"HTTP/1.1 200 OK\r\n"+headers+b"Connection: close\r\n\r\n"+body


def cl(body,declared=None):
    count=len(body) if declared is None else declared
    return wire(b"Content-Length: "+str(count).encode()+b"\r\n",body)


def chunks(*parts,trailer=b""):
    return b"".join(f"{len(p):X}\r\n".encode()+p+b"\r\n" for p in parts)+b"0\r\n"+trailer+b"\r\n"


def te(body):
    return wire(b"Transfer-Encoding: chunked\r\n",body)


class WatchedIO(BytesIO):
    def __init__(self,data):
        super().__init__(data)
        self.watching=False
        self.calls=[]
        self.hook=None
        self.fragment=None

    def track(self,kind,n,result):
        if self.watching:
            self.calls.append((kind,n,len(result)))
            if self.hook:self.hook()
        return result

    def read(self,n=-1):
        if self.watching and self.fragment and n>0:n=min(n,self.fragment)
        return self.track("read",n,super().read(n))

    def read1(self,n=-1):
        if self.watching and self.fragment and n>0:n=min(n,self.fragment)
        return self.track("read1",n,super().read1(n))

    def readline(self,n=-1):
        return self.track("line",n,super().readline(n))


class FakeSocket:
    def __init__(self,wire_bytes):
        self.stream=WatchedIO(wire_bytes)

    def makefile(self,*args,**kwargs):
        return self.stream


def raw_response(wire_bytes):
    fake=FakeSocket(wire_bytes)
    response=http.client.HTTPResponse(fake)
    response.begin()
    fake.stream.watching=True
    return response,fake.stream


class CompletenessTests(unittest.TestCase):
    def setUp(self):
        self.now=5
        self.auth=ModuleType("execution_authority")
        self.auth.recheck=Mock(return_value=SimpleNamespace(action="delegate",route="local",seconds=30))
        p=patch.dict(sys.modules,{"execution_authority":self.auth});p.start();self.addCleanup(p.stop)
        p=patch.object(net.time,"monotonic",lambda:self.now);p.start();self.addCleanup(p.stop)
        for target in ("socket.socket","socket.create_connection","socket.getaddrinfo"):
            p=patch(target,side_effect=AssertionError("network forbidden"))
            m=p.start();self.addCleanup(p.stop);self.addCleanup(m.assert_not_called)

    def wrap(self,payload):
        response,stream=raw_response(payload)
        r=net._BoundedResponse(response,10)
        self.addCleanup(r.close)
        return r,stream

    def denied(self,payload,n=-1):
        r,stream=self.wrap(payload)
        with self.assertRaises((SecurityDenied,http.client.HTTPException,ValueError,TimeoutError)):
            r.read(n)
        self.assertTrue(stream.closed)
        before=list(stream.calls)
        with self.assertRaises(SecurityDenied):r.read1()
        self.assertEqual(stream.calls,before)

    def test_exact_content_length_and_json_load(self):
        r,stream=self.wrap(cl(BODY))
        stream.fragment=3
        self.assertEqual(json.load(r),json.loads(BODY))
        self.assertEqual(r.read1(),b"")
        self.assertGreater(len(stream.calls),1)
        self.assertGreaterEqual(self.auth.recheck.call_count,2*len(stream.calls))

    def test_complete_chunked_with_trailer_and_short_reads(self):
        r,stream=self.wrap(te(chunks(BODY[:8],BODY[8:],trailer=b"X-Trace: complete\r\n")))
        stream.fragment=3
        self.assertEqual(json.load(r),json.loads(BODY))
        self.assertEqual(r.read(),b"")
        self.assertGreaterEqual(self.auth.recheck.call_count,2*len(stream.calls))

    def test_valid_json_content_length_truncation_not_positive(self):
        r,stream=self.wrap(cl(BODY,len(BODY)+7))
        with self.assertRaises(SecurityDenied):json.load(r)
        self.assertTrue(stream.closed)
        self.denied(cl(BODY[:-2],len(BODY)))
        # Even a finite bound exactly matching the valid prefix cannot succeed.
        self.denied(cl(BODY,len(BODY)+1),len(BODY))

    def test_framing_headers_ambiguous_malformed_or_absent(self):
        length=b"Content-Length: "+str(len(BODY)).encode()+b"\r\n"
        for headers in (
            length+length, length+b"Transfer-Encoding: chunked\r\n",
            b"Transfer-Encoding: chunked\r\nTransfer-Encoding: chunked\r\n",
            b"Content-Length: +32\r\n",b"Content-Length: 32, 32\r\n",
            b"Content-Length: -1\r\n",b"Content-Length: 32 \r\n",
            b"Content-Length: "+b"9"*80+b"\r\n",
            b"Transfer-Encoding: gzip, chunked\r\n",
            b"Transfer-Encoding: identity\r\n",b"",
        ):
            with self.subTest(headers=headers):self.denied(wire(headers,BODY))

    def test_chunk_terminator_separator_trailer_fail_closed(self):
        prefix=f"{len(BODY):X}\r\n".encode()+BODY
        for raw in (
            prefix, prefix+b"\r\n", prefix+b"\r\n0\r\n",
            prefix+b"\r\n0\r\nX-Trace: partial",
            prefix+b"XY0\r\n\r\n",
            prefix+b"\r\n0\r\nBroken\r\n\r\n",
            prefix+b"\r\n0\r\nContent-Length: 1\r\n\r\n",
            prefix+b"\r\n0\r\nX: a\r\nX: b\r\n\r\n",
            b"Z\r\n"+BODY+b"\r\n0\r\n\r\n",
            f"{len(BODY):X};extension=yes\r\n".encode()+BODY+b"\r\n0\r\n\r\n",
            f"{len(BODY)+20:X}\r\n".encode()+BODY,
        ):
            with self.subTest(raw=raw[-40:]):self.denied(te(raw))

    def test_finite_read_is_complete_bound_not_prefix(self):
        for payload in (cl(BODY+b" "),te(chunks(BODY,b" "))):
            self.denied(payload,len(BODY))
        for payload in (cl(BODY),te(chunks(BODY))):
            r,_=self.wrap(payload)
            self.assertEqual(r.read(len(BODY)),BODY)

    def test_global_and_caller_caps_and_framing_cap(self):
        cap=net._MAX_RESPONSE
        exact=b"x"*cap
        for payload in (cl(exact),te(chunks(exact))):
            r,_=self.wrap(payload)
            self.assertEqual(len(r.read(cap+1)),cap)
        self.denied(cl(b"",cap+1))
        self.denied(te(f"{cap+1:X}\r\n".encode()))
        self.denied(te(b"1\r\na\r\n"*14000+b"0\r\n\r\n"))
        for payload in (cl(BODY+b" "),te(chunks(BODY,b" "))):
            self.denied(payload,len(BODY))

    def test_deadline_before_read_and_after_final_io(self):
        r,stream=self.wrap(cl(BODY))
        self.now=10
        with self.assertRaises(TimeoutError):r.read()
        self.assertEqual(stream.calls,[])
        self.now=5
        for payload in (cl(BODY),te(chunks(BODY))):
            r,stream=self.wrap(payload)
            stream.hook=lambda:setattr(self,"now",10)
            with self.assertRaises(TimeoutError):r.read1()
            self.assertTrue(stream.closed)
            self.now=5

    def test_revocation_between_underlying_reads_or_buffer_reads(self):
        for payload in (cl(BODY),te(chunks(BODY))):
            r,stream=self.wrap(payload)
            stream.fragment=4
            def revoke():
                if len(stream.calls)>=2:self.auth.recheck.side_effect=SecurityDenied("revoked")
            stream.hook=revoke
            with self.assertRaises(SecurityDenied):r.read()
            self.assertTrue(stream.closed)
            self.auth.recheck.side_effect=None
        r,stream=self.wrap(cl(BODY))
        self.assertEqual(r.read1(1),BODY[:1])
        before=list(stream.calls)
        self.auth.recheck.side_effect=SecurityDenied("revoked")
        with self.assertRaises(SecurityDenied):r.read1()
        self.assertEqual(stream.calls,before)
        self.assertTrue(stream.closed)

    def test_real_external_read1_loop_validates_before_first_byte(self):
        # Load the exact caller function from the pinned source without importing
        # credential/provider configuration or executing module startup.
        source=(ROOT/"external_providers.py").read_text(encoding="utf-8")
        node=next(n for n in ast.parse(source).body
                  if isinstance(n,ast.FunctionDef) and n.name=="read_inference_response")
        ns={"time":net.time,"MAX_RESPONSE_BYTES":net._MAX_RESPONSE}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<pinned caller>","exec"),ns)
        read=ns["read_inference_response"]
        large=b'{"x":"'+b"a"*140000+b'"}'
        for payload in (cl(large),te(chunks(large[:70000],large[70000:]))):
            r,stream=self.wrap(payload)
            self.assertEqual(json.loads(read(r,10)),json.loads(large))
            self.assertTrue(stream.calls)
        for payload in (cl(BODY,len(BODY)+1),te(chunks(BODY)[:-2])):
            r,_=self.wrap(payload)
            with self.assertRaises(SecurityDenied):read(r,10)
            r,_=self.wrap(payload)
            with self.assertRaises(SecurityDenied):r.read1(1)

    def test_crossref_actual_caller_keeps_two_million_limit_and_no_artifact(self):
        safe=ModuleType("safe_artifacts")
        safe.write_text=Mock()
        from importlib.util import spec_from_file_location,module_from_spec
        spec=spec_from_file_location("nz111_research",ROOT/"research_tools.py")
        mod=module_from_spec(spec)
        with patch.dict(sys.modules,{"safe_artifacts":safe}):
            spec.loader.exec_module(mod)
        exact=RESEARCH+b" "*(2_000_000-len(RESEARCH))
        for payload in (cl(exact),te(chunks(exact))):
            r,_=self.wrap(payload)
            with patch.object(mod,"urlopen",return_value=r):
                self.assertIn("fixture",mod._literature_impl("synthetic",ROOT))
        self.assertEqual(safe.write_text.call_count,2)
        for payload in (cl(exact+b" "),te(chunks(exact,b" ")),cl(RESEARCH,len(RESEARCH)+3)):
            r,_=self.wrap(payload)
            with patch.object(mod,"urlopen",return_value=r),self.assertRaises(SecurityDenied):
                mod._literature_impl("synthetic",ROOT)
        self.assertEqual(safe.write_text.call_count,2)

    def test_urlopen_routes_through_wrapper_no_raw_read_access(self):
        raw,stream=raw_response(cl(BODY,len(BODY)+1))
        opener=Mock();opener.open.return_value=raw
        with patch.object(net,"_admit",return_value=(self.auth.recheck.return_value,"POST")), \
                patch.object(net,"_build_opener",return_value=opener):
            with net.urlopen(Request("http://127.0.0.1:11434/api/chat",data=b"fixture")) as r:
                self.assertFalse(hasattr(r,"fp"))
                self.assertFalse(hasattr(r,"readline"))
                self.assertFalse(hasattr(r,"readinto"))
                with self.assertRaises(TypeError):iter(r)
                with self.assertRaises(SecurityDenied):json.load(r)
        opener.open.assert_called_once()
        self.assertTrue(stream.closed)

    def test_inventory_unchanged_positive_negative_controls(self):
        initial=self.auth.recheck.call_count
        for payload in (cl(BODY),te(chunks(BODY))):
            raw,stream=raw_response(payload)
            with raw:self.assertEqual(net._read_local_inventory(raw),BODY)
        for payload in (cl(BODY,len(BODY)+1),te(chunks(BODY)[:-2])):
            raw,stream=raw_response(payload)
            with raw,self.assertRaises((SecurityDenied,http.client.HTTPException)):
                net._read_local_inventory(raw)
        self.assertEqual(self.auth.recheck.call_count,initial)
