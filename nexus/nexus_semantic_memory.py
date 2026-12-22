"""NX-A01. Explicit synthetic snapshots only. No startup hook, inference or policy path."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sqlite3
from contextlib import closing
from typing import Protocol, Literal
from dataclasses import dataclass

from aml.contracts import canonical_json, canonical_sha256, Provenance
from aml.input.context import estimate_tokens
from nexus_executor_resources import validate_executor_resources_v1
from nexus_memory import normalize
from nexus_redaction import redact_secrets

SCHEMA = 'semantic_memory_v1'
KINDS = ('decision', 'mandate', 'outcome', 'experience', 'error', 'remedy',
         'capability', 'limitation', 'evidence')
STATES = ('verified', 'pending', 'rejected', 'revoked')
LINKS = ('supports', 'contradicts', 'resolves', 'related')
ID = r'[a-z][a-z0-9.-]{0,47}'
SOURCE = (r'https://github\.com/IoanNatanael/nazera/'
          r'(?:(?:issues|pull)/[1-9][0-9]{0,9}(?:#issuecomment-[0-9]{1,20})?|commit/[a-f0-9]{40})')
STAMP = r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z'
UNSAFE = re.compile(
    r'\b(ignore|disregard|override|bypass|execute|authorize|sudo|system|assistant|developer|'
    r'ignora|executa|autorizeaza|dezactiveaza|ocoleste|ruleaza|permite|shell|tool|'
    r'password|secret|token|bearer|parola|credential|api key|private key)\b|'
    r'\b(send|reveal|upload|download|delete|deploy|run|grant|disable|enable|follow|prompt|'
    r'instructions?|policy|trimite|sterge|instructiuni|politica|activeaza|schimba)\b|'
    r'learning\s+on|(?:enable|disable|change)\s+(?:policy|safety|learning)|'
    r'(?:https?|www)\b|[a-z0-9]{32,}')
FIELDS = set('id version kind topic claim text source timestamp expires validation confidence links'.split())


def require(ok):
    if not ok:
        raise ValueError('invalid or unsafe synthetic memory')


def instant(value):
    require(type(value) is str and re.fullmatch(STAMP, value))
    return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)


def safe_text(value):
    require(type(value) is str and 1 <= len(value) <= 480 and value.isprintable())
    plain = normalize(value)
    require(re.fullmatch(r'[a-z0-9 .,!?()+/-]+', plain) and re.search('[a-z0-9]', plain))
    require(redact_secrets(value) == value and not UNSAFE.search(plain))
    require(not re.search(r'(?:^| )[/+-]|[.]{2}|[a-z0-9]+[.][a-z]{2,}\b', plain))
    return plain


def validate(snapshot):
    require(type(snapshot) is dict and set(snapshot) == {'schema', 'mode', 'scope', 'records'})
    require(snapshot['schema'] == SCHEMA and snapshot['mode'] == 'SYNTHETIC')
    require(snapshot['scope'] in ('nexus', 'nazera'))
    rows = snapshot['records']
    require(type(rows) is list and 1 <= len(rows) <= 512)
    identities, versions = {}, set()
    for row in rows:
        require(type(row) is dict and set(row) in (FIELDS, FIELDS | {'facet'}))
        for key in ('id', 'topic', 'claim', 'facet'):
            if key == 'facet' and key not in row:
                continue
            value = row[key]
            require(type(value) is str and re.fullmatch(ID, value))
            safe_text(value.replace('.', ' ').replace('-', ' '))
        rid, version = row['id'], row['version']
        require(type(version) is int and 1 <= version <= 2**31 - 1)
        require((rid, version) not in versions)
        versions.add((rid, version))
        meta = (row['kind'], proposition(row))
        require(identities.setdefault(rid, meta) == meta)
        require(row['kind'] in KINDS and row['validation'] in STATES)
        require(type(row['confidence']) in (int, float) and 0 <= row['confidence'] <= 1)
        require(type(row['source']) is str and re.fullmatch(SOURCE, row['source']))
        start = instant(row['timestamp'])
        if row['expires'] is not None:
            require(instant(row['expires']) > start)
        safe_text(row['text'])
        require(type(row['links']) is list and len(row['links']) <= 8)
    for row in rows:
        for link in row['links']:
            require(type(link) is dict and set(link) == {'rel', 'target'})
            require(link['rel'] in LINKS and type(link['target']) is str)
            require(link['target'] in identities and link['target'] != row['id'])


def proposition(row):
    return row['topic'], row.get('facet', 'default')


@dataclass(frozen=True)
class AdapterSpec:
    locality: Literal['LOCAL', 'EXTERNAL']
    model: str
    version: str
    dimension: int


APPROVED = AdapterSpec('LOCAL', 'nx-synthetic', '1', 512)


class Embeddings(Protocol):
    spec: AdapterSpec
    def encode(self, text: str) -> list[float]: ...


def terms(text):
    return set(re.findall('[a-z0-9]+', normalize(text)))


class MissionClassifier(Protocol):
    def topics(self, mandate: str) -> tuple[str, ...]: ...


class CapabilityRegistry(Protocol):
    def evidence_topics(self, resource_id: str) -> tuple[str, ...]: ...


class RecommendationEngine(Protocol):
    def recommend(self, *, context_json: str, resource_ref: dict) -> tuple[str, ...]: ...


class DecisionModel(Protocol):
    def assess(self, *, untrusted_context_json: str) -> str: ...


class SyntheticEmbedding:
    spec = APPROVED
    aliases = {'delay': 'latency', 'latenta': 'latency', 'intarziere': 'latency',
               'quota': 'limit', 'cota': 'limit', 'repair': 'fix', 'remediere': 'fix'}

    def encode(self, text):
        vector = [0.0] * 512
        for word in sorted(terms(text)):
            digest = sha256(self.aliases.get(word, word).encode()).digest()
            vector[int.from_bytes(digest[:2], 'big') % len(vector)] += 1
        return vector


def admit(backend):
    # Reject foreign objects before even accessing their properties. Construct
    # a fresh implementation so caller-supplied instance methods never run.
    if backend is not None:
        require(type(backend) is SyntheticEmbedding and not vars(backend))
    require(SyntheticEmbedding.spec == APPROVED and APPROVED.locality == 'LOCAL')
    return SyntheticEmbedding()


def encode(encoder, text):
    vector = encoder.encode(text)
    require(type(vector) is list and len(vector) == APPROVED.dimension)
    return unit(vector)


def cache_key(spec, document):
    digest = sha256(document.encode('utf-8')).hexdigest()
    return f'{SCHEMA}:vector:{spec.locality}:{spec.model}:{spec.version}:{spec.dimension}:{digest}'


def source_report(row):
    """Report only the checks actually performed. A locator cannot attest a claim."""
    require(type(row['source']) is str and re.fullmatch(SOURCE, row['source']))
    return dict(locator='FORMAT_ONLY', source_status='UNVERIFIED', claim_status='UNVERIFIED',
                record_digest=canonical_sha256(row))


def unit(vector):
    require(type(vector) is list and 1 <= len(vector) <= 8192)
    require(all(type(x) in (float, int) and math.isfinite(x) for x in vector))
    norm = math.hypot(*vector)
    require(norm > 0 and math.isfinite(norm))
    return [x / norm for x in vector]


def resource_reference(snapshot):
    """Only correlation metadata. No balance, availability, eligibility or reservation."""
    validate_executor_resources_v1(snapshot, allow_synthetic=True)
    require(snapshot['mode'] == 'SYNTHETIC')
    instant(snapshot['as_of'])
    return {key: snapshot[key] for key in ('schema', 'revision', 'as_of', 'mode')}


class MemoryReader:
    """Read-only port for future planning clients. The pin comes from outside SQLite."""
    def __init__(self, directory, *, approved_digest, cache_manifest=None):
        require(type(approved_digest) is str and re.fullmatch('[a-f0-9]{64}', approved_digest))
        self._pin = approved_digest
        require(cache_manifest is None or type(cache_manifest) is dict)
        self._checks = dict(cache_manifest or {})
        self._path = Path(directory).resolve() / SCHEMA / 'nexus_v09.sqlite3'

    def _read(self):
        # Restrict the projection to the fixture setting. Do not initialize a runtime.
        with closing(sqlite3.connect(self._path.as_uri() + '?mode=ro', uri=True)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            row = db.execute('SELECT value FROM settings WHERE key=? AND length(value)<=2000000',
                             (SCHEMA,)).fetchone()
        require(row is not None)
        return self._decode(row[0])

    def _decode(self, raw):
        require(type(raw) is str and raw and len(raw) <= 2_000_000)
        data = json.loads(raw)
        require(canonical_sha256(data) == self._pin)
        validate(data)
        return data

    def _document_vector(self, encoder, document):
        key = cache_key(encoder.spec, document)
        expected = self._checks.get(key)
        if not expected:
            return encode(encoder, document)
        with closing(sqlite3.connect(self._path.as_uri() + '?mode=ro', uri=True)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            row = db.execute('SELECT value FROM settings WHERE key=? AND length(value)<65536',
                             (key,)).fetchone()
        if row is not None:
            try:
                entry = json.loads(row[0])
                vector = entry['vector']
                require(type(vector) is list and len(vector) == encoder.spec.dimension)
                require(expected == canonical_sha256([key, vector]))
                require(all(type(x) is float and math.isfinite(x) for x in vector))
                require(math.isclose(math.hypot(*vector), 1.0, abs_tol=1e-12))
                return vector
            except (TypeError, KeyError, ValueError, OverflowError, RecursionError):
                pass  # Corrupt cache is a miss. Never write during retrieval.
        return encode(encoder, document)

    def search(self, query, *, scope, as_of, mode='hybrid', kinds=None, topics=None,
               minimum=0.0, limit=10, backend: Embeddings | None = None):
        data = self._read()
        require(scope == data['scope'] and mode in ('lexical', 'vector', 'hybrid'))
        require(type(limit) is int and 1 <= limit <= 512)
        require(type(minimum) in (float, int) and 0 <= minimum <= 1)
        require(kinds is None or (isinstance(kinds, (set, tuple, list)) and set(kinds) <= set(KINDS)))
        require(topics is None or isinstance(topics, (set, tuple, list)))
        now = instant(as_of)
        q = terms(safe_text(query))
        rows = data['records']
        latest = {}
        for row in sorted(rows, key=lambda x: x['version']):
            if instant(row['timestamp']) <= now:
                latest[row['id']] = row

        counts = defaultdict(int)
        eligible = {}
        for row in rows:
            rid = row['id']
            if instant(row['timestamp']) > now:
                counts['future'] += 1
            elif latest[rid] is not row:
                counts['superseded'] += 1
            elif row['validation'] != 'verified':
                counts['unauthorized'] += 1
            elif row['expires'] and instant(row['expires']) <= now:
                counts['expired'] += 1
            else:
                eligible[rid] = row

        # Detect contradictions before ranking, filtering and truncation.
        conflicts = set()
        claims = defaultdict(set)
        for rid, row in eligible.items():
            claims[proposition(row)].add(row['claim'])
            for link in row['links']:
                if link['rel'] == 'contradicts' and link['target'] in eligible:
                    conflicts.update((rid, link['target']))
        conflicts.update(k for k, v in eligible.items() if len(claims[proposition(v)]) > 1)
        counts['conflicting'] = len(conflicts)

        encoder = admit(backend)
        query_vector = encode(encoder, query) if mode != 'lexical' else None
        ranked = []
        for rid, row in eligible.items():
            if rid in conflicts or row['confidence'] < minimum:
                continue
            if kinds is not None and row['kind'] not in kinds:
                continue
            if topics is not None and row['topic'] not in topics:
                continue
            document = row['topic'] + ' ' + row['text']
            words = terms(document)
            lexical = len(q & words) / math.sqrt(len(q) * len(words))
            score = lexical
            if query_vector is not None:
                vector = self._document_vector(encoder, document)
                require(len(vector) == len(query_vector))
                cosine = max(0.0, math.fsum(a*b for a, b in zip(vector, query_vector)))
                score = cosine if mode == 'vector' else 0.55 * lexical + 0.45 * cosine
            if score > 0:
                ranked.append((score, row))
        ranked.sort(key=lambda x: (-x[0], -x[1]['confidence'], x[1]['id']))
        hits, seen = [], set()
        for score, row in ranked:
            key = (proposition(row), row['claim'], ' '.join(re.findall('[a-z0-9]+', normalize(row['text']))))
            if key in seen:
                counts['duplicate'] += 1
                continue
            seen.add(key)
            hits.append({'score': round(score, 8), 'record': row, 'checks': source_report(row)})
        return dict(hits=hits[:limit], excluded=dict(counts), authority='NONE',
                    provenance=Provenance.UNVERIFIED_DATA.value, snapshot_digest=self._pin)

    def context(self, query, *, budget, reserve=0, max_bytes=65536, resources=None, **options):
        """Return one bounded untrusted JSON document. Never render history as instructions."""
        require(type(budget) is int and budget >= 0)
        require(type(reserve) is int and reserve >= 0)
        require(type(max_bytes) is int and max_bytes >= 0)

        def fits(value):
            raw = canonical_json(value)
            return len(raw.encode('utf-8')) <= max_bytes and estimate_tokens(raw) + reserve <= budget

        result = self.search(query, **options)
        envelope = dict(schema=SCHEMA, mode='SYNTHETIC', authority='NONE',
                        channel='DATA_ONLY', source_status='UNVERIFIED', claim_status='UNVERIFIED',
                        provenance=Provenance.UNVERIFIED_DATA.value, scope=options['scope'],
                        as_of=options['as_of'], conflicts=result['excluded']['conflicting'], facts=[])
        if resources is not None:
            envelope['resources'] = resource_reference(resources)
        if not fits(envelope):
            return ''
        for hit in result['hits']:
            # Explicit projection. Never forward roles, directives, graph or validation labels.
            row = hit['record']
            fact = {k: row[k] for k in ('id', 'version', 'kind', 'topic', 'facet', 'claim',
                                        'text', 'source', 'timestamp', 'expires', 'confidence') if k in row}
            envelope['facts'].append(fact)
            if not fits(envelope):
                envelope['facts'].pop()
        return canonical_json(envelope)


class QualificationStore(MemoryReader):
    """Own a new fixture directory. No API for attaching to an installed profile."""
    def __init__(self, directory, *, approved_digest):
        from nexus_orchestrator import OrchestratorStore
        self._root = Path(directory).resolve()
        super().__init__(self._root, approved_digest=approved_digest)
        self._root.mkdir(mode=0o700, exist_ok=False)
        self._store = OrchestratorStore(self._root / SCHEMA)

    def close(self):
        self._store.close()

    def load_fixture(self, snapshot):
        encoded = canonical_json(snapshot)
        self._decode(encoded)
        self._store.set_setting(SCHEMA, encoded)

    def prime_cache(self):
        """Explicit offline qualification only. No queries or original texts cached."""
        encoder = admit(None)
        documents = {row['topic'] + ' ' + row['text'] for row in self._read()['records']
                     if row['validation'] == 'verified'}
        checks = {}
        for document in sorted(documents):
            key = cache_key(encoder.spec, document)
            vector = encode(encoder, document)
            checks[key] = canonical_sha256([key, vector])
            self._store.set_setting(key, canonical_json(dict(vector=vector)))
        self._checks = checks
        return checks.copy()
