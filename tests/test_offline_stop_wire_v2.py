"""Actual inert bytes and exact pinned app framing-only source parity.

Reference extracts only pure framing functions from the pinned source AST.
The STOP admission branch and response are removed before compilation;
there is no app import, fake auth authority, latch, socket or response.
"""
import ast
from email.message import Message
import hashlib
import json
from pathlib import Path
import re
import secrets
import sys
from types import SimpleNamespace
import unittest

import offline_stop_wire_v2 as w
from http_routes import parse

ROOT=Path(__file__).resolve().parents[1]
APP_SHA="f90d1a8612d24b05a98021ca008e2b29e5d8fe97d6f0d7e6d6ebc4daa510bc55"
ROUTES_SHA="738c74195c0b7a35b70b9142528f1c5cfe1549c9897ff0aa42c8903e661478cc"
TOKEN=w._SYNTHETIC_TOKEN.encode("ascii")


def wire(body=b"{}",*,method=b"POST",path=b"/api/security/emergency-stop",version=b"HTTP/1.1",
         host=b"localhost:8773",token=TOKEN,content_type=b"application/json",length=None,extra=b""):
    first=method+b" "+path+b" "+version+b"\r\n"
    headers=(b"Host: "+host+b"\r\n" if host is not None else b"")
    if token is not None:headers+=b"X-Studio-Token: "+token+b"\r\n"
    if content_type is not None:headers+=b"Content-Type: "+content_type+b"\r\n"
    headers+=b"Content-Length: "+(str(len(body)).encode() if length is None else length)+b"\r\n"
    return first+headers+extra+b"\r\n"+body


class _ReferenceClock:
    def __init__(self,step_ns):self.now_ns=0;self.step_ns=step_ns
    def monotonic(self):
        value=self.now_ns;self.now_ns+=self.step_ns
        return value/1e9


class _ReferenceRequest:
    """No socket: fixed inert read and timeout accounting."""
    def __init__(self,raw):self.raw=raw;self.offset=0
    def settimeout(self,value):
        if not 0<value<=1.000000001:raise AssertionError("incorrect deadline")
    def read(self,n):
        if n!=1:raise AssertionError("unexpected chunk")
        result=self.raw[self.offset:self.offset+n]
        self.offset+=len(result)
        return result


def reference(raw,*,port=8773,rehearsal=False,step_ns=0):
    """Stop at actual parser's pre-admission boundary, never execute STOP."""
    source=(ROOT/"app.py").read_bytes()
    if hashlib.sha256(source).hexdigest()!=APP_SHA:raise AssertionError("app pin changed")
    if hashlib.sha256((ROOT/"http_routes.py").read_bytes()).hexdigest()!=ROUTES_SHA:
        raise AssertionError("route pin changed")
    tree=ast.parse(source)
    names={"_guard_headers","_remaining","_StopReader","_lexical_token","_header_token","_stop_exchange"}
    nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
    if {n.name for n in nodes}!=names:raise AssertionError("pinned functions missing")
    exchange=next(n for n in nodes if n.name=="_stop_exchange")
    parsing=next(n for n in exchange.body if isinstance(n,ast.Try))
    lexical=next(n for n in parsing.body if isinstance(n,ast.If)
                 and ast.unparse(n.test)=="not _lexical_token(_header_token(headers))")
    fence=next(i for i,n in enumerate(lexical.orelse) if isinstance(n,ast.If)
               and ast.unparse(n.test)=="not _stop_admission.acquire(timeout=_remaining(reader.deadline))")
    # Keep every real header/token/body statement and the exact pre-admission
    # deadline check; erase lock, closing, authority, response statements.
    lexical.orelse=lexical.orelse[:fence]+ast.parse("_remaining(reader.deadline)\nreturn 'FRAME_VALID_ONLY'").body
    exchange.body=exchange.body[:exchange.body.index(parsing)+1]+ast.parse("return 'HOLD'").body
    compiled=ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[]))
    rendered=ast.unparse(compiled)
    if any(t in rendered for t in ("_stop_admission","authority.","_stop_reply","_closing")):
        raise AssertionError("reference crossed framing boundary")
    clock=_ReferenceClock(step_ns)
    ns=dict(Message=Message,re=re,json=json,secrets=secrets,time=clock,parse_route=parse,
            _session_token=w._SYNTHETIC_TOKEN,_REHEARSAL=rehearsal,PORT=port,
            STOP_PATH=w.STOP_PATH,STOP_PREFIX=w.STOP_PREFIX,PAIR_PREFIX=b"POST /api/security/pair ",
            STOP_LINE_LIMIT=w.STOP_LINE_LIMIT,STOP_HEADER_LIMIT=w.STOP_HEADER_LIMIT,
            STOP_BODY_LIMIT=w.STOP_BODY_LIMIT)
    exec(compile(compiled,"pinned-stop-framing-only","exec"),ns)
    req=_ReferenceRequest(raw)
    reader=ns["_StopReader"](req,req.read,clock.monotonic()+1.0)
    try:result=ns["_stop_exchange"](reader,reader.prefix())
    except (OSError,ValueError):result=w.HOLD
    return (w.FRAME_VALID_ONLY if result==w.FRAME_VALID_ONLY else w.HOLD),req.offset


class StopWireTests(unittest.TestCase):
    def parity(self,raw,expected,*,port=8773,rehearsal=False,step_ns=0):
        reader=w._InertReader(raw,w._SyntheticClock(step_ns))
        actual=w._inspect(reader,port,rehearsal)
        prior,offset=reference(raw,port=port,rehearsal=rehearsal,step_ns=step_ns)
        self.assertEqual((actual,reader._offset),(prior,offset))
        self.assertEqual(actual,expected)
        return reader

    def test_exact_pins_and_canonical_http_versions(self):
        source=ast.parse((ROOT/"app.py").read_bytes())
        values={node.targets[0].id:ast.literal_eval(node.value) for node in source.body
                if isinstance(node,ast.Assign) and len(node.targets)==1
                and isinstance(node.targets[0],ast.Name) and node.targets[0].id in
                {"STOP_PATH","STOP_PREFIX","STOP_LINE_LIMIT","STOP_HEADER_LIMIT","STOP_BODY_LIMIT","STOP_SECONDS"}}
        self.assertEqual(values,{"STOP_PATH":w.STOP_PATH,"STOP_PREFIX":w.STOP_PREFIX,
                         "STOP_LINE_LIMIT":w.STOP_LINE_LIMIT,"STOP_HEADER_LIMIT":w.STOP_HEADER_LIMIT,
                         "STOP_BODY_LIMIT":w.STOP_BODY_LIMIT,"STOP_SECONDS":w.STOP_NS/1e9})
        self.assertEqual(w.PORT,8773)
        for version in (b"HTTP/1.0",b"HTTP/1.1"):
            raw=wire(version=version);r=self.parity(raw,w.FRAME_VALID_ONLY)
            self.assertEqual(r._offset,len(raw))
            self.assertEqual(r._observations,2*len(raw)+2)
            self.assertEqual(w.inspect_frame(raw),w.FRAME_VALID_ONLY)
        self.assertNotIn("app",sys.modules)
        self.assertNotIn("execution_authority",sys.modules)

    def test_reserved_prefix_never_pair_or_other_route(self):
        for raw in (wire(path=b"/api/security/pair"),wire(method=b"GET"),
                    wire(path=b"/api/security/emergency-stop?x=1"),
                    wire(path=b"/api/security/emergency-stop/"),
                    wire(path=b"/api/security/%65mergency-stop"),
                    wire(version=b"HTTP/2"),wire(version=b"HTTP/1.1 extra")):
            r=self.parity(raw,w.HOLD)
            self.assertLess(r._offset,raw.index(b"\r\n\r\n")+4)

    def test_token_refusal_before_any_body_read(self):
        for token in (None,b"",b"wrong",b"x"*129,b"\xff"):
            raw=wire(b"{}",token=token)
            r=self.parity(raw,w.HOLD)
            # Non-ASCII can fail within headers; others stop at blank line.
            header_end=raw.index(b"\r\n\r\n")+4
            if token!=b"\xff":self.assertEqual(r._offset,header_end)
            else:self.assertLessEqual(r._offset,header_end)
        raw=wire(b"not-json",token=b"wrong",length=b"999999999")
        self.assertEqual(self.parity(raw,w.HOLD)._offset,raw.index(b"\r\n\r\n")+4)

    def test_host_origin_fetch_site_normal_and_rehearsal(self):
        cases=[
            (wire(),False,w.FRAME_VALID_ONLY),
            (wire(),True,w.HOLD),
            (wire(host=b"127.0.0.1:8773"),True,w.FRAME_VALID_ONLY),
            (wire(host=b"127.0.0.1:8773",extra=b"Origin: http://localhost:8773\r\n"),False,w.FRAME_VALID_ONLY),
            (wire(host=b"127.0.0.1:8773",extra=b"Origin: http://localhost:8773\r\n"),True,w.HOLD),
            (wire(host=b"127.0.0.1:8773",extra=b"Sec-Fetch-Site: same-origin\r\n"),True,w.FRAME_VALID_ONLY),
            (wire(host=b"127.0.0.1:8773",extra=b"Sec-Fetch-Site: none\r\n"),True,w.FRAME_VALID_ONLY),
            (wire(extra=b"Sec-Fetch-Site: cross-site\r\n"),False,w.HOLD),
            (wire(host=b"127.0.0.1:8773",extra=b"Sec-Fetch-Site: same-site\r\n"),True,w.HOLD),
            (wire(host=b"evil:8773"),False,w.HOLD),
            (wire(host=None),False,w.HOLD),
            (wire(extra=b"Origin: https://localhost:8773\r\n"),False,w.HOLD),
            (wire(extra=b"Origin: null\r\n"),False,w.HOLD)]
        for raw,rehearsal,status in cases:self.parity(raw,status,rehearsal=rehearsal)
        self.parity(wire(host=b"localhost:8765"),w.FRAME_VALID_ONLY,port=8765)
        self.parity(wire(host=b"127.0.0.1:8765"),w.HOLD,port=8765,rehearsal=True)

    def test_header_grammar_duplicate_crlf_and_aggregate_exact(self):
        for extra in (b"host: localhost:8773\r\n",b"CONTENT-LENGTH: 2\r\n",
                      b"x-studio-token: "+TOKEN+b"\r\n",b"Bad Name: x\r\n",
                      b"X-A: x\x00\r\n",b"X-A: \xff\r\n",b" X-A: x\r\n",
                      b"X-A x\r\n",b"X-A: x\n",b"X-A: x\r\nX-a: y\r\n"):
            self.parity(wire(extra=extra),w.HOLD)
        self.parity(wire(extra=b"X-Obs: \t ok\t\r\n"),w.FRAME_VALID_ONLY)
        raw=wire();header_total=raw.index(b"\r\n\r\n")+4-(raw.index(b"\r\n")+2)
        pad=w.STOP_HEADER_LIMIT-header_total-len(b"X-Pad: \r\n")
        for extra,expected in ((b"X-Pad: "+b"a"*pad+b"\r\n",w.FRAME_VALID_ONLY),
                               (b"X-Pad: "+b"a"*(pad+1)+b"\r\n",w.HOLD)):
            self.parity(wire(extra=extra),expected)
        self.parity(wire(version=b"x"*4096),w.HOLD)

    def test_length_content_type_and_exact_body_bounds(self):
        for raw in (wire(length=b"1"),wire(length=b"257"),wire(length=b"0000000002"),
                    wire(length=b"+2"),wire(length=b"02x"),wire(content_type=None),
                    wire(content_type=b"text/json"),wire(extra=b"Transfer-Encoding: chunked\r\n"),
                    wire(extra=b"Expect: 100-continue\r\n")):
            r=self.parity(raw,w.HOLD)
            self.assertEqual(r._offset,raw.index(b"\r\n\r\n")+4)
        self.parity(wire(content_type=b"Application/JSON; charset=utf-8"),w.FRAME_VALID_ONLY)
        self.parity(wire(length=b"000000002"),w.FRAME_VALID_ONLY)
        self.parity(wire(b"{"+b" "*254+b"}"),w.FRAME_VALID_ONLY)
        raw=wire(b"{"+b" "*255+b"}")
        self.assertEqual(self.parity(raw,w.HOLD)._offset,raw.index(b"\r\n\r\n")+4)

    def test_json_duplicate_constant_empty_dict_and_trailing(self):
        for body in (b'{"x":1}',b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}',
                     b'[]',b'null',b'{}{}',b'{\xff}',b'{{',b'  '):
            self.parity(wire(body),w.HOLD)
        self.parity(wire(b" \n{}\t"),w.FRAME_VALID_ONLY)
        raw=wire()+b"POST /api/security/pair HTTP/1.1\r\n"
        r=self.parity(raw,w.FRAME_VALID_ONLY)
        self.assertEqual(r._offset,len(wire()))
        self.assertEqual(w._inspect(r,8773,False),w.HOLD)
        self.assertEqual(r._offset,len(wire()))
        self.parity(wire()[:-1],w.HOLD)

    def test_one_deadline_before_after_each_byte_and_no_reset(self):
        raw=wire()
        r=self.parity(raw,w.HOLD,step_ns=1_000_000_000)
        self.assertEqual(r._offset,0)
        r=self.parity(raw,w.HOLD,step_ns=600_000_000)
        self.assertEqual(r._offset,1)
        self.parity(raw,w.FRAME_VALID_ONLY,step_ns=1_000_000)
        r=self.parity(raw,w.HOLD,step_ns=5_300_000)
        self.assertGreater(r._offset,1);self.assertLess(r._offset,len(raw))
        self.assertEqual(r._deadline,w.STOP_NS)
        # Exact pre-admission recheck can expire after all body bytes are read.
        step=w.STOP_NS//(2*len(raw)+1)+1
        r=self.parity(raw,w.HOLD,step_ns=step)
        self.assertEqual(r._offset,len(raw))

    def test_inert_input_bound_and_no_callback_or_token_output(self):
        for value in (None,bytearray(wire()),b"x"*(w.MAX_INERT_BYTES+1),lambda:wire()):
            self.assertEqual(w.inspect_frame(value),w.HOLD)
        for kwargs in ({"port":True},{"port":0},{"port":65536},{"rehearsal":1}):
            self.assertEqual(w.inspect_frame(wire(),**kwargs),w.HOLD)
        self.assertEqual(w.inspect_frame(wire()),w.FRAME_VALID_ONLY)
        with self.assertRaises(TypeError):w.inspect_frame(wire(),token="real")
        with self.assertRaises(TypeError):w.inspect_frame(wire(),read=lambda _:b"x")
