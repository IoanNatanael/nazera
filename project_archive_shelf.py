"""Detached, synthetic-only historical PUMP archive. No live product imports."""
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass, field
import base64
import fcntl
import hashlib
import json
import math
import os
import re
import stat
import threading
import time
from urllib.parse import quote

FILE = 'selected-project.nza.json'
NAMES = ('terminal.json', 'curve.csv', 'curve.svg', 'report.md', 'verification.json')
CAP = 131072
TOOL = 'cca14c9f0e9d1ff2329eca117478fdb4958adacd6cc5a5f9119a73861c0de742'
LIMITS = {'density_g_m3': (900000,1100000,1000), 'diameter_um': (1000,5000000,1000000),
          'efficiency_ppm': (10000,1000000,1000000), 'friction_ppm': (0,1000000,1000000),
          'hstatic_mm': (0,1000000,1000), 'length_mm': (0,10000000,1000),
          'points': (2,21,1), 'qmax_l_h': (0,1000000,1000), 'sum_k_milli': (0,1000000,1000)}
HEADER = 'q_m3_h,velocity_m_s,friction_head_m,minor_head_m,head_m,hydraulic_w,shaft_w'
HOLD = 'HOLD_ARCHIVE'

class Denied(Exception):
    pass

def need(ok):
    if not ok:
        raise Denied(HOLD)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(obj, *, sorted_keys=True):
    return json.dumps(obj, sort_keys=sorted_keys, ensure_ascii=True, allow_nan=False,
                      separators=(',', ':')).encode('ascii')

def hexstr(s, n):
    return type(s) is str and len(s) == n and re.fullmatch('[a-f0-9]+', s) is not None

def exact(obj, names):
    need(type(obj) is dict and set(obj) == set(names))

def integer(v, lo, hi):
    need(type(v) is int and lo <= v <= hi)

def number(v, *, nonnegative=True):
    need(type(v) in (float,int) and math.isfinite(v) and (not nonnegative or v >= 0))

def parse(raw, cap, *, sorted_keys=True):
    need(type(raw) is bytes and 0 < len(raw) <= cap and raw.isascii())
    # Bound nesting and structural tokens before json.loads; ignore quoted data.
    depth = nodes = 0
    quoted = escaped = False
    for n in raw:
        if quoted:
            if escaped: escaped = False
            elif n == 92: escaped = True
            elif n == 34: quoted = False
        elif n == 34: quoted = True
        elif n in (91,123):
            depth += 1; nodes += 1
            need(depth <= 12 and nodes <= 256)
        elif n in (93,125):
            depth -= 1; need(depth >= 0)
        elif n in (44,58):
            nodes += 1; need(nodes <= 256)
    need(depth == 0 and not quoted)
    def pairs(xs):
        d = {}
        for k,v in xs:
            need(k not in d and len(k) <= 64); d[k] = v
        return d
    def asint(s):
        need(len(s) <= 20); return int(s)
    def asfloat(s):
        need(len(s) <= 32); v = float(s); number(v, nonnegative=False); return v
    def invalid(_):
        raise Denied(HOLD)
    obj = json.loads(raw, object_pairs_hook=pairs, parse_int=asint, parse_float=asfloat,
                     parse_constant=invalid)
    need(canonical(obj, sorted_keys=sorted_keys) == raw)
    return obj

@dataclass(frozen=True, slots=True)
class MemberPin:
    name: str
    size: int
    digest: str

@dataclass(frozen=True, slots=True)
class PackagePin:
    commit: str
    tree: str
    size: int
    digest: str
    manifest_digest: str
    members: tuple
    # Bound separately by the provisioner; never read authority from manifest.
    diameter_um: int


def pin_shape(p):
    need(type(p) is PackagePin and hexstr(p.commit,40) and hexstr(p.tree,40)
         and hexstr(p.digest,64) and hexstr(p.manifest_digest,64)
         and type(p.members) is tuple and len(p.members)==5
         and type(p.diameter_um) is int and p.diameter_um in (25000,32000))
    integer(p.size,1,CAP)
    for i,m in enumerate(p.members):
        need(type(m) is MemberPin and m.name == NAMES[i] and hexstr(m.digest,64))
        integer(m.size,1,4096 if i==0 else 16384)
    need(sum(m.size for m in p.members[1:]) <= 65536)


def manifest(p):
    pin_shape(p)
    return {'format':'nazera.selected-project-archive.v1','source_commit':p.commit,
            'source_tree':p.tree,'project':'Atlas','conversation':'Same name',
            'saved_revision':1,'recipe':'PUMP_SYSTEM_DEMAND_V1','tool_sha256':TOOL,
            'status':'HISTORICAL_SYNTHETIC_RESULT_ONLY','operational_authority':False,
            'history':'NOT_EXPORTED','input':'VERIFICATION_JSON_PARAMETERS_ONLY',
            'files':[{'name':m.name,'bytes':m.size,'sha256':m.digest,'encoding':'base64'} for m in p.members]}


def _body_pins(p, bodies):
    need(type(bodies) is tuple and len(bodies)==5)
    for m, raw in zip(p.members,bodies,strict=True):
        need(type(raw) is bytes and (len(raw),sha(raw))==(m.size,m.digest))
        need(not raw.startswith(b'\xef\xbb\xbf') and b'\x00' not in raw)
        raw.decode('utf-8','strict')


def _same_number(a,b):
    number(a); number(b)
    need(math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-9))


def _evidence(p,bodies):
    t=parse(bodies[0],4096,sorted_keys=False)
    keys=('status','execution','mode','operational_authority','evidence_status','measured',
          'events','receipts','used','last','artifacts','captured_files')
    need(type(t) is dict and tuple(t)==keys)
    need((t['status'],t['execution'],t['mode'],t['evidence_status']) ==
         ('PUMP_ARTIFACTS_VERIFIED','PAUSED_NO_FURTHER_DISPATCH','demo','MODEL_ASSUMPTIONS_NOT_MEASURED'))
    need(t['operational_authority'] is False and t['measured'] is False)
    for k,n in (('events',7),('receipts',1),('captured_files',6)): integer(t[k],n,n)
    need(type(t['used']) is dict and tuple(t['used'])==('steps','tool','local','cloud'))
    for k,n in (('steps',1),('tool',1),('local',0),('cloud',0)): integer(t['used'][k],n,n)
    last=('head_m','hydraulic_w','shaft_w')
    need(type(t['last']) is dict and tuple(t['last'])==last)
    for x in t['last'].values(): number(x)
    need(type(t['artifacts']) is list and len(t['artifacts'])==4)
    for a,m in zip(t['artifacts'],p.members[1:],strict=True):
        need(type(a) is dict and tuple(a)==('name','bytes','sha256') and
             a['name']==m.name and a['sha256']==m.digest);integer(a['bytes'],m.size,m.size)
    raw=bodies[4];need(raw.endswith(b'\n'))
    v=parse(raw[:-1],16384)
    exact(v,('schema','recipe','tool_sha256','goal_sha256','input_sha256','parameters','scales',
             'g_m_s2','points','max_abs_deltas','relative_tolerance','absolute_tolerance','last',
             'files','status','measured','operational_authority'))
    need((v['schema'],v['recipe'],v['tool_sha256'],v['status'])==
         ('pump_system_demand_verification_v1','PUMP_SYSTEM_DEMAND_V1',TOOL,'MODEL_ASSUMPTIONS_NOT_MEASURED'))
    need(v['measured'] is False and v['operational_authority'] is False)
    for k,n in (('g_m_s2',9.81),('relative_tolerance',1e-10),('absolute_tolerance',1e-9)):
        number(v[k]);need(v[k]==n)
    a=v['parameters'];exact(a,LIMITS);exact(v['scales'],LIMITS)
    for k,(lo,hi,scale) in LIMITS.items():
        integer(a[k],lo,hi);integer(v['scales'][k],scale,scale)
    # Fixed independent synthetic fixtures only (not real operator data).
    need(a=={'density_g_m3':998000,'diameter_um':p.diameter_um,'efficiency_ppm':650000,
             'friction_ppm':25000,'hstatic_mm':8000,'length_mm':30000,'points':5,
             'qmax_l_h':2000,'sum_k_milli':5000})
    integer(v['points'],5,5)
    g=canonical(a);need((v['input_sha256'],v['goal_sha256'])==(sha(g),sha(b'PUMP_SYSTEM_DEMAND_V1\n'+g)))
    exact(v['last'],last)
    for k in last: number(v['last'][k]);need(v['last'][k]==t['last'][k])
    exact(v['max_abs_deltas'],HEADER.split(','))
    for x in v['max_abs_deltas'].values():number(x);need(x<=1e-9)
    exact(v['files'],NAMES[1:4])
    for m in p.members[1:4]:
        r=v['files'][m.name];exact(r,('bytes','sha256'));integer(r['bytes'],m.size,m.size);need(r['sha256']==m.digest)
    lines=bodies[1].decode('ascii').splitlines()
    need(bodies[1].endswith(b'\n') and b'\r' not in bodies[1] and len(lines)==6 and lines[0]==HEADER)
    d=a['diameter_um']/1e6
    for i,line in enumerate(lines[1:]):
        cols=line.split(',');need(len(cols)==7 and all(len(s)<=32 and re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]+)?)(?:e[+-]?[0-9]+)?',s,re.ASCII) for s in cols))
        got=tuple(float(s) for s in cols)
        q=i*.5/3600; base=8*q*q/(math.pi**2*9.81*d**4)
        fr=.025*30/d*base; minor=5*base; h=8+fr+minor; ph=998*9.81*q*h
        ref=(i*.5,4*q/(math.pi*d*d),fr,minor,h,ph,ph/.65)
        for x,y in zip(got,ref,strict=True):_same_number(x,y)
    for k,x in zip(last,got[4:],strict=True):need(t['last'][k]==x)
    return t,v


def pack(p,bodies):
    """Construct from observed bodies, compare independent predeclared pin."""
    pin_shape(p);_body_pins(p,bodies);_evidence(p,bodies)
    m=manifest(p); mr=canonical(m)
    need(len(mr)<=4096 and sha(mr)==p.manifest_digest)
    raw=canonical({'manifest':m,'members':[{'name':n,'data':base64.b64encode(b).decode('ascii')}
                                           for n,b in zip(NAMES,bodies,strict=True)]})
    need((len(raw),sha(raw))==(p.size,p.digest))
    return raw


def verified(p,raw):
    pin_shape(p);need(type(raw) is bytes and (len(raw),sha(raw))==(p.size,p.digest))
    obj=parse(raw,CAP);exact(obj,('manifest','members'))
    m=obj['manifest'];need(canonical(m)==canonical(manifest(p)) and len(canonical(m))<=4096
                            and sha(canonical(m))==p.manifest_digest)
    need(type(obj['members']) is list and len(obj['members'])==5)
    bodies=[]
    for m,entry in zip(p.members,obj['members'],strict=True):
        exact(entry,('name','data'));s=entry['data']
        need(entry['name']==m.name and type(s) is str and s.isascii() and len(s)==4*((m.size+2)//3))
        b=base64.b64decode(s,validate=True);need(base64.b64encode(b).decode('ascii')==s);bodies.append(b)
    bodies=tuple(bodies);_body_pins(p,bodies);t,v=_evidence(p,bodies)
    return bodies,t,v


def literal_guard(raw,bodies,extra=()):
    # Fixed synthetic-only guard, no credential/provider registry, also scan decoded bytes.
    need(type(extra) is tuple and all(type(x) is str and 0<len(x)<=512 for x in extra))
    for s in ('SENSITIVE_FIXTURE_SENTINEL','SYNTHETIC_KNOWN_SECRET','peer private',*extra):
        r=s.encode('utf-8'); b=base64.b64encode(r);u=base64.urlsafe_b64encode(r)
        pats=(r,canonical(s)[1:-1],quote(s,safe='').encode(),b,u,b.rstrip(b'='),u.rstrip(b'='),s.encode('utf-16-le'),s.encode('utf-16-be'))
        need(not any(x in data for data in (raw,*bodies) for x in pats if x))


def dir_identity(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_mode)
def leaf_identity(s):return (s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

@dataclass(frozen=True,slots=True)
class DirectorySlot:
    root: str=field(repr=False)
    chain: tuple=field(repr=False)
    lock_fd: int=field(repr=False)


def slot_shape(s):
    need(os.name=='posix' and os.geteuid()!=0 and type(s) is DirectorySlot and type(s.root) is str
         and 0<len(s.root)<=1024 and s.root.startswith('/') and s.root == os.path.normpath(s.root)
         and not s.root.startswith('//') and '\x00' not in s.root)
    parts=s.root.split('/')[1:];need(1<=len(parts)<=32 and all(x not in ('','.','..') for x in parts)
                                    and parts[-1].startswith('nz576-'))
    need(type(s.chain) is tuple and len(s.chain)==len(parts)+1 and
         all(type(x) is tuple and len(x)==4 and all(type(k) is int for k in x) for x in s.chain))
    need(type(s.lock_fd) is int and s.lock_fd>=0 and s.chain[-1][2:]==(os.geteuid(),stat.S_IFDIR|0o700))
    return parts


def check_chain(s,fds,parts):
    need(tuple(dir_identity(os.fstat(fd)) for fd in fds)==s.chain)
    for i,part in enumerate(parts):
        need(dir_identity(os.stat(part,dir_fd=fds[i],follow_symlinks=False))==s.chain[i+1])
    need(dir_identity(os.fstat(s.lock_fd))==s.chain[-1])
    # Cooperating owner has an independently open exclusive flock. A successful
    # probe means no such retained lock; release our probe and refuse.
    try:fcntl.flock(fds[-1],fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:pass
    else:
        fcntl.flock(fds[-1],fcntl.LOCK_UN);raise Denied(HOLD)


@contextmanager
def pinned_dir(s):
    parts=slot_shape(s);fds=[]
    try:
        flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
        fds.append(os.open('/',flags))
        for i,k in enumerate(parts):
            need(dir_identity(os.fstat(fds[-1]))==s.chain[i])
            fds.append(os.open(k,flags,dir_fd=fds[-1]))
        def check():check_chain(s,fds,parts)
        check();yield fds[-1],check
    finally:
        error=False
        for f in reversed(fds):
            try:os.close(f)
            except OSError:error=True
        need(not error)


def inventory(fd,expected):
    # Bounded exact directory inventory; no os.listdir/unbounded collection.
    with os.scandir(fd) as it:
        names=[]
        for entry in it:
            names.append(entry.name);need(len(names)<=1)
    need(tuple(names)==expected)


def read_leaf(fd,pin):
    before=os.fstat(fd);need(leaf_identity(before)==pin)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=CAP)
    remaining=before.st_size+1; chunks=[]
    while remaining:
        b=os.read(fd,min(remaining,65536))
        if not b:break
        chunks.append(b);remaining-=len(b)
    raw=b''.join(chunks);need(remaining==1 and len(raw)==before.st_size and leaf_identity(os.fstat(fd))==pin)
    return raw


@dataclass(frozen=True,slots=True)
class ReaderPermit:
    package: PackagePin
    slot: DirectorySlot=field(repr=False)
    leaf: tuple=field(repr=False)
    session: str=field(repr=False)
    pid: int
    expires_ns: int
    latch: object=field(repr=False)


class ArchiveReadOwner(ABC):
    def __init__(self,approval):self._approval=approval
    @abstractmethod
    def observe_read(self):...


def _expiry(n):
    return type(n) is int and 0<n-time.monotonic_ns()<=120_000_000_000


_ENROLLED_LOCK=threading.Lock()
_ENROLLED={}  # strong, no session/root reuse or reset in this process

class ArchiveShelf:
    """One fixed, independently issued slot in one local process. No reset."""
    def __init__(self,owner,permit):
        need(isinstance(owner,ArchiveReadOwner) and type(permit) is ReaderPermit
             and owner._approval is permit and type(permit.latch) is threading.Event
             and type(permit.pid) is int and permit.pid==os.getpid() and hexstr(permit.session,32)
             and _expiry(permit.expires_ns) and not permit.latch.is_set())
        pin_shape(permit.package);slot_shape(permit.slot)
        need(type(permit.leaf) is tuple and len(permit.leaf)==8 and all(type(x) is int for x in permit.leaf)
             and permit.leaf[0]==permit.slot.chain[-1][0] and permit.leaf[2]==os.geteuid()
             and permit.leaf[3]==stat.S_IFREG|0o400 and permit.leaf[4:6]==(1,permit.package.size))
        with _ENROLLED_LOCK:
            key=permit.slot.chain[-1][:2]
            need(len(_ENROLLED)<32 and all(q.session!=permit.session and q.slot.chain[-1][:2]!=key for q in _ENROLLED.values()))
            _ENROLLED[permit.session]=permit
        self._owner=owner;self._p=permit;self._lock=threading.Lock();self._closed=False;self._blocked=False
        self._opened=False

    def _pure(self):
        p=self._p
        need(self._owner._approval is p and p.pid==os.getpid() and _expiry(p.expires_ns)
             and not p.latch.is_set() and not self._closed and not self._blocked)

    def _current(self):
        self._pure();p=self._p;seen=self._owner.observe_read()
        need(type(seen) is ReaderPermit and seen is not p and seen==p and seen.package is p.package
             and seen.slot is p.slot and seen.latch is p.latch);self._pure()

    def command(self,op,name=None):
        if type(op) is not str:return None
        if op=='STOP' and name is None:
            self._p.latch.set()  # latch first; no FS or callbacks, never cleared.
            self._opened=False
            return {'state':'STOP_REQUESTED','local':True,'persistence':'NOT_CLAIMED',
                    'termination':'NOT_CLAIMED','operational_authority':False}
        if op=='CLOSE' and name is None:
            self._closed=True;self._opened=False;return 'CLOSED'
        if not ((op in ('OPEN','RESULT') and name is None) or
                (op=='READ' and type(name) is str and name in NAMES[1:])):return None
        if not self._lock.acquire(False):return None
        try:
            self._pure();need(op=='OPEN' or self._opened)
            self._current();p=self._p;deadline=time.monotonic()+5
            with pinned_dir(p.slot) as (d,check):
                inventory(d,(FILE,));st=os.stat(FILE,dir_fd=d,follow_symlinks=False)
                need(leaf_identity(st)==p.leaf)
                f=os.open(FILE,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
                try:
                    raw=read_leaf(f,p.leaf);bodies,t,v=verified(p.package,raw);literal_guard(raw,bodies)
                    self._current();need(time.monotonic()<deadline)
                    check();inventory(d,(FILE,));need(leaf_identity(os.fstat(f))==leaf_identity(os.stat(FILE,dir_fd=d,follow_symlinks=False))==p.leaf)
                finally:os.close(f)
            self._pure();need(time.monotonic()<deadline)
            self._opened=True
            if op=='READ':return bodies[NAMES.index(name)]
            # Canonical immutable data, never a live mission or a cached body.
            return canonical({'status':'HISTORICAL_SYNTHETIC_RESULT_ONLY','project':'Atlas','conversation':'Same name',
                              'history':'NOT_EXPORTED','operational_authority':False,'terminal':t,
                              'source_commit':p.package.commit,'source_tree':p.package.tree,
                              'package_sha256':p.package.digest,'parameters':v['parameters']})
        except Exception:
            self._blocked=True;self._opened=False;return None
        finally:self._lock.release()
