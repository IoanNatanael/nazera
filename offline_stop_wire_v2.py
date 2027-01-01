"""Reserved STOP framing candidate, inert bytes only; never authorizes STOP.

Preserves the pinned app parser's framing order for bounded synthetic input.
No app, socket, response, session token, authority, callback or dispatch port.
"""
from email.message import Message
import hmac
import json
import re
import time

from http_routes import parse
from identity import PORT

STOP_PATH="/api/security/emergency-stop"
STOP_PREFIX=b"POST /api/security/emergency-stop "
STOP_LINE_LIMIT=4096
STOP_HEADER_LIMIT=8192
STOP_BODY_LIMIT=256
STOP_NS=1_000_000_000
MAX_INERT_BYTES=STOP_LINE_LIMIT+STOP_HEADER_LIMIT+STOP_BODY_LIMIT

FRAME_VALID_ONLY="FRAME_VALID_ONLY"
HOLD="HOLD"
# Known test vocabulary, never a real session credential or provider input.
_SYNTHETIC_TOKEN="synthetic-stop-token-v2"
_HEADER_NAME=re.compile(rb"[!#$%&'*+.^_\x60|~0-9A-Za-z-]+")


class _SyntheticClock:
    """Fixed deterministic monotonic test clock, not a callback."""
    __slots__=("_now","_step")
    def __init__(self,step_ns):
        if type(step_ns) is not int or not 0<=step_ns<=STOP_NS:raise ValueError
        self._now=0;self._step=step_ns

    def now(self):
        value=self._now;self._now+=self._step
        return value


class _InertReader:
    """Exact raw bytes, one immutable deadline, one byte at a time."""
    __slots__=("_raw","_offset","_clock","_deadline","_observations","_used")
    def __init__(self,raw,clock=None):
        if type(raw) is not bytes or len(raw)>MAX_INERT_BYTES:raise ValueError
        if clock is not None and type(clock) is not _SyntheticClock:raise ValueError
        self._raw=raw;self._offset=0;self._clock=clock;self._observations=0
        self._used=False
        self._deadline=self._now()+STOP_NS

    def _now(self):
        self._observations+=1
        return time.monotonic_ns() if self._clock is None else self._clock.now()

    def remaining(self):
        remaining=self._deadline-self._now()
        if remaining<=0:raise TimeoutError
        return remaining

    def byte(self):
        self.remaining()
        data=self._raw[self._offset:self._offset+1]
        self._offset+=len(data)
        self.remaining()
        if len(data)!=1:raise ValueError
        return data

    def prefix(self):
        value=bytearray()
        while True:
            value.extend(self.byte())
            current=bytes(value)
            if current==STOP_PREFIX or not STOP_PREFIX.startswith(current):
                return current

    def line(self,limit,prefix=b""):
        value=bytearray(prefix)
        while not value.endswith(b"\n"):
            if len(value)>=limit:raise ValueError
            value.extend(self.byte())
        if len(value)>limit or not value.endswith(b"\r\n"):raise ValueError
        return bytes(value)

    def body(self,count):
        return b"".join(self.byte() for _ in range(count))


def _guard_headers(headers,port,rehearsal):
    if headers.get("Host") not in (f"127.0.0.1:{port}",f"localhost:{port}"):raise ValueError
    origin=headers.get("Origin")
    if origin is not None and origin not in (f"http://127.0.0.1:{port}",f"http://localhost:{port}"):
        raise ValueError
    if headers.get("Sec-Fetch-Site")=="cross-site":raise ValueError
    # Historical rehearsal mode has a deliberately narrower fixed origin.
    if rehearsal and (headers.get("Host")!="127.0.0.1:8773"
                      or origin not in (None,"http://127.0.0.1:8773")
                      or headers.get("Sec-Fetch-Site") not in (None,"same-origin","none")):
        raise ValueError


def _headers(reader,port,rehearsal):
    """Phase one: reserved prefix, canonical request line, bounded headers."""
    prefix=reader.prefix()
    if prefix!=STOP_PREFIX:raise ValueError
    line=reader.line(STOP_LINE_LIMIT,prefix)
    if line not in (STOP_PREFIX+b"HTTP/1.0\r\n",STOP_PREFIX+b"HTTP/1.1\r\n"):raise ValueError
    route=parse("POST",STOP_PATH)
    if not route.private or route.path!=STOP_PATH:raise ValueError
    headers=Message();seen=set();total=0
    while True:
        raw=reader.line(STOP_HEADER_LIMIT-total);total+=len(raw)
        if raw==b"\r\n":break
        name,sep,value=raw[:-2].partition(b":")
        if (not sep or _HEADER_NAME.fullmatch(name) is None
                or any(c<32 and c!=9 or c>126 for c in value)):raise ValueError
        key=name.decode("ascii").lower()
        if key in seen:raise ValueError
        seen.add(key);headers[key]=value.decode("ascii").strip(" \t")
    _guard_headers(headers,port,rehearsal)
    return headers,seen


def _token_matches(headers):
    values=headers.get_all("X-Studio-Token",[])
    value=values[0] if len(values)==1 else ""
    return (type(value) is str and value.isascii() and len(value)<=128
            and hmac.compare_digest(value,_SYNTHETIC_TOKEN))


def _body(reader,headers,seen):
    """Phase two: only after exact synthetic lexical comparison."""
    lengths=headers.get_all("Content-Length",[])
    if (len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit()
            or len(lengths[0])>9 or "transfer-encoding" in seen or "expect" in seen
            or headers.get_content_type()!="application/json"):raise ValueError
    count=int(lengths[0])
    if not 2<=count<=STOP_BODY_LIMIT:raise ValueError
    def unique(pairs):
        obj={}
        for k,v in pairs:
            if k in obj:raise ValueError
            obj[k]=v
        return obj
    def reject(value):raise ValueError
    obj=json.loads(reader.body(count).decode("utf-8"),object_pairs_hook=unique,parse_constant=reject)
    if type(obj) is not dict or obj:raise ValueError
    # Exact old pre-admission deadline fence; no admission/lock/latch here.
    reader.remaining()


def _inspect(reader,port,rehearsal):
    if type(reader) is not _InertReader or reader._used:return HOLD
    reader._used=True
    if type(port) is not int or not 1<=port<=65535 or type(rehearsal) is not bool:return HOLD
    try:
        # Keep phase ordering deliberate: wrong/missing token never consumes
        # body bytes, even if length or JSON would otherwise be valid.
        headers,seen=_headers(reader,port,rehearsal)
        if not _token_matches(headers):return HOLD
        _body(reader,headers,seen)
        return FRAME_VALID_ONLY
    except (TimeoutError,OSError,ValueError,TypeError,UnicodeError,RecursionError):
        return HOLD


def inspect_frame(raw:bytes,*,port=PORT,rehearsal=False):
    """Bounded inert frame classification only; status, no content or token.

    The old reserved parser reads the declared body and closes connection;
    trailing bytes, if present inside the inert input cap, are untouched.
    This function never consumes a second frame, calls a socket, returns a
    response or establishes current authorization or STOP admission.
    """
    try:return _inspect(_InertReader(raw),port,rehearsal)
    except (ValueError,TypeError):return HOLD
