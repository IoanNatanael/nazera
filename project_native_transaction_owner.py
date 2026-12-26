"""NZ381. Disposable Windows fixture only, no session selection or application wiring.

One exact classic missions + execution ledger variant. Only fixture setup
creates a host. Store.initialize explicitly adds metadata. Cooperative trusted
callers, one Store per operation/thread. No protection from hostile local code.
"""
from contextlib import closing, contextmanager
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import stat
import tempfile
import threading

import profile_guard
import security_control
import security_state as host
from project_scope import Store, ScopeError, require
from project_scope_adapter import LEGACY_TABLES, PROJECT_CATALOG
from storage_paths import StoragePaths


def _classic_catalog():
    rows = {("table", "missions", "missions", LEGACY_TABLES["missions"])}
    for table in ("missions", "grants", "executions"):
        rows.add(("index", f"sqlite_autoindex_{table}_1", table, None))
    for stmt in security_control._SCHEMA.split(";"):
        sql = stmt.strip()
        if sql:
            _, kind, name, *_ = sql.split()
            rows.add((kind.lower(), name, name if kind == "TABLE" else "executions", sql))
    return frozenset(rows)


_CLASSIC = _classic_catalog()
_FULL = _CLASSIC | PROJECT_CATALOG


def _identity(path, directory=False):
    s = path.lstat()
    require(not s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
            and (stat.S_ISDIR(s.st_mode) if directory else
                 stat.S_ISREG(s.st_mode) and s.st_nlink == 1)
            and s.st_ino and path.resolve(strict=True) == path, "HOLD_CHANGED")
    return s.st_dev, s.st_ino


def _close(handle):
    close = ctypes.WinDLL("kernel32").CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    require(close(handle), "HOLD_DENIED")


def _check_mutex(key, handle):
    # Reopen the existing object by profile_guard's canonical name. Never
    # create/reacquire a missing lock. Compare the actual kernel objects.
    name = "Global\\NAZERA-profile-" + hashlib.sha256(key.encode("utf-8")).hexdigest()
    lookup = ctypes.WinDLL("kernel32").OpenMutexW
    lookup.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    lookup.restype = wintypes.HANDLE
    compare = ctypes.WinDLL("kernelbase").CompareObjectHandles
    compare.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    other = lookup(0x00100000, False, name)  # SYNCHRONIZE
    require(other, "HOLD_DENIED")
    try:
        require(other != handle and compare(handle, other), "HOLD_DENIED")
    finally:
        _close(other)


class _Lease:
    def __init__(self, paths):
        self.paths = paths
        self.db = paths.workspace / "studio.sqlite"
        self.pid = os.getpid()
        self.locks = {}
        self.failed = False
        self.integrity = None  # Explicit NZ381 legacy fixture; never auto-adopt.

    def check(self):
        with profile_guard._LOCK:
            require(not self.failed and (self.integrity is None or not self.integrity._failed) and self.pid == os.getpid() == profile_guard._PID
                    and len(self.locks) == 2, "HOLD_DENIED")
            for path, (identity, handle) in self.locks.items():
                key = os.path.normcase(str(path))
                require(profile_guard._HANDLES.get(key) == handle, "HOLD_DENIED")
                _check_mutex(key, handle)
                require(_identity(path, True) == identity, "HOLD_CHANGED")
            require(self.db == self.paths.workspace / "studio.sqlite"
                    and _identity(self.db) == self.db_id, "HOLD_CHANGED")
            _identity(host.anchor_path(self.db))


    def integrity_identity(self):
        # Re-observe the actual existing fixture, including both held objects.
        # This is NOT a native antirollback or protected-principal claim.
        self.check()
        profile,workspace=self.paths.profile,self.paths.workspace
        return host.FixtureIdentity(str(profile),str(workspace),str(self.db),
                                    self.locks[profile][0],self.locks[workspace][0],
                                    self.db_id,tuple((str(p),*self.locks[p]) for p in (profile,workspace)))

    def enable_integrity(self, approval, authority):
        """One explicit, independently approved empty fixture transition.

        The trusted owner obtains approval outside this module; there is no
        native verifier or registry provided here. Legacy NZ381 fixtures stay
        explicitly legacy unless this entry point is called. No populated
        metadata adoption, no live paths, and no retry on failed enable.
        """
        require(self.integrity is None and type(approval) is host.EnableApproval,
                "HOLD_DENIED")
        self.check()
        self.integrity=host.FixturePin(approval.identity,1,self.integrity_identity)
        try:
            enable_fixture(self.integrity,approval,authority)
            self.check()
        except BaseException:
            self.integrity.poison()
            self.failed=True
            raise ScopeError("STORE_ERROR") from None


def enable_fixture(pin, approval, authority):
    """Shared fixture transition, including independently observed synthetic
    POSIX fixtures. Does not provision a path or emulate Windows locks."""
    require(type(pin) is host.FixturePin and pin.mode==1,"HOLD_DENIED")
    path=Path(pin.identity.database)
    try:
        with closing(host.connect(path,must_exist=True,timeout=0.1,
                                  fixture=pin,component="enable")) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:
                host.enable_project_metadata(db,approval,authority)
                pin.check(path)
                db.commit()
                pin.check(path)
            except BaseException:
                db.rollback()
                raise
    except BaseException:
        pin.poison()
        raise ScopeError("STORE_ERROR") from None


@contextmanager
def temporary_fixture():
    """Only provisioning entry. No path, session or caller connection input."""
    require(os.name == "nt", "HOLD_UNSUPPORTED")
    with tempfile.TemporaryDirectory(prefix="nz381-") as root:
        profile = Path(root).resolve() / "profile"
        workspace = profile / "workspace"
        lease = _Lease(StoragePaths(profile, workspace))
        try:
            for path in (profile, workspace):
                path.mkdir()
                key = os.path.normcase(str(path))
                with profile_guard._LOCK:
                    require(key not in profile_guard._HANDLES, "HOLD_DENIED")
                    profile_guard.acquire(path)
                    lease.locks[path] = (_identity(path, True), profile_guard._HANDLES[key])
            with closing(host.connect(lease.db)) as db, db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                db.execute(LEGACY_TABLES["missions"])
                security_control.SecurityControl.in_transaction(db, install=True)
            lease.db_id = _identity(lease.db)
            lease.check()
            yield lease
        finally:
            lease.failed = True
            with profile_guard._LOCK:
                for path, (_, handle) in lease.locks.items():
                    key = os.path.normcase(str(path))
                    if profile_guard._HANDLES.get(key) == handle:
                        del profile_guard._HANDLES[key]
                        _close(handle)


class _FixtureStore(Store):
    """Shared exact HostConnection transaction owner for fixtures only."""
    def __init__(self, lease, verifier=None, exclusions=None):
        super().__init__(None, verifier, exclusions)
        self._lease = lease
        self._busy = threading.Lock()

    def _schema(self, empty_ok=False):
        self._lease.check()
        db = self._conn
        require(type(db) is host.HostConnection and db.host_path == self._lease.db
                and db.in_transaction and db._checked and db._before is not None
                and db.row_factory is None and db.text_factory is str, "HOLD_DENIED")
        dbs = db.execute("PRAGMA database_list").fetchall()
        require(len(dbs) in (1, 2) and dbs[0][1] == "main"
                and Path(dbs[0][2]) == db.host_path
                and (len(dbs) == 1 or dbs[1][1] == "temp")
                and not db.execute("SELECT 1 FROM temp.sqlite_schema LIMIT 1").fetchone()
                and db.execute("PRAGMA journal_mode").fetchone() == ("delete",)
                and db.execute("PRAGMA encoding").fetchone() == ("UTF-8",),
                "HOLD_UNSUPPORTED")
        rows = db.execute("SELECT type,name,tbl_name,sql FROM main.sqlite_schema").fetchmany(len(_FULL)+1)
        catalog = frozenset(rows)
        require(len(rows) == len(catalog) and
                (catalog == _FULL or (empty_ok and catalog == _CLASSIC)), "HOLD_UNSUPPORTED")
        security_control.SecurityControl.in_transaction(db)
        require(db.execute("PRAGMA foreign_key_check").fetchone() is None, "HOLD_UNSUPPORTED")
        if catalog == _CLASSIC:
            return False
        require(db.execute("SELECT version FROM project_scope_version").fetchmany(2)
                == [(1,)], "HOLD_UNSUPPORTED")
        return True

    @contextmanager
    def _transaction(self, write=False, init=False):
        require(self._busy.acquire(False), "HOLD_DENIED")
        lease = self._lease
        try:
            lease.check()
            if not write:
                # The host opens mode=ro and begins before yielding. FK enforcement
                # cannot be enabled mid-read. Check integrity in that snapshot.
                with host.read_transaction(lease.db,fixture=lease.integrity) as db:
                    require(type(db) is host.HostConnection, "HOLD_DENIED")
                    self._conn = db
                    require(db.execute("PRAGMA query_only").fetchone() == (1,), "HOLD_DENIED")
                    yield self._schema()
                    self._schema()
                lease.check()
                return
            kwargs=({"fixture":lease.integrity,"component":"metadata"}
                    if lease.integrity is not None else {})
            with closing(host.connect(lease.db, must_exist=True, timeout=0.1, **kwargs)) as db:
                require(type(db) is host.HostConnection, "HOLD_DENIED")
                self._conn = db
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                try:
                    require(db.execute("PRAGMA foreign_keys").fetchone() == (1,), "HOLD_DENIED")
                    yield self._schema(empty_ok=init)
                    self._schema()
                    # Metadata has no authority to alter the protected ledger.
                    if lease.integrity is None:
                        require(host.validate(db, lease.db) == db._before, "HOLD_CHANGED")
                    else:
                        require(type(db._before) is host.SnapshotPair
                                and host.ledger_v1(db)==db._before.ledger_sha256,
                                "HOLD_CHANGED")
                    lease.check()
                    try:
                        db.commit()
                        lease.check()
                    except BaseException:
                        lease.failed = True
                        raise
                except BaseException:
                    try:
                        db.rollback()
                    except BaseException:
                        lease.failed = True
                        raise
                    raise
        except ScopeError:
            raise
        except Exception:
            raise ScopeError("STORE_ERROR") from None
        finally:
            self._conn = None
            self._busy.release()


class NativeFixtureStore(_FixtureStore):
    """Original Windows fixture owner. Native repro remains separate."""
    def __init__(self, lease, verifier=None, exclusions=None):
        require(type(lease) is _Lease, "HOLD_DENIED")
        super().__init__(lease,verifier,exclusions)


class _ProtectedLease:
    def __init__(self,pin):
        self.integrity=pin
        self.db=Path(pin.identity.database)

    def check(self):
        require(self.integrity.mode==2 and not self.integrity._failed,"HOLD_DENIED")
        self.integrity.check(self.db)

    @property
    def failed(self):
        return self.integrity._failed

    @failed.setter
    def failed(self,value):
        if value:self.integrity.poison()


class ProtectedFixtureStore(_FixtureStore):
    """Same transaction path under an independently pinned test fixture.

    No native root/lock implementation, no profile provisioning, no runtime
    session selection. Test owners must supply their actual observations.
    """
    def __init__(self,pin,verifier=None,exclusions=None):
        require(type(pin) is host.FixturePin and pin.mode==2,"HOLD_DENIED")
        super().__init__(_ProtectedLease(pin),verifier,exclusions)
