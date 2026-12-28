"""Read-only READY_ONLY preparation status, never execution authority."""
import json
import time
from pathlib import Path

import execution_authority as authority
import project_mission_handoff as hand
import project_mission_handoff_http as bridge
import project_mission_handoff_marker as marker
import project_mission_handoff_schema as mh
import security_state as host


def wire(clear=False):
    return json.dumps({'stopped':True,'available':False,'pending':None,
                       'fixture':'READY_ONLY','fixture_stop_clear':clear is True,
                       'operational_authority':False},separators=(',',':')).encode('ascii')


def observe(server,session,session_current):
    """Return a positive wire and release fence only after one anchored reader.

    The marker's independent metadata checks are reused, not its HTML or
    presence. No selected project/root/draft/file access; only existing host
    validation (which covers the complete bounded metadata) and fixed SQL.
    """
    try:
        binding=getattr(server,hand._ATTR,None)
        permit=getattr(server,bridge.READ_ATTR,None)
        if type(binding) is not hand.Binding or type(permit) is not hand.ReadPermit:
            return wire(),None
        ga=binding.goal.approval
        approval=binding.approval
        pin=ga.read.pin
        latch=authority._STOP
        path=Path(pin.identity.database)

        def current():
            return (session_current() is True
                    and getattr(server,hand._ATTR,None) is binding
                    and getattr(server,bridge.READ_ATTR,None) is permit
                    and type(permit.expires_ns) is int and permit.expires_ns>time.monotonic_ns()
                    and binding.approval is approval
                    and (approval is None or (type(approval) is hand.Approval
                         and type(approval.expires_ns) is int and approval.expires_ns>time.monotonic_ns()))
                    and binding.goal.approval is ga and ga.read.pin is pin
                    and type(pin) is host.FixturePin and type(pin.mode) is int and pin.mode==2
                    and pin.metadata_policy==host.PROJECT_MISSION_HANDOFF_V1
                    and host._BOUNDED_FIXTURES.get(str(path)) is pin
                    and ga.stop_latch is latch and pin._stop_latch is latch
                    and authority._STOP is latch and not pin._failed
                    and not pin.metadata_stop_observed() and not latch.is_set())

        def metadata_current():
            if not current() or not marker.present(server,session,current):return False
            pin.check(path)
            return current()

        if not metadata_current():return wire(),None
        with host.read_transaction(path,fixture=pin) as db:
            if type(db._before) is not host.SnapshotPair:return wire(),None
            pair=db._before
            anchor=host._anchor_bytes(path)
            if host._decode_anchor(anchor)!=pair:return wire(),None
            control=db.execute('SELECT singleton,stopped FROM control LIMIT 2').fetchall()
            if (len(control)!=1 or control[0]!=(1,0)
                    or any(type(v) is not int for v in control[0])):
                return wire(),None
            mh.empty_ledger(db)
            if not current():return wire(),None
        # The context manager must positively exit and revalidate the
        # catalogue, ledger, metadata and anchor. A changed anchor after
        # that observation is not the same snapshot. No second DB read.
        def release():
            try:
                return (metadata_current()
                        and host._anchor_bytes(path)==anchor
                        and current())
            except Exception:
                return False
        if not release():return wire(),None
        return wire(True),release
    except Exception:
        return wire(),None
