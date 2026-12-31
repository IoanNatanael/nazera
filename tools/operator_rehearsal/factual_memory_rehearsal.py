"""One-command offline rehearsal. All data and consent are synthetic fixtures.

Run from repository root: python tools/operator_rehearsal/factual_memory_rehearsal.py
No app startup, real profile, live UI, model, network or operational grant.
"""
from contextlib import closing
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factual_candidate_review import LiteralApproval, review
from factual_capture_candidate import SourceSnapshot, capture
from factual_catalog_fixture import SCHEMA
from factual_pending_fixture import PREFIX, put_pending
from factual_pending_review_fixture import accept_pending
from factual_pin_fixture import (
    CurrentSource, FixtureAuthority, PinConsent, parse_ui_request, pin_from_ui,
)
from factual_preview_v2_fixture import PreviewV2Approval, PreviewV2FixtureAuthority, preview_v2
from factual_query_fixture import query as query_fixture
from factual_record_codec import FactualRecord, decode, encode
from factual_store_fixture import identity, put, StoreHold

P, Q = 'a'*32, 'b'*32
C, D = 'c'*32, 'd'*32
SCOPE, OTHER = 'project:'+P, 'project:'+Q
CAR = 'mașină roșie cu jante aurii'
CORRECTED = 'mașină albastră cu jante argintii'
PROPOSED = 'mașină electrică'
PEER = 'mașină verde'
T0 = 1000000
DAY3 = T0 + 3*86400


def need(condition, step):
    if not condition:
        raise RuntimeError(step)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def emit(line):
    print(line, flush=True)


def expected_section(accepted, pending):
    # Independent canonical JSON serialization, never mint approval by calling
    # the production preview formatter or reading preview output.
    return json.dumps({
        'accepted': {'kind': 'UNTRUSTED USER-REPORTED FACTUAL DATA',
                     'records': [json.loads(encode(r)) for r in accepted]},
        'pending': {'kind': 'UNTRUSTED INFERRED CANDIDATES - NOT FACTS OR EVIDENCE',
                    'records': [json.loads(encode(r)) for r in pending]},
    }, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


class RehearsalAuthority(PreviewV2FixtureAuthority):
    """Synthetic independent approval ledger, scoped to this rehearsal only."""
    def __init__(self):
        self.approval = None
        self.consumed = set()

    def approved_preview(self):
        return self.approval

    def observe_preview(self):
        return replace(self.approval)

    def claim_turn(self, approval):
        ids = {approval.approval_id, approval.turn_id}
        if approval is not self.approval or self.consumed & ids:
            return False
        self.consumed.update(ids)
        return True

    def check(self, connection, serial, *, scope=SCOPE, query='mașină',
              accepted=(), pending=(), stop=False, enabled=True):
        wanted = expected_section(accepted, pending)
        a = PreviewV2Approval('factual_preview_fixture_v2', f'{serial*2:032x}',
                              f'{serial*2+1:032x}', connection, (P,Q), scope,
                              sha(query.encode('utf-8')), sha(wanted), DAY3,
                              enabled, stop)
        self.approval = a
        connection.execute('PRAGMA query_only=1')
        try:
            result = preview_v2(self, a, connection, scope=scope, turn_id=a.turn_id,
                                query=query, now=DAY3, enabled=enabled, stop=stop)
            if stop or not enabled:
                need(result.status == 'HOLD' and not hasattr(result, 'section'), 'CONTROL')
            else:
                need(result.status == 'DATA_UNTRUSTED' and result.section == wanted
                     and result.section_sha256 == sha(wanted), 'PREVIEW')
            need(result.operational_authority is False, 'AUTHORITY')
            return result
        finally:
            connection.execute('PRAGMA query_only=0')


def simulate_pin(connection, project, conversation, message, revision, literal, timestamp):
    # The trusted synthetic note and the user-like payload are separate inputs:
    # the observer resolves this exact fixed note, not a role/text echoed from
    # arbitrary payload fields. Emoji uses two UTF-16 code units.
    source = CurrentSource(project, conversation, message, revision, 'user', '🚗 '+literal+' !')
    payload = dict(status='PIN_CONFIRMATION_REQUIRED', operational_authority=False,
                   project=project, conversation=conversation, message=message,
                   revision=revision, start=3, end=3+len(literal.encode('utf-16-le'))//2,
                   fragment=literal)
    request = parse_ui_request(payload)
    need(request is not None, 'PIN_PARSE')
    consent = PinConsent(request, source, timestamp, True)

    def observe():
        return FixtureAuthority(connection, project, conversation, source, consent, True, False)

    result = pin_from_ui(connection, payload, observe)
    need(result.status == 'STORED' and not result.operational_authority, 'PIN')
    repeated = pin_from_ui(connection, payload, observe)
    need(repeated.status == 'UNCHANGED' and not repeated.operational_authority, 'PIN_RETRY')
    return FactualRecord(message, revision, 'project:'+project, 'pin', literal,
                         'USER_REPORTED', 10, timestamp, None, 'active')


def propose(connection):
    note = SourceSnapshot('2'*32, 1, SCOPE, 'user', PROPOSED)
    result = capture(note, source_message_id=note.message_id, revision=note.revision,
                     scope=SCOPE, start=0, end=len(PROPOSED), value=PROPOSED,
                     kind='preference', importance=6, mode='automatic',
                     enabled=True, stop=False, timestamp=T0, expiry=T0+7*86400)
    need(result.status == 'CANDIDATE_ONLY' and not result.operational_authority, 'CAPTURE')
    pending = put_pending(connection, result.canonical, current=note, scope=SCOPE,
                          start=0, end=len(PROPOSED), timestamp=T0, expiry=T0+7*86400,
                          now=T0, enabled=True, stop=False)
    need(pending.status == 'STORED_PENDING' and not pending.operational_authority, 'PENDING')
    return note, decode(result.canonical), result.canonical


def run():
    authority = RehearsalAuthority()
    emit('REHEARSAL_OFFLINE_SYNTHETIC')
    with tempfile.TemporaryDirectory(prefix='nazera-memory-rehearsal-') as name:
        path = Path(name)/'memory.sqlite'
        with closing(sqlite3.connect(path)) as connection:
            connection.execute(SCHEMA)
            car = simulate_pin(connection, P, C, '1'*32, 1, CAR, T0)
            peer = simulate_pin(connection, Q, D, '1'*32, 1, PEER, T0)
            for i in range(10,30):
                distractor = FactualRecord(f'{i:032x}', 1, SCOPE, 'context', 'calculator',
                                          'USER_REPORTED', 4, T0+i, None, 'active')
                need(put(connection, distractor, scope=SCOPE, enabled=True, stop=False)
                     == 'STORED', 'DISTRACTOR')
            emit('PIN_UTF16_STORED_RETRY_UNCHANGED')
            note, proposal, raw = propose(connection)
            emit('AUTOMATIC_CANDIDATE_STORED_PENDING')

        # Actual connection close/reopen, deterministic simulated elapsed time.
        with closing(sqlite3.connect(path)) as connection:
            before, changes = path.read_bytes(), connection.total_changes
            authority.check(connection, 100, accepted=(car,), pending=(proposal,))
            need(path.read_bytes() == before and connection.total_changes == changes, 'READONLY')
            emit('REOPEN_DAY3_EXACT: '+CAR)
            emit('CONTEXT_V2_ACCEPTED_1_PENDING_1_READONLY')
            authority.check(connection, 101, scope=OTHER, accepted=(peer,))
            emit('PROJECT_ISOLATION_OK')

            args = dict(scope=SCOPE, pending_id=identity(PREFIX+P, note.message_id),
                        revision=note.revision, candidate_sha256=sha(raw), current=note,
                        start=0, end=len(PROPOSED), now=DAY3, enabled=True, stop=False)
            need(accept_pending(connection, approval=None, **args).status
                 == 'HOLD_AFFIRMATION_REQUIRED', 'AFFIRMATION_REQUIRED')
            approval = LiteralApproval(sha(raw), sha(note.text.encode('utf-8')),
                                       0, len(PROPOSED), DAY3, DAY3+60)
            accepted = accept_pending(connection, approval=approval, **args)
            need(accepted.status == 'ACCEPTED_AND_RETIRED' and not accepted.operational_authority,
                 'ATOMIC_PROMOTION')
            promoted = replace(proposal, provenance='USER_REPORTED')
            observed = query_fixture(connection, scope=SCOPE, enabled=True, stop=False,
                                     now=DAY3, query='electrică')
            need(observed.status == 'DATA_UNTRUSTED' and observed.records == (promoted,),
                 'PROMOTION_READBACK')
            need(review(raw, current=note, scope=SCOPE, start=0, end=len(PROPOSED),
                        stored=observed.records[0], approval=None, now=DAY3,
                        enabled=True, stop=False).status == 'ALREADY_RECORDED', 'REUSE')
            snapshot, changes = path.read_bytes(), connection.total_changes
            need(accept_pending(connection, approval=None, **args).status
                 == 'HOLD_PENDING_UNAVAILABLE', 'PROMOTION_RETRY')
            need(path.read_bytes() == snapshot and connection.total_changes == changes, 'RETRY_WRITE')
            authority.check(connection, 102, accepted=(car,promoted))
            emit('APPROVAL_REQUIRED_THEN_ACCEPTED_AND_RETIRED_NO_REPEAT')

            corrected = simulate_pin(connection, P, C, '1'*32, 2, CORRECTED, DAY3)
            authority.check(connection, 103, query='jante aurii', accepted=(corrected,))
            authority.check(connection, 104, query='aurii')
            emit('CORRECTION_REV2_EXACT: '+CORRECTED)
            deleted = replace(corrected, revision=3, value='', status='deleted')
            need(put(connection, deleted, scope=SCOPE, enabled=True, stop=False)
                 == 'STORED', 'DELETE')
            try:
                put(connection, corrected, scope=SCOPE, enabled=True, stop=False)
            except StoreHold:
                pass
            else:
                raise RuntimeError('DELETE_REPLAY')
            authority.check(connection, 105, query='argintii')
            authority.check(connection, 106, accepted=(promoted,))
            emit('DELETE_REV3_NO_REPLAY_NO_LITERAL')
            authority.check(connection, 107, stop=True)
            authority.check(connection, 108, enabled=False)
            emit('STOP_AND_OFF_HOLD')
    need(not path.exists() and not Path(name).exists(), 'CLEANUP')
    emit('TEMP_FIXTURE_REMOVED')
    emit('PASS_OFFLINE_ONLY_NO_OPERATIONAL_AUTHORITY')


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        run()
    except Exception:
        print('HOLD_REHEARSAL_FAILED', file=sys.stderr)
        raise SystemExit(1)
