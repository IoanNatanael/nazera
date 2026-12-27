"""NZ377: metadata-only coexistence adapter, isolated fixture research.

Exact NZ369 Store (project_scope.py blob 0fe86aebfed13249337caf56d4385e40f1ca17f4)
is reused, not copied. The ONLY admitted legacy catalog is the existing
classic + autonomous + experience journal unanchored fixture variant from
engine.py 2935b59e9419cbb7ef04663cbd31d7c158150dd9,
autonomous_engine.py 29d3f609cb3972ff9fdf4749f511a82b4eab53b3 and
experience_journal.py 43cc47b7922d65d7b5b3582b5ed3440cce0f7055.
Exact SQL and implicit indexes below. No legacy association/read API.

This is not a production connection adapter. Actual security_state.HostConnection
is a subclass with anchor validation at BEGIN IMMEDIATE and anchor publication
at commit(), whereas NZ369 Store requires an exact sqlite3.Connection and
uses SQL COMMIT. Do NOT pass a HostConnection, strip its type, open a raw
connection to the active DB or emulate an anchor. ALL execution-ledger,
CLE, revision, partial, unknown and anchored-store variants are HOLD.
No storage_paths.session_paths() (which can migrate), no live profile.
Future host transaction integration requires separate authorization/review.

The trusted fixture owner selects an already created isolated fixture and holds
both profile/workspace locks for the complete operation, as in storage_paths.py
2a74a54b2cd6e0c559ae2f75166f3c374b893f3f and profile_guard.py
4d9a34580383ef264a0a79c5c3efda6d6474be8b. It must independently re-observe
actual identity, lock ownership, no anchor/ambiguous sidecar, and connection
binding, not assert a caller boolean. No built-in permissive verifier.
The tests supply the only concrete fixture owner using the unchanged POSIX
profile_guard. This module does not open files, lock or create a profile,
provision a database, inspect native paths, or qualify Windows ownership.
A trusted cooperating test owner is required, not a protection against hostile
same-process code, path races, malicious SQLite or rollback of a physical DB.
"""
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass
import os
import re
import sqlite3

from project_scope import Store, ScopeError, SCHEMA_MAP, require

# sqlite_schema's stored spellings omit "IF NOT EXISTS". Independent tests
# create these using the actual legacy CREATE statements.
LEGACY_TABLES = {
    "missions": "CREATE TABLE missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)",
    "agent_missions": "CREATE TABLE agent_missions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)",
    "agent_events": "CREATE TABLE agent_events (seq INTEGER PRIMARY KEY AUTOINCREMENT, mission TEXT NOT NULL REFERENCES agent_missions(id), created REAL NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL)",
    "agent_journal_meta": "CREATE TABLE agent_journal_meta (singleton INTEGER PRIMARY KEY CHECK(singleton=1), source_id TEXT NOT NULL, schema_version TEXT NOT NULL)",
    "sqlite_sequence": "CREATE TABLE sqlite_sequence(name,seq)",
}
LEGACY_CATALOG = frozenset(
    ("table",name,name,sql) for name,sql in LEGACY_TABLES.items()
) | frozenset((
    ("index","sqlite_autoindex_missions_1","missions",None),
    ("index","sqlite_autoindex_agent_missions_1","agent_missions",None),
    ("index","agent_events_mission","agent_events",
     "CREATE INDEX agent_events_mission ON agent_events(mission,seq)"),
))
# Exact NZ369 implicit indexes, derived from unchanged schema constraints.
# No permissive filter by table or prefix (extra indexes/triggers refused).
PROJECT_CATALOG = frozenset(
    ("table",name,name,sql) for name,sql in SCHEMA_MAP.items()
) | frozenset(
    ("index",f"sqlite_autoindex_{table}_{n}",table,None)
    for table,count in (("projects",3),("conversations",3),("conversation_messages",1))
    for n in range(1,count+1)
)
COMBINED_CATALOG = LEGACY_CATALOG | PROJECT_CATALOG


@dataclass(frozen=True)
class FixtureBinding:
    """Independent fixture owner pin; paths only refer to disposable storage.

    The owner must bind the *opened connection* to the fixture it provisioned;
    path strings alone are not a physical SQLite file-handle attestation.
    POSIX (dev,ino,uid) checks in the fixture owner are not NTFS equivalence.
    """
    generation: str
    owner_pid: int
    connection_id: int
    profile_path: str
    workspace_path: str
    database_path: str
    profile_identity: tuple[int,int,int]
    workspace_identity: tuple[int,int,int]
    database_identity: tuple[int,int,int]
    profile_lock_identity: tuple[int,int,int]
    workspace_lock_identity: tuple[int,int,int]


class FixtureOwner(ABC):
    """Trusted bootstrap/test-side capability, not a browser/request object.

    A binding is returned only after fresh independent verification of the
    exact registered connection/profile/workspace/database objects, current
    process ownership and both actual held locks, private fixture namespace,
    and absent security anchor. No automatic acquisition, repair or rebind.
    A later exception/changed binding aborts and rolls back before commit.
    Keep the cooperating profile lock until the entire transaction exits.
    A trusted caller may create another connection under the same lease.
    No production implementation is supplied.
    """
    @abstractmethod
    def observe(self,connection) -> FixtureBinding: ...


def _path(value):
    return (type(value) is str and 0<len(value)<=4096 and "\x00" not in value
            and os.path.isabs(value) and os.path.normpath(value)==value)


def _identity(value):
    return (type(value) is tuple and len(value)==3 and
            all(type(x) is int and 0<=x<2**64 for x in value) and value[1]>0)


def _binding_shape(b,connection):
    require(type(b) is FixtureBinding,"HOLD_DENIED")
    require(type(b.generation) is str and re.fullmatch(r"[a-f0-9]{32}",b.generation)
            and b.generation!="0"*32 and type(b.owner_pid) is int
            and b.owner_pid==os.getpid() and type(b.connection_id) is int
            and b.connection_id==id(connection),"HOLD_DENIED")
    require(os.name=="posix" and all(_path(x) for x in
            (b.profile_path,b.workspace_path,b.database_path)),"HOLD_UNSUPPORTED")
    require(b.workspace_path in (b.profile_path,os.path.join(b.profile_path,"workspace"))
            and b.database_path==os.path.join(b.workspace_path,"studio.sqlite"),"HOLD_CHANGED")
    require(all(_identity(x) for x in
            (b.profile_identity,b.workspace_identity,b.database_identity,
             b.profile_lock_identity,b.workspace_lock_identity)),"HOLD_DENIED")
    if b.profile_path==b.workspace_path:
        require(b.profile_identity==b.workspace_identity and
                b.profile_lock_identity==b.workspace_lock_identity,"HOLD_CHANGED")
    else:
        require(b.profile_identity!=b.workspace_identity and
                b.profile_lock_identity!=b.workspace_lock_identity,"HOLD_CHANGED")


class FixtureAdapter(Store):
    """NZ369 Store over one explicitly bound existing studio.sqlite fixture.

    Inherit accepted public operations, validation, quotas, composite scope,
    CAS, explicit BEGIN/ROLLBACK/COMMIT and immutable projections. Only extend
    schema admission to an exact catalog union and require lease at entry,
    after transaction acquisition, and immediately before commit. No
    lifecycle ownership of connection or locks, no retries or schema drop.
    """

    def __init__(self,connection,owner=None,expected=None,verifier=None,exclusions=None):
        super().__init__(connection,verifier,exclusions)
        self._fixture_owner=owner
        self._expected=expected

    def _lease(self):
        c=self._conn
        # Reject actual HostConnection subclasses; never call SQLite base
        # methods on a HostConnection to bypass its execution authority.
        require(type(c) is sqlite3.Connection,"HOLD_UNSUPPORTED")
        require(isinstance(self._fixture_owner,FixtureOwner),"HOLD_DENIED")
        _binding_shape(self._expected,c)
        try:
            observed=self._fixture_owner.observe(c)
        except Exception:
            raise ScopeError("HOLD_DENIED") from None
        _binding_shape(observed,c)
        require(observed==self._expected,"HOLD_CHANGED")
        # No path-based DB opening; confirm existing connection's path.
        rows=c.execute("PRAGMA database_list").fetchall()
        require(len(rows) in (1,2) and rows[0][1:]==
                ("main",observed.database_path) and
                (len(rows)==1 or rows[1][1]=="temp"),"HOLD_CHANGED")
        require(c.execute("PRAGMA journal_mode").fetchone()==("delete",),"HOLD_UNSUPPORTED")

    def _connection(self,init=False):
        self._lease()
        # The accepted exact connection, FK and temp/attached checks remain.
        super()._connection(init)

    def _schema(self,empty_ok=False):
        self._lease()  # inside the accepted consistent transaction
        c=self._conn
        rows=c.execute("SELECT type,name,tbl_name,sql FROM main.sqlite_schema ORDER BY name").fetchmany(32)
        catalog=frozenset(rows)
        require(len(catalog)==len(rows),"HOLD_UNSUPPORTED")
        if catalog==LEGACY_CATALOG:
            # Only explicit inherited initialize() may install the accepted
            # metadata tables, using its same transaction and exact SCHEMA.
            require(empty_ok,"HOLD_UNSUPPORTED")
            return False
        require(catalog==COMBINED_CATALOG,"HOLD_UNSUPPORTED")
        require(c.execute("SELECT version FROM project_scope_version").fetchmany(2)==[(1,)],"HOLD_UNSUPPORTED")
        return True

    @contextmanager
    def _transaction(self,write=False,init=False):
        # No duplicate transaction implementation, no manual bypass of the
        # accepted Store._transaction. A lease loss after a mutation throws
        # inside it before SQL COMMIT; accepted rollback reverts only this
        # transaction. SQLite busy/uncertain errors remain STORE_ERROR.
        with super()._transaction(write=write,init=init) as present:
            yield present
            # Verify full catalog and independent ownership again; no
            # unanchored fallback if an incompatible schema appears.
            self._schema()
