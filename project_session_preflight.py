"""NZ738: read-only production ProjectSession preflight contract, version 1.

This is a denial/classification seam, not a ProjectSession owner or grant.
Current production HostConnection only validates the legacy ledger anchor;
its project metadata SnapshotPair requires a disposable FixturePin. There
is therefore no READY result at this source revision, even for coherent
observations. Nothing here opens a profile/DB, acquires locks, calls
session_paths(), migrates, reads conversation bodies, enables memory, or
accepts browser/model assertions. Reviewed host-side observation ports are
required; none is supplied. Synthetic tests qualify only the classification.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
import re

from storage_paths import StoragePaths
from project_scope import (RootProof, ScopeError, Store, MAX_PROJECTS, _id,
                           _proof, _anchor, _overlap, _revision)
from project_native_transaction_owner import _FULL
from security_state import SnapshotPair, _decode_anchor

VERSION = "project-session-preflight-v1"


@dataclass(frozen=True)
class Selection:
    """Trusted caller's previously selected intent, not proof of ownership."""
    paths: StoragePaths
    generation: str
    project_id: str
    conversation_id: str
    revision: int
    root: RootProof


@dataclass(frozen=True)
class ProfileObservation:
    """Independently observed existing profile, not a supplied request flag.

    The reviewed owner must hold the actual OS profile and workspace locks
    throughout the readback; handle IDs alone are not OS proof. Identity
    tuples represent native device/file identities and the lock objects.
    All are freshly observed by the external owner, including sticky STOP.
    No concrete production verifier currently implements this interface.
    """
    provenance: str  # PRODUCTION_HOST or FIXTURE/LEGACY; never request input
    paths: StoragePaths
    generation: str
    profile_identity: tuple[int, int]
    workspace_identity: tuple[int, int]
    database_identity: tuple[int, int]
    profile_lock_identity: tuple[int, int]
    workspace_lock_identity: tuple[int, int]
    stop: bool


@dataclass(frozen=True)
class MetadataObservation:
    """One coherent read-only existing host snapshot, no conversation text.

    The reviewed reader must independently check the live held owner and
    anchor at entry and clean exit, never open a raw unrestricted DB. Root
    rows contain only (id,path,key,object identity) and are paired with
    freshly verified full root proofs and independent fresh exclusions.
    catalog uses sqlite_schema's exact tuple format; the only understood
    shape in v1 is the actual classic project metadata contract, not an
    approved production variant. validated_anchor is the host's readback
    value (not a digest asserted by the caller); raw is the matching sidecar.
    """
    owner: ProfileObservation
    database_path: Path
    query_only: bool
    clean_exit: bool
    catalog: frozenset
    schema_version: int
    anchor_raw: bytes
    validated_anchor: str | SnapshotPair | None
    roots: tuple[tuple[str, str, str, str], ...]
    root_proofs: tuple[RootProof, ...]
    exclusions: tuple[RootProof, ...]
    project_row: tuple  # actual Store._stored_project columns
    conversation_row: tuple  # actual Store._stored_summary columns


class ReviewedProfilePort(ABC):
    @abstractmethod
    def observe(self) -> ProfileObservation:
        """Observe actual selected host, current identity/held locks and STOP."""


class ReviewedMetadataPort(ABC):
    @abstractmethod
    def observe(self, owner: ProfileObservation, project_id: str,
                conversation_id: str) -> MetadataObservation:
        """Return clean coherent readback, or raise on any ambiguity."""


@dataclass(frozen=True)
class Preflight:
    status: str
    version: str = VERSION
    read_only: bool = True
    operational_authority: bool = False
    memory_enabled: bool = False
    native_start_authorized: bool = False


def _digest(value):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{64}",value) is not None


def _generation(value):
    return (type(value) is str and re.fullmatch(r"[a-f0-9]{32}", value)
            is not None and value != "0"*32)


def _identity(value):
    return (type(value) is tuple and len(value)==2
            and all(type(x) is int and 0<=x<2**128 for x in value)
            and value[1]>0)


def _paths(value):
    return (type(value) is StoragePaths
            and all(type(p) is type(Path()) and p.is_absolute()
                    and len(str(p))<=4096 and ".." not in p.parts
                    for p in (value.profile,value.workspace))
            and value.workspace in (value.profile,value.profile/"workspace"))


def _owner_shape(value):
    if (type(value) is not ProfileObservation or not _paths(value.paths)
            or not _generation(value.generation) or type(value.stop) is not bool
            or not all(_identity(x) for x in
                       (value.profile_identity,value.workspace_identity,
                        value.database_identity,value.profile_lock_identity,
                        value.workspace_lock_identity))):
        return False
    same = value.paths.profile==value.paths.workspace
    return (same==(value.profile_identity==value.workspace_identity)
            and same==(value.profile_lock_identity==value.workspace_lock_identity)
            and value.database_identity not in (value.profile_identity,value.workspace_identity,
                                                value.profile_lock_identity,value.workspace_lock_identity)
            and not {value.profile_identity,value.workspace_identity}
                    & {value.profile_lock_identity,value.workspace_lock_identity})


def _selection_shape(selection):
    if (type(selection) is not Selection or not _paths(selection.paths)
            or not _generation(selection.generation)):
        return False
    _id(selection.project_id); _id(selection.conversation_id)
    _revision(selection.revision); _proof(selection.root)
    return True


def _metadata_status(m, owner, selection):
    if (type(m) is not MetadataObservation or m.owner != owner
            or type(m.database_path) is not type(Path())
            or m.database_path!=owner.paths.workspace/"studio.sqlite"):
        return "HOLD_CHANGED"
    if m.query_only is not True or m.clean_exit is not True:
        return "HOLD_READBACK"
    # Exact, bounded, classic catalog only. Continuation/CLE/unknown extra
    # tables, triggers, attached variants and newer fixture policies aren't
    # adopted by prefix or subset match.
    if (type(m.catalog) is not frozenset or m.catalog!=_FULL
            or type(m.schema_version) is not int or m.schema_version!=1):
        return "HOLD_UNKNOWN_SCHEMA"
    if (type(m.anchor_raw) is not bytes or not 1<=len(m.anchor_raw)<=1024):
        return "HOLD_UNKNOWN_ANCHOR"
    try:
        anchor=_decode_anchor(m.anchor_raw)
    except Exception:
        return "HOLD_UNKNOWN_ANCHOR"
    if type(anchor) is SnapshotPair:
        # Current host source only authorizes this pair in fixture mode.
        return "HOLD_FIXTURE_ANCHOR"
    if not _digest(m.validated_anchor) or anchor!=m.validated_anchor:
        return "HOLD_UNKNOWN_ANCHOR"

    if (type(m.project_row) is not tuple or len(m.project_row)!=5
            or type(m.conversation_row) is not tuple or len(m.conversation_row)!=5):
        return "HOLD_CHANGED"
    row=Store._stored_project(m.project_row)
    conv=Store._stored_summary(m.conversation_row)
    if (row[0]!=selection.project_id or conv.project_id!=selection.project_id
            or conv.id!=selection.conversation_id or conv.revision!=selection.revision):
        return "HOLD_CHANGED"
    if (type(m.roots) is not tuple or type(m.root_proofs) is not tuple
            or not 1<=len(m.roots)==len(m.root_proofs)<=MAX_PROJECTS
            or type(m.exclusions) is not tuple or not 1<=len(m.exclusions)<=128):
        return "HOLD_ROOT"
    seen=set(); fresh=[]; selected=None
    for item,proof in zip(m.roots,m.root_proofs):
        if type(item) is not tuple or len(item)!=4:return "HOLD_ROOT"
        pid,path,key,oid=item
        _id(pid); proof=_proof(proof)
        if (pid in seen or _anchor(proof)!=RootProof(path,key,oid,(),(),"ANCHOR_ONLY")
                or any(_overlap(proof,other) for other in fresh)):
            return "HOLD_ROOT"
        seen.add(pid);fresh.append(proof)
        if pid==selection.project_id:
            if (path,key,oid)!=row[2:]:return "HOLD_ROOT"
            selected=proof
    exclusions=tuple(_proof(x) for x in m.exclusions)
    if (selected!=selection.root
            or any(_overlap(a,b) for a in fresh for b in exclusions)):
        return "HOLD_ROOT"
    # Exact positive legacy ledger readback does not validate project rows.
    # Do NOT create or emulate a production metadata anchor here.
    return "HOLD_PRODUCTION_METADATA_ANCHOR_UNAVAILABLE"


def preflight(selection=None, *, enabled=False, profile=None, metadata=None):
    """Fixed status only; no paths, IDs, transcript, credentials or grants.

    All ports are reviewed cooperating host code, not an authentication
    boundary against malicious same-process code. No positive authorization
    result exists in v1. A newer qualified production owner and anchor
    contract would require separate review/version; not a new flag here.
    """
    if enabled is not True:
        return Preflight("OFF")
    try:
        if not _selection_shape(selection):return Preflight("HOLD_SELECTION")
        if not isinstance(profile,ReviewedProfilePort):return Preflight("HOLD_OWNER_UNAVAILABLE")
        first=profile.observe()
        if not _owner_shape(first):return Preflight("HOLD_OWNER")
        if first.stop:return Preflight("HOLD_STOP")
        if type(first.provenance) is not str or first.provenance!="PRODUCTION_HOST":
            return Preflight("HOLD_NONPRODUCTION_OWNER")
        if first.paths!=selection.paths or first.generation!=selection.generation:
            return Preflight("HOLD_CHANGED")
        if not isinstance(metadata,ReviewedMetadataPort):
            return Preflight("HOLD_METADATA_PORT_UNAVAILABLE")
        try:
            observed=metadata.observe(first,selection.project_id,selection.conversation_id)
            result=_metadata_status(observed,first,selection)
        except ScopeError:
            result="HOLD_INVALID_OBSERVATION"
        except Exception:
            result="HOLD_OBSERVATION_FAILED"
        last=profile.observe()
        if not _owner_shape(last):return Preflight("HOLD_OWNER")
        if last.stop:return Preflight("HOLD_STOP")
        if last!=first:return Preflight("HOLD_CHANGED")
        return Preflight(result)
    except ScopeError:
        return Preflight("HOLD_INVALID_OBSERVATION")
    except Exception:
        return Preflight("HOLD_OBSERVATION_FAILED")
