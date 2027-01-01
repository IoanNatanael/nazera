"""Interactive offline, synthetic project memory management; no live port.

Uses existing protected project appendix/receipt/pin and factual SQLite
records. A cooperating fixture controller owns the selected project, STOP
latch, one-shot explicit correction/forget confirmation and connection.
A correction is a new revision of a factual record, NEVER of its history
message. Forget is logical tombstoning, not forensic erase or history deletion.
"""
from contextlib import closing
from dataclasses import dataclass, field, replace
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
NOTE = "mașină roșie cu jante aurii"
CORRECTION = "mașină albastră cu jante argintii"
PEER = "mașină verde cu jante negre"
WALK = "i\nc\nn\ni\nc\ny\ni\np\ni\np\nf\ny\ni\nr\ns\nc\ni\nq\n"
MENU = "i Inspectează | c Propune corecție | f Propune uitare | y Confirmă | n Anulează | p Schimbă proiect | r Redeschide memorie | s STOP fixture | q Închide"


@dataclass(frozen=True, slots=True)
class Change:
    operation: str
    project: str
    generation: int
    original: object = field(repr=False)
    replacement: object = field(repr=False)
    _claimed: threading.Event = field(default_factory=threading.Event, repr=False, compare=False)


class MemoryConsole:
    """Fixed synthetic operator actions; no arbitrary input nor new live authority."""
    def __init__(self, preview, path):
        import factual_store_fixture as store
        import factual_pin_fixture as pin
        from factual_catalog_fixture import SCHEMA
        from factual_record_codec import FactualRecord, encode
        self.store, self.pin, self.record, self.encode = store, pin, FactualRecord, encode
        self.preview = preview
        self.path = path
        self.db = sqlite3.connect(path)
        try:
            self.db.execute(SCHEMA)
            self.generation, self.pending = 0, None
            self.uncertain = False
            self.known = {}
            for name, note in (("Atlas", NOTE), ("Lumen", PEER)):
                preview.select(name)
                self.known[name] = self._seed(note)
            preview.select("Atlas")
        except Exception:
            self.db.close()
            raise

    def close(self):
        self.pending = None
        self.db.close()

    def _active(self):
        return not self.uncertain and not self.preview.f.latch.is_set() and not self.preview.f.pin.metadata_stop_observed()

    def _seed(self, note):
        import project_fixture_append_note_http as append
        import project_factual_append_receipt_fixture as receipt
        import project_factual_pin_endpoint_fixture as endpoint
        from http_routes import parse
        p = self.preview
        binding = receipt.bind_fixture(p.read, append._bind_fixture(p.read))
        old, _ = p.history()
        route = parse("POST", f"/api/projects/{p.p}/conversations/{p.c}/messages")
        raw = json.dumps({"expected_revision":old.revision,"text":note}).encode()
        intent = receipt.UserNoteIntent(route, raw, "EXPLICIT_LOCAL_USER_NOTE", True)
        retained = receipt.append_with_receipt(route, raw, binding, intent,
            lambda:receipt.AppendAuthority(binding,p.read,intent,p.p,p.c,True,not self._active(),True))
        bound = endpoint.bind_fixture(binding, retained, self.db)
        def selection(intent=None):
            return endpoint.SelectionAuthority(bound,p.read,self.db,p.p,p.c,intent,True,not self._active())
        projected = endpoint.selected_source(bound, selection)
        source = self.pin.CurrentSource(**projected["source"])
        payload = dict(status="PIN_CONFIRMATION_REQUIRED",project=p.p,conversation=p.c,
            message=source.message,revision=source.revision,start=0,end=len(note.encode("utf-16-le"))//2,
            fragment=note,operational_authority=False)
        consent = self.pin.PinConsent(self.pin.parse_ui_request(payload),source,1,True)
        independent = endpoint.PinIntent(bound,consent)
        result = endpoint.selected_pin(bound,payload,independent,lambda:selection(independent))
        if result != {"status":"STORED","operational_authority":False}:
            raise ValueError("HOLD")
        return source.message

    def _scope(self):
        p = self.preview
        if not self._active() or not self.pin._fixture_schema(self.db):
            raise ValueError("HOLD")
        if p.known[p.name] != (p.p,p.c) or p.store.open_project(p.p).name != p.name:
            raise ValueError("HOLD")
        view,_ = p.history()
        if (view.project_id,view.id)!=(p.p,p.c):
            raise ValueError("HOLD")
        return "project:"+p.p

    def _row(self, scope):
        key = self.store.scope_key(scope)
        identity = self.store.identity(key,self.known[self.preview.name])
        rows = self.db.execute("SELECT id,source,content,vector,ts FROM chunks WHERE id=? AND space=? AND scope=?",
                               (identity,self.store.SPACE,key)).fetchall()
        if len(rows)!=1:
            raise ValueError("HOLD")
        item=self.store.unpack(rows[0],scope,key)
        if item.provenance!="USER_REPORTED" or item.kind!="pin" or item.expiry is not None:
            raise ValueError("HOLD")
        return item

    def inspect(self):
        try:
            scope=self._scope()
            item=self._row(scope)
            active=self.store.read(self.db,scope=scope,enabled=True,stop=False,now=100)
            if self._scope()!=scope:
                raise ValueError("HOLD")
            if item.status=="deleted" and active==():
                return "Memorie activă: goală · uitare logică verificată."
            if active!=(item,) or item.status!="active":
                raise ValueError("HOLD")
            return f"Memorie activă · revizie {item.revision} · declarat de utilizator: {item.value}"
        except Exception:
            return "HOLD: inspectarea nu este disponibilă."

    def propose(self, operation):
        self.pending=None
        try:
            scope=self._scope()
            old=self._row(scope)
            if old.status!="active" or self.preview.name!="Atlas" or operation not in ("CORRECT","FORGET"):
                raise ValueError("HOLD")
            if operation=="CORRECT" and old.value!=NOTE:
                raise ValueError("HOLD")
            value = CORRECTION if operation=="CORRECT" else ""
            status = "active" if operation=="CORRECT" else "deleted"
            replacement=replace(old,value=value,status=status,revision=old.revision+1,timestamp=old.timestamp+1)
            self.encode(replacement)
            self.pending=Change(operation,self.preview.p,self.generation,old,replacement)
            if operation=="CORRECT":
                return f"Corecție propusă: {old.value} → {value}. Confirmă cu y sau anulează cu n."
            return f"Uitare logică propusă: {old.value}. Nota din istoric rămâne. Confirmă cu y sau anulează cu n."
        except Exception:
            return "HOLD: nicio modificare propusă."

    def confirm(self):
        intent=self.pending
        self.pending=None
        attempted=False
        try:
            if type(intent) is not Change or intent._claimed.is_set():
                raise ValueError("HOLD")
            intent._claimed.set()
            scope=self._scope()
            if ((self.preview.p,self.generation)!=(intent.project,intent.generation)
                    or self.preview.name!="Atlas" or self._row(scope)!=intent.original
                    or intent.original.status!="active"
                    or intent.original.value not in (NOTE,CORRECTION)
                    or (intent.operation=="CORRECT" and intent.original.value!=NOTE)):
                raise ValueError("HOLD")
            expected=replace(intent.original,revision=intent.original.revision+1,
                timestamp=intent.original.timestamp+1,
                value=CORRECTION if intent.operation=="CORRECT" else "",
                status="active" if intent.operation=="CORRECT" else "deleted")
            if intent.operation not in ("CORRECT","FORGET") or expected!=intent.replacement:
                raise ValueError("HOLD")
            if self._scope()!=scope:
                raise ValueError("HOLD")
            attempted=True
            result=self.store.put(self.db,expected,scope=scope,enabled=True,stop=False)
            if self._scope()!=scope or result!="STORED" or self._row(scope)!=expected:
                raise ValueError("UNCERTAIN")
            observed=self.store.read(self.db,scope=scope,enabled=True,stop=False,now=100)
            if observed!=((expected,) if expected.status=="active" else ()) or self._scope()!=scope:
                raise ValueError("UNCERTAIN")
            return "SAVED_VERIFIED · "+("Corecție recitită." if intent.operation=="CORRECT" else "Uitare logică verificată; nu este ștergere fizică.")
        except Exception:
            if attempted:
                self.uncertain=True
                return "UNCERTAIN: efect posibil; fără repetare."
            return "HOLD: nu s-a confirmat modificarea."

    def cancel(self):
        self.pending=None
        return "Selecție anulată."

    def switch(self):
        self.pending=None;self.generation+=1
        if not self._active():
            return "HOLD: selecție blocată."
        self.preview.select("Lumen" if self.preview.name=="Atlas" else "Atlas")
        return "Proiect selectat: "+self.preview.name

    def reopen(self):
        self.pending=None;self.generation+=1
        if not self._active():
            return "HOLD: redeschidere blocată."
        self.db.close()
        self.db=sqlite3.connect(self.path)
        self._scope()
        return "SQLite redeschis · "+self.inspect()

    def stop(self):
        self.pending=None;self.generation+=1
        self.preview.stop()
        return "STOP fixture · fără reluare."

    def run(self, stream, emit):
        from controlled_project_preview import _line
        emit(MENU)
        actions={"i":self.inspect,"c":lambda:self.propose("CORRECT"),"f":lambda:self.propose("FORGET"),
            "y":self.confirm,"n":self.cancel,"p":self.switch,"r":self.reopen,"s":self.stop}
        for _ in range(64):
            emit("Selectat: "+self.preview.name+" | comandă:")
            cmd=_line(stream)
            if cmd=="q": return
            emit(actions[cmd]() if cmd in actions else "Comandă necunoscută.")
        raise ValueError("HOLD")


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if (argv not in (["--walkthrough"],["--preview"]) or os.name!="posix" or os.geteuid()==0
        or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
        or "RSA_DATA" in os.environ
        or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower()!="restricted"
        or (argv==["--preview"] and not sys.stdin.isatty())):
        print("HOLD_MEMORY_PREVIEW",file=sys.stderr);return 3
    sys.path.insert(0,str(HERE))
    from controlled_project_preview import _deny_effects, _session
    sys.addaudithook(_deny_effects)
    try:
        print("NAZERA · MEMORIE FIXTURE SINTETICĂ · HOLD_CURRENT_START")
        with _session() as preview, tempfile.TemporaryDirectory(prefix="nz658-memory-",dir="/tmp") as name:
            path=Path(name)/"memory.sqlite"
            with closing(MemoryConsole(preview,path)) as console:
                console.run(io.StringIO(WALK) if argv==["--walkthrough"] else sys.stdin,
                            lambda line:print(line,flush=True))
        if Path(name).exists():
            raise ValueError("HOLD")
        print("PASS_MEMORY_PREVIEW | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except Exception:
        print("HOLD_MEMORY_PREVIEW",file=sys.stderr);return 3


if __name__=="__main__":
    raise SystemExit(main())
