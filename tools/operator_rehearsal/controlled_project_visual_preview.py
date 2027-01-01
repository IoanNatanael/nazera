"""Generate one self-contained visual preview from disposable real fixtures.

Only fixed synthetic data is exported to stdout; the protected session is
closed before delivery. No browser server, app start, file import or model.
The static browser page has NO persistence callback, owner or live authority.
"""
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
import base64
import json
import os
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NOTE = "Notă demo verificată: mașină roșie cu jante aurii."


def _source(preview):
    import project_fixture_append_note_http as append
    import project_factual_append_receipt_fixture as receipt
    import project_factual_pin_endpoint_fixture as endpoint
    from factual_catalog_fixture import SCHEMA
    from http_routes import parse
    preview.select("Atlas")
    binding = receipt.bind_fixture(preview.read, append._bind_fixture(preview.read))
    current, _ = preview.history()
    route = parse("POST", f"/api/projects/{preview.p}/conversations/{preview.c}/messages")
    raw = json.dumps({"expected_revision": current.revision, "text": NOTE}).encode()
    intent = receipt.UserNoteIntent(route, raw, "EXPLICIT_LOCAL_USER_NOTE", True)
    def observe():
        return receipt.AppendAuthority(binding, preview.read, intent, preview.p,
                    preview.c, True, preview.f.latch.is_set(), True)
    retained = receipt.append_with_receipt(route, raw, binding, intent, observe)
    if retained.status != "RECEIPT_READY" or retained.operational_authority is not False:
        raise ValueError("HOLD")
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(SCHEMA)
        pinned = endpoint.bind_fixture(binding, retained, db)
        def selection():
            return endpoint.SelectionAuthority(pinned, preview.read, db,
                preview.p, preview.c, None, True, preview.f.latch.is_set())
        result = endpoint.selected_source(pinned, selection)
        if result.get("status") != "SOURCE_READY" or result.get("operational_authority") is not False:
            raise ValueError("HOLD")
        if db.execute("SELECT COUNT(*) FROM chunks").fetchone() != (0,):
            raise ValueError("HOLD")
    return result["source"]


def _snapshot(preview):
    note = _source(preview)
    result = []
    for project in sorted(preview.store.list_projects(), key=lambda p:p.name):
        if project.name not in ("Atlas", "Lumen"):
            raise ValueError("HOLD")
        preview.select(project.name)
        extra = preview.store.create_conversation(preview.p, "Plan demo")
        preview.store.append_message(preview.p, extra.id, extra.revision, "Plan sintetic: verificare offline.")
        chats = []
        for conversation in sorted(preview.store.list_conversations(preview.p), key=lambda c:c.name):
            preview.c = conversation.id
            view, messages = preview.history()
            # Preserve the actual read projection, without inventing role or ID.
            chats.append({"id":view.id, "name":view.name, "revision":view.revision,
                          "messages":[asdict(m) for m in messages]})
        preview.select(project.name)
        f = preview.list_files()
        t = preview.read_file()
        result.append({"id":project.id, "name":project.name, "conversations":chats,
                       "files":[asdict(entry) for entry in f.entries],
                       "file_text":{"name":t.name,"text":t.text}})
    if len(result) != 2 or not any(c["id"] == note["conversation"]
            and p["id"] == note["project"]
            and c["messages"][-1]["text"] == note["text"]
            for p in result for c in p["conversations"]):
        raise ValueError("HOLD")
    return {"fixture":"VISUAL_PREVIEW_ONLY", "projects":result, "source":note}


def _hash(text):
    return "sha256-" + base64.b64encode(sha256(text.encode()).digest()).decode()


def _render(snapshot):
    # All content is either trusted source code or bounded fixed fixture data.
    # Escape HTML-significant characters even in synthetic JSON.
    data = json.dumps(snapshot, ensure_ascii=True, separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    script = "const visualFixtureData = " + data + ";\n" + "\n".join(
        p.read_text(encoding="utf-8") for p in (
            ROOT/"static/memory_pin_selection.js", ROOT/"static/memory_pin_fixture_ui.js",
            HERE/"controlled_project_visual_preview.js"))
    css = (ROOT/"static/style.css").read_text(encoding="utf-8") + "\n" + """
    body.visual-preview aside{gap:12px;overflow:auto}
    body.visual-preview main{max-width:980px}
    body.visual-preview .preview-banner{border:1px solid #e6c27f;color:#e6c27f;padding:12px 15px;border-radius:10px;background:var(--field)}
    body.visual-preview #preview-pin textarea{min-height:84px;margin:12px 0}
    body.visual-preview #preview-pin button{margin:4px 6px 4px 0}
    body.visual-preview #preview-pin p{white-space:pre-wrap;overflow-wrap:anywhere}
    body.visual-preview #preview-pin{margin-top:20px}
    body.visual-preview #project-file-text-body{max-height:200px}
    body.visual-preview .preview-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px}
    body.visual-preview .preview-metrics p{margin:0}
    """
    if "</script" in script.lower() or "</style" in css.lower():
        raise ValueError("HOLD")
    csp = ("default-src 'none'; script-src '" + _hash(script) + "'; style-src '"
           + _hash(css) + "'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'")
    html = (HERE/"controlled_project_visual_preview.html").read_text(encoding="utf-8")
    for key, value in (("@@CSP@@",csp),("@@STYLE@@",css),("@@SCRIPT@@",script)):
        if html.count(key) != 1:
            raise ValueError("HOLD")
        html = html.replace(key,value)
    return html


def main():
    if (len(sys.argv) != 1 or os.name != "posix" or os.geteuid() == 0
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or "RSA_DATA" in os.environ
            or os.environ.get("NAZERA_SESSION_POLICY","restricted").strip().lower() != "restricted"):
        print("HOLD_VISUAL_PREVIEW", file=sys.stderr)
        return 3
    sys.path.insert(0,str(HERE))
    from controlled_project_preview import _deny_effects, _session
    sys.addaudithook(_deny_effects)
    try:
        with _session() as preview:
            snapshot = _snapshot(preview)
        # No session or database survives into the browser.
        html = _render(snapshot)
        sys.stdout.buffer.write(html.encode("utf-8"))
        return 0
    except Exception:
        print("HOLD_VISUAL_PREVIEW", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
