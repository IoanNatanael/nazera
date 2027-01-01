"""NZ801 explicit isolated Windows fixture observation; never production selection."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import uuid

ROOT = Path(__file__).resolve().parents[2]
FLAG = "--approved-disposable-native-fixture"


class FixtureHold(RuntimeError):
    pass


class _InvocationHold(FixtureHold):
    """Refused before any native fixture attempt."""


class _OneUse:
    """Process-local accidental replay fence, not authority or a Python sandbox."""
    def __init__(self):
        self._lock = threading.Lock()
        self._spent = False

    def claim(self):
        with self._lock:
            if self._spent:
                raise _InvocationHold("HOLD_FIXTURE_INVOCATION_ALREADY_ATTEMPTED")
            self._spent = True


_run_once = _OneUse()


def need(condition):
    if not condition:
        raise FixtureHold("HOLD_FIXTURE_PRECONDITION_OR_OBSERVATION")


def _runtime_ready():
    return (os.name == "nt" and sys.platform == "win32"
            and sys.implementation.name == "cpython"
            and (3, 12) <= sys.version_info[:2] <= (3, 14)
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and "RSA_DATA" not in os.environ
            and os.environ.get("NAZERA_SESSION_POLICY", "restricted").strip().lower() == "restricted"
            and threading.active_count() == 1
            and not {"app", "engine", "storage_paths", "profile_guard", "execution_authority",
                     "project_file_import_rehearsal_fixture"} & sys.modules.keys())


def _snapshot(lease, host):
    """Only existing disposable fixture bytes, no external paths or contents exported."""
    return tuple(hashlib.sha256(path.read_bytes()).digest()
                 for path in (lease.db, host.anchor_path(lease.db)))


def _clean(storage, guard, authority, *, stopped=False):
    with storage.LOCK, guard._LOCK:
        need(storage._session_paths is None and not guard._HANDLES
             and guard._PID == os.getpid()
             and not authority._LIVE and not authority._OPERATOR_OWNERS
             and authority._STOP.is_set() is stopped
             and not authority._STOP_COMPLETE.is_set()
             and authority._STOP_RESULT is None
             and authority.RESTRICTED_SESSION is True
             and authority.restricted_policy.OFFLINE_DEMO is False
             and "project_file_import_rehearsal_fixture" not in sys.modules)


def _deny_effects(event, args):
    if (event.startswith("socket.") or event in
            {"subprocess.Popen", "os.system", "os.startfile", "os.spawn",
             "os.exec", "webbrowser.open", "urllib.Request"}):
        raise PermissionError("fixture-only: external effects prohibited")


def _native_fixture_run():
    # The actual invocation boundary independently refuses import-callers.
    # Trusted Python can circumvent in-process controls; this is solely an
    # accidental invocation fence, not a production authority credential.
    if __name__ != "__main__":
        raise _InvocationHold("HOLD_REQUIRE_STANDALONE_FIXTURE_PROCESS")
    _run_once.claim()
    if not _runtime_ready():
        raise _InvocationHold("HOLD_REQUIRE_FRESH_RESTRICTED_ISOLATED_WINDOWS_PROCESS")
    sys.addaudithook(_deny_effects)
    # The standalone process has no selected profile or app before importing
    # these actual host classes; no production resolver or server is invoked.
    sys.path.insert(0, str(ROOT))
    import storage_paths as storage
    import profile_guard as guard
    import execution_authority as authority
    import project_native_transaction_owner as classic
    import project_session_native_owner_v2 as owner
    import project_session_native_file_identity_v2 as files
    import security_state as host
    from project_scope import RootProof

    selected_leases = []
    @contextmanager
    def _selected_fixture(lease):
        """Test-only selection of the exact lease already made by temporary_fixture.

        Never calls the real session resolver, does not acquire or duplicate ANY
        lock, and neither suppresses nor patches the observer's refusal criteria.
        The isolated process cannot serve a product request or resume a session.
        """
        # This closure is reachable only from the actual standalone invocation
        # and bound to the fixture lease created there, never exported or reused.
        need(all(previous is not lease for previous in selected_leases))
        selected_leases.append(lease)
        need(type(lease) is classic._Lease and not lease.failed
             and lease.metadata_policy is None and lease.integrity is None)
        lease.check()
        paths = lease.paths
        closing = threading.Event()
        epoch = owner.SelectedHostEpoch(paths, os.getpid(), uuid.uuid4().hex,
                                        authority._STOP, closing)
        scope = files.ApprovedFileScope(epoch, paths.profile, paths.workspace, lease.db)
        registry = guard._HANDLES
        keys = {os.path.normcase(str(p)): handle for p, (_, handle) in lease.locks.items()}

        class FixtureLifecycle(files.ReviewedFileIdentityLifecycle):
            def observe_epoch(self):
                with storage.LOCK, guard._LOCK:
                    need(not closing.is_set() and not lease.failed
                         and storage._session_paths is paths and guard._HANDLES is registry
                         and registry == keys and authority._STOP is epoch.stop_latch
                         and not owner._known_nonproduction_owner(authority))
                    return epoch

            def observe_file_scope(self):
                need(self.observe_epoch() is epoch)
                return scope

        with storage.LOCK, guard._LOCK:
            need(storage._session_paths is None and guard._PID == os.getpid()
                 and len(keys) == 2 and registry == keys
                 and not authority._STOP.is_set()
                 and not owner._known_nonproduction_owner(authority)
                 and "project_file_import_rehearsal_fixture" not in sys.modules)
            storage._session_paths = paths  # disposable fixture only, no production session
        try:
            yield FixtureLifecycle()
        finally:
            closing.set()
            with storage.LOCK, guard._LOCK:
                need(storage._session_paths is paths)
                storage._session_paths = None

    class Roots:
        # Metadata-only synthetic root registration, as in existing NZ381 tests.
        def verify(self, key):
            return RootProof("synthetic:"+key, key, "v:"+key, ("volume",), ("v:root",), "VERIFIED")

        def recheck(self, proof):
            return self.verify(proof.canonical_key)

    _clean(storage, guard, authority)
    with classic.temporary_fixture() as lease:
        fixture_root = lease.paths.profile.parent
        store = classic.NativeFixtureStore(lease, Roots(), (Roots().verify("protected"),))
        store.initialize()
        project = store.create_project("Fixture", "fixture").id
        conversation = store.create_conversation(project, "Fixture chat").id
        store.save_draft(project, conversation, 0, "Synthetic note")
        before = _snapshot(lease, host)
        with _selected_fixture(lease) as lifecycle:
            result = files.observe_selected_file_identity(lifecycle, enabled=True)
            if result.status != "HOLD_FILE_IDS_OBSERVED_METADATA_AND_DACL_UNAVAILABLE":
                # Only reviewed fixed observer statuses, never exception or path text.
                raise FixtureHold(result.status if result.status in files._REASONS
                                  else "HOLD_FILE_OBSERVATION_FAILED")
            need(result.status == "HOLD_FILE_IDS_OBSERVED_METADATA_AND_DACL_UNAVAILABLE"
                 and result.windows_file_ids_observed is True
                 and not (result.dacl_measured or result.path_authority_proven
                          or result.sqlite_handle_identity_proven or result.metadata_measured
                          or result.native_start_authorized or result.operational_authority
                          or result.memory_enabled or result.stop_marker_ledger_measured
                          or result.retained_handles))
        view, messages = store.read_conversation(project, conversation)
        need(view.revision == 1 and view.draft == "Synthetic note" and not messages
             and _snapshot(lease, host) == before)
    need(not fixture_root.exists())
    _clean(storage, guard, authority)

    # Separate actual disposable owner; the first generation is spent.
    # This process STOP latch is real, sticky, and NEVER cleared afterwards.
    with classic.temporary_fixture() as lease:
        fixture_root = lease.paths.profile.parent
        before = _snapshot(lease, host)
        with _selected_fixture(lease) as lifecycle:
            observer = owner.NativeOwnerObserver(lifecycle, enabled=True)
            initial = observer.observe()
            if initial.status != "HOLD_NATIVE_MUTEX_OBSERVED_FILE_METADATA_UNAVAILABLE":
                raise FixtureHold(initial.status if initial.status in owner._FIXED_REFUSALS
                                  else "HOLD_MUTEX_OBSERVATION_FAILED")
            need(initial.status == "HOLD_NATIVE_MUTEX_OBSERVED_FILE_METADATA_UNAVAILABLE"
                 and initial.windows_mutex_observed is True
                 and not (initial.operational_authority or initial.native_start_authorized
                          or initial.memory_enabled))
            authority._STOP.set()
            stopped = observer.observe()
            need(stopped.status == "HOLD_STOP_OR_CLOSING" and not stopped.windows_mutex_observed
                 and not stopped.operational_authority
                 and observer.observe().status == "HOLD_NATIVE_OWNER_POISONED")
        need(_snapshot(lease, host) == before)
    need(not fixture_root.exists())
    _clean(storage, guard, authority, stopped=True)
    return {"fixture": "ACTUAL_DISPOSABLE_WINDOWS_OBSERVATION_MATCH",
            "checks": ["FILE_IDS_OBSERVED_HOLD", "METADATA_BYTES_AND_READBACK_UNCHANGED",
                       "MUTEX_OBSERVED_HOLD", "STOP_LATCH_REFUSAL_AND_POISON",
                       "FIXTURE_CLEANUP_CONFIRMED"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(FLAG, action="store_true")
    args = parser.parse_args(argv)
    report = {"fixture": "OFF", "startup": "NOT_STARTED", "listener": "NOT_CREATED",
              "operational_authority": False, "native_start_authorized": False,
              "rc3": "HOLD", "production_owner": "NOT_QUALIFIED",
              "windows_native": "NOT_RUN"}
    rc = 3
    if args.approved_disposable_native_fixture:
        try:
            report.update(_native_fixture_run(), windows_native="DISPOSABLE_ONLY")
            rc = 0
        except _InvocationHold as exc:
            report["fixture"] = str(exc)
        except FixtureHold as exc:
            # Only fixed harness/observer vocabulary, never raw native errors.
            report.update(fixture=str(exc), windows_native="DISPOSABLE_FIXTURE_ATTEMPTED")
        except Exception:
            report.update(fixture="HOLD_FIXTURE_PRECONDITION_OR_OBSERVATION",
                          windows_native="DISPOSABLE_FIXTURE_ATTEMPTED")
    print(json.dumps(report, sort_keys=True))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
