"""Detached cooperative presentation gate; no UI or archive reader.

Trusted in-process host only. Lifecycle invalidation is cooperative.
Previously returned immutable snapshots cannot be recalled.
"""
from dataclasses import dataclass
import threading

from tools.operator_rehearsal.archive_review import (
    ArchiveReview,
    HistoricalView,
    Member,
    ReviewReply,
    open_review,
)


_NAMES = (
    "curve.csv",
    "curve.svg",
    "report.md",
    "verification.json",
)


@dataclass(frozen=True, slots=True)
class Presentation:
    state: str
    message: str
    view: HistoricalView | None = None
    member: Member | None = None
    operational_authority: bool = False
    persistence: str = "NOT_CLAIMED"
    termination: str = "NOT_CLAIMED"


HOLD = Presentation(
    "HOLD_ARCHIVE", "Rezultat indisponibil."
)
READY = Presentation(
    "READY", "Deschide rezultatul istoric."
)
PENDING = Presentation(
    "PENDING", "Se verifică arhiva..."
)
STOPPED = Presentation(
    "STOP_REQUESTED",
    "STOP local solicitat. Rezultatul nu mai este disponibil.",
)
CLOSED = Presentation(
    "CLOSED", "Sesiune locală închisă."
)


class ArchivePresentation:
    """One trusted host-owned presentation, without reset.

    No public reply/snapshot injection interface. Publication is performed
    only for the reply returned by the internally bound ArchiveReview.

    The host must report lifecycle loss through invalidate(), and must
    call snapshot() at each presentation boundary. This is not continuous
    idle revocation or a cross-process delivery guarantee.
    """

    def __init__(self, owner, permit):
        self._lock = threading.Lock()
        self._owner = owner
        self._permit = permit
        self._review = open_review(owner, permit)
        self._generation = 0
        self._busy = False
        self._opened = False
        self._terminal = type(self._review) is not ArchiveReview
        self._snapshot = HOLD if self._terminal else READY

    def _invalidate_locked(self, status=HOLD):
        self._generation += 1
        self._terminal = True
        self._opened = False
        self._snapshot = status

    def _current_locked(self):
        """Reuse the actual callback-free controller release fence.

        Host/controller/shelf identities must match exactly.
        The existing fence supplies permit PID, expiry validity,
        latch, controller and shelf blocked/closed checks.

        No filesystem access or owner.observe_read().
        """
        if self._terminal:
            return False

        try:
            r = self._review
            p = self._permit

            if not (
                type(r) is ArchiveReview
                and r._owner is self._owner
                and r._permit is p
                and r._shelf._owner is self._owner
                and r._shelf._p is p
            ):
                return False

            r._release_fence()
            return True

        except Exception:
            return False

    def invalidate(self):
        """Trusted host reports loss, drift, hide, expiry or unknown state.

        No archive I/O, owner observation, retry or backend STOP claim.
        """
        with self._lock:
            self._invalidate_locked()
            return self._snapshot

    def snapshot(self):
        """Explicit trusted host presentation/time boundary."""
        with self._lock:
            if not self._terminal and not self._current_locked():
                self._invalidate_locked()
            return self._snapshot

    def _finish(self, op):
        # No currentness/owner checks before STOP.
        # The real shared shelf latch is set first.
        with self._lock:
            if self._review is None:
                self._invalidate_locked()
                return self._snapshot

            if op == "STOP":
                try:
                    self._permit.latch.set()
                except Exception:
                    self._invalidate_locked()
                    return self._snapshot

            self._invalidate_locked()
            generation = self._generation

        # STOP/CLOSE do not wait for an outstanding data command.
        try:
            reply = self._review.command(op)
        except Exception:
            reply = None

        with self._lock:
            if generation != self._generation:
                return self._snapshot

            if type(reply) is ReviewReply:
                if (
                    op == "STOP"
                    and reply.state == "STOP_REQUESTED"
                    and reply.local_stop is True
                    and reply.persistence == "NOT_CLAIMED"
                    and reply.termination == "NOT_CLAIMED"
                    and reply.operational_authority is False
                    and reply.view is None
                    and reply.member is None
                    and reply.body is None
                ):
                    self._snapshot = STOPPED

                elif (
                    op == "CLOSE"
                    and reply.state == "CLOSED"
                    and reply.view is None
                    and reply.member is None
                    and reply.body is None
                    and reply.operational_authority is False
                ):
                    self._snapshot = CLOSED

            return self._snapshot

    def command(self, op, name=None):
        """One explicit command; no prefetch, replay or automatic retry."""
        if type(op) is str and op in ("STOP", "CLOSE") and name is None:
            return self._finish(op)

        with self._lock:
            if self._terminal:
                return self._snapshot

            if not self._current_locked() or self._busy:
                self._invalidate_locked()
                return self._snapshot

            allowed = type(op) is str and (
                (op == "OPEN" and name is None and not self._opened)
                or (op == "RESULT" and name is None and self._opened)
                or (
                    op == "READ"
                    and self._opened
                    and type(name) is str
                    and name in _NAMES
                    and self._snapshot.view is not None
                    and name in tuple(
                        m.name for m in self._snapshot.view.attachments
                    )
                )
            )

            if not allowed:
                self._invalidate_locked()
                return self._snapshot

            self._generation += 1
            generation = self._generation
            self._busy = True
            self._snapshot = PENDING

        reply = None
        try:
            reply = self._review.command(op, name)
        except Exception:
            pass

        with self._lock:
            self._busy = False

            # Never publish an invalidated or superseded reply.
            if generation != self._generation or self._terminal:
                return self._snapshot

            if not self._current_locked():
                self._invalidate_locked()
                return self._snapshot

            if (
                type(reply) is not ReviewReply
                or reply.operational_authority is not False
                or reply.local_stop is not False
            ):
                self._invalidate_locked()
                return self._snapshot

            if (
                op in ("OPEN", "RESULT")
                and reply.state == "HISTORICAL_SYNTHETIC_RESULT_ONLY"
                and type(reply.view) is HistoricalView
                and reply.view.operational_authority is False
                and reply.view.measured is False
                and reply.member is None
                and reply.body is None
            ):
                self._opened = True
                self._snapshot = Presentation(
                    reply.state,
                    "Rezultat istoric sintetic",
                    view=reply.view,
                )

            elif (
                op == "READ"
                and reply.state == "MEMBER_READ_ONLY"
                and reply.view is None
                and type(reply.member) is Member
                and reply.member.name == name
                and type(reply.body) is bytes
            ):
                # Keep only verified metadata. No retained reply/body.
                self._snapshot = Presentation(
                    reply.state,
                    "Atașament istoric verificat.",
                    member=reply.member,
                )
            else:
                self._invalidate_locked()

            return self._snapshot
