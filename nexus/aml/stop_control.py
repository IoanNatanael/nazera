"""One-shot external stop, explicitly authorized by desktop operator only.

A granted request is an uncertainty fence, not a result or cancellation receipt.
No AML action, new permissions, retries, or arbitrary browser operations.
"""
from __future__ import annotations
import time
import uuid
from aml.operation_actions import _version, _write, _event, _read

STOP_PREFIX = 'brain_stop_v1:'


def stop_fenced(store, row):
    aid = row['attempt_id']
    entry = _read(store, STOP_PREFIX + aid) if aid else None
    return isinstance(entry, dict) and entry.get('created') == row['created'] and entry.get('mid') == row['id']


def local_antigravity_stop_fenced(store, row):
    """Reuse the durable, attempt-scoped local STOP/PAUSE event log.

    An accepted terminal pause is not resumable. Query exact identity, not a
    bounded UI event list; earlier mission incarnations cannot fence this one.
    """
    if not row or row.get('actual_executor') != 'ANTIGRAVITY' or not row.get('attempt_id'):
        return False
    with store._lock:
        return store.db.execute(
            "SELECT 1 FROM events WHERE mission=? AND detail=? AND at>=? "
            "AND event IN ('LOCAL_MISSION_STOP_REQUESTED','LOCAL_MISSION_PAUSE_REQUESTED') LIMIT 1",
            (row['id'], row['attempt_id'], row['created'])).fetchone() is not None


class OperatorStop:
    def __init__(self, store, mapping):
        self.store = store
        self.mapping = mapping
        self.requests = {}

    def _matches(self, row, url):
        from nexus_orchestrator import _norm_url, WORKER_AGENTS
        return bool(row and row['state'] == 'DISPATCHED' and row['attempt_id'] and
                    row['agent'] in WORKER_AGENTS and not row['agent'].startswith('CODEX') and
                    row['agent'] not in ('OLLAMA_LOCAL', 'NEMOTRON') and row['actual_executor'] == row['agent'] and
                    row['source'] not in ('ui:local_chat','chat_ui') and url and
                    _norm_url(self.mapping().get(row['agent'])) == url and
                    self.store.get_setting('delivery_origin:' + row['attempt_id']) == url and
                    self.store.get_setting('delivery_intent:' + row['attempt_id']) and
                    not stop_fenced(self.store, row))

    def _prune(self):
        now = time.time()
        for aid, req in list(self.requests.items()):
            if req['expires'] <= now:
                self.requests.pop(aid, None)
                self.store.log(req['mid'], 'BROWSER_STOP_EXPIRED', 'Nicio confirmare de stop; starea nu a fost modificată.')

    def expire(self):
        with self.store._lock:
            self._prune()

    def request(self, mid, revision, url):
        """Desktop method. No HTTP endpoint can create an authorization."""
        with self.store._lock:
            self._prune()
            row = self.store.get(mid)
            if not self._matches(row, url) or _version(row) != revision:
                return False
            aid = row['attempt_id']
            if aid in self.requests:
                return True
            self.requests[aid] = dict(mid=mid, aid=aid, revision=revision, url=url,
                                      request_id=uuid.uuid4().hex, expires=time.time()+40)
            self.store.log(mid, 'BROWSER_STOP_REQUESTED', 'Operator: stop individual solicitat; aștept dovada turei și butonul activ.')
            return True

    def offer(self, mid, aid, url):
        with self.store._lock:
            self._prune()
            req = self.requests.get(aid)
            if not req or req['mid'] != mid or req['url'] != url:
                return None
            row = self.store.get(mid)
            if not self._matches(row, url) or _version(row) != req['revision']:
                return None
            return {k:req[k] for k in ('mid','aid','request_id','expires')}

    def claim(self, mid, aid, url, request_id):
        """Fence before click; lost response is uncertain and cannot be replayed."""
        with self.store._lock:
            self._prune()
            req = self.requests.get(aid)
            row = self.store.get(mid)
            if (not req or req['mid'] != mid or req['url'] != url or req['request_id'] != request_id or
                    not self._matches(row, url) or _version(row) != req['revision']):
                return False
            now = time.time()
            with self.store.db:
                _write(self.store, STOP_PREFIX+aid, dict(mid=mid, created=row['created'], url=url,
                                                       request_id=request_id, at=now, observed=None))
                self.store.db.execute("UPDATE missions SET state='UNCERTAIN', error=?, updated=?, completed_at=? WHERE id=?",
                    ('Stop individual autorizat de operator; execuția externă și rezultatul rămân neconfirmate.',now,now,mid))
                _event(self.store, mid, 'BROWSER_STOP_GRANTED', 'Permis unic; rezultatul acestei încercări nu se promovează automat.')
            self.requests.pop(aid,None)
            self.store._attempt_started.pop(mid,None)
            return True

    def acknowledge(self, mid, aid, url, request_id, outcome):
        if outcome not in ('STOP_SIGNAL_GONE','CLICKED_UNCONFIRMED','NOT_CLICKED'):
            return False
        with self.store._lock, self.store.db:
            rec = _read(self.store, STOP_PREFIX+aid)
            if not isinstance(rec, dict) or rec.get('mid') != mid or rec.get('url') != url or rec.get('request_id') != request_id:
                return False
            if rec.get('observed'):
                return rec['observed'] == outcome
            rec['observed'] = outcome
            _write(self.store, STOP_PREFIX+aid, rec)
            _event(self.store, mid, 'BROWSER_STOP_OBSERVED', outcome+'; nu confirmă anularea lucrului deja efectuat.')
            return True
