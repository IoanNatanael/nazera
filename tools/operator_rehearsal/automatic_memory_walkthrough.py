"""Actual offline protected append -> lexical automatic candidate -> review.

One-command synthetic walkthrough, not a live capture hook or an interactive
authorization port. All note contents, explicit opt-in and separate approval
are fixed example operator actions. Real SQLite close/reopen; three-day
clock is simulated. Reuse existing protected fixture and effect guards.
Correction/forget remain the separate NZ658 rehearsal.
"""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

HERE = Path(__file__).resolve().parent
NOTE = "Prefer o mașină roșie cu jante aurii."
OFF_NOTE = "I prefer a green car."
T0 = 1000000
DAY3 = T0 + 3*86400
QUERY = "mașină jante"


def need(condition):
    if not condition:
        raise ValueError("HOLD_AUTOMATIC_MEMORY")


def digest(raw):
    return sha256(raw).hexdigest()


def append_note(p, note):
    import project_fixture_append_note_http as append
    import project_factual_append_receipt_fixture as appended
    from http_routes import parse
    binding = appended.bind_fixture(p.read, append._bind_fixture(p.read))
    current, _ = p.history()
    route = parse("POST", f"/api/projects/{p.p}/conversations/{p.c}/messages")
    raw = json.dumps({"expected_revision": current.revision, "text": note}).encode()
    intent = appended.UserNoteIntent(route, raw, "EXPLICIT_LOCAL_USER_NOTE", True)
    def observe():
        return appended.AppendAuthority(binding, p.read, intent, p.p, p.c, True,
                                        p.f.latch.is_set(), True)
    retained = appended.append_with_receipt(route, raw, binding, intent, observe)
    need(retained.status == "RECEIPT_READY" and not retained.operational_authority)
    need(p.history()[1][-1].text == note)
    return binding, retained


def capture_note(p, db, receipt_binding, retained, opted_in):
    import factual_automatic_capture_fixture as auto
    binding = auto.bind_fixture(receipt_binding, retained, db)
    intent = auto.AutomaticIntent(binding, T0, opted_in)
    def observe():
        return auto.AutomaticAuthority(binding, p.read, db, p.p, p.c, intent,
                                       opted_in, p.f.latch.is_set(), T0)
    result = auto.automatic_capture(binding, intent, observe)
    need(not result.operational_authority)
    need(auto.automatic_capture(binding, intent, observe).status == "HOLD")
    return result.status


def verified_snapshot(p, db, receipt_binding, retained):
    """Independently resolve original receipt against current protected source."""
    import project_factual_pin_endpoint_fixture as endpoint
    from factual_capture_candidate import SourceSnapshot
    binding = endpoint.bind_fixture(receipt_binding, retained, db)
    def observe():
        return endpoint.SelectionAuthority(binding, p.read, db, p.p, p.c, None,
                                           True, p.f.latch.is_set())
    result = endpoint.selected_source(binding, observe)
    need(result.get("status") == "SOURCE_READY" and result.get("operational_authority") is False)
    source = result["source"]
    need((source["project"], source["conversation"], source["role"], source["text"]) ==
         (p.p, p.c, "user", NOTE))
    return SourceSnapshot(source["message"], source["revision"], "project:"+p.p,
                          source["role"], source["text"])


def preview_context(p, db, serial, *, accepted=(), pending=(), enabled=True):
    """Actual V2 context preview with independent expected byte digest.

    The selected current chat is observed at each approval check; factual
    storage is project-scoped, not chat-scoped. No actual model receives data.
    """
    from factual_preview_v2_fixture import PreviewV2Approval, PreviewV2FixtureAuthority, preview_v2
    from factual_memory_rehearsal import expected_section
    scope = "project:"+p.p
    expected = expected_section(accepted, pending)
    stop = p.f.latch.is_set()
    projects = tuple(sorted(x[0] for x in p.known.values()))
    selection, _ = p.history()
    approval = PreviewV2Approval("factual_preview_fixture_v2", f"{serial*2:032x}",
                                f"{serial*2+1:032x}", db, projects, scope,
                                digest(QUERY.encode()), digest(expected), DAY3, enabled, stop)

    class Authority(PreviewV2FixtureAuthority):
        claimed = False
        def approved_preview(self):
            return approval

        def observe_preview(self):
            current, _ = p.history()
            need(current == selection and "project:"+p.p == scope
                 and p.f.latch.is_set() is stop)
            return replace(approval)

        def claim_turn(self, candidate):
            if candidate is not approval or self.claimed:
                return False
            self.claimed = True
            return True

    owner = Authority()
    db.execute("PRAGMA query_only=1")
    try:
        changes = db.total_changes
        result = preview_v2(owner, approval, db, scope=scope, turn_id=approval.turn_id,
                            query=QUERY, now=DAY3, enabled=enabled, stop=stop)
        need(result.operational_authority is False and changes == db.total_changes)
        if enabled and not stop:
            need(result.status == "DATA_UNTRUSTED" and result.section == expected
                 and result.section_sha256 == digest(expected))
            need(preview_v2(owner, approval, db, scope=scope, turn_id=approval.turn_id,
                            query=QUERY, now=DAY3, enabled=enabled, stop=stop).status == "HOLD")
        else:
            need(result.status == "HOLD" and not hasattr(result, "section"))
        return result
    finally:
        db.execute("PRAGMA query_only=0")


def run(p, path, emit):
    from factual_catalog_fixture import SCHEMA
    from factual_pending_fixture import PREFIX, list_pending
    from factual_pending_review_fixture import accept_pending
    from factual_candidate_review import LiteralApproval
    from factual_store_fixture import read, identity
    from factual_record_codec import FactualRecord, encode
    def pending_rows(db, selected, now):
        result = list_pending(db,scope=selected,now=now,enabled=True,stop=False)
        need(result.status == "PENDING_DATA_UNTRUSTED" and not result.operational_authority)
        return result.records

    p.select("Atlas")
    original_chat = p.c
    scope = "project:"+p.p
    other = "project:"+p.known["Lumen"][0]

    with closing(sqlite3.connect(path)) as db:
        db.execute(SCHEMA)
        off_binding, off_receipt = append_note(p, OFF_NOTE)
        need(capture_note(p, db, off_binding, off_receipt, False) == "HOLD")
        need(pending_rows(db,scope,T0) == ())
        need(read(db,scope=scope,now=T0,enabled=True,stop=False) == ())
        emit("OFF: nota rămâne în istoric; nicio propunere de memorie.")

        receipt_binding, retained = append_note(p, NOTE)
        emit("Notă utilizator: "+NOTE)
        emit("Operator demo: ACTIVEAZĂ capturarea automată.")
        need(capture_note(p, db, receipt_binding, retained, True) == "STORED_PENDING")
        source = verified_snapshot(p, db, receipt_binding, retained)
        expected = FactualRecord(source.message_id,source.revision,scope,"preference",NOTE,
                                 "INFERRED_CANDIDATE",6,T0,T0+7*86400,"active")
        need(pending_rows(db,scope,T0) == (expected,))
        need(read(db,scope=scope,now=T0,enabled=True,stop=False) == ())
        emit("PENDING: preferință 6/10; NU este fapt acceptat.")

    # Real close/reopen; explicitly simulated three-day clock.
    with closing(sqlite3.connect(path)) as db:
        source = verified_snapshot(p, db, receipt_binding, retained)
        snapshot = path.read_bytes()
        preview_context(p, db, 1, pending=(expected,))
        need(path.read_bytes() == snapshot)
        p.select("Lumen")
        preview_context(p, db, 2)
        need(read(db,scope=other,now=DAY3,enabled=True,stop=False) == ()
             and pending_rows(db,other,DAY3) == ())
        emit("În proiectul Lumen: nicio propunere și nicio memorie Atlas.")
        p.select("Atlas")
        need(p.c == original_chat)
        raw = encode(expected)
        args = dict(scope=scope,pending_id=identity(PREFIX+p.p,source.message_id),
                    revision=source.revision,candidate_sha256=digest(raw),current=source,
                    start=0,end=len(NOTE),now=DAY3,enabled=True,stop=False)
        need(accept_pending(db,approval=None,**args).status == "HOLD_AFFIRMATION_REQUIRED")
        emit("După 3 zile simulate și redeschidere: propunerea exactă persistă; confirmare necesară.")
        # Separate synthetic operator confirmation of reviewed exact text.
        approval = LiteralApproval(digest(raw),digest(source.text.encode()),0,len(NOTE),
                                   DAY3,DAY3+60)
        emit("Operator demo: CONFIRMĂ literalul exact.")
        need(verified_snapshot(p,db,receipt_binding,retained) == source)
        result = accept_pending(db,approval=approval,**args)
        need(result.status == "ACCEPTED_AND_RETIRED" and not result.operational_authority)
        accepted = replace(expected,provenance="USER_REPORTED")
        need(read(db,scope=scope,now=DAY3,enabled=True,stop=False) == (accepted,))
        need(pending_rows(db,scope,DAY3) == ())
        need(accept_pending(db,approval=approval,**args).status == "HOLD_PENDING_UNAVAILABLE")
        emit("Acceptat atomic, propunerea retrasă; repetarea nu dublează.")

    with closing(sqlite3.connect(path)) as db:
        need(read(db,scope=scope,now=DAY3,enabled=True,stop=False) == (accepted,))
        p.c = p.store.create_conversation(p.p,"Conversație nouă memorie demo").id
        need(p.c != original_chat and p.history()[1] == ())
        returned = preview_context(p, db, 3, accepted=(accepted,))
        data = json.loads(returned.section)
        need(len(data["accepted"]["records"]) == 1 and not data["pending"]["records"])
        emit("Conversație nouă Atlas: contextul factual recuperează exact: "+
             data["accepted"]["records"][0]["value"])
        p.select("Lumen")
        preview_context(p, db, 4)
        emit("Lumen: niciun fapt din Atlas.")
        p.select("Atlas")
        preview_context(p, db, 5, enabled=False)
        p.stop()
        preview_context(p, db, 6)
        emit("OFF și STOP: context refuzat, fără reluare.")
        need(db.execute("SELECT COUNT(*) FROM chunks").fetchone() == (1,))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if (argv != ["--walkthrough"] or os.name != "posix" or os.geteuid() == 0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower() != "restricted"):
        print("HOLD_AUTOMATIC_MEMORY",file=sys.stderr)
        return 3
    sys.path.insert(0,str(HERE))
    from controlled_project_preview import _deny_effects, _session
    sys.addaudithook(_deny_effects)
    try:
        if hasattr(sys.stdout,"reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print("NAZERA · MEMORIE AUTOMATĂ DEMO SINTETICĂ · HOLD_CURRENT_START")
        with _session() as p, tempfile.TemporaryDirectory(prefix="nz661-memory-",dir="/tmp") as name:
            run(p,Path(name)/"memory.sqlite",lambda line:print(line,flush=True))
        need(not Path(name).exists())
        print("PASS_AUTOMATIC_MEMORY | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except Exception:
        print("HOLD_AUTOMATIC_MEMORY",file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
