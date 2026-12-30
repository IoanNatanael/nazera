"""Detached selected P source preparation; never an ingestion capability."""
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import threading
import weakref

import project_file_text_preview_fixture as file
import project_file_tree_fixture as tree
import project_memory_scope as pm

POLICY = "utf8-scalar-greedy-1024-no-overlap-v1"
DOMAIN = "NAZERA/selected-source-packet/v1"
MAX_CHUNK = 1024
MAX_CHUNKS = 128
MAX_PACKET = 256 * 1024
_LOCK = threading.Lock()
_ACTIVE = weakref.WeakKeyDictionary()
_SPENT = weakref.WeakKeyDictionary()
_BLOCKED = weakref.WeakSet()
_MAX_ATTEMPTS = 128


@dataclass(frozen=True, slots=True)
class SourcePacketApproval:
    approval_id: str
    issuer: "SourcePacketIssuer"
    file_owner: file.FileTextOwner
    file_approval: file.FileTextApproval
    source_id: str
    policy: str
    expected_file_sha256: str
    expected_packet_sha256: str


class SourcePacketIssuer(ABC):
    """Independent host-only source purpose; no production implementation."""
    @abstractmethod
    def approved_source(self) -> SourcePacketApproval: ...
    @abstractmethod
    def observe_source(self) -> SourcePacketApproval: ...


@dataclass(frozen=True, slots=True)
class SourceChunk:
    source_id: str
    project_id: str
    conversation_id: str
    revision: int
    ordinal: int
    start_byte: int
    end_byte: int
    content_sha256: str
    text: str


@dataclass(frozen=True, slots=True)
class SourcePacket:
    domain: str
    policy: str
    source_id: str
    project_id: str
    conversation_id: str
    revision: int
    content_bytes: int
    content_sha256: str
    chunks: tuple[SourceChunk, ...]
    status: str = "SOURCE_PACKET_SYNTHETIC_NOT_INDEXED"
    operational_authority: bool = False
    embedding: str = "UNKNOWN"
    token_count: str = "UNKNOWN"

    @property
    def canonical_bytes(self):
        return json.dumps(asdict(self), ensure_ascii=True, separators=(",", ":"),
                          allow_nan=False).encode("ascii")

    @property
    def packet_sha256(self):
        return hashlib.sha256(self.canonical_bytes).hexdigest()


@dataclass(frozen=True, slots=True)
class SourcePacketHold:
    status: str = "HOLD"
    operational_authority: bool = False


def _need(ok):
    if not ok:
        raise ValueError("HOLD")


def _shape(issuer, a, p, c, revision, relative, name, mode):
    _need(isinstance(issuer, SourcePacketIssuer)
          and not isinstance(issuer, (file.FileTextOwner, tree.FileTreeOwner))
          and type(a) is SourcePacketApproval and a.issuer is issuer
          and type(a.policy) is str and a.policy == POLICY
          and tree._hex(a.approval_id, 32) and a.approval_id != "0"*32
          and tree._hex(a.source_id, 32) and a.source_id != "0"*32
          and tree._hex(a.expected_file_sha256, 64)
          and tree._hex(a.expected_packet_sha256, 64))
    fa = a.file_approval
    tokens, path, base = file._shape(a.file_owner, fa, p, c, revision, relative, name, mode)
    d = fa.directory_approval
    _need(issuer is not a.file_owner and issuer is not fa.directory_owner
          and a.expected_file_sha256 == fa.content_sha256
          and len({a.approval_id, a.source_id, fa.approval_id, fa.session_id,
                   d.approval_id, d.generation, p, c}) == 8)
    return tokens, path, base


def _lane(d):
    """Denial-only observation; no registration or imported runtime."""
    s, pin = d.server, d.read.pin
    with _LOCK:
        _need(pin not in _BLOCKED)
    mixed = any(hasattr(s, key) for key in (
        "_project_file_import_fixture", "_operator_import_rehearsal",
        "_project_create_conversation_fixture", "_project_append_note_fixture",
        "_project_draft_fixture", "_project_register_fixture",
        "_project_context_preview_fixture", "_project_goal_preflight_fixture",
        "_project_file_tree_fixture", "_project_file_text_preview_fixture",
        *tree._MARKERS))
    # Observe already loaded registries, including orphaned bindings.
    for name in ("project_file_import_fixture", "project_file_import_reconciliation"):
        m = sys.modules.get(name)
        if m is not None:
            with m._LOCK:
                mixed |= pin in m._BOUND
    m = sys.modules.get("project_file_import_http")
    if m is not None:
        mixed |= m.observed(s)
    m = sys.modules.get("project_file_import_rehearsal")
    if m is not None:
        state = m._STATE
        mixed |= state is not None and state.server is s
    m = sys.modules.get("project_file_import_rehearsal_fixture")
    if m is not None:
        mixed |= m._ATTEMPTED is not False
    for name in ("project_file_tree_http", "project_file_text_preview_http"):
        m = sys.modules.get(name)
        if m is not None:
            binding, status = m._registered(s)
            mixed |= binding is not None or status != 403
            if name.endswith("text_preview_http"):
                mixed |= m._known(s)
    if mixed:
        with _LOCK:
            _BLOCKED.add(pin)
        raise ValueError("HOLD")


def _packet(a, text):
    # The original port has already decoded and verified the literal bytes.
    raw = text.encode("utf-8", "strict")
    _need(1 <= len(raw) <= file.MAX_BYTES
          and hashlib.sha256(raw).hexdigest() == a.expected_file_sha256)
    d = a.file_approval.directory_approval
    chunks = []
    start = end = 0
    for ch in text:
        width = len(ch.encode("utf-8"))
        if end - start + width > MAX_CHUNK:
            part = raw[start:end]
            chunks.append(SourceChunk(a.source_id, d.project_id, d.conversation_id,
                         d.revision, len(chunks), start, end,
                         hashlib.sha256(part).hexdigest(), part.decode("utf-8")))
            start = end
        end += width
    part = raw[start:end]
    chunks.append(SourceChunk(a.source_id, d.project_id, d.conversation_id,
                  d.revision, len(chunks), start, end,
                  hashlib.sha256(part).hexdigest(), part.decode("utf-8")))
    _need(end == len(raw) and 1 <= len(chunks) <= MAX_CHUNKS)
    packet = SourcePacket(DOMAIN, POLICY, a.source_id, d.project_id, d.conversation_id,
                          d.revision, len(raw), a.expected_file_sha256, tuple(chunks))
    wire = packet.canonical_bytes
    _need(len(wire) <= MAX_PACKET
          and hashlib.sha256(wire).hexdigest() == a.expected_packet_sha256)
    return packet


def _metadata_snapshot(d, tokens, path, base, fa):
    """Bound metadata only, no open/scan. Called only AFTER protected selection.

    Original descriptor checks remain authoritative during acquisition/release.
    The extra lstat comparison detects observed post-close path/identity drift
    in the cooperating private fixture; it is not hostile-FS containment.
    """
    nodes = tuple(reversed(path.parents)) + (path,)
    expected = d.root.ancestor_identities + (d.root.object_identity,)
    proof = []
    for node, identity in zip(nodes, expected):
        st = os.lstat(node)
        _need(stat.S_ISDIR(st.st_mode) and tree._object(tree._identity(st)) == identity)
        private = node == base or base in node.parents
        _need(not private or (st.st_uid == os.geteuid() and st.st_mode & 0o077 == 0))
        proof.append(tree._fingerprint(st) if private else (tree._identity(st), st.st_mode))
    target = path
    for index, token in enumerate(tokens):
        target = target / token
        st = os.lstat(target)
        _need(stat.S_ISDIR(st.st_mode) and tree._identity(st) == d.directories[index+1]
              and st.st_mode & 0o077 == 0)
        proof.append(tree._fingerprint(st))
    leaf = os.lstat(target / fa.name)
    file._checked_leaf(leaf, fa)
    return tuple(proof), file._fingerprint(leaf)


def prepare_source_packet(issuer, approval, project_id, conversation_id, revision,
                          relative_dir, name, *, mode="P"):
    """One-use exact fresh read; return data only after positive close."""
    pin = reservation = None
    entered = False
    try:
        a = approval
        tokens, path, base = _shape(issuer, a, project_id, conversation_id, revision,
                                   relative_dir, name, mode)
        fa = a.file_approval
        d = fa.directory_approval
        owner, directory = a.file_owner, fa.directory_owner
        pin = d.read.pin
        with file._LOCK:
            _need(pin not in file._ACTIVE and fa.approval_id not in file._SPENT.get(pin, ()))
        reservation = object()
        with _LOCK:
            spent = _SPENT.setdefault(pin, set())
            ids = {a.approval_id, a.source_id, fa.approval_id}
            _need(pin not in _ACTIVE and pin not in _BLOCKED and not ids & spent
                  and len(spent) + len(ids) <= 3*_MAX_ATTEMPTS)
            spent.update(ids)
            _ACTIVE[pin] = reservation
        seen = []
        seen_files = []
        seen_dirs = []

        def current():
            _lane(d)
            file._ordinary(fa)
            _need(issuer.approved_source() is a)
            obs = issuer.observe_source()
            _need(type(obs) is SourcePacketApproval and obs is not a
                  and all(obs is not old for old in seen)
                  and obs.issuer is issuer and obs.file_owner is owner
                  and obs.file_approval is fa and obs == a
                  and _shape(issuer, obs, project_id, conversation_id, revision,
                             relative_dir, name, mode) == (tokens, path, base))
            seen.append(obs)
            _need(owner.approved_file() is fa and directory.approved_tree() is d)
            fo, do = owner.observe_file(), directory.observe_tree()
            _need(type(fo) is file.FileTextApproval and fo is not fa
                  and all(fo is not old for old in seen_files)
                  and fo.directory_owner is directory and fo.directory_approval is d
                  and fo.leaf is fa.leaf and fo == fa
                  and type(do) is tree.FileTreeApproval and do is not d
                  and all(do is not old for old in seen_dirs) and do == d
                  and all(getattr(do, k) is getattr(d, k) for k in
                          ("server", "read", "lease", "verifier", "exclusions", "stop_latch")))
            seen_files.append(fo)
            seen_dirs.append(do)
            boundary = owner.export_boundary()
            _need(directory.export_boundary() is boundary and pm._boundary_bound(boundary)
                  and tree._checked_store(d.read) is d.read.store
                  and issuer.approved_source() is a and owner.approved_file() is fa
                  and directory.approved_tree() is d)
            _lane(d)
            file._ordinary(fa)
            with _LOCK:
                _need(_ACTIVE.get(pin) is reservation)
            return boundary

        boundary = current()
        entered = True
        with file._checked_file(owner, fa, project_id, conversation_id, revision,
                                relative_dir, name, mode=mode) as (candidate, release):
            _need(type(candidate) is file.FileTextPreview
                  and candidate.name == name and candidate.size == fa.leaf.size
                  and candidate.operational_authority is False
                  and candidate.status == "SYNTHETIC_FILE_TEXT_ONLY")
            before = _metadata_snapshot(d, tokens, path, base, fa)
            _need(current() is boundary)
            packet = _packet(a, candidate.text)
            pm._guard_record(asdict(packet), boundary)
            ascii_wire = packet.canonical_bytes.decode("ascii")
            _need(pm._boundary_bound(boundary)
                  and boundary.checked_text(ascii_wire) == ascii_wire
                  and current() is boundary)
            _need(release(candidate) is True)
            _need(_metadata_snapshot(d, tokens, path, base, fa) == before)
        # Both checked original Store exits and all descriptor closes returned.
        # Fresh independent purpose/file/directory checks AFTER close; last
        # physical comparison follows all owner/export callbacks.
        _need(current() is boundary)
        _lane(d)
        file._ordinary(fa)
        _need(pm._boundary_bound(boundary)
              and packet.packet_sha256 == a.expected_packet_sha256)
        _need(_metadata_snapshot(d, tokens, path, base, fa) == before)
        return packet
    except Exception:
        # The old context does not expose a typed certainty-of-close result
        # on failure. Conservatively retire this packet lane for the pin,
        # without modifying the original reader's bookkeeping or authority.
        if entered:
            with _LOCK:
                _BLOCKED.add(pin)
        return SourcePacketHold()
    finally:
        if pin is not None and reservation is not None:
            with _LOCK:
                if _ACTIVE.get(pin) is reservation:
                    del _ACTIVE[pin]
