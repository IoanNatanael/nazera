"""M147 namespace entry point. No host credentials, no direct external network."""
import base64
import hashlib
import tempfile
import time
import json
import os
from pathlib import Path
import socket
import stat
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


def observe(argv, phase, kind="test"):
    started = time.monotonic()
    size = 0
    digest = hashlib.sha256()
    prefix = bytearray()
    try:
        with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT) as proc:
            for chunk in iter(lambda: proc.stdout.read1(8192), b""):
                digest.update(chunk)
                size += len(chunk)
                keep = chunk[:max(0, 131072-len(prefix))]
                prefix.extend(keep)
                if kind == "cli_exit" and keep:
                    emit({"evidence": {"kind": "cli_output",
                                       "output": keep.decode("utf-8", "replace")}})
            rc = proc.wait()
    except OSError:
        rc = 127
    event = {"kind": kind, "phase": phase, "exit": rc,
             "duration_ms": round((time.monotonic()-started)*1000),
             "sha256": digest.hexdigest(), "bytes": size,
             "truncated": size > len(prefix)}
    if kind == "test":
        event.update(argv=argv, output=bytes(prefix).decode("utf-8", "replace"))
    emit({"evidence": event})
    return rc


def observe_delta(base):
    # A disposable index includes new files without changing the model's index.
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp)/"index"))
        def run(*args):
            subprocess.run(["git", *args], env=env, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        run("read-tree", "HEAD")
        run("add", "-A", "--", ".")
        args = ["git", "-c", "core.quotePath=true", "diff", "--cached", "--no-ext-diff",
                "--no-textconv", "--binary", base, "--"]
        digest = hashlib.sha256()
        prefix = bytearray()
        size = 0
        with subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
            for chunk in iter(lambda: p.stdout.read(65536), b""):
                digest.update(chunk)
                size += len(chunk)
                prefix.extend(chunk[:max(0, 131072-len(prefix))])
            if p.wait():
                raise RuntimeError("diff failed")
        names = subprocess.check_output(["git", "diff", "--cached", "--no-ext-diff", "--no-textconv",
                                         "--name-only", "-z", base, "--"], env=env)
    count = names.count(b"\0")
    emit({"evidence": {"kind": "delta", "sha256": digest.hexdigest(),
                       "changed_files": count, "bytes": size,
                       "output": bytes(prefix).decode("utf-8", "replace"),
                       "truncated": size>len(prefix)}})
    return count


def write_config(home, cfg):
    # The trusted CLI's --version may already have created this directory.
    # Accept real directories only; never follow an unexpected config link.
    for directory in (home.parent, home):
        directory.mkdir(exist_ok=True)
        if directory.is_symlink() or not directory.is_dir():
            raise RuntimeError("invalid ephemeral config directory")
    target = home / "opencode.json"
    if target.exists() or target.is_symlink():
        if not stat.S_ISREG(target.lstat().st_mode):
            raise RuntimeError("invalid ephemeral config file")
    # Replace, rather than truncate, any regular file left by --version.
    # This also avoids writing through an existing hard link.
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=home,
                                         delete=False) as stream:
            temp = Path(stream.name)
            json.dump(cfg, stream)
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main():
    if socket.if_nameindex() != [(1, "lo")] or any(Path(p).exists() for p in
            ("/mnt/c", "/home", "/root", "/run", "/etc/passwd")):
        raise RuntimeError("namespace required")
    job = json.loads(input())
    os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                      GIT_AUTHOR_NAME="NEXUS", GIT_AUTHOR_EMAIL="nx@example.invalid",
                      GIT_COMMITTER_NAME="NEXUS", GIT_COMMITTER_EMAIL="nx@example.invalid",
                      NX_DUMMY="placeholder", PYTHONDONTWRITEBYTECODE="1", OPENCODE_DISABLE_AUTOUPDATE="true",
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
    write_config(home, cfg)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # Full project is the actual cwd. No snapshot/write-list/command allowlist.
    prompt = (job["prompt"] + "\nWork on the assigned branch. Run relevant tests, "
              "commit the result locally, and leave the worktree clean. "
              "Publication is handled by the external scoped Git broker.")
    local = job.get("delivery") == "LOCAL"
    evidence = job.get("evidence") is True
    if local:
        prompt = job["prompt"] + "\nWork locally on the assigned branch. Do not push. No commit required."
    cli = ["/opencode", "run", "--standalone", "--format", "json",
           "--auto", "-m", "nx/" + model, "--", prompt]
    if evidence:
        for argv in job.get("tests", []):
            observe(argv, "baseline")
        rc = observe(cli, "engineering", "cli_exit")
        finals = [observe(argv, "final") for argv in job.get("tests", [])]
        changed = observe_delta(job["base"])
        if git("branch", "--show-current") != job["branch"]:
            raise RuntimeError("branch changed")
        if local or rc or any(finals) or not changed:
            emit({"completed": True})
            return
        if git("status", "--porcelain"):
            subprocess.run(["git", "add", "-A", "--", "."], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["git", "commit", "-m", "NEXUS authorized engineering candidate"],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        rc = subprocess.run(cli, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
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
