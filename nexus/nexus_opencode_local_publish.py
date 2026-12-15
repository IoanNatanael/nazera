"""Offline local bare-remote publisher for M147 qualification only."""
from pathlib import Path
import os
import subprocess
import tempfile
import time

from nexus_opencode_project import HEX, _valid_branch


def local_publisher(remote: Path, authorized_branch: str):
    """Trusted fixture factory. Never accepts a remote path from model output."""
    remote = remote.resolve(strict=True)
    if not _valid_branch(authorized_branch):
        raise ValueError("protected branch")

    def publish(bundle, branch, base, deadline, cancel):
        if branch != authorized_branch or not HEX.fullmatch(base):
            raise ValueError("scope")
        def git(*args, cwd):
            if cancel.is_set() or time.time() >= deadline:
                raise RuntimeError("cancelled")
            return subprocess.check_output(
                ["git", "-c", "core.hooksPath=" + os.devnull, *map(str, args)],
                cwd=cwd, env={"PATH": os.defpath, "HOME": str(cwd),
                              "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                              "GIT_TERMINAL_PROMPT": "0"},
                stderr=subprocess.DEVNULL,
                timeout=max(.1, min(10, deadline-time.time()))).decode().strip()
        with tempfile.TemporaryDirectory(prefix="nx-git-quarantine-") as tmp:
            cwd = Path(tmp)
            git("init", "--bare", cwd=cwd)
            if git("--git-dir", remote, "rev-parse", "--is-bare-repository", cwd=cwd) != "true":
                raise ValueError("fixture remote not bare")
            ref = "refs/heads/" + branch
            git("fetch", "--no-tags", bundle, ref + ":refs/heads/candidate", cwd=cwd)
            head = git("rev-parse", "refs/heads/candidate", cwd=cwd)
            if head == base:
                raise ValueError("no candidate")
            git("merge-base", "--is-ancestor", base, head, cwd=cwd)
            old = git("ls-remote", "--refs", remote, ref, cwd=cwd).split()
            if old != [base, ref]:
                raise ValueError("remote base moved")
            # No force, no wildcard refspec, no tags, no other refs.
            git("push", "--no-follow-tags", remote, "refs/heads/candidate:" + ref, cwd=cwd)
            if git("ls-remote", "--refs", remote, ref, cwd=cwd).split() != [head, ref]:
                raise RuntimeError("remote verification")
            return head
    return publish
