"""NZ367 Slice A: isolated fixture metadata, no product/profile/native IO.

Caller owns a dedicated SQLite connection per thread. Explicit initialize()
only, no migration, opening, closing, or configuring live studio.sqlite.
RootVerifier is a trusted host port, not a browser or model API; no native
implementation exists. Recheck receives an ANCHOR_ONLY RootProof with empty
ancestor tuples from the three immutable persisted fields. It must return
a fresh independently verified complete ancestry, or a failure status.
No historical ancestor inventory is persisted or invented.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import re
import sqlite3
import unicodedata
import uuid
from typing import Protocol

MAX_PROJECTS = 32
MAX_CONVERSATIONS = 64
MAX_MESSAGES = 256
MAX_TEXT = 16384
MAX_PROJECT_TEXT = 4 * 1024 * 1024
MAX_REVISION = 2**63 - 1
ROOT_FAILURES = frozenset(("MISSING", "DENIED", "CHANGED", "UNSUPPORTED"))
ERRORS = frozenset(("INVALID", "NOT_FOUND", "CONFLICT", "LIMIT",
                    "HOLD_MISSING", "HOLD_DENIED", "HOLD_CHANGED",
                    "HOLD_UNSUPPORTED", "STORE_ERROR"))

SCHEMA = (
    "CREATE TABLE project_scope_version(version INTEGER PRIMARY KEY CHECK(version=1))",
    "CREATE TABLE projects(id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, root_path TEXT NOT NULL, root_key TEXT NOT NULL UNIQUE, root_identity TEXT NOT NULL UNIQUE)",
    "CREATE TABLE conversations(id TEXT PRIMARY KEY NOT NULL, project_id TEXT NOT NULL REFERENCES projects(id), name TEXT NOT NULL, name_key TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>=0), draft TEXT NOT NULL, UNIQUE(project_id,name_key), UNIQUE(project_id,id))",
    "CREATE TABLE conversation_messages(project_id TEXT NOT NULL, conversation_id TEXT NOT NULL, seq INTEGER NOT NULL CHECK(seq>=1), text TEXT NOT NULL, PRIMARY KEY(project_id,conversation_id,seq), FOREIGN KEY(project_id,conversation_id) REFERENCES conversations(project_id,id))",
)
SCHEMA_MAP = {s.split("(",1)[0].split()[-1]: s for s in SCHEMA}


class ScopeError(ValueError):
    """Fixed sanitized code, never embeds supplied input or SQLite details."""
    def __init__(self, code):
        self.code = code if type(code) is str and code in ERRORS else "STORE_ERROR"
        super().__init__(self.code)


def require(ok, code):
    if not ok:
        raise ScopeError(code)


@dataclass(frozen=True)
class RootProof:
    canonical_path: str
    canonical_key: str
    object_identity: str
    ancestor_keys: tuple[str, ...]
    ancestor_identities: tuple[str, ...]
    status: str


class RootVerifier(Protocol):
    def verify(self, operator_selection) -> RootProof: ...
    def recheck(self, proof: RootProof) -> RootProof | str: ...


@dataclass(frozen=True)
class ProjectView:
    id: str
    name: str
    root_status: str


@dataclass(frozen=True)
class ConversationView:
    id: str
    project_id: str
    name: str
    revision: int
    draft: str


@dataclass(frozen=True)
class ConversationSummary:
    id: str
    project_id: str
    name: str
    revision: int


@dataclass(frozen=True)
class Message:
    seq: int
    text: str


def _id(value):
    require(type(value) is str and re.fullmatch(r"[a-f0-9]{32}", value) is not None, "INVALID")
    return value


def _new_id():
    return _id(uuid.uuid4().hex)


def _bytes(value, cap, code="INVALID"):
    require(type(value) is str and len(value)<=cap, code)
    try:
        n=len(value.encode("utf-8","strict"))
    except UnicodeError:
        raise ScopeError(code) from None
    require(n<=cap and "\x00" not in value, code)
    return n


def _control(value):
    return any(unicodedata.category(c) in ("Cc","Cf","Cs") for c in value)


def _name(value):
    _bytes(value,1280)
    require(not _control(value),"INVALID")
    value=unicodedata.normalize("NFC",value.strip())
    require(1<=len(value)<=80,"INVALID")
    _bytes(value,320)
    return value,unicodedata.normalize("NFC",value.casefold())


def _text(value, nonblank=False):
    n=_bytes(value,MAX_TEXT)
    require(not nonblank or bool(value.strip()),"INVALID")
    return n


def _revision(value):
    require(type(value) is int and 0<=value<=MAX_REVISION,"INVALID")
    return value


def _root_string(value,cap):
    _bytes(value,cap,"HOLD_UNSUPPORTED")
    require(bool(value) and not _control(value),"HOLD_UNSUPPORTED")


def _anchor(proof):
    return RootProof(proof.canonical_path,proof.canonical_key,proof.object_identity,
                     (),(),"ANCHOR_ONLY")


def _proof(value):
    if type(value) is str and value in ROOT_FAILURES:
        raise ScopeError("HOLD_"+value)
    require(type(value) is RootProof,"HOLD_DENIED")
    if type(value.status) is str and value.status in ROOT_FAILURES:
        raise ScopeError("HOLD_"+value.status)
    require(type(value.status) is str and value.status=="VERIFIED","HOLD_UNSUPPORTED")
    _root_string(value.canonical_path,4096)
    _root_string(value.canonical_key,4096)
    _root_string(value.object_identity,256)
    require(type(value.ancestor_keys) is tuple and type(value.ancestor_identities) is tuple
            and 1<=len(value.ancestor_keys)==len(value.ancestor_identities)<=128,"HOLD_UNSUPPORTED")
    for x in value.ancestor_keys:
        _root_string(x,4096)
    for x in value.ancestor_identities:
        _root_string(x,256)
    require(len(set(value.ancestor_keys))==len(value.ancestor_keys)
            and len(set(value.ancestor_identities))==len(value.ancestor_identities)
            and value.canonical_key not in value.ancestor_keys
            and value.object_identity not in value.ancestor_identities,"HOLD_UNSUPPORTED")
    return value


def _overlap(a,b):
    # Compare root to root and each root to the other's ancestors. Shared
    # ancestors alone (e.g. same drive) are not overlap. No path parsing,
    # prefix or case normalization on allegedly authoritative host values.
    return (a.canonical_key==b.canonical_key or a.object_identity==b.object_identity
            or a.canonical_key in b.ancestor_keys or b.canonical_key in a.ancestor_keys
            or a.object_identity in b.ancestor_identities or b.object_identity in a.ancestor_identities)


class Store:
    def __init__(self, conn, verifier=None, exclusions=None):
        self._conn=conn
        self._verifier=verifier
        self._exclusions=exclusions

    def _connection(self, init=False):
        c=self._conn
        require(type(c) is sqlite3.Connection and c.row_factory is None
                and c.text_factory is str,"STORE_ERROR")
        require(not c.in_transaction,"STORE_ERROR")
        # SQLite may create an empty temp namespace internally (e.g.
        # quick_check). Refuse attached databases or any temp shadow object,
        # not an empty internal namespace.
        dbs=[r[1] for r in c.execute("PRAGMA database_list")]
        require(dbs in (["main"],["main","temp"]),"HOLD_UNSUPPORTED")
        require(c.execute("SELECT 1 FROM temp.sqlite_schema LIMIT 1").fetchone() is None,"HOLD_UNSUPPORTED")
        require(c.execute("PRAGMA encoding").fetchone()==("UTF-8",),"HOLD_UNSUPPORTED")
        if init:
            c.execute("PRAGMA foreign_keys=ON")
        require(c.execute("PRAGMA foreign_keys").fetchone()==(1,),"HOLD_UNSUPPORTED")

    def _schema(self, empty_ok=False):
        c=self._conn
        # Exact CREATE statements pin constraints, indices implied by them,
        # and absence of external triggers/views/tables/explicit indexes.
        # Also refuse unexpected internal objects except the exact implicit
        # autoindexes generated by those constraints.
        rows=c.execute("SELECT type,name,tbl_name,sql FROM main.sqlite_schema ORDER BY name").fetchmany(32)
        if not rows and empty_ok:
            return False
        tables={name:sql for kind,name,table,sql in rows if kind=="table" and name==table}
        implicit={
            ("index","sqlite_autoindex_projects_1","projects",None),
            ("index","sqlite_autoindex_projects_2","projects",None),
            ("index","sqlite_autoindex_projects_3","projects",None),
            ("index","sqlite_autoindex_conversations_1","conversations",None),
            ("index","sqlite_autoindex_conversations_2","conversations",None),
            ("index","sqlite_autoindex_conversations_3","conversations",None),
            ("index","sqlite_autoindex_conversation_messages_1","conversation_messages",None),
        }
        require(tables==SCHEMA_MAP and len(rows)==len(SCHEMA_MAP)+len(implicit)
                and {r for r in rows if r[0]!="table"}==implicit,"HOLD_UNSUPPORTED")
        require(c.execute("SELECT version FROM project_scope_version").fetchmany(2)==[(1,)],"HOLD_UNSUPPORTED")
        return True

    @contextmanager
    def _transaction(self, write=False, init=False):
        c=self._conn
        began=False
        try:
            self._connection(init)
            c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            began=True
            present=self._schema(empty_ok=init)
            yield present
            c.execute("COMMIT")
            began=False
        except BaseException as exc:
            if began and c.in_transaction:
                try:
                    c.execute("ROLLBACK")
                except sqlite3.Error:
                    raise ScopeError("STORE_ERROR") from None
            if type(exc) is ScopeError:
                raise ScopeError(exc.code) from None
            if isinstance(exc,(KeyboardInterrupt,SystemExit)):
                raise
            code=getattr(exc,"sqlite_errorcode",0)
            if isinstance(code,int) and code&255 in (sqlite3.SQLITE_CORRUPT,sqlite3.SQLITE_NOTADB,sqlite3.SQLITE_SCHEMA):
                raise ScopeError("HOLD_UNSUPPORTED") from None
            raise ScopeError("STORE_ERROR") from None

    def initialize(self):
        """Explicit init only on caller's empty dedicated fixture or exact v1."""
        with self._transaction(write=True,init=True) as present:
            c=self._conn
            if not present:
                for sql in SCHEMA:
                    c.execute(sql)
                c.execute("INSERT INTO project_scope_version VALUES (1)")
                self._schema()
            require(c.execute("PRAGMA quick_check(1)").fetchone()==("ok",)
                    and c.execute("PRAGMA foreign_key_check").fetchone() is None,"HOLD_UNSUPPORTED")

    def _recheck(self,anchor):
        require(self._verifier is not None,"HOLD_DENIED")
        try:
            result=self._verifier.recheck(anchor)
        except Exception:
            raise ScopeError("HOLD_DENIED") from None
        current=_proof(result)
        require(_anchor(current)==anchor,"HOLD_CHANGED")
        return current

    def _excluded(self):
        require(type(self._exclusions) is tuple and 1<=len(self._exclusions)<=128,"HOLD_DENIED")
        out=[]
        for e in self._exclusions:
            # Host-owned exclusion inventory must also be freshly verified.
            approved=_proof(e)
            out.append(self._recheck(_anchor(approved)))
        return tuple(out)

    @staticmethod
    def _stored_project(row):
        try:
            _id(row[0])
            require(_name(row[1])[0]==row[1],"HOLD_UNSUPPORTED")
            _root_string(row[2],4096)
            _root_string(row[3],4096)
            _root_string(row[4],256)
        except ScopeError:
            raise ScopeError("HOLD_UNSUPPORTED") from None
        return row

    @staticmethod
    def _stored_summary(row):
        try:
            _id(row[0]);_id(row[1]);_revision(row[3])
            name,key=_name(row[2])
            require((name,key)==(row[2],row[4]),"HOLD_UNSUPPORTED")
        except ScopeError:
            raise ScopeError("HOLD_UNSUPPORTED") from None
        return ConversationSummary(*row[:4])

    def _project_rows(self):
        rows=self._conn.execute("SELECT id,name,root_path,root_key,root_identity FROM projects ORDER BY id").fetchmany(MAX_PROJECTS+1)
        require(len(rows)<=MAX_PROJECTS,"HOLD_UNSUPPORTED")
        return tuple(self._stored_project(row) for row in rows)

    def _root_rows(self):
        # Peer verification requires root anchors, not peer display names.
        rows=self._conn.execute("SELECT id,NULL,root_path,root_key,root_identity FROM projects ORDER BY id").fetchmany(MAX_PROJECTS+1)
        require(len(rows)<=MAX_PROJECTS,"HOLD_UNSUPPORTED")
        for p,_,path,key,oid in rows:
            try:
                _id(p)
                _root_string(path,4096);_root_string(key,4096);_root_string(oid,256)
            except ScopeError:
                raise ScopeError("HOLD_UNSUPPORTED") from None
        return rows

    def _project_row(self,p):
        row=self._conn.execute("SELECT id,name,root_path,root_key,root_identity FROM projects WHERE id=?",(p,)).fetchone()
        require(row is not None,"NOT_FOUND")
        return self._stored_project(row)

    def _fresh_roots(self,rows):
        # No cached/historical ancestry accepted: all registered roots
        # independently verified on the same serialized DB snapshot.
        verified=[]
        for _,_,path,key,oid in rows:
            anchor=RootProof(path,key,oid,(),(),"ANCHOR_ONLY")
            fresh=self._recheck(anchor)
            require(not any(_overlap(fresh,x) for x in verified),"HOLD_CHANGED")
            verified.append(fresh)
        exclusions=self._excluded()
        require(not any(_overlap(a,b) for a in verified for b in exclusions),"HOLD_DENIED")
        return tuple(verified),exclusions

    def _status(self,row,rows):
        # Prefer the exact selected root's failure before checking peers.
        try:
            self._fresh_roots((row,)+tuple(x for x in rows if x[0]!=row[0]))
            return "VERIFIED"
        except ScopeError as e:
            if e.code.startswith("HOLD_"):
                return e.code
            raise

    def _scope(self,p):
        row=self._project_row(p)
        status=self._status(row,self._root_rows())
        require(status=="VERIFIED",status)
        return row

    def create_project(self,name,operator_selection):
        name,_=_name(name)
        with self._transaction(write=True):
            rows=self._root_rows()
            require(len(rows)<MAX_PROJECTS,"LIMIT")
            require(self._verifier is not None and type(self._exclusions) is tuple
                    and 1<=len(self._exclusions)<=128,"HOLD_DENIED")
            try:
                result=self._verifier.verify(operator_selection)
            except Exception:
                raise ScopeError("HOLD_DENIED") from None
            fresh=self._recheck(_anchor(_proof(result)))
            roots,exclusions=self._fresh_roots(rows)
            require(not any(_overlap(fresh,x) for x in exclusions),"HOLD_DENIED")
            require(not any(_overlap(fresh,x) for x in roots),"CONFLICT")
            p=_new_id()
            self._conn.execute("INSERT INTO projects VALUES (?,?,?,?,?)",
                (p,name,fresh.canonical_path,fresh.canonical_key,fresh.object_identity))
            return ProjectView(p,name,"VERIFIED")

    def list_projects(self):
        with self._transaction():
            rows=self._project_rows()
            return tuple(ProjectView(row[0],row[1],self._status(row,rows)) for row in rows)

    def open_project(self,project_id):
        p=_id(project_id)
        with self._transaction():
            row=self._project_row(p)
            return ProjectView(p,row[1],self._status(row,self._root_rows()))

    def create_conversation(self,project_id,name):
        p=_id(project_id)
        name,key=_name(name)
        with self._transaction(write=True):
            self._scope(p)
            c=self._conn
            require(c.execute("SELECT 1 FROM conversations WHERE project_id=? AND name_key=?",(p,key)).fetchone() is None,"CONFLICT")
            require(c.execute("SELECT count(*) FROM conversations WHERE project_id=?",(p,)).fetchone()[0]<MAX_CONVERSATIONS,"LIMIT")
            cid=_new_id()
            c.execute("INSERT INTO conversations VALUES (?,?,?,?,0,'')",(cid,p,name,key))
            return ConversationView(cid,p,name,0,"")

    def list_conversations(self,project_id):
        p=_id(project_id)
        with self._transaction():
            self._scope(p)
            rows=self._conn.execute("SELECT id,project_id,name,revision,name_key FROM conversations WHERE project_id=? ORDER BY id",(p,)).fetchmany(MAX_CONVERSATIONS+1)
            require(len(rows)<=MAX_CONVERSATIONS,"HOLD_UNSUPPORTED")
            return tuple(self._stored_summary(r) for r in rows)

    def _owned(self,p,cid):
        # No content column in ownership query, and no global ID fallback.
        row=self._conn.execute("SELECT id,project_id,name,revision,name_key FROM conversations WHERE project_id=? AND id=?",(p,cid)).fetchone()
        require(row is not None,"NOT_FOUND")
        return self._stored_summary(row)

    def _view(self,summary):
        draft=self._conn.execute("SELECT draft FROM conversations WHERE project_id=? AND id=?",
                                 (summary.project_id,summary.id)).fetchone()
        require(draft is not None,"HOLD_UNSUPPORTED")
        _bytes(draft[0],MAX_TEXT,"HOLD_UNSUPPORTED")
        return ConversationView(summary.id,summary.project_id,summary.name,summary.revision,draft[0])

    def _messages(self,p,cid):
        rows=self._conn.execute("SELECT seq,text FROM conversation_messages WHERE project_id=? AND conversation_id=? ORDER BY seq",(p,cid)).fetchmany(MAX_MESSAGES+1)
        require(len(rows)<=MAX_MESSAGES,"HOLD_UNSUPPORTED")
        for i,(seq,text) in enumerate(rows,1):
            require(type(seq) is int and seq==i,"HOLD_UNSUPPORTED")
            _bytes(text,MAX_TEXT,"HOLD_UNSUPPORTED")
            require(bool(text.strip()),"HOLD_UNSUPPORTED")
        return tuple(Message(*r) for r in rows)

    def read_conversation(self,project_id,conversation_id):
        p,cid=_id(project_id),_id(conversation_id)
        with self._transaction():
            self._scope(p)
            return self._view(self._owned(p,cid)),self._messages(p,cid)

    def _usage(self,p):
        c=self._conn
        d=c.execute("SELECT coalesce(sum(length(CAST(draft AS BLOB))),0) FROM conversations WHERE project_id=?",(p,)).fetchone()[0]
        m=c.execute("SELECT coalesce(sum(length(CAST(text AS BLOB))),0) FROM conversation_messages WHERE project_id=?",(p,)).fetchone()[0]
        require(type(d) is int and type(m) is int and 0<=d+m<=MAX_PROJECT_TEXT,"HOLD_UNSUPPORTED")
        return d+m

    def _cas(self,p,cid,expected):
        summary=self._owned(p,cid)
        self._scope(p)
        require(summary.revision==expected,"CONFLICT")
        require(expected<MAX_REVISION,"LIMIT")
        return self._view(summary)

    def save_draft(self,project_id,conversation_id,expected_revision,text,*,_pump_input=None):
        p,cid=_id(project_id),_id(conversation_id)
        revision=_revision(expected_revision)
        n=_text(text)
        if _pump_input is not None:
            from project_native_transaction_owner import ProtectedFixtureStore
            import project_pump_input as pump_input
            require(type(self) is ProtectedFixtureStore,"HOLD_DENIED")
            pump_input._writer_entry(self,_pump_input,p,cid,revision,text)
        transaction=self._transaction(write=True) if _pump_input is None else self._transaction(write=True,_pump_input=_pump_input)
        with transaction:
            old=self._cas(p,cid,revision)
            if _pump_input is not None:pump_input._old_draft(self,_pump_input,old)
            require(self._usage(p)-len(old.draft.encode("utf-8"))+n<=MAX_PROJECT_TEXT,"LIMIT")
            if _pump_input is not None:pump_input._before_dml(self,_pump_input)
            cursor=self._conn.execute("UPDATE conversations SET draft=?,revision=revision+1 WHERE project_id=? AND id=? AND revision=?",(text,p,cid,revision))
            require(cursor.rowcount==1,"CONFLICT")
            return ConversationView(cid,p,old.name,revision+1,text)

    def append_message(self,project_id,conversation_id,expected_revision,text):
        p,cid=_id(project_id),_id(conversation_id)
        revision=_revision(expected_revision)
        n=_text(text,nonblank=True)
        with self._transaction(write=True):
            old=self._cas(p,cid,revision)
            c=self._conn
            count,high=c.execute("SELECT count(*),coalesce(max(seq),0) FROM conversation_messages WHERE project_id=? AND conversation_id=?",(p,cid)).fetchone()
            require(type(count) is int and count==high and 0<=count<=MAX_MESSAGES,"HOLD_UNSUPPORTED")
            require(count<MAX_MESSAGES,"LIMIT")
            require(self._usage(p)-len(old.draft.encode("utf-8"))+n<=MAX_PROJECT_TEXT,"LIMIT")
            seq=high+1
            c.execute("INSERT INTO conversation_messages VALUES (?,?,?,?)",(p,cid,seq,text))
            cursor=c.execute("UPDATE conversations SET draft='',revision=revision+1 WHERE project_id=? AND id=? AND revision=?",(p,cid,revision))
            require(cursor.rowcount==1,"CONFLICT")
            return ConversationView(cid,p,old.name,revision+1,""),Message(seq,text)
