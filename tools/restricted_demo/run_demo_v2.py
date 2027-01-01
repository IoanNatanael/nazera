"""Independent D launch preflight. SOURCE_BYTES MATCH never authorizes START.

Run only as an independently pinned separate verifier copy under -I -S -B.
No product imports, profile creation, listener, arm, or launch entry.
"""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
import threading
import time
from types import ModuleType

ROOT = Path(__file__).absolute().parents[2]
_PINS = {
    "tools/operator_rehearsal/current_install_preflight_v2.py":
        "064afed398b480390dd3ca2f0441770c837b1ba5fe9e69d194b5dd6eeede163e",
    "tools/restricted_demo/launch_receipt_v2.py":
        "054d68471cd8586b22fa933518b9110ae756a6f1fd2b1967c997a424f4da6606",
    "tools/restricted_demo/retained_owner_v2.py":
        "324a73b77b2f0022f7c1bd4bfb2e3bbc774fc2ef7b46a063afa4f4ca826d12cf",
}
_NAMESPACE = "_nazera_d_preflight_v2_trusted"
_PORTS = None
_NO_PRODUCT = {"app", "engine", "autonomous_engine", "external_providers",
               "gemini_api", "credentials", "storage_paths", "profile_guard",
               "execution_authority", "quotas", "restricted_policy",
               "project_file_import_rehearsal_fixture", "project_native_transaction_owner"}
_MAX_LINE = 64


class Hold(ValueError):
    pass


def _need(ok, reason="HOLD_SOURCE_OBSERVATION"):
    if not ok:
        raise Hold(reason)


def _hex(value, width):
    return (type(value) is str and re.fullmatch(r"[a-f0-9]{%d}" % width, value) is not None
            and value != "0" * width)


def _ordinary(st):
    return not (getattr(st, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns,
            st.st_ctime_ns, getattr(st, "st_file_attributes", 0))


def _verified_dependency(relative, digest):
    """Fixed small trusted verifier dependencies, never candidate files."""
    path = ROOT / relative
    for parent in path.parents:
        st = parent.lstat()
        _need(stat.S_ISDIR(st.st_mode) and _ordinary(st), "HOLD_VERIFIER_PATH")
    before = path.lstat()
    _need(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
          and _ordinary(before) and before.st_nlink == 1
          and 0 < before.st_size <= 1024 * 1024, "HOLD_VERIFIER_PATH")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    try:
        source = os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise
    with source:
        inside = os.fstat(source.fileno())
        _need(stat.S_ISREG(inside.st_mode) and _ordinary(inside)
              and (inside.st_dev, inside.st_ino, inside.st_nlink, inside.st_size)
              == (before.st_dev, before.st_ino, before.st_nlink, before.st_size),
              "HOLD_VERIFIER_IDENTITY")
        raw = source.read(before.st_size + 1)
        _need(_identity(os.fstat(source.fileno())) == _identity(inside),
              "HOLD_VERIFIER_IDENTITY")
    _need(len(raw) == before.st_size and _identity(path.lstat()) == _identity(before)
          and hmac.compare_digest(hashlib.sha256(raw).hexdigest(), digest), "HOLD_VERIFIER_HASH")
    return raw


def _load_ports():
    """Execute only independently reviewed exact verifier bytes in isolation."""
    global _PORTS
    raws = {p: _verified_dependency(p, pin) for p, pin in _PINS.items()}
    if _PORTS is not None:
        _need(all(sys.modules.get(m.__name__) is m for m in _PORTS), "HOLD_VERIFIER_MODULE")
        return _PORTS
    _need(not any(n == _NAMESPACE or n.startswith(_NAMESPACE + ".") for n in sys.modules),
          "HOLD_VERIFIER_MODULE")
    package = ModuleType(_NAMESPACE)
    package.__path__ = ()
    package.__package__ = _NAMESPACE
    sys.modules[_NAMESPACE] = package
    loaded = []
    try:
        for relative, raw in raws.items():
            name = _NAMESPACE + "." + Path(relative).stem
            module = ModuleType(name)
            module.__file__ = str(ROOT / relative)
            module.__package__ = _NAMESPACE
            sys.modules[name] = module
            exec(compile(raw, module.__file__, "exec", dont_inherit=True), module.__dict__)
            loaded.append(module)
        _PORTS = tuple(loaded)
        return _PORTS
    except BaseException:
        for name in tuple(sys.modules):
            if name == _NAMESPACE or name.startswith(_NAMESPACE + "."):
                sys.modules.pop(name, None)
        raise


def _overlaps(a, b):
    x, y = tuple(p.casefold() for p in a.parts), tuple(p.casefold() for p in b.parts)
    return x[:len(y)] == y or y[:len(x)] == x


def _exclude_real_windows_profile(root, manifest):
    if os.name != "nt":
        return
    local = PureWindowsPath(os.environ["LOCALAPPDATA"])
    _need(local.is_absolute() and ".." not in local.parts and not local.drive.startswith("\\\\"),
          "HOLD_PROFILE_EXCLUSION")
    for p in (root, manifest, ROOT):
        _need(not any(_overlaps(p, local / name) for name in ("NAZERA", "ResearchStudioAI")),
              "HOLD_PROFILE_EXCLUSION")


def _source_owner(directory, external_manifest, commit, tree, digest):
    # No auto-repin from HEAD, source metadata or caller's file bytes.
    _need(_hex(commit, 40) and _hex(tree, 40) and _hex(digest, 64),
          "HOLD_INDEPENDENT_PINS_REQUIRED")
    _exclude_real_windows_profile(ROOT, ROOT)
    check, receipt, retained = _load_ports()
    root, manifest = check._local_absolute(directory), check._local_absolute(external_manifest)
    check._outside(root, manifest)
    _need(not _overlaps(root, ROOT) and not _overlaps(manifest, ROOT)
          and not _overlaps(root, manifest), "HOLD_SEPARATE_VERIFIER_SOURCE_MANIFEST")
    _exclude_real_windows_profile(root, manifest)
    check._parents(root)
    check._directory(root.lstat())
    check._parents(manifest)
    check._regular(manifest.lstat(), check.MAX_MANIFEST)
    _need(root.resolve(strict=True) == root and manifest.resolve(strict=True) == manifest,
          "HOLD_CANONICAL_SOURCE")
    pin = receipt._SourcePin(commit, tree, digest)

    def ancestry():
        identities = []
        for ancestor in (*root.parents, *manifest.parents):
            st = ancestor.lstat()
            check._directory(st)
            identities.append((st.st_dev, st.st_ino, st.st_mode,
                               getattr(st, "st_file_attributes", 0)))
        return tuple(identities)

    class SourceOwner(retained._ReviewedSourceOwner):
        def __init__(self):
            self._lock = threading.Lock()
            self._initial = None
            self._poisoned = False
            self._consent_attempted = False
            self._files = None

        def _snapshot(self):
            _need(_load_ports() == (check, receipt, retained), "HOLD_VERIFIER_MODULE")
            check._parents(root)
            check._parents(manifest)
            check._directory(root.lstat())
            parents = ancestry()
            manifest_id = check._identity(manifest.lstat())
            observed, raw = check._read(manifest, check.MAX_MANIFEST, expected=manifest_id, keep=True)
            _need(hmac.compare_digest(observed, digest), "HOLD_MANIFEST_SHA256_MISMATCH")
            files, dirs = check._manifest(raw)
            metadata = json.loads(raw)
            _need((metadata["commit"], metadata["tree"]) == (commit, tree),
                  "HOLD_INDEPENDENT_COMMIT_TREE_MISMATCH")
            before = check._inventory(root, files, dirs)
            for relative, (size, expected) in files.items():
                path = root / relative
                check._parents(path)
                actual, _ = check._read(path, size, expected=before[relative])
                _need(hmac.compare_digest(actual, expected), "HOLD_SOURCE_BYTES")
            _need(check._inventory(root, files, dirs) == before, "HOLD_SOURCE_IDENTITY_CHANGED")
            check._parents(root)
            check._parents(manifest)
            again, _ = check._read(manifest, check.MAX_MANIFEST, expected=manifest_id)
            _need(hmac.compare_digest(again, digest), "HOLD_MANIFEST_SHA256_MISMATCH")
            _need(ancestry() == parents, "HOLD_SOURCE_ANCESTRY_CHANGED")
            self._files = len(files)
            return manifest_id, before, parents

        def observe_source(self):
            with self._lock:
                _need(not self._poisoned, "HOLD_SOURCE_OWNER_POISONED")
                try:
                    snapshot = self._snapshot()
                    if self._initial is None:
                        self._initial = snapshot
                    else:
                        _need(snapshot == self._initial, "HOLD_SOURCE_IDENTITY_CHANGED")
                    return pin
                except BaseException:
                    self._poisoned = True
                    raise

        def _begin_consent(self):
            with self._lock:
                _need(not self._poisoned and not self._consent_attempted, "HOLD_CONSENT_SPENT")
                self._consent_attempted = True

        def _poison(self):
            with self._lock:
                self._poisoned = True

    return SourceOwner()


def _bounded_line(poll, deadline_ns, *, clock=time.monotonic_ns, sleep=time.sleep):
    """One reader, bounded ASCII line; no readline, hidden thread or replay."""
    _need(type(deadline_ns) is int and clock() < deadline_ns, "HOLD_CONSOLE_TIMEOUT")
    chars = []
    while True:
        now = clock()
        _need(now < deadline_ns, "HOLD_CONSOLE_TIMEOUT")
        char = poll()
        _need(clock() < deadline_ns, "HOLD_CONSOLE_TIMEOUT")
        if char is None:
            sleep(min(.02, max(0, deadline_ns - clock()) / 1e9))
            continue
        _need(type(char) is str and len(char) == 1, "HOLD_CONSOLE_INPUT")
        if char in ("\r", "\n"):
            return "".join(chars) + "\n"
        _need(" " <= char <= "~" and len(chars) < _MAX_LINE, "HOLD_CONSOLE_INPUT")
        chars.append(char)


class _WindowsConsole:
    """Candidate readiness polling only; no Windows liveness qualification.

    Requires a private, exclusive console reader. Another reader can race
    readiness with getwch; this contract is not a native hard-deadline proof.
    No current CLI invokes it until independent native qualification.
    """
    def __init__(self):
        _need(os.name == "nt" and sys.platform == "win32" and threading.active_count() == 1,
              "HOLD_WINDOWS_CONSOLE_REQUIRED")
        import ctypes as c
        from ctypes.wintypes import BOOL, DWORD, HANDLE
        import msvcrt
        self._c, self._ms = c, msvcrt
        kernel = c.WinDLL("kernel32", use_last_error=True)
        self._mode = kernel.GetConsoleMode
        self._mode.argtypes, self._mode.restype = [HANDLE, c.POINTER(DWORD)], BOOL
        self._count = kernel.GetNumberOfConsoleInputEvents
        self._count.argtypes, self._count.restype = [HANDLE, c.POINTER(DWORD)], BOOL
        self._streams = (sys.stdin, sys.stdout, sys.stderr)
        self._handles = tuple(msvcrt.get_osfhandle(s.fileno()) for s in self._streams)
        self._DWORD = DWORD
        self._verify()

    def _verify(self):
        _need(threading.active_count() == 1
              and (sys.stdin, sys.stdout, sys.stderr) == self._streams
              and all(s.isatty() and self._ms.get_osfhandle(s.fileno()) == h
                      and self._mode(h, self._c.byref(self._DWORD()))
                      for s, h in zip(self._streams, self._handles)), "HOLD_CONSOLE_OWNER")

    def poll(self):
        self._verify()
        count = self._DWORD()
        _need(self._count(self._handles[0], self._c.byref(count)), "HOLD_CONSOLE_READINESS")
        if not count.value or not self._ms.kbhit():
            return None
        char = self._ms.getwch()
        self._verify()
        return char


def _confirm_source(source, poll, prompt, *, clock=time.monotonic_ns, sleep=time.sleep):
    """Future console port: exact existing one-use challenge, same source twice.

    No native consent/launch receipt is issued here; CLI never uses this port
    today. Synthetic tests only may supply inert polling/clock callbacks.
    """
    source._begin_consent()
    challenge = None
    try:
        _, _, retained = _load_ports()
        pin = source.observe_source()
        challenge = retained._LaunchChallenge(clock())
        prompt(challenge.prompt())
        line = _bounded_line(poll, challenge._expires, clock=clock, sleep=sleep)
        challenge.consume_line(line, clock())
        _need(source.observe_source() is pin and clock() < challenge._expires,
              "HOLD_SOURCE_OR_CONSENT_CHANGED")
        return pin
    except BaseException:
        source._poison()
        if challenge is not None and not challenge._spent:
            try:
                challenge.consume_line("", clock())
            except Exception:
                pass
        raise


def _runtime_ok():
    return (sys.implementation.name == "cpython" and (3, 12) <= sys.version_info[:2] <= (3, 14)
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and threading.active_count() == 1
            and "RSA_DATA" not in os.environ and not _NO_PRODUCT & set(sys.modules)
            and os.environ.get("NAZERA_SESSION_POLICY", "restricted").strip().lower() == "restricted")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--rehearse", action="store_true")
    for option in ("distribution", "manifest", "commit", "tree", "manifest-sha256"):
        parser.add_argument("--" + option, required=True)
    args = parser.parse_args(argv)
    try:
        _need(_runtime_ok(), "HOLD_CLEAN_TRUSTED_VERIFIER_REQUIRED")
        source = _source_owner(args.distribution, args.manifest, args.commit, args.tree, args.manifest_sha256)
        pin = source.observe_source()
        _need(source.observe_source() is pin and _runtime_ok(), "HOLD_SOURCE_OR_RUNTIME_CHANGED")
        print("SOURCE_BYTES MATCH", source._files, "FILES")
        print("EXTERNAL_PIN_AUTHENTICITY NOT_VERIFIED; START_HOLD; NO_PROFILE_OR_LISTENER")
        if args.rehearse:
            # NZ841 issuer hard-disabled; its original _confirm_once uses
            # unbounded readline. Never bypass it, call historical arm, reserve
            # a profile, or import product while native qualification is absent.
            print("HOLD_NATIVE_CONSOLE_AND_RETAINED_OWNER_ISSUER_UNQUALIFIED")
            return 3
        return 0
    except Hold as exc:
        print(str(exc), "START_HOLD")
    except Exception:
        print("HOLD_EXACT_SOURCE_OR_VERIFIER START_HOLD")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
