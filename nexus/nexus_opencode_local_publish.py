"""Scoped bundle publication: local fixture and trusted GitHub host broker."""
from pathlib import Path
import os
import hashlib
import subprocess
import tempfile
import time

from nexus_opencode_project import REPO, HEX, Publication, _valid_branch, github_remote_for

GITHUB_REMOTE = "https://github.com/IoanNatanael/nazera.git"


def local_publisher(remote: Path, authorized_branch: str, *, allow_create=False):
    """Trusted fixture factory. Never accepts a remote path from model output."""
    remote = remote.resolve(strict=True)
    return _publisher(remote, authorized_branch, lambda: True, None, local=True, allow_create=allow_create)


def github_publisher(authorized_branch, *, askpass: Path, ready, candidate_allowed, allow_create=False, repo=REPO):
    """Requires an external branch-scoped credential/remote policy and lease.

    ready() must verify remote-side scope and standing authorization; the
    askpass executable must be trusted, outside the mutable clone, and provide
    only the scoped Git credential. Never invoke from model subprocesses.
    """
    askpass = askpass.resolve(strict=True)
    if not askpass.is_file():
        raise ValueError("trusted askpass required")
    remote_url = GITHUB_REMOTE if repo == REPO else github_remote_for(repo)
    return _publisher(remote_url, authorized_branch, ready, askpass, local=False, allow_create=allow_create,
                      candidate_allowed=candidate_allowed)


def _publisher(remote, authorized_branch, ready, askpass, *, local, allow_create=False, candidate_allowed=None):
    if not _valid_branch(authorized_branch):
        raise ValueError("protected branch")

    def publish(bundle, branch, base, deadline, cancel):
        if branch != authorized_branch or not HEX.fullmatch(base):
            raise ValueError("scope")
        def git(*args, cwd):
            if cancel.is_set() or time.time() >= deadline or ready() is not True:
                raise RuntimeError("cancelled")
            env = {"PATH": os.defpath, "HOME": str(cwd),
                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                   "GIT_TERMINAL_PROMPT": "0"}
            if askpass is not None:
                env["GIT_ASKPASS"] = str(askpass)
            return subprocess.check_output(
                ["git", "-c", "core.hooksPath=" + os.devnull,
                 "-c", "credential.helper=", "-c", "http.followRedirects=false",
                 "-c", "protocol.ext.allow=never",
                 *map(str, args)], cwd=cwd, env=env,
                stderr=subprocess.DEVNULL,
                timeout=max(.1, min(10, deadline-time.time()))).decode().strip()
        with tempfile.TemporaryDirectory(prefix="nx-git-quarantine-") as tmp:
            cwd = Path(tmp)
            git("init", "--bare", cwd=cwd)
            if local and git("--git-dir", remote, "rev-parse", "--is-bare-repository", cwd=cwd) != "true":
                raise ValueError("fixture remote not bare")
            ref = "refs/heads/" + branch
            git("fetch", "--no-tags", bundle, ref + ":refs/heads/candidate", cwd=cwd)
            head = git("rev-parse", "refs/heads/candidate", cwd=cwd)
            if head == base:
                raise ValueError("no candidate")
            git("merge-base", "--is-ancestor", base, head, cwd=cwd)
            old = git("ls-remote", "--refs", remote, ref, cwd=cwd).split()
            if old != [base, ref] and not (allow_create is True and not old):
                raise ValueError("remote base moved")
            names = git("diff", "--name-only", "-z", base, head, cwd=cwd)
            delta = git("diff", "--raw", "--no-abbrev", "-z", base, head, cwd=cwd)
            if not local and (candidate_allowed is None or candidate_allowed(cwd, base, head) is not True):
                raise ValueError("candidate data clearance required")
            # No force, no wildcard refspec, no tags, no other refs.
            git("push", "--no-follow-tags", remote, "refs/heads/candidate:" + ref, cwd=cwd)
            if git("ls-remote", "--refs", remote, ref, cwd=cwd).split() != [head, ref]:
                raise RuntimeError("remote verification")
            return Publication(head, hashlib.sha256(delta.encode()).hexdigest(), names.count("\0"))
    return publish
