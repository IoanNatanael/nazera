"""NX-220-R1. One local coordinator/store owns all quota domains.
Trusted read-only evidence enters only through the local observer, never HTTP.
"""
import hashlib
import json
import re
import time

from aml.operation_actions import coordinator_execution_paused

VERSION = '0.9.23.0'
CAPS = 'r1.atomic.instant.control'
LIMITS = {'UNKNOWN', 'EXHAUSTED', 'LOCKED', 'CREDITS', 'UPGRADE', 'TEMPORARY'}
REASONS = LIMITS | {'SELECTOR', 'IDENTITY', 'MODEL_CHANGED', 'REASONING',
                    'UI_UNAVAILABLE', 'STORAGE_UNKNOWN', 'RECHECK_REQUIRED'}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


class DomainGuard:
    def __init__(self, store, clock=time.time, registry=None):
        self.store, self.clock = store, clock
        self.observer = None
        if registry is None and store is not None:
            from nexus_executor_resources import ResourceRegistry
            registry = ResourceRegistry(store, clock=clock)
        self.registry = registry

    def bind(self, url, domain):
        """Trusted provisioning only. Persists opaque domain binding in ResourceRegistry/SQLite."""
        if self.registry is None:
            raise ValueError('unverified domain')
        with self.store._lock:
            return self.registry.bind_guard_url(url, domain)

    def _resolve_domain(self, url):
        if self.registry is None:
            return None
        b = self.registry.resolve_guard_binding(url)
        if not b or not b.get('valid', True):
            return None
        return b.get('domain')

    def read_registry_observer(self, url, domain):
        """Read-only local ResourceRegistry snapshot reader; never auto-installed in production."""
        if self.registry is None:
            return None
        bound = self._resolve_domain(url)
        if not bound or bound != domain:
            return None
        res = self.registry.check_domain_read_only(domain, now=self.clock())
        if not (res.get('known') and res.get('eligible')):
            return None
        return dict(url=url, domain=domain, available=True, at=res.get('observed_at', 0.0))

    def submitted(self, url, action):
        with self.store._lock:
            domain = self._resolve_domain(url) or 'unknown'
            key = 'guard_r1:' + domain
            state = json.loads(self.store.get_setting(key, '{}'))
            if action and state.get('busy_id') == digest(action):
                state.pop('busy_until', None)
                state.pop('busy_id', None)
                state.pop('rotation_binding', None)
                self.store.set_setting(key, json.dumps(state))

    def check(self, url, proof, *, attempt=None, rotation_origin=None, rotation_role=None):
        with self.store._lock:
            try:
                return self._check(url, proof if type(proof) is dict else {}, attempt, rotation_origin, rotation_role)
            except Exception:
                # A guard storage failure must veto sends without breaking inbound polls.
                return dict(allowed=False, reason='GUARD_ERROR')

    def _check(self, url, proof, attempt, rotation_origin, rotation_role):
        db = self.store
        now = self.clock()
        if self.registry is not None:
            self.registry.sync_codex_profiles_from_store(db)
        domain = self._resolve_domain(url)
        orig_domain = self._resolve_domain(rotation_origin) if rotation_origin else None
        key = 'guard_r1:' + (domain or 'unknown')
        state = json.loads(db.get_setting(key, '{}'))
        if 'last_limit' in state:
            state.setdefault('last_limit_at', state.pop('last_limit'))

        def hold(reason, limit_at=None):
            if limit_at is None:
                state['no_evidence_at'] = now
                delay = min(300, max(5, state.get('delay', 0)*2))
                db.log(None, 'GUARD_RETRY', f'{domain} wait={delay}')
            else:
                state['last_limit_at'] = max(limit_at, state.get('last_limit_at', -1))
                delay = 0
            state.update(block=reason, since=state.get('since', now), retry=now+(delay or 5),
                         delay=delay, revision=state.get('revision', 0)+1)

        local = key + ':' + digest(url or '')
        prior = json.loads(db.get_setting(local, '{}'))
        control = digest(db.get_setting('coordinator_last_receipt', '') or '')
        paused = coordinator_execution_paused(db)
        version = proof.get('bridge_version')
        compatible = (version == VERSION and proof.get('caps') == CAPS
                      and proof.get('schema') == 'reasoning_guard_v1')
        model = proof.get('model', '')
        if not isinstance(model, str) or not re.fullmatch(r'(?:(?:chatgpt|gpt-5(?:\.\d+)?) )?instant', model):
            model = 'unknown'
        reason = proof.get('reason')
        if not isinstance(reason, str) or reason not in REASONS | {'OK'}:
            reason = 'UNKNOWN'
        quota = proof.get('quota')
        if not isinstance(quota, str) or quota not in LIMITS | {'NO_VISIBLE_LIMIT'}:
            quota = 'UNKNOWN'
        try:
            fresh = 0 <= now - int(proof.get('checked', 0))/1000 <= 5
        except (TypeError, ValueError, OverflowError):
            fresh = False
        why = None
        if not domain or (rotation_origin and orig_domain != domain):
            why = 'IDENTITY'
        elif not compatible:
            why = 'INCOMPATIBLE'
        elif not fresh or proof.get('origin') != url:
            why = 'STALE'
        elif quota in LIMITS:
            why = quota
            hold(why, None if quota == 'UNKNOWN' else now)
        elif paused:
            why = 'CONTROL'
        elif reason not in ('OK', 'RECHECK_REQUIRED') or model == 'unknown':
            why = reason if reason != 'OK' else 'SELECTOR'
        elif (proof.get('reasoning') != 'instant' or
              (reason == 'OK' and (proof.get('confidence') != 'UI_ONLY' or proof.get('ui') != 'yes'))):
            why = 'INVALID_UI'
        elif now < state.get('retry', 0):
            why = 'BACKOFF'
        else:
            reg_check = (self.registry.check_domain_read_only(domain, now=now)
                         if self.registry is not None else {'known': False, 'eligible': False, 'reason': 'NO_EVIDENCE'})
            if reg_check.get('known') and not reg_check.get('eligible'):
                reg_reason = reg_check.get('reason')
                if reg_reason == 'IDENTITY':
                    why = 'IDENTITY'
                elif reg_reason == 'EXHAUSTED':
                    why = 'EXHAUSTED'
                    hold(why, reg_check.get('observed_at') or state.get('last_limit_at', now))
                else:
                    why = 'NO_EVIDENCE'
                    hold(why)
            else:
                # Observer is a trusted, nonblocking local snapshot reader. No probe.
                try:
                    obs = self.observer(url, domain) if self.observer else None
                    stamp = obs['at']
                    positive = (obs['url'] == url and obs['domain'] == domain and
                                obs['available'] is True and type(stamp) in (float, int) and
                                0 <= self.clock()-stamp <= 10 and stamp > state.get('last_limit_at', -1)
                                and stamp >= state.get('evidence_at', -1))
                except Exception:
                    positive = False
                if not positive:
                    why = 'NO_EVIDENCE'
                    hold(why)
                else:
                    state['evidence_at'] = stamp
                    if state.get('block'):
                        db.log(None, 'GUARD_RECOVER', f'{domain} standby_s={max(0,int(now-state["since"]))}')
                        state['revision'] += 1
                        for field in ('block', 'since', 'delay', 'retry'):
                            state.pop(field, None)
        if paused:
            why = 'CONTROL'
        epoch = digest(str(domain)+':'+str(state.get('revision',0))+':'+control+':'+url+':'+model)
        if attempt is not None and not why:
            if (not attempt or proof.get('epoch') != epoch or proof.get('target') != attempt
                    or proof.get('origin') != url or reason != 'OK'):
                why = 'STALE_GRANT'
            elif rotation_origin:
                record = json.loads(db.get_setting('chat_handover:' + rotation_role, '{}'))
                binding = digest(json.dumps([rotation_role, rotation_origin, url, attempt]))
                ledger_key = 'guard_rotation:' + binding
                reserved = db.get_setting(ledger_key)
                same = (reserved == digest(domain) and state.get('rotation_binding') == binding
                        and state.get('busy_id') == digest(attempt))
                if (record.get('role') != rotation_role or record.get('old_url') != rotation_origin
                        or record.get('project_url') != url or not record.get('prepared')
                        or record.get('binding') != attempt or record.get('rotation_id') != attempt
                        or any(record.get(k) for k in ('submitted', 'done', 'action_fenced'))):
                    why = 'ROTATION_INVALID'
                elif record.get('intent'):
                    if not same or record.get('action_id') != attempt:
                        why = 'ROTATION_UNCERTAIN'
                elif reserved or state.get('busy_until', 0) > now:
                    why = 'BUSY'
                else:
                    # Crash after this write leaves a permanent veto for this exact rotation.
                    db.set_setting(ledger_key, digest(domain))
                    state.update(busy_until=now+5, busy_id=digest(attempt), rotation_binding=binding)
            elif state.get('busy_until', 0) > now:
                why = 'BUSY'
            else:
                state.update(busy_until=now+5, busy_id=digest(attempt))
        label = version if isinstance(version, str) and re.fullmatch(r'[0-9]{1,4}(?:[.][0-9]{1,4}){2,3}', version) else 'unknown'
        event = dict(reason=why or 'READY', model=model, version=label,
                     paused=paused)
        if prior.get('event') != event:
            elapsed = max(0, int(now-prior.get('since',now)))
            db.log(None, 'GUARD_CHANGE', json.dumps(dict(event, domain=domain, proof_reason=reason, proof_quota=quota, previous_seconds=elapsed)))
            db.set_setting(local, json.dumps(dict(event=event, since=now)))
        if domain and db.get_setting(key) != json.dumps(state):
            db.set_setting(key, json.dumps(state))
        return dict(allowed=not why, reason=why, epoch=epoch, caps=CAPS, version=VERSION)
