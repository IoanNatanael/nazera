"""Versioned append-oriented SQLite store. Only trusted application code owns it.

No existing application database is opened or changed by this module.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import json
import sqlite3
import time

from .contract import canonical, digest, ContractError, ref, identifier, check_safe

SCHEMA_VERSION = 3
STATES = ('candidate','validating','validated','uncertain','contested','refuted','superseded')
SCHEMA = (
    'CREATE TABLE meta (name TEXT PRIMARY KEY, value TEXT NOT NULL)',
    'CREATE TABLE cursors (source TEXT PRIMARY KEY, cursor TEXT)',
    'CREATE TABLE experience (id TEXT NOT NULL, rev INTEGER NOT NULL, source TEXT NOT NULL, body TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(id,rev))',
    'CREATE TABLE evidence (id TEXT NOT NULL, rev INTEGER NOT NULL, body TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(id,rev))',
    '''CREATE TABLE evidence_edge (id TEXT NOT NULL, rev INTEGER NOT NULL, dep_id TEXT NOT NULL, dep_rev INTEGER NOT NULL,
        PRIMARY KEY(id,rev,dep_id,dep_rev), FOREIGN KEY(id,rev) REFERENCES evidence(id,rev), FOREIGN KEY(dep_id,dep_rev) REFERENCES evidence(id,rev))''',
    '''CREATE TABLE experience_evidence (id TEXT NOT NULL, rev INTEGER NOT NULL, ev_id TEXT NOT NULL, ev_rev INTEGER NOT NULL,
        PRIMARY KEY(id,rev,ev_id,ev_rev), FOREIGN KEY(id,rev) REFERENCES experience(id,rev), FOREIGN KEY(ev_id,ev_rev) REFERENCES evidence(id,rev))''',
    '''CREATE TABLE lesson (id TEXT NOT NULL, rev INTEGER NOT NULL, body TEXT NOT NULL, digest TEXT NOT NULL,
        created REAL NOT NULL, PRIMARY KEY(id,rev))''',
    '''CREATE TABLE lesson_experience (id TEXT NOT NULL, rev INTEGER NOT NULL, exp_id TEXT NOT NULL, exp_rev INTEGER NOT NULL,
        PRIMARY KEY(id,rev,exp_id,exp_rev), FOREIGN KEY(id,rev) REFERENCES lesson(id,rev), FOREIGN KEY(exp_id,exp_rev) REFERENCES experience(id,rev))''',
    '''CREATE TABLE lesson_evidence (id TEXT NOT NULL, rev INTEGER NOT NULL, ev_id TEXT NOT NULL, ev_rev INTEGER NOT NULL,
        PRIMARY KEY(id,rev,ev_id,ev_rev), FOREIGN KEY(id,rev) REFERENCES lesson(id,rev), FOREIGN KEY(ev_id,ev_rev) REFERENCES evidence(id,rev))''',
    '''CREATE TABLE lesson_edge (id TEXT NOT NULL, rev INTEGER NOT NULL, dep_id TEXT NOT NULL, dep_rev INTEGER NOT NULL, critical INTEGER NOT NULL CHECK(critical IN (0,1)),
        PRIMARY KEY(id,rev,dep_id,dep_rev), FOREIGN KEY(id,rev) REFERENCES lesson(id,rev), FOREIGN KEY(dep_id,dep_rev) REFERENCES lesson(id,rev))''',
    '''CREATE TABLE evidence_lesson (id TEXT NOT NULL, rev INTEGER NOT NULL, dep_id TEXT NOT NULL, dep_rev INTEGER NOT NULL,
        PRIMARY KEY(id,rev,dep_id,dep_rev), FOREIGN KEY(id,rev) REFERENCES evidence(id,rev), FOREIGN KEY(dep_id,dep_rev) REFERENCES lesson(id,rev))''',
    '''CREATE TABLE decision (seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL, rev INTEGER NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('candidate','validating','validated','uncertain','contested','refuted','superseded')),
        policy_id TEXT, policy_version TEXT, policy_digest TEXT, validator_version TEXT, reason TEXT NOT NULL,
        details TEXT NOT NULL, created REAL NOT NULL, FOREIGN KEY(id,rev) REFERENCES lesson(id,rev))''',
    'CREATE INDEX decision_lookup ON decision(id,rev,seq DESC)',
    'CREATE INDEX edge_reverse ON lesson_edge(dep_id,dep_rev)',
    'CREATE INDEX evidence_reverse ON evidence_edge(dep_id,dep_rev)',
    'CREATE INDEX evidence_lesson_reverse ON evidence_lesson(dep_id,dep_rev)',
    'CREATE INDEX lesson_evidence_reverse ON lesson_evidence(ev_id,ev_rev)',
    'CREATE INDEX lesson_experience_reverse ON lesson_experience(exp_id,exp_rev)',
    '''CREATE TABLE opportunity (id TEXT PRIMARY KEY, exp_id TEXT NOT NULL, exp_rev INTEGER NOT NULL, reason TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('pending','done')), FOREIGN KEY(exp_id,exp_rev) REFERENCES experience(id,rev))''',
    'CREATE TABLE budgets (id TEXT PRIMARY KEY, total TEXT NOT NULL, execution TEXT NOT NULL, learning TEXT NOT NULL, used TEXT NOT NULL, deadline REAL NOT NULL)',
    'CREATE TABLE reservation (id TEXT PRIMARY KEY, budget_id TEXT NOT NULL REFERENCES budgets(id), amounts TEXT NOT NULL, purpose TEXT NOT NULL, created REAL NOT NULL)',
    'CREATE TABLE baseline (id TEXT PRIMARY KEY, body TEXT NOT NULL, digest TEXT NOT NULL, created REAL NOT NULL)',
    'CREATE TABLE audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT NOT NULL, body TEXT NOT NULL, created REAL NOT NULL)',
    '''CREATE TABLE contradiction (id TEXT NOT NULL, rev INTEGER NOT NULL, ev_id TEXT NOT NULL, ev_rev INTEGER NOT NULL, PRIMARY KEY(id,rev,ev_id,ev_rev), FOREIGN KEY(id,rev) REFERENCES lesson(id,rev), FOREIGN KEY(ev_id,ev_rev) REFERENCES evidence(id,rev))''',
    '''CREATE TABLE contradiction_resolution (id TEXT NOT NULL, rev INTEGER NOT NULL, ev_id TEXT NOT NULL, ev_rev INTEGER NOT NULL, reason TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(id,rev,ev_id,ev_rev), FOREIGN KEY(id,rev,ev_id,ev_rev) REFERENCES contradiction(id,rev,ev_id,ev_rev))''',
    'CREATE TABLE revoked_policy (id TEXT NOT NULL, version TEXT NOT NULL, digest TEXT NOT NULL, reason TEXT NOT NULL, PRIMARY KEY(id,version,digest))',
)
# No destructive migrations. All records of knowledge/provenance are immutable;
# mutable cursors, budget counters, and work queue states are separate.
IMMUTABLE=('experience','evidence','evidence_edge','experience_evidence','lesson','lesson_experience','lesson_evidence','lesson_edge','evidence_lesson','decision','reservation','baseline','audit','revoked_policy','contradiction','contradiction_resolution')


# Migration 1 -> 2: index claim digests and persist bounded counterrecord reviews.
# Kept separate from initial schema so a populated v1 database is upgraded in-place.
MIGRATION_2 = (
    "CREATE TABLE lesson_claim (id TEXT NOT NULL, rev INTEGER NOT NULL, claim_digest TEXT NOT NULL, PRIMARY KEY(id,rev), FOREIGN KEY(id,rev) REFERENCES lesson(id,rev))",
    "CREATE INDEX lesson_claim_digest ON lesson_claim(claim_digest)",
    "CREATE INDEX evidence_claim_digest ON evidence(json_extract(body,'$.claim_digest'))",
    """CREATE TABLE counter_review (id TEXT NOT NULL, rev INTEGER NOT NULL, ev_id TEXT NOT NULL, ev_rev INTEGER NOT NULL,
        policy_digest TEXT NOT NULL, credible INTEGER NOT NULL CHECK(credible IN (0,1)), created REAL NOT NULL,
        PRIMARY KEY(id,rev,ev_id,ev_rev,policy_digest), FOREIGN KEY(id,rev) REFERENCES lesson(id,rev), FOREIGN KEY(ev_id,ev_rev) REFERENCES evidence(id,rev))""",
)


def _protect(c, tables):
    for table in tables:
        for action in ('UPDATE','DELETE'):
            c.execute(f"CREATE TRIGGER protect_{table}_{action.lower()} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'immutable learning record'); END")


def _migrate_2(c):
    for sql in MIGRATION_2: c.execute(sql)
    for ident,rev,body,stored_digest in c.execute('SELECT id,rev,body,digest FROM lesson').fetchall():
        data=json.loads(body)
        if digest(data)!=stored_digest: raise ContractError('stored lesson integrity mismatch during migration')
        c.execute('INSERT INTO lesson_claim VALUES (?,?,?)',(ident,rev,digest(data['claim'])))
    _protect(c,('lesson_claim','counter_review'))
    c.execute('PRAGMA user_version=2')


def _migrate_3(c):
    c.execute("CREATE TABLE learning_scope (singleton INTEGER PRIMARY KEY CHECK(singleton=1), mode TEXT NOT NULL CHECK(mode IN ('SHADOW','ACTIVE','LEGACY_UNCLASSIFIED')), baseline_id TEXT REFERENCES baseline(id))")
    _protect(c,('learning_scope',))
    if any(c.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone() for table in ('lesson','opportunity','decision','experience','evidence','cursors')):
        c.execute("INSERT INTO learning_scope VALUES (1,'LEGACY_UNCLASSIFIED',NULL)")
    c.execute('PRAGMA user_version=3')


class LearningStore:
    def __init__(self, path):
        self.path=Path(path).resolve()
        if self.path.name in {'studio.sqlite','quota.sqlite','memory.sqlite','providers.sqlite','benchmarks.sqlite'}:
            raise ValueError('learning database must be separate')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.transaction() as c:
            version=c.execute('PRAGMA user_version').fetchone()[0]
            if version==0:
                if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone():
                    raise ContractError('refusing unversioned nonempty database')
                for sql in SCHEMA: c.execute(sql)
                _protect(c,IMMUTABLE)
                c.execute("INSERT INTO meta VALUES ('format','nazera.learning')")
                c.execute('PRAGMA user_version=1')
                version=1
            if version not in (1,2,SCHEMA_VERSION):
                raise ContractError('unsupported learning database schema')
            if c.execute("SELECT value FROM meta WHERE name='format'").fetchone()!=('nazera.learning',):
                raise ContractError('not a learning database')
            if version==1: _migrate_2(c)
            if version in (1,2): _migrate_3(c)
            if c.execute('PRAGMA foreign_key_check').fetchone():
                raise ContractError('broken learning database references')

    def bind_learning_scope(self,mode,baseline_id):
        """One permanent experimental learning mode per database; no adoption API."""
        if mode not in ('SHADOW','ACTIVE'): raise ContractError('invalid learning scope')
        with self.transaction() as c:
            row=c.execute('SELECT mode,baseline_id FROM learning_scope WHERE singleton=1').fetchone()
            if row is None:
                c.execute('INSERT INTO learning_scope VALUES (1,?,?)',(mode,baseline_id))
            elif row!=(mode,baseline_id):
                raise ContractError('learning database scope mismatch; use a separate database')

    def journal_experience(self,experience_id,revision):
        with self.read() as c:
            row=self._get(c,'experience',(experience_id,revision))
            return row.get('release_projection') if row else None

    def journal_evidence(self,source_id,evidence_id,revision=1):
        from .release_reader import _evidence_key
        with self.read() as c:
            row=self._get(c,'evidence',(_evidence_key(source_id,evidence_id),revision))
            return row.get('release_projection') if row else None

    @contextmanager
    def transaction(self):
        c=sqlite3.connect(self.path,timeout=20,isolation_level=None)
        try:
            c.execute('PRAGMA foreign_keys=ON')
            c.execute('BEGIN IMMEDIATE')
            try:
                yield c
                c.commit()
            except BaseException:
                c.rollback()
                raise
        finally:
            c.close()

    @contextmanager
    def read(self):
        c=sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,timeout=20,isolation_level=None)
        try:
            c.execute('PRAGMA query_only=ON')
            c.execute('BEGIN')
            yield c
        finally:
            c.close()

    @staticmethod
    def _audit(c,event,body):
        check_safe(body)
        c.execute('INSERT INTO audit(event,body,created) VALUES (?,?,?)',(event,canonical(body),time.time()))

    @staticmethod
    def _get(c,table,key):
        if table not in ('experience','evidence','lesson'): raise ValueError('invalid table')
        row=c.execute(f'SELECT body,digest FROM {table} WHERE id=? AND rev=?',key).fetchone()
        if row is None: return None
        data=json.loads(row[0])
        if digest(data)!=row[1]: raise ContractError('stored record digest mismatch')
        return data

    @staticmethod
    def _latest(c,table,id):
        if table not in ('experience','evidence','lesson'): raise ValueError('invalid table')
        return c.execute(f'SELECT MAX(rev) FROM {table} WHERE id=?',(id,)).fetchone()[0]

    @staticmethod
    def _put(c,table,body,source=None):
        if table not in ('experience','evidence','lesson'): raise ValueError('invalid table')
        key=(body['id'],body['revision']); d=digest(body)
        existing=LearningStore._get(c,table,key)
        if existing is not None:
            if digest(existing)!=d: raise ContractError('immutable revision conflict')
            return False
        prior=LearningStore._latest(c,table,key[0])
        if prior is not None and key[1]<=prior: raise ContractError('out-of-order revision')
        if table=='experience':
            c.execute('INSERT INTO experience VALUES (?,?,?,?,?)',(*key,source,canonical(body),d))
        elif table=='lesson':
            c.execute('INSERT INTO lesson VALUES (?,?,?,?,?)',(*key,canonical(body),d,time.time()))
            c.execute('INSERT INTO lesson_claim VALUES (?,?,?)',(*key,digest(body['claim'])))
        else:
            c.execute('INSERT INTO evidence VALUES (?,?,?,?)',(*key,canonical(body),d))
        return True

    @staticmethod
    def _state(c,key):
        row=c.execute('SELECT state,policy_id,policy_version,policy_digest,validator_version,reason,details FROM decision WHERE id=? AND rev=? ORDER BY seq DESC LIMIT 1',key).fetchone()
        if not row: return None
        return dict(zip(('state','policy_id','policy_version','policy_digest','validator_version','reason','details'),(*row[:-1],json.loads(row[-1]))))

    @staticmethod
    def _decision(c,key,state,reason,policy=None,details=None):
        if state not in STATES: raise ValueError('invalid state')
        prior=LearningStore._state(c,key)
        allowed={None:{'candidate'},'candidate':{'validating','contested','superseded'},'validating':{'validated','uncertain','refuted','contested'},'validated':{'validating','contested','superseded'},'uncertain':{'validating','contested','superseded'},'contested':{'validating','superseded'},'refuted':{'validating','superseded'},'superseded':set()}
        if state not in allowed[prior['state'] if prior else None]:
            raise ContractError('invalid decision transition')
        if state=='validated' and not policy: raise ContractError('validation policy required')
        metadata=policy or (None,None,None,None)
        c.execute('INSERT INTO decision(id,rev,state,policy_id,policy_version,policy_digest,validator_version,reason,details,created) VALUES (?,?,?,?,?,?,?,?,?,?)',(*key,state,*metadata,reason,canonical(details or {}),time.time()))

    @staticmethod
    def _affected_by_evidence(c,roots):
        pending=list(roots); seen=set(); lessons=set()
        while pending:
            ev=pending.pop()
            if ev in seen: continue
            seen.add(ev)
            lessons.update(c.execute('SELECT id,rev FROM lesson_evidence WHERE ev_id=? AND ev_rev=?',ev).fetchall())
            pending.extend(c.execute('SELECT id,rev FROM evidence_edge WHERE dep_id=? AND dep_rev=?',ev).fetchall())
        return lessons

    @staticmethod
    def _suspend(c,roots,reason):
        pending=list(roots); seen=set()
        while pending:
            key=pending.pop()
            if key in seen: continue
            seen.add(key)
            state=LearningStore._state(c,key)
            if state and state['state'] in {'validated','candidate','validating','uncertain'}:
                LearningStore._decision(c,key,'contested',reason)
            pending.extend(c.execute('SELECT id,rev FROM lesson_edge WHERE dep_id=? AND dep_rev=? AND critical=1',key).fetchall())
            evidence=c.execute('SELECT id,rev FROM evidence_lesson WHERE dep_id=? AND dep_rev=?',key).fetchall()
            pending.extend(LearningStore._affected_by_evidence(c,evidence))
            for dependent in c.execute('SELECT id,rev FROM lesson_edge WHERE dep_id=? AND dep_rev=? AND critical=0',key):
                LearningStore._audit(c,'noncritical_dependency_warning',{'id':dependent[0],'revision':dependent[1],'dependency':list(key)})
        return seen

    def status(self,lesson_id,revision):
        with self.read() as c: return self._state(c,(lesson_id,revision))

    def history(self,lesson_id,revision):
        with self.read() as c:
            rows=c.execute('SELECT seq,state,policy_id,policy_version,policy_digest,validator_version,reason,details,created FROM decision WHERE id=? AND rev=? ORDER BY seq',(lesson_id,revision)).fetchall()
            return [dict(zip(('seq','state','policy_id','policy_version','policy_digest','validator_version','reason','details','created'),(*r[:7],json.loads(r[7]),r[8]))) for r in rows]

    def counts(self):
        with self.read() as c:
            return {t:c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('experience','evidence','lesson','opportunity','decision','baseline')}

    @staticmethod
    def _limit(limit):
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ContractError('invalid audit limit')
        return limit

    def pending_opportunities(self, *, limit=100):
        with self.read() as c:
            return [dict(zip(('id','experience_id','revision','reason'),row)) for row in
                    c.execute("SELECT id,exp_id,exp_rev,reason FROM opportunity WHERE state='pending' ORDER BY id LIMIT ?",(self._limit(limit),))]

    def pending_validation(self, *, limit=100):
        with self.read() as c:
            return c.execute('''SELECT l.id,l.rev FROM lesson l JOIN decision d ON d.seq=(
                SELECT MAX(seq) FROM decision WHERE id=l.id AND rev=l.rev)
                WHERE d.state IN ('candidate','validating') ORDER BY l.created,l.id,l.rev LIMIT ?''',
                (self._limit(limit),)).fetchall()

    def inspect_lesson(self, lesson_id, revision):
        """Host audit only; never inject this raw candidate record into prompts."""
        with self.read() as c:
            key=(lesson_id,revision); body=self._get(c,'lesson',key)
            if body is None: return None
            state=self._state(c,key)
            return {'lesson':body,'decision':state,
                    'retention':'consolidated' if state and state['state']=='validated' else
                    'archive' if state and state['state'] in {'refuted','superseded'} else 'candidate'}

    def audit_events(self, *, after=0, limit=100):
        if type(after) is not int or after<0: raise ContractError('invalid audit cursor')
        with self.read() as c:
            return [{'seq':s,'event':event,'body':json.loads(body),'created':created}
                    for s,event,body,created in c.execute('SELECT seq,event,body,created FROM audit WHERE seq>? ORDER BY seq LIMIT ?',
                                                         (after,self._limit(limit)))]
