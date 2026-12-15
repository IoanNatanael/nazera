"""M147 namespace entry point. No host credentials, no direct external network."""
import base64
import json
import os
from pathlib import Path
import socket
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


def emit(obj):
    print(json.dumps(obj), flush=True)


class Relay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        if self.path != "/v1/chat/completions" or not 0 < size < 1_500_000:
            self.send_error(403)
            return
        emit({"call": json.loads(self.rfile.read(size))})
        answer = json.loads(input())
        self.send_response(answer["status"])
        self.send_header("Content-Type", "text/event-stream" if answer["status"] == 200
                         else "application/json")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(base64.b64decode(answer["body"], validate=True))


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL).decode().strip()


def main():
    if socket.if_nameindex() != [(1, "lo")] or any(Path(p).exists() for p in
            ("/mnt/c", "/home", "/root", "/run", "/etc/passwd")):
        raise RuntimeError("namespace required")
    job = json.loads(input())
    os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                      GIT_AUTHOR_NAME="NEXUS", GIT_AUTHOR_EMAIL="nx@example.invalid",
                      GIT_COMMITTER_NAME="NEXUS", GIT_COMMITTER_EMAIL="nx@example.invalid",
                      NX_DUMMY="placeholder", OPENCODE_DISABLE_AUTOUPDATE="true",
                      OPENCODE_DISABLE_MODELS_FETCH="true", OPENCODE_DISABLE_LSP_DOWNLOAD="true")
    if git("rev-parse", "HEAD") != job["base"] or git("branch", "--show-current") != job["branch"]:
        raise RuntimeError("clone provenance")
    if git("status", "--porcelain"):
        raise RuntimeError("dirty clone")
    if subprocess.check_output(["/opencode", "--version"], stderr=subprocess.DEVNULL).decode().strip() != job["version"]:
        raise RuntimeError("CLI version")
    server = HTTPServer(("127.0.0.1", 0), Relay)
    model = job["model"]
    cfg = {"providers": {"nx": {"name": "NX", "env": ["NX_DUMMY"],
           "package": "@opencode/ai/providers/openai-compatible",
           "settings": {"baseURL": "http://127.0.0.1:%s/v1" % server.server_port},
           "models": {model: {"name": model}}}},
           "permissions": [{"action": "*", "resource": "*", "effect": "allow"},
                           {"action": "external_directory", "resource": "*", "effect": "deny"},
                           {"action": "webfetch", "resource": "*", "effect": "deny"},
                           {"action": "websearch", "resource": "*", "effect": "deny"}]}
    home = Path("/tmp/.config/opencode")
    home.mkdir(parents=True)
    (home / "opencode.json").write_text(json.dumps(cfg), encoding="utf-8")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # Full project is the actual cwd. No snapshot/write-list/command allowlist.
    prompt = (job["prompt"] + "\nWork on the assigned branch. Run relevant tests, "
              "commit the result locally, and leave the worktree clean. "
              "Publication is handled by the external scoped Git broker.")
    rc = subprocess.run(["/opencode", "run", "--standalone", "--format", "json",
                         "--auto", "-m", "nx/" + model, "--", prompt],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL).returncode
    if rc or git("branch", "--show-current") != job["branch"] or git("status", "--porcelain"):
        raise RuntimeError("incomplete candidate")
    if git("rev-parse", "HEAD") == job["base"]:
        raise RuntimeError("no new commit")
    subprocess.run(["git", "bundle", "create", "/out/candidate.bundle",
                    "refs/heads/" + job["branch"]], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    emit({"completed": True})


if __name__ == "__main__":
    main()
