"""Host-only exact-ref refresh. No GitHub refresh authorized in M149 qualification."""
from pathlib import Path
import os
import subprocess
import time
import uuid

from nexus_opencode_project import REPO, HEX, github_remote_for
from nexus_opencode_workspace import valid_source_branch
from nexus_opencode_local_publish import GITHUB_REMOTE


def refresh_mirror(mirror: Path, source_ref: str, expected_commit: str, *,
                   askpass: Path, ready, deadline, cancel, repo: str = REPO):
    """Fetch one fixed NAZERA ref into a dedicated trusted bare mirror.

    External ready() must establish read-only GitHub credential scope,
    provenance of the mirror and authorization for network access. No push.
    The local mirror is not the active checkout. Protected remote refs are read
    only. Non-fast-forward movement and stale pins are rejected, not followed.
    """
    mirror = mirror.resolve(strict=True)
    askpass = askpass.resolve(strict=True)
    if not valid_source_branch(source_ref) or not HEX.fullmatch(expected_commit):
        raise ValueError("INVALID_SOURCE_REF")
    if not askpass.is_file() or askpass.is_relative_to(mirror):
        raise ValueError("HOST_CREDENTIAL_SCOPE")
    ref = "refs/heads/" + source_ref
    staging = "refs/nexus-source/" + uuid.uuid4().hex
    env = {"PATH": os.defpath, "HOME": str(mirror.parent),
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": str(askpass)}
    def git(*args):
        if cancel.is_set() or time.time() >= deadline or ready() is not True:
            raise RuntimeError("SOURCE_REFRESH_NOT_AUTHORIZED")
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "credential.helper=",
             "-c", "http.followRedirects=false", "-c", "protocol.ext.allow=never",
             "--git-dir", str(mirror), *args], cwd=mirror.parent, env=env,
            stderr=subprocess.DEVNULL, timeout=max(.1, min(30, deadline-time.time()))).decode().strip()
    remote_url = GITHUB_REMOTE if repo == REPO else github_remote_for(repo)
    if git("rev-parse", "--is-bare-repository") != "true":
        raise ValueError("BARE_MIRROR_REQUIRED")
    remote = git("ls-remote", "--refs", remote_url, ref).split()
    if remote != [expected_commit, ref]:
        raise ValueError("SOURCE_MOVED_OR_MISSING")
    git("fetch", "--no-tags", "--no-write-fetch-head", remote_url, ref + ":" + staging)
    if git("rev-parse", staging) != expected_commit:
        raise ValueError("SOURCE_MOVED")
    try:
        old = git("show-ref", "--verify", "--hash", ref)
    except subprocess.CalledProcessError:
        old = "0"*40
    if old != "0"*40 and old != expected_commit:
        git("merge-base", "--is-ancestor", old, expected_commit)
    git("update-ref", ref, expected_commit, old)
    git("update-ref", "-d", staging, expected_commit)
    return expected_commit
