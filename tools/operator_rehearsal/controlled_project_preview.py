"""Explicit disposable POSIX preview; current live product startup stays HOLD.

This CLI uses the actual protected fixture store and accepted file adapters.
The cooperating fixture owner is not a native owner or operational authority.
Only fixed synthetic text, roots and file names are exposed. No app import,
listener, inference, real profile, credential access, or retained data.
"""
import argparse
from contextlib import contextmanager, ExitStack
import hashlib
import io
import os
from pathlib import Path
import stat
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
MENU = ("1 Proiecte | 2 Conversații | 3 Deschide conversație | "
        "4 Istoric | 5 Conversație nouă | 6 Salvează ciornă demo | "
        "7 Adaugă notă demo | 8 Fișiere | 9 Citește fișier demo | "
        "s STOP fixture | q Închide")
NOTE = "Notă demo: verificarea a fost efectuată offline."
DRAFT = "Ciornă demo: verifică următorul pas."
SEED = {"Atlas": ("alpha", "Atlas: observație inițială.", "Atlas: 12 V.\n"),
        "Lumen": ("beta", "Lumen: observație inițială.", "Lumen: 24 V.\n")}
FORBIDDEN_MODULES = {"app", "engine", "autonomous_engine", "external_providers",
                     "gemini_api", "quotas", "credentials"}
WALKTHROUGH = "1\n1\n4\n5\n6\n7\n4\n8\n9\n1\n2\n4\n9\ns\n7\nq\n"


class PreviewHold(RuntimeError):
    pass


def need(value):
    if not value:
        raise PreviewHold("HOLD_CONTROLLED_PREVIEW")


def _deny_effects(event, args):
    # This process is not a general sandbox; independently block Python's
    # audited network/listener and external-process paths before imports.
    if event == "import" and args and args[0].split(".", 1)[0] in FORBIDDEN_MODULES:
        raise PermissionError("offline fixture module")
    if (event.startswith("socket.") or event in
            {"subprocess.Popen", "os.system", "os.posix_spawn", "os.spawn",
             "os.exec", "os.startfile", "webbrowser.open", "urllib.Request"}):
        raise PermissionError("offline fixture")


def _imports():
    sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
    import execution_authority as authority
    import export_guard
    import profile_guard
    import project_file_tree_fixture as tree
    import project_file_text_preview_fixture as text
    import project_memory_scope as pm
    import project_read_only_http as read_http
    import security_state as host
    import storage_paths
    from project_native_transaction_owner import ProtectedFixtureStore
    from project_scope import ScopeError
    from test_project_metadata_bounds import BoundedFixture
    from test_project_file_tree_fixture import Roots, Owner, Server, identity, proof
    from test_project_file_text_preview_fixture import FileOwner, independent_leaf
    from unittest.mock import patch
    return locals()


class Preview:
    def __init__(self, base, f, parts, boundary):
        for key, value in parts.items():
            setattr(self, key, value)
        self.f = f
        self.roots = self.Roots(base)
        (base / "projects").mkdir()
        self.boundary = boundary
        self.store = self.ProtectedFixtureStore(f.pin, self.roots,
                                               (self.roots.verify("excluded"),))
        self.known = {}
        self.files = {}
        for name, (key, initial, literal) in SEED.items():
            root = self.roots.paths[key]
            root.mkdir()
            path = root / "date-demo.txt"
            raw = literal.encode("utf-8")
            path.write_bytes(raw)
            self.files[name] = (root, raw)
            p = self.store.create_project(name, key).id
            c = self.store.create_conversation(p, "Jurnal demo").id
            self.store.append_message(p, c, 0, initial)
            self.known[name] = (p, c)
        self.read = self.read_http._bind_fixture(self.store)
        self.server = self.Server()  # identity token only; no socket class
        self.server._project_read_only_fixture = self.read
        self.generation = uuid.uuid4().hex
        self.select("Atlas")

    def select(self, name):
        self.name = name
        self.p, self.c = self.known[name]
        need(self.store.open_project(self.p).name == name)

    def history(self):
        view, messages = self.store.read_conversation(self.p, self.c)
        need(view.project_id == self.p and view.id == self.c)
        return view, messages

    def _tree_ticket(self):
        root, _ = self.files[self.name]
        view, _ = self.history()
        approval = self.tree.FileTreeApproval(
            uuid.uuid4().hex, self.server, self.read, self.store._lease,
            self.f.observe(), self.generation, self.roots, self.store._exclusions,
            self.f.latch, self.p, self.c, view.revision, self.f.pair(),
            hashlib.sha256(self.f.marker.read_bytes()).hexdigest(),
            self.proof(root), "", (self.identity(root),))
        return self.Owner(approval, self.boundary), approval, view.revision

    def list_files(self):
        owner, approval, rev = self._tree_ticket()
        result = self.tree.list_directory(owner, approval, self.p, self.c, rev, "")
        need(type(result) is self.tree.FileTree and not result.operational_authority)
        need(len(result.entries) == 1 and result.entries[0].name == "date-demo.txt")
        return result

    def read_file(self):
        owner, directory, rev = self._tree_ticket()
        root, expected = self.files[self.name]
        approval = self.text.FileTextApproval(
            uuid.uuid4().hex, uuid.uuid4().hex, owner, directory, "date-demo.txt",
            self.independent_leaf(root / "date-demo.txt"),
            hashlib.sha256(expected).hexdigest())
        result = self.text.preview(self.FileOwner(approval, self.boundary), approval,
                                   self.p, self.c, rev, "", "date-demo.txt")
        need(type(result) is self.text.FileTextPreview and not result.operational_authority
             and result.text.encode("utf-8") == expected)
        return result

    def stop(self):
        # Only the existing synthetic session latch. No durable STOP claim,
        # no application reconciliation, no resume button.
        self.f.latch.set()
        need(self.f.pin.metadata_stop_observed())

    def check_no_authority(self):
        with self.host.read_transaction(self.f.path, fixture=self.f.pin) as db:
            for table in ("missions", "grants", "executions", "execution_activity"):
                need(db.execute("SELECT COUNT(*) FROM " + table).fetchone() == (0,))
        need(not (FORBIDDEN_MODULES & set(sys.modules))
             and self.storage_paths._session_paths is None)


@contextmanager
def _session():
    parts = _imports()
    a, fcls = parts["authority"], parts["BoundedFixture"]
    pg, host = parts["profile_guard"], parts["host"]
    need(a.RESTRICTED_SESSION and not pg._HANDLES and not host._BOUNDED_FIXTURES
         and not (FORBIDDEN_MODULES & set(sys.modules))
         and parts["storage_paths"]._session_paths is None)
    previous = os.umask(0o077)
    temp = None
    f = None
    try:
        # Never honor TMPDIR or an operator-supplied path.
        temp = tempfile.TemporaryDirectory(prefix="nz556-nz652-", dir="/tmp")
        base = Path(temp.name)
        need(base.resolve() == base and stat.S_IMODE(base.lstat().st_mode) == 0o700)
        f = fcls.__new__(fcls)
        f.__init__(base)
        f.enable()
        def denied(*args, **kwargs):
            raise PreviewHold("HOLD_AMBIENT_PROFILE")
        with ExitStack() as stack:
            patch = parts["patch"].object
            stack.enter_context(patch(a, "_STOP", f.latch))
            # These paths are not part of the cooperating synthetic owner.
            # Refuse accidental fallback to the ordinary live profile/memory.
            for name in ("session_paths", "user_data_root", "workspace_data",
                         "migrate_workspace"):
                stack.enter_context(patch(parts["storage_paths"], name, denied))
            stack.enter_context(patch(parts["export_guard"], "known_secrets", denied))
            boundary = parts["pm"].FixtureExportBoundary()
            stack.enter_context(patch(parts["export_guard"], "checked_text",
                                      boundary.checked_text))
            preview = Preview(base, f, parts, boundary)
            yield preview
            preview.check_no_authority()
    finally:
        try:
            if f is not None and hasattr(f, "pin"):
                f.close()
            elif f is not None:
                with pg._LOCK:
                    for p, fd in getattr(f, "handles", {}).items():
                        if pg._HANDLES.get(str(p)) == fd:
                            del pg._HANDLES[str(p)]
                            os.close(fd)
        finally:
            try:
                if temp is not None:
                    root = Path(temp.name)
                    temp.cleanup()
                    need(not root.exists())
                if f is not None and hasattr(f, "pin"):
                    host.retire_bounded_fixture(f.pin)
                need(not pg._HANDLES and not host._BOUNDED_FIXTURES)
            finally:
                os.umask(previous)


def _line(stream):
    # A finite read also denies an overlong command without interpreting it.
    raw = stream.readline(32)
    if raw == "":
        return "q"
    need(raw.endswith("\n") and len(raw) <= 16)
    return raw.strip().lower()


def _menu(preview, stream, emit):
    emit(MENU)
    for _ in range(64):
        emit("Selectat: " + preview.name + " | comandă:")
        cmd = _line(stream)
        if cmd == "q":
            return
        if cmd == "s":
            preview.stop()
            emit("STOP_FIXTURE_LATCHED | fără reluare; datele demo rămân temporare.")
        elif cmd == "1":
            projects = sorted(preview.store.list_projects(), key=lambda p: p.name)
            need(tuple(p.name for p in projects) == ("Atlas", "Lumen"))
            emit("1 Atlas | 2 Lumen")
            selection = _line(stream)
            if selection in ("1", "2"):
                preview.select(("Atlas", "Lumen")[int(selection)-1])
            else:
                emit("Selecție invalidă.")
        elif cmd == "2":
            for i, chat in enumerate(sorted(preview.store.list_conversations(preview.p),
                                           key=lambda c: c.name), 1):
                emit(f"{i} {chat.name} (rev {chat.revision})")
        elif cmd == "3":
            chats = sorted(preview.store.list_conversations(preview.p), key=lambda c: c.name)
            for i, chat in enumerate(chats, 1):
                emit(f"{i} {chat.name}")
            selection = _line(stream)
            if selection.isascii() and selection.isdecimal() and 1 <= int(selection) <= len(chats):
                preview.c = chats[int(selection)-1].id
            else:
                emit("Selecție invalidă.")
        elif cmd == "4":
            view, messages = preview.history()
            emit(f"{view.name} | rev {view.revision} | ciornă: {view.draft or '(goală)'}")
            for message in messages:
                emit(f"{message.seq}. {message.text}")
        elif cmd in ("5", "6", "7", "8", "9"):
            if preview.f.latch.is_set():
                # Exercise a real metadata refusal after STOP, without
                # resetting the latch or reporting persistent STOP.
                if cmd == "7":
                    try:
                        view, _ = preview.history()
                        preview.store.append_message(preview.p, preview.c, view.revision, NOTE)
                    except preview.ScopeError as e:
                        need(e.code == "HOLD_DENIED")
                    else:
                        raise PreviewHold()
                emit("HOLD: STOP fixture; acțiune refuzată.")
                continue
            if cmd == "5":
                try:
                    preview.c = preview.store.create_conversation(preview.p, "Conversație demo nouă").id
                    emit("Conversație nouă creată în proiectul selectat.")
                except preview.ScopeError as e:
                    need(e.code == "CONFLICT")
                    emit("Conversația demo există deja; folosește 3.")
            elif cmd == "6":
                view, _ = preview.history()
                preview.store.save_draft(preview.p, preview.c, view.revision, DRAFT)
                need(preview.history()[0].draft == DRAFT)
                emit("Ciornă salvată și recitită.")
            elif cmd == "7":
                view, _ = preview.history()
                preview.store.append_message(preview.p, preview.c, view.revision, NOTE)
                need(preview.history()[1][-1].text == NOTE)
                emit("Notă salvată și recitită.")
            elif cmd == "8":
                for entry in preview.list_files().entries:
                    emit(f"{entry.name} | {entry.kind} | {entry.size} bytes")
            else:
                result = preview.read_file()
                emit(result.name + ": " + result.text.rstrip("\n"))
        else:
            emit("Comandă necunoscută; folosește meniul.")
    raise PreviewHold("HOLD_LIMIT")


def main(argv=None):
    parser = argparse.ArgumentParser(description="NAZERA preview sintetic, offline, numai POSIX")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", action="store_true", help="meniu interactiv cu exemple fixe")
    mode.add_argument("--walkthrough", action="store_true", help="parcurgere deterministă a meniului")
    args = parser.parse_args(argv)
    if (os.name != "posix" or os.geteuid() == 0 or not sys.flags.isolated or not sys.flags.no_site
            or not sys.dont_write_bytecode or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY", "restricted").strip().lower() != "restricted"
            or (args.preview and not sys.stdin.isatty())):
        print("HOLD_CONTROLLED_PREVIEW | necesar POSIX, python -I -S -B, profil neconfigurat; --preview cere terminal.")
        return 3
    sys.addaudithook(_deny_effects)
    print("NAZERA | PREVIEW_OFFLINE_SYNTHETIC | HOLD_CURRENT_START")
    print("Doar exemple fixe; fără AI, proiecte reale, server sau salvare permanentă.")
    try:
        with _session() as preview:
            _menu(preview, io.StringIO(WALKTHROUGH) if args.walkthrough else sys.stdin,
                  lambda line: print(line, flush=True))
        print("PASS_PREVIEW_OFFLINE | TEMP_REMOVED | OPERATIONAL_AUTHORITY_FALSE")
        return 0
    except (Exception, KeyboardInterrupt):
        print("HOLD_CONTROLLED_PREVIEW | fără pornire produs sau reluare automată.")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
