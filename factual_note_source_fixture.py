"""Cooperative source bridge for newly appended explicit local user notes.

V1 project history has only sequence and literal, never a message role or ID.
Do not infer provenance from history, a draft, or an arbitrary model result.
A separate trusted append coordinator supplies a receipt ONLY for a user-note
operation it actually observed before append, after successful CAS append and
on exact independent scoped readback. A trusted current observer resolves the
selected conversation again and binds owner and consent to that receipt. The
receipt is in-process evidence, not cryptographic authentication or a durable
receipt registry; callers must preserve it and never reconstruct it from old
history. There is no live path, DB mutation, HTTP, or operational authority.
The caller serializes source/control changes during this read-only operation.
"""
from dataclasses import dataclass
from hashlib import sha256
import re

from factual_pin_fixture import CurrentSource
from project_scope import ConversationSummary, Message, MAX_MESSAGES, MAX_TEXT


@dataclass(frozen=True, slots=True)
class HistorySnapshot:
    conversation: ConversationSummary
    messages: tuple[Message, ...]


@dataclass(frozen=True, slots=True)
class AppendReceipt:
    owner: object
    operation: str
    user_initiated: bool
    original_text: str
    original_sha256: str
    expected_revision: int
    status: int
    appended_conversation: ConversationSummary
    appended_seq: int
    before: HistorySnapshot
    after: HistorySnapshot


@dataclass(frozen=True, slots=True)
class NoteAuthority:
    owner: object
    project: str
    conversation: str
    current: HistorySnapshot | None
    consented_receipt: AppendReceipt | None
    enabled: bool
    stop: bool
    confirmed: bool


@dataclass(frozen=True, slots=True)
class NoteSourceResult:
    status: str
    source: CurrentSource | None = None
    operational_authority: bool = False


HOLD = NoteSourceResult('HOLD')
_DOMAIN = b'NAZERA:factual:explicit-local-user-note:v1\0'


def _hex(value, size):
    return type(value) is str and re.fullmatch('[a-f0-9]{%d}' % size, value) is not None


def _uint(value, minimum=0, maximum=2**53-1):
    return type(value) is int and minimum <= value <= maximum


def _text(value, cap=MAX_TEXT):
    return (type(value) is str and 0 < len(value) <= cap and '\0' not in value
            and bool(value.strip()) and len(value.encode('utf-8', 'strict')) <= cap)


def _summary(value):
    return (type(value) is ConversationSummary and _hex(value.id, 32)
            and _hex(value.project_id, 32) and _uint(value.revision)
            and _text(value.name, 320) and len(value.name) <= 80)


def _snapshot(value):
    return (type(value) is HistorySnapshot and _summary(value.conversation)
            and type(value.messages) is tuple and len(value.messages) <= MAX_MESSAGES
            and value.conversation.revision >= len(value.messages)
            and all(type(m) is Message and _uint(m.seq, 1, MAX_MESSAGES) and m.seq == i
                    and _text(m.text) for i, m in enumerate(value.messages, 1)))


def _shape(value, keys):
    return (type(value) is dict and len(value) == len(keys)
            and all(type(k) is str for k in value) and set(value) == set(keys))


def snapshot_from_projection(value):
    """Adapt the existing scoped GET projection; never assign any provenance."""
    try:
        if not _shape(value, ('conversation', 'messages')):
            return None
        conv, messages = value['conversation'], value['messages']
        if (not _shape(conv, ('id', 'project_id', 'name', 'revision'))
                or type(messages) is not list or len(messages) > MAX_MESSAGES
                or not all(_shape(m, ('seq', 'text')) for m in messages)):
            return None
        snapshot = HistorySnapshot(ConversationSummary(**conv), tuple(Message(**m) for m in messages))
        return snapshot if _snapshot(snapshot) else None
    except (TypeError, ValueError, UnicodeError):
        return None


def _receipt(receipt):
    if (type(receipt) is not AppendReceipt or receipt.owner is None
            or type(receipt.operation) is not str or receipt.operation != 'EXPLICIT_LOCAL_USER_NOTE'
            or receipt.user_initiated is not True or not _text(receipt.original_text)
            or not _hex(receipt.original_sha256, 64)
            or sha256(receipt.original_text.encode('utf-8')).hexdigest() != receipt.original_sha256
            or not _uint(receipt.expected_revision, maximum=2**53-2)
            or type(receipt.status) is not int or receipt.status != 201
            or not _summary(receipt.appended_conversation) or not _uint(receipt.appended_seq, 1, MAX_MESSAGES)
            or not _snapshot(receipt.before) or not _snapshot(receipt.after)):
        return False
    before, after = receipt.before, receipt.after
    b, a = before.conversation, after.conversation
    return ((b.project_id, b.id, b.name) == (a.project_id, a.id, a.name)
            and b.revision == receipt.expected_revision and a.revision == b.revision + 1
            and receipt.appended_conversation == a
            and receipt.appended_seq == len(before.messages) + 1 == len(after.messages)
            and after.messages == before.messages + (Message(receipt.appended_seq, receipt.original_text),))


def _authorized(state, receipt):
    if (type(state) is not NoteAuthority or state.owner is not receipt.owner
            or state.enabled is not True or state.stop is not False or state.confirmed is not True
            or state.consented_receipt is not receipt or not _hex(state.project, 32)
            or not _hex(state.conversation, 32) or not _snapshot(state.current)):
        return False
    a, current = receipt.after, state.current
    old, new = a.conversation, current.conversation
    return ((state.project, state.conversation) == (old.project_id, old.id)
            == (new.project_id, new.id) and old.name == new.name
            and new.revision >= old.revision + len(current.messages) - len(a.messages)
            and len(current.messages) >= len(a.messages)
            and current.messages[:len(a.messages)] == a.messages)


def resolve_note_source(receipt, observe):
    """Return only a source for the exact trusted receipt/current readback.

    Subsequent append-only notes and draft revisions may advance conversation
    revision; the verified literal's per-message revision remains 1. This
    cannot authenticate a forged trusted receipt, observe a concurrent STOP
    after return, or infer provenance for any unreceipted historical note.
    The trusted caller must route only this exact source and revalidate it at
    the subsequent pin boundary, with independent pin consent.
    """
    try:
        if not _receipt(receipt):
            return HOLD
        state = observe()
        if not _authorized(state, receipt):
            return HOLD
        current = observe()
        if (not _authorized(current, receipt) or current.current != state.current
                or current.project != state.project or current.conversation != state.conversation):
            return HOLD
        p, c, seq = state.project, state.conversation, receipt.appended_seq
        message_id = sha256(_DOMAIN + bytes.fromhex(p) + bytes.fromhex(c)
                            + seq.to_bytes(8, 'big')).hexdigest()[:32]
        return NoteSourceResult('SOURCE_READY', CurrentSource(p, c, message_id, 1,
                                                             'user', receipt.original_text))
    except Exception:
        # Unverifiable evidence or observer errors never disclose source data.
        return HOLD
