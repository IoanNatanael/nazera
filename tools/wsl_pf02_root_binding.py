"""NZ-078 D1 root binding. Diagnostic only; requires qualified external dependencies."""
from dataclasses import dataclass
import os
import stat
from typing import Protocol

from tools.wsl_pf02_diagnostic import DiagnosticReport, _identity, inspect_profile


@dataclass(frozen=True)
class Context:
    session: str
    distribution: str
    mount_namespace: tuple[int, int]
    mount_id: int


@dataclass(frozen=True)
class Binding:
    context: Context
    root_identity: tuple[int, ...]


class ExternalVerifier(Protocol):
    """Trusted injection point; no implementation or qualification is supplied.

    Consume must authenticate independent evidence and the trusted FD handoff,
    atomically refuse replay, expiry and revocation, and return the expected
    binding from external authority. Recheck must validate the same consumed
    grant and its continued validity, including the FD handoff. Both must deny
    if the authority or verifier is unqualified or unavailable.
    """

    def consume(self, evidence: bytes, root_fd: int) -> Binding | None: ...

    def recheck(self, evidence: bytes, root_fd: int) -> Binding | None: ...


class ContextObserver(Protocol):
    """Trusted live observation of session, distro, namespace and FD mount ID.

    Must obtain current values independently of the expected binding and refuse
    uncertain observations. No default or qualified implementation is supplied.
    """

    def observe(self, root_fd: int) -> Context: ...


@dataclass(frozen=True)
class RootBindingReport:
    reason: str
    diagnostic: DiagnosticReport | None = None
    status: str = "HOLD_EXTERNAL_BOUNDARY"
    native_admission: str = "NO_NATIVE_ADMISSION"


def _valid_context(context):
    return (type(context) is Context
            and type(context.session) is str and bool(context.session)
            and type(context.distribution) is str and context.distribution == "Ubuntu"
            and type(context.mount_namespace) is tuple
            and len(context.mount_namespace) == 2
            and all(type(value) is int and value > 0 for value in context.mount_namespace)
            and type(context.mount_id) is int and context.mount_id > 0)


def _valid_binding(binding):
    if type(binding) is not Binding or not _valid_context(binding.context):
        return False
    identity = binding.root_identity
    return (type(identity) is tuple and len(identity) == 9
            and all(type(value) is int for value in identity)
            and stat.S_ISDIR(identity[2]) and identity[3] == 0
            and not identity[2] & 0o022 and identity[5] > 0)


def _matches(fd, binding, observer):
    context = observer.observe(fd)
    return (_valid_context(context) and context == binding.context
            and _identity(os.fstat(fd)) == binding.root_identity)


def inspect_bound_profile(root_fd=None, evidence=None, *,
                          verifier: ExternalVerifier | None = None,
                          observer: ContextObserver | None = None):
    """Borrow an already-open trusted root FD; retain no descriptor or grant.

    Call only from trusted code with qualified dependencies. The caller must
    retain its original FD throughout and prevent concurrent descriptor reuse.
    Evidence is opaque to this adapter and must come from independent authority.
    """
    if (type(root_fd) is not int or root_fd < 0 or type(evidence) is not bytes
            or not evidence or verifier is None or observer is None):
        return RootBindingReport("external_binding_required")

    pinned = None
    result = RootBindingReport("binding_uncertain")
    try:
        binding = verifier.consume(evidence, root_fd)
        if not _valid_binding(binding):
            return RootBindingReport("external_binding_refused")
        if not _matches(root_fd, binding, observer):
            return RootBindingReport("initial_binding_mismatch")
        duplicate = os.dup(root_fd)
        if type(duplicate) is not int or duplicate < 0 or duplicate == root_fd:
            return RootBindingReport("duplicate_uncertain")
        pinned = duplicate
        if (os.get_inheritable(pinned) or not _matches(pinned, binding, observer)
                or not _matches(root_fd, binding, observer)):
            result = RootBindingReport("duplicate_binding_mismatch")
        else:
            current = verifier.recheck(evidence, root_fd)
            if (not _valid_binding(current) or current != binding
                    or os.get_inheritable(pinned)
                    or not _matches(pinned, binding, observer)
                    or not _matches(root_fd, binding, observer)):
                result = RootBindingReport("pre_inspection_binding_refused")
            else:
                diagnostic = inspect_profile(pinned, binding.root_identity)
                current = verifier.recheck(evidence, root_fd)
                if (not _valid_binding(current) or current != binding
                        or os.get_inheritable(pinned)
                        or not _matches(pinned, binding, observer)
                        or not _matches(root_fd, binding, observer)):
                    result = RootBindingReport("post_inspection_binding_refused")
                elif (type(diagnostic) is DiagnosticReport
                      and diagnostic.status == "OBSERVED_ONLY"
                      and diagnostic.physical_boundary == "HOLD_EXTERNAL_BOUNDARY"
                      and diagnostic.native_admission == "NO_NATIVE_ADMISSION"):
                    result = RootBindingReport("profile_observed_only", diagnostic)
                else:
                    result = RootBindingReport("profile_held")
    except Exception:
        result = RootBindingReport("binding_uncertain")
    finally:
        if pinned is not None:
            try:
                os.close(pinned)
            except Exception:
                result = RootBindingReport("cleanup_uncertain")
    return result
