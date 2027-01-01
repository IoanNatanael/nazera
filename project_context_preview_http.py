"""NZ476 selected conversation context summary, fixture metadata only."""
from dataclasses import dataclass, fields
import json
import threading

import execution_authority as authority
from http_routes import Route, parse
import project_context_packet as cp
import project_memory_scope as pm
from project_native_transaction_owner import ProtectedFixtureStore, _ProtectedLease
from project_read_only_http import _FixtureReadBinding, _checked_store
from project_scope import ScopeError
import security_state as host
import skill_registry as reg

MAX_RESPONSE_BYTES = 4096


@dataclass(frozen=True, slots=True)
class _FixtureContextBinding:
    read: _FixtureReadBinding
    lease: object
    provider: cp.ContextFixtureAuthority
    owner: pm.ProjectMemoryFixtureOwner
    approval: cp.ContextApproval
    permit: pm.ProjectMemoryPermit
    query: str
    vector: bytes
    k: int
    catalogue: bytes
    review: bytes
    skill_host: bytes
    request: bytes
    budget: bytes
    boundary: pm.FixtureExportBoundary
    stop_latch: threading.Event


def _need(ok):
    if not ok:
        raise ValueError("HOLD")


def _encode(body):
    return json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def hold():
    return 503, _encode({"scope": "SYNTHETIC_FIXTURE", "operational_authority": False,
                         "status": "HOLD", "actual_token_count": "UNKNOWN", "preview": None})


def capture(binding):
    _need(type(binding) is _FixtureContextBinding)
    return tuple(getattr(binding, f.name) for f in fields(_FixtureContextBinding))


def _same(binding, pinned):
    current = capture(binding)
    return type(pinned) is tuple and len(pinned) == len(current) and all(a is b for a,b in zip(current,pinned))


def _store(binding, read):
    _need(type(binding) is _FixtureContextBinding and type(read) is _FixtureReadBinding
          and binding.read is read and type(read.store) is ProtectedFixtureStore
          and type(binding.lease) is _ProtectedLease and binding.lease is read.store._lease
          and type(read.pin) is host.FixturePin and read.pin is binding.lease.integrity
          and type(binding.stop_latch) is threading.Event and binding.stop_latch is authority._STOP
          and read.pin._stop_latch is binding.stop_latch and not binding.stop_latch.is_set()
          and authority.RESTRICTED_SESSION is True and authority.restricted_policy.OFFLINE_DEMO is False
          and not read.pin._failed and not read.pin.metadata_stop_observed()
          and isinstance(binding.provider, cp.ContextFixtureAuthority)
          and isinstance(binding.owner, pm.ProjectMemoryFixtureOwner)
          and binding.owner.project_store() is read.store)
    return _checked_store(read)


def _decoded(raw, maximum):
    _need(type(raw) is bytes and 0 < len(raw) <= maximum)
    value = json.loads(raw.decode("ascii"))
    _need(reg.canonical(value) == raw)
    return value


def _arguments(binding):
    return (binding.provider, binding.owner, binding.approval, binding.permit, binding.query,
            _decoded(binding.vector, 1024), binding.k, binding.catalogue,
            _decoded(binding.review, 32768), _decoded(binding.skill_host, 32768),
            _decoded(binding.request, 32768), _decoded(binding.budget, 32768))


def _validate(binding, read, pinned):
    _need(_same(binding,pinned))
    store = _store(binding,read)
    args = _arguments(binding)
    cp._current(*args[:3])
    _,profile,_ = pm._check_owner(binding.owner,binding.permit,store)
    _need(binding.owner.export_boundary() is binding.boundary and pm._boundary_bound(binding.boundary))
    manifest,text,_ = cp._inputs(*args[2:])
    _need(_same(binding,pinned))
    return args,store,profile,manifest,text


def _bind_fixture(read,provider,owner,approval,permit,query,vector,k,catalogue,review,skill_host,request,budget):
    """Trusted independent provisioning only; canonical input copies are immutable."""
    _need(type(read) is _FixtureReadBinding and type(read.store) is ProtectedFixtureStore)
    cp._inputs(approval,permit,query,vector,k,catalogue,review,skill_host,request,budget)
    binding = _FixtureContextBinding(read,read.store._lease,provider,owner,approval,permit,query,
        reg.canonical(vector),k,catalogue,reg.canonical(review),reg.canonical(skill_host),
        reg.canonical(request),reg.canonical(budget),owner.export_boundary(),authority._STOP)
    _validate(binding,read,capture(binding))
    return binding


def current_binding(binding, read, pinned):
    """Original final checks only, no second search or skill selection."""
    try:
        args,store,profile,_,_ = _validate(binding,read,pinned)
        cp._final(*args[:4],store,profile,binding.boundary)
        _need(_store(binding,read) is store)
        cp._current(*args[:3])
        # These final independent owner/provider observations occur AFTER
        # cp._final's protected read and byte pins. They may change the
        # cooperating fixture before the HTTP post-export fence releases
        # the summary. Recheck the same actual selected stores after them;
        # never search again, reissue an approval, or read a draft/history.
        actual,current_profile,_ = pm._check_owner(binding.owner,binding.permit,store)
        _need(binding.provider.memory_owner() is binding.owner)
        observed_approval=binding.provider.approved_context()
        cp._approval_shape(observed_approval)
        observed_permit=binding.owner.approved_permit()
        _need(observed_approval==binding.approval
              and type(observed_permit) is pm.ProjectMemoryPermit and observed_permit==binding.permit
              and actual is store and current_profile==profile
              and binding.owner.export_boundary() is binding.boundary
              and pm._boundary_bound(binding.boundary)
              and store._lease is binding.lease and binding.lease.integrity is read.pin)
        pm._project_check(store,binding.permit)
        path=pm._memory_path(profile,binding.permit.identity)
        _need(pm._file_pin(path,binding.permit.identity)==binding.permit.memory_file_sha256
              and pm._hash(pm.host._anchor_bytes(store._lease.db))==binding.permit.project_anchor_sha256
              and pm._boundary_bound(binding.boundary)
              and not read.pin.metadata_stop_observed()
              and not pm.stop_signal.requested(profile/"workspace"))
        return (_same(binding,pinned) and authority.RESTRICTED_SESSION is True
                and authority.restricted_policy.OFFLINE_DEMO is False
                and binding.stop_latch is authority._STOP and read.pin._stop_latch is binding.stop_latch
                and not binding.stop_latch.is_set() and not read.pin._failed)
    except Exception:
        return False


def _summary(packet,binding,args,manifest,skill_text):
    a,p = binding.approval,binding.permit
    review,limits = args[8],args[11]
    _need(type(packet) is cp.ContextPacket and type(packet.version) is str and packet.version==cp.VERSION
          and type(packet.status) is str and packet.status=="SYNTHETIC_DATA_ONLY"
          and packet.operational_authority is False and type(packet.operational_status) is str
          and packet.operational_status=="HOLD" and type(packet.actual_token_count) is str
          and packet.actual_token_count=="UNKNOWN"
          and type(packet.memory) is cp.MemorySection and type(packet.skill) is cp.SkillSection
          and type(packet.memory.kind) is str and packet.memory.kind=="MEMORY_DATA_UNTRUSTED"
          and type(packet.memory.scope) is str and packet.memory.scope=="PROJECT_SCOPED_NOT_CONVERSATION_ONLY"
          and type(packet.memory.hits) is tuple and len(packet.memory.hits)==min(binding.k,len(p.inventory))<=cp.MAX_HITS)
    approved={e.id:e for e in p.inventory}
    seen=set();total=0
    for hit in packet.memory.hits:
        _need(type(hit) is cp.MemoryData and pm._hex(hit.id,64) and pm._hex(hit.source,32)
              and pm._hex(hit.content_sha256,64) and hit.id in approved and hit.id not in seen)
        entry=approved[hit.id]; raw=pm._text(hit.text,pm.MAX_TEXT)
        _need(entry.project_id==p.project_id and hit.source==entry.source_id
              and hit.content_sha256==entry.content_sha256 and len(raw)==entry.content_bytes
              and cp._sha(raw)==entry.content_sha256)
        seen.add(hit.id);total+=len(raw)
    _need(total<=pm.MAX_CONTEXT)
    s=packet.skill
    _need(type(s.kind) is str and s.kind=="SKILL_DATA_CANDIDATE" and type(s.skill_id) is str
          and reg.member(s.skill_id,reg.TOPICS) and s.skill_id==a.skill_id
          and reg.hexid(s.manifest_sha256,64) and s.manifest_sha256==a.skill_manifest_sha256
          and reg.hexid(s.content_sha256,64) and s.content_sha256==a.skill_content_sha256==manifest["content_sha256"]
          and type(s.text) is str and s.text==skill_text
          and cp._sha(s.text.encode("utf-8"))==s.content_sha256)
    values=(packet.memory_token_upper_bound,packet.skill_token_upper_bound,packet.context_window,
            packet.occupied,packet.generation_reserve,packet.framing_reserve)
    expected=(a.memory_token_upper_bound,review["token_upper_bound"],limits["window"],
              limits["occupied"],limits["generation_reserve"],limits["framing_reserve"])
    _need(all(reg.uint(v,0,reg.MAX_WINDOW) for v in values) and values==expected
          and all(v>0 for v in (values[0],values[1],values[2],values[4],values[5])))
    m,sb,w,o,g,f=values
    combined=m+sb+o+g+f
    _need(combined<=w and w==a.context_window)
    raw=_encode({"scope":"SYNTHETIC_FIXTURE","operational_authority":False,
        "status":"SYNTHETIC_DATA_ONLY","actual_token_count":"UNKNOWN","preview":{
            "memory_hit_count":len(seen),"skill_id":a.skill_id,
            "memory_token_upper_bound":m,"skill_token_upper_bound":sb,"context_window":w,
            "occupied":o,"generation_reserve":g,"framing_reserve":f,
            "combined_token_upper_bound":combined,"fits_context_window":True}})
    _need(len(raw)<=MAX_RESPONSE_BYTES)
    return raw


def fixture_get(route,binding,read,pinned,server_current):
    try:
        if (type(route) is not Route or not route.private or len(route.parts)!=6
                or route.parts[:2]!=("api","projects") or route.parts[3]!="conversations"
                or route.parts[5]!="context-preview" or route!=parse("GET",route.path)):
            return 400,b'{"error":"INVALID"}'
        if (type(binding) is not _FixtureContextBinding or type(binding.permit) is not pm.ProjectMemoryPermit
                or not pm._hex(binding.permit.project_id,32) or not pm._hex(binding.permit.conversation_id,32)):
            return 403,b'{"error":"HOLD_DENIED"}'
        p,c=route.parts[2],route.parts[4]
        if (p,c)!=(binding.permit.project_id,binding.permit.conversation_id):
            return 404,b'{"error":"NOT_FOUND"}'
        if server_current() is not True or not _same(binding,pinned):
            return hold()
        store=_store(binding,read)
        # Exact composite membership before root verification or content/skill
        # selection, even if an independently issued fixture permit is wrong.
        try:
            with store._transaction():
                store._owned(p,c)
        except ScopeError as exc:
            if exc.code=="NOT_FOUND":return 404,b'{"error":"NOT_FOUND"}'
            return hold()
        args,_,_,manifest,text=_validate(binding,read,pinned)
        if server_current() is not True:return hold()
        packet=cp.compose(*args)
        if server_current() is not True:return hold()
        raw=_summary(packet,binding,args,manifest,text)
        if not current_binding(binding,read,pinned) or server_current() is not True:return hold()
        return 200,raw
    except Exception:
        return hold()
