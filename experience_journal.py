"""Versioned read-only projection of the append-only autonomous mission journal."""
import hashlib
import json
import math
import platform
import re
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from evidence_integrity import PROVIDERS, PUBLIC_MODEL, export_evidence
from identity import VERSION as APP_VERSION


VERSION = '1.0'
DECISION_CONTRACT = '1'
_HEX_ID = re.compile(r'[0-9a-f]{32}')
_DIGEST = re.compile(r'[0-9a-f]{64}')
_LABEL = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._:/@+-]{0,159}')
# Keep the explicit provider-token shapes in sync with learning_core.contract.
# The same conservative length floors avoid rejecting short ordinary labels.
_SECRET = re.compile(r'(?:sk[-_]|g[hp][a-z]_|ghp_|aiza|xox[bp]-|bearer|password|api[-_]?key|'
                     r'(?<![a-z0-9])(?:nvapi-[a-z0-9_-]{20,}|gsk_[a-z0-9]{20,}|hf_[a-z0-9]{20,}|xapp-[a-z0-9-]{20,}))', re.I)
_TERMINALS = ('decision_accepted', 'decision_rejected', 'decision_cancelled', 'action_rejected',
              'action_finished', 'action_failed', 'uncertain')
_TERMINAL_SQL = ','.join('?' for _ in _TERMINALS)
_REVISION_EVENT = 'experience_revised'
_EXPERIENCE_EVENTS = (*_TERMINALS, _REVISION_EVENT)
_EXPERIENCE_SQL = ','.join('?' for _ in _EXPERIENCE_EVENTS)
_STATUSES = {'succeeded', 'failed', 'unknown', 'cancelled'}
_COUNTERS = ('requests', 'promptTokenCount', 'candidatesTokenCount', 'totalTokenCount', 'thoughtsTokenCount')
_LEGACY_EVIDENCE_KINDS = {'calculate', 'isa', 'research', 'data', 'inspect', 'simulate', 'lab', 'delegate'}


def initialize(connection):
    """Assign the database its own identity without rewriting existing tables."""
    if connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='agent_journal_meta'"
    ).fetchone():
        return
    with connection:
        connection.execute('BEGIN IMMEDIATE')
        connection.execute('CREATE TABLE IF NOT EXISTS agent_journal_meta ('
                           'singleton INTEGER PRIMARY KEY CHECK(singleton=1), source_id TEXT NOT NULL, '
                           'schema_version TEXT NOT NULL)')
        connection.execute('INSERT OR IGNORE INTO agent_journal_meta VALUES (1,?,?)', (uuid.uuid4().hex, VERSION))


def _digest(obj):
    canonical = json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def _label(value):
    return value if isinstance(value, str) and _LABEL.fullmatch(value) and not _SECRET.search(value) else None


def _public_model(value):
    return value if isinstance(value, str) and PUBLIC_MODEL.fullmatch(value) else None


def public_route(route):
    if route == 'local':
        return route
    provider, _, model = route.partition(':') if isinstance(route, str) else ('', '', '')
    return route if provider in PROVIDERS and _public_model(model) else None


def _ids(values):
    return [value for value in values if isinstance(value, str) and _HEX_ID.fullmatch(value)]


def usage(metrics):
    return {key: metrics[key] for key in _COUNTERS if type(metrics.get(key)) is int and metrics[key] >= 0}


def _numeric(value):
    if value is None:
        return None
    if type(value) is int or (type(value) is float and math.isfinite(value)):
        return value
    if isinstance(value, list) and all(type(x) is int or type(x) is float and math.isfinite(x) for x in value):
        return value
    return None


def action_summary(action):
    """Keep whitelisted parameters and references, excluding free-form fields."""
    kind, args = action['kind'], action['args']
    kept = {}
    if kind == 'calculate':
        expression = args['expression']
        if re.fullmatch(r'(?:[\d.eE+*/()\s-]|sqrt|sin|cos|log|exp)+', expression):
            kept['expression'] = expression
    elif kind == 'isa':
        kept = {key: _numeric(args[key]) for key in ('altitudes_m', 'wind_ms', 'area_m2', 'cp') if key in args}
    elif kind == 'simulate':
        kept = {'model': _label(args['model']), 'parameters': {
            key: _numeric(value) for key, value in args['parameters'].items() if _label(key)}}
    elif kind == 'inspect':
        kept = {key: args[key] for key in ('offset', 'count')}
    elif kind == 'delegate':
        kept = {'role': _label(args['role'])}
    return {'kind': kind, 'args': kept, 'omitted_args': sorted(set(args) - kept.keys()),
            'evidence': _ids(action['evidence']), 'route': public_route(action['route']),
            'fingerprint': action['fingerprint']}


def _director_observation_steps(observations):
    # Current director projection is either empty or exactly one redacted
    # historical placeholder. Its step is UNKNOWN, not a checkpoint lookup.
    if type(observations) is not list or len(observations) > 4:
        raise ValueError('Invalid director observation history')
    if not observations:
        return []
    if len(observations) == 1:
        row = observations[0]
        if (type(row) is dict and set(row) == {'kind', 'provenance'}
                and type(row['kind']) is str and row['kind'] == 'history'
                and type(row['provenance']) is str and row['provenance'] == 'UNCONFIRMED'):
            return []
    # Historical decision_state exposed observe()'s last four exact
    # {step, kind, message} records. Retain only valid bounded steps from
    # that existing typed shape, never the message or a guessed step.
    kinds = {'invalid_decision', 'director_error', 'budget', 'action_uncertain',
             'action_failed', 'action_success', 'review_pass', 'review_revise',
             'review_inconclusive'}
    steps = []
    for row in observations:
        if (type(row) is not dict or set(row) != {'step', 'kind', 'message'}
                or type(row['step']) is not int or not 1 <= row['step'] <= 40
                or type(row['kind']) is not str or row['kind'] not in kinds
                or type(row['message']) is not str or len(row['message']) > 500):
            raise ValueError('Invalid director observation history')
        steps.append(row['step'])
    return steps


def context(mission, phase, action=None, *, visible=None, settings=None):
    route = mission['director'] if phase == 'decision' else action['route']
    provider, _, model = route.partition(':') if route else ('', '', '')
    if route == 'local':
        provider, model = 'ollama', mission['local_model']
    if mission['mode'] == 'demo':
        provider, model = None, None
    snapshot = {
        'version': VERSION, 'mode': mission['mode'], 'step': mission['used']['steps'],
        'checkpoint_schema': mission['schema'], 'decision_contract': DECISION_CONTRACT,
        'application_version': APP_VERSION, 'application_commit': None, 'python_version': platform.python_version(),
        'provider': provider if provider in PROVIDERS else None, 'model': _public_model(model), 'model_version': None,
        'settings': settings if provider in PROVIDERS else None,
        'goal_reference': {'kind': 'local_mission', 'mission_id': mission['id'], 'access_class': 'restricted'},
        'limits': mission['limits'], 'reserved': mission['used'], 'deadline': mission['deadline'],
        'permissions': {'cloud': mission['cloud_confirmed'], 'public_network': mission['public_network'],
                        'lab': mission['lab'], 'review_required': mission['require_review'],
                        'engineering_models': [model for entry in mission.get('engineering_models', [])
                                               if (model := _label(entry))]},
        'routes': [route for entry in mission['routes'][:8] if (route := public_route(entry))],
        'route_count': len(mission['routes']),
        'available_evidence_ids': _ids([item['id'] for item in mission['evidence']]),
        'recent_observations': [{'step': item['step'], 'kind': item['kind']} for item in mission['observations'][-4:]],
        'input_action': action_summary(action) if action else None,
        'tool_identity': {'kind': action['kind'], 'adapter_version': APP_VERSION} if action else None,
    }
    if visible is not None:
        snapshot['director_view'] = {
            'allowed_actions': visible['allowed_actions'], 'remaining': visible['remaining'],
            'evidence_previews': [
                {'id': item['id'], 'summary_chars': len(item['summary']), 'artifact_count': len(item['paths'])}
                for item in visible['evidence'] if _ids([item['id']])
            ],
            'older_evidence_ids': _ids(visible['older_evidence_ids']),
            'observation_steps': _director_observation_steps(visible['recent_observations']),
            'review_count': len(visible['reviews']), 'uncertain_count': len(visible['uncertain']),
            'text_retained': False,
        }
    return snapshot


def _manifest(rows):
    # File names are deliberately omitted at this boundary. Paths are not authorization.
    return [{'sha256': row['sha256'], 'bytes': row['bytes']} for row in rows
            if isinstance(row.get('sha256'), str) and _DIGEST.fullmatch(row['sha256'])
            and type(row.get('bytes')) is int and row['bytes'] >= 0]


def result_summary(kind, result):
    if kind == 'calculate':
        try:
            data = json.loads(result.get('summary', ''))
        except (ValueError, TypeError):
            return None
        if isinstance(data, dict):
            return {'value': _numeric(data.get('value')), 'unit_verified': False}
    if kind == 'simulate' and isinstance(result.get('simulation'), dict):
        data = result['simulation']
        metrics = [
            {'name': _label(metric.get('name')), 'value': _numeric(metric.get('value')),
             'reference': _numeric(metric.get('reference')), 'passed': metric.get('passed') is True}
            for metric in data.get('metrics', []) if isinstance(metric, dict)
        ]
        executables = {key: value for key, value in data.get('executable_digests', {}).items()
                       if _label(key) and isinstance(value, str) and _DIGEST.fullmatch(value)}
        return {'model': _label(data.get('model')), 'reference_checks': metrics,
                'template_version': _label(data.get('template_version')), 'executable_digests': executables}
    if kind == 'review' and result['review']['verdict'] in ('pass', 'revise', 'inconclusive'):
        return {'reported_verdict': result['review']['verdict']}
    return None


def terminal(inflight, status, *, errors=(), metrics=None, files=(), evidence_id=None, result_summary=None):
    metrics = metrics or {}
    return {
        'version': VERSION, 'phase': inflight['phase'], 'step': inflight['step'],
        'started_event_seq': inflight.get('started_event_seq'), 'operational_status': status,
        'causes': list(errors), 'usage': usage(metrics), 'model_version': _public_model(metrics.get('modelVersion')),
        'artifact_digests': _manifest(files), 'evidence_id': evidence_id, 'result_summary': result_summary,
    }


def _validate_revision(value):
    if type(value) is not int or not 1 <= value <= 2**31 - 1:
        raise ValueError('Invalid experience revision')


def append_usage_revision(connection, terminal_seq, revision, metrics):
    """Append a corrected telemetry snapshot in the caller's write transaction."""
    _validate_revision(revision)
    if type(terminal_seq) is not int or not 1 <= terminal_seq <= 2**63 - 1:
        raise ValueError('Invalid terminal event sequence')
    if not connection.in_transaction:
        raise ValueError('Experience revision requires a write transaction')
    original = connection.execute(
        f'SELECT mission,payload FROM agent_events WHERE seq=? AND kind IN ({_TERMINAL_SQL})',
        (terminal_seq, *_TERMINALS),
    ).fetchone()
    if original is None:
        raise ValueError('Unknown terminal event')
    mission, terminal_payload = original
    terminal_record = json.loads(terminal_payload).get('journal') or {}
    if terminal_record.get('version') != VERSION:
        raise ValueError('Experience revision requires a versioned terminal event')
    corrected = usage(metrics)
    latest, previous_usage = 1, terminal_record['usage']
    rows = connection.execute(
        "SELECT seq,payload FROM agent_events WHERE mission=? AND kind=? "
        "AND json_extract(payload,'$.terminal_event_seq')=? ORDER BY seq DESC",
        (mission, _REVISION_EVENT, terminal_seq),
    )
    for seq, payload in rows:
        prior = json.loads(payload)
        if prior['revision'] == revision:
            if prior['usage'] != corrected:
                raise ValueError('Conflicting experience revision')
            return seq
        if prior['revision'] > latest:
            latest, previous_usage = prior['revision'], prior['usage']
    if revision != latest + 1:
        raise ValueError('Experience revisions must be consecutive')
    if corrected == previous_usage:
        raise ValueError('Experience revision must change telemetry')
    record = {'version': VERSION, 'terminal_event_seq': terminal_seq, 'revision': revision, 'usage': corrected}
    return connection.execute(
        'INSERT INTO agent_events(mission,created,kind,payload) VALUES(?,?,?,?)',
        (mission, time.time(), _REVISION_EVENT, json.dumps(record, sort_keys=True)),
    ).lastrowid


class ExperienceReader:
    """Read committed events from one explicitly selected studio.sqlite."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        with self._snapshot() as connection:
            self.source_id = self._identity(connection)

    @staticmethod
    def _identity(connection):
        row = connection.execute('SELECT source_id,schema_version FROM agent_journal_meta WHERE singleton=1').fetchone()
        if not row or not _HEX_ID.fullmatch(row['source_id']):
            raise ValueError('Missing journal source identity')
        if row['schema_version'] != VERSION:
            raise ValueError('Unsupported experience journal version')
        return row['source_id']

    @contextmanager
    def _snapshot(self):
        # No raw experience projection from an independently protected project
        # fixture, even if a handoff binding is lost or only partly installed.
        import security_state as host
        if str(self.path) in host._BOUNDED_FIXTURES:
            raise ValueError('Protected project journal unavailable')
        raw=host._anchor_bytes(self.path)
        if raw is not None and type(host._decode_anchor(raw)) is host.SnapshotPair:
            raise ValueError('Protected project journal unavailable')
        with closing(sqlite3.connect(self.path.as_uri() + '?mode=ro', uri=True, timeout=20)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute('PRAGMA query_only=ON')
            connection.execute('BEGIN')
            if connection.execute("SELECT 1 FROM sqlite_schema WHERE name IN ('project_agent_claims','project_agent_ready') LIMIT 1").fetchone():
                raise ValueError('Protected project journal unavailable')
            expected = getattr(self, 'source_id', None)
            if expected is not None and self._identity(connection) != expected:
                raise ValueError('Experience journal source changed')
            yield connection

    def _sequence(self, token, kind, initial=False):
        if initial and token is None:
            return 0
        prefix = f'{self.source_id}:{kind}:'
        seq = token.removeprefix(prefix) if isinstance(token, str) and token.startswith(prefix) else ''
        if not re.fullmatch(r'[1-9][0-9]{0,18}', seq):
            raise ValueError('Invalid or foreign journal cursor or identifier')
        value = int(seq)
        if value > 2**63 - 1:
            raise ValueError('Invalid journal sequence')
        return value

    def _token(self, kind, seq):
        return f'{self.source_id}:{kind}:{seq}'

    def read_after(self, cursor=None, limit=100):
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError('Experience page limit must be in [1, 500]')
        after = self._sequence(cursor, 'position', initial=True)
        experiences = []
        with self._snapshot() as connection:
            rows = connection.execute(
                f'SELECT * FROM agent_events WHERE seq>? AND kind IN ({_EXPERIENCE_SQL}) ORDER BY seq',
                (after, *_EXPERIENCE_EVENTS),
            )
            for row in rows:
                cursor = self._token('position', row['seq'])
                item = self._experience(connection, row)
                if item is not None:
                    experiences.append(item)
                if len(experiences) == limit:
                    break
        return {'experiences': experiences, 'next_cursor': cursor}

    def get_experience(self, experience_id, revision=None):
        if revision is not None:
            _validate_revision(revision)
        anchor = self._sequence(experience_id, 'experience')
        with self._snapshot() as connection:
            origin = connection.execute('SELECT mission FROM agent_events WHERE seq=?', (anchor,)).fetchone()
            if origin is None:
                return None
            rows = connection.execute(
                f'SELECT * FROM agent_events WHERE mission=? AND seq>=? AND kind IN ({_EXPERIENCE_SQL}) ORDER BY seq DESC',
                (origin['mission'], anchor, *_EXPERIENCE_EVENTS),
            )
            for row in rows:
                item = self._experience(connection, row)
                if item and item['experience_id'] == experience_id and (revision is None or item['revision'] == revision):
                    return item
        return None

    def get_evidence(self, evidence_id, revision=1):
        if not isinstance(evidence_id, str) or not _HEX_ID.fullmatch(evidence_id):
            raise ValueError('Invalid evidence identifier')
        _validate_revision(revision)
        if revision != 1:
            return None
        with self._snapshot() as connection:
            row = connection.execute(
                "SELECT * FROM agent_events WHERE kind='action_finished' AND json_valid(payload) "
                "AND json_extract(payload,'$.id')=? ORDER BY seq DESC LIMIT 1", (evidence_id,),
            ).fetchone()
            if row is None:
                return None
            item = self._experience(connection, row)
            if item is None or evidence_id != item['output_evidence_id']:
                return None
            metadata = export_evidence({'id': evidence_id, 'evidence': item['input_evidence_ids'],
                                        'evidence_metadata': json.loads(row['payload']).get('evidence_metadata')})
        return {**metadata, 'incomplete': metadata['legacy'] or metadata['provenance_status'] == 'incomplete'}

    def _experience(self, connection, row):
        payload = json.loads(row['payload'])
        if row['kind'] == _REVISION_EVENT:
            return self._revised_experience(connection, row, payload)
        record = payload.get('journal')
        legacy = record is None
        if legacy:
            record = self._legacy(connection, row, payload)
            if record is None:
                return None
        elif record['version'] != VERSION:
            raise ValueError('Unsupported experience journal version')
        status = record['operational_status']
        if status not in _STATUSES:
            raise ValueError('Unknown operational status')
        started = record['started_event_seq']
        start = connection.execute(
            'SELECT * FROM agent_events WHERE seq=? AND mission=? AND kind=? AND seq<?',
            (started, row['mission'], record['phase'] + '_started', row['seq']),
        ).fetchone() if started is not None else None
        start_payload = json.loads(start['payload']) if start else {}
        snapshot = start_payload.get('context')
        if snapshot is not None and snapshot['version'] != VERSION:
            raise ValueError('Unsupported experience context version')
        action = (snapshot or {}).get('input_action')
        action_id = start_payload.get('id') or payload.get('id')
        action_id = action_id if isinstance(action_id, str) and _HEX_ID.fullmatch(action_id) else None
        raw_fingerprint = (action or start_payload.get('action') or {}).get('fingerprint') or payload.get('fingerprint')
        action_fingerprint = raw_fingerprint if isinstance(raw_fingerprint, str) and _DIGEST.fullmatch(raw_fingerprint) else None
        output = record.get('evidence_id') if status == 'succeeded' else None
        dependencies = _ids(start_payload.get('evidence', []))
        metadata = payload.get('evidence_metadata')
        epistemic = 'not_assessed'
        if output and metadata is not None:
            epistemic = export_evidence({'id': output, 'evidence_metadata': metadata})['epistemic_status']
        item = {
            'schema_version': VERSION, 'source_id': self.source_id, 'mission_id': row['mission'],
            'experience_id': self._token('experience', start['seq'] if start else row['seq']), 'revision': 1,
            'phase': record['phase'], 'started_event_seq': start['seq'] if start else None,
            'terminal_event_seq': row['seq'], 'started_at': start['created'] if start else None,
            'terminal_at': row['created'], 'step': record.get('step') or start_payload.get('step'),
            'action_id': action_id, 'action_fingerprint': action_fingerprint,
            'action_kind': (action or {}).get('kind', _label(start_payload.get('kind') or payload.get('kind'))),
            'operational_status': status, 'epistemic_status': epistemic,
            'legacy': legacy or snapshot is None, 'incomplete': legacy or snapshot is None,
            'context': snapshot, 'context_digest': _digest(snapshot) if snapshot else None,
            'causes': record.get('causes', []), 'usage': record.get('usage', {}),
            'model_version': record.get('model_version'), 'result_summary': record.get('result_summary'),
            'input_evidence_ids': dependencies, 'output_evidence_id': output,
            'artifact_digests': record.get('artifact_digests', []),
        }
        return {**item, 'integrity_digest': _digest(item)}

    def _revised_experience(self, connection, row, payload):
        revision = payload['revision']
        _validate_revision(revision)
        if payload['version'] != VERSION or revision == 1:
            raise ValueError('Unsupported experience revision event')
        original = connection.execute(
            f'SELECT * FROM agent_events WHERE seq=? AND mission=? AND seq<? AND kind IN ({_TERMINAL_SQL})',
            (payload['terminal_event_seq'], row['mission'], row['seq'], *_TERMINALS),
        ).fetchone()
        if original is None:
            raise ValueError('Missing terminal event for experience revision')
        if (json.loads(original['payload']).get('journal') or {}).get('version') != VERSION:
            raise ValueError('Experience revision requires a versioned terminal event')
        item = self._experience(connection, original)
        item.pop('integrity_digest')
        item.update(revision=revision, usage=usage(payload['usage']))
        return {**item, 'integrity_digest': _digest(item)}

    @staticmethod
    def _legacy(connection, row, payload):
        kind = row['kind']
        phase = payload.get('phase') or ('decision' if kind in ('decision_rejected', 'action_rejected')
                                         or kind == 'uncertain' and not payload.get('id') else 'action')
        key = 'id' if phase == 'action' else 'step'
        value = payload.get(key)
        if phase == 'action' and kind != 'uncertain' and value:
            # v0.12.1 wrote uncertain and action_failed in the same transaction.
            if connection.execute(
                "SELECT 1 FROM agent_events WHERE mission=? AND kind='uncertain' "
                "AND json_valid(payload) AND json_extract(payload,'$.id')=? LIMIT 1", (row['mission'], value),
            ).fetchone():
                return None
        started = payload.get('started_event_seq')
        if started is None and phase == 'decision' and value is None:
            previous = connection.execute(
                "SELECT seq,kind FROM agent_events WHERE mission=? AND seq<? AND "
                "kind IN ('decision_started','decision_rejected','action_rejected','action_started','uncertain') "
                "ORDER BY seq DESC LIMIT 1", (row['mission'], row['seq']),
            ).fetchone()
            started = previous['seq'] if previous and previous['kind'] == 'decision_started' else None
        elif started is None and value is not None:
            rows = connection.execute(
                'SELECT seq,payload FROM agent_events WHERE mission=? AND kind=? AND seq<? ORDER BY seq DESC',
                (row['mission'], phase + '_started', row['seq']),
            )
            for candidate in rows:
                preceding = json.loads(candidate['payload']).get(key)
                if preceding == value:
                    started = candidate['seq']
                    break
        status = {'uncertain': 'unknown', 'action_finished': 'succeeded', 'action_rejected': 'cancelled'}.get(kind, 'failed')
        output = value if status == 'succeeded' and payload.get('kind') in _LEGACY_EVIDENCE_KINDS else None
        causes = [{'category': 'unknown', 'code': 'unknown', 'certainty': 'unknown',
                   'http_status': None, 'origin_code': None}]
        return {'phase': phase, 'started_event_seq': started, 'operational_status': status,
                'step': payload.get('step'), 'usage': usage(payload.get('usage') or {}), 'evidence_id': output,
                'causes': causes if status in ('failed', 'unknown') else []}
