"""Trusted full-clone provisioner. No provider or remote requests here."""
from pathlib import Path
import os
import shutil
import stat
import subprocess
import time

from nexus_opencode_project import HEX, _valid_branch


def prepare_clone(source: Path, destination: Path, branch: str, base: str,
                  *, deadline: float, cancel, data_clearance):
    """Clone a trusted local NAZERA mirror; caller owns source authorization.

    data_clearance(clone, base) is a standing policy check of the committed
    project and history, not operator confirmation for each file or mission.
    False/unknown fails closed. Source must be an independently verified
    mirror, not a model-selected checkout. Destination must be new and outside
    active runtime/source. Never copy a dirty worktree or user environment.
    """
    source = source.resolve(strict=True)
    destination = destination.absolute()
    parent = destination.parent.resolve(strict=True)
    destination = parent / destination.name
    if (not _valid_branch(branch) or not HEX.fullmatch(base)
            or destination.exists() or destination.is_symlink()
            or destination.is_relative_to(source)
            or source.is_relative_to(destination)
            or Path(__file__).resolve().is_relative_to(destination)):
        raise ValueError("clone scope")
    env = {"PATH": os.defpath, "HOME": str(parent),
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_TERMINAL_PROMPT": "0"}
    def git(*args, cwd):
        if cancel.is_set() or time.time() >= deadline:
            raise RuntimeError("cancelled")
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=" + os.devnull, "-c",
             "protocol.ext.allow=never", *map(str, args)], cwd=cwd,
            env=env, stderr=subprocess.DEVNULL,
            timeout=max(.1, min(30, deadline-time.time()))).decode().strip()

    made = False
    try:
        # Reserve a fresh directory before any Git operation so cleanup never
        # removes an existing checkout. External supervisor owns this parent.
        destination.mkdir(mode=0o700)
        made = True
        git("clone", "--no-local", "--no-hardlinks", "--single-branch",
            "--no-recurse-submodules", "--no-checkout", "--branch", branch,
            "--", source, destination, cwd=parent)
        if git("rev-parse", "HEAD", cwd=destination) != base:
            raise ValueError("base mismatch")
        if any(line.startswith("160000 ") for line in
               git("ls-tree", "-r", base, cwd=destination).splitlines()):
            raise ValueError("unprovisioned submodule")
        git("checkout", "--force", branch, cwd=destination)
        git("remote", "remove", "origin", cwd=destination)
        if git("status", "--porcelain", cwd=destination):
            raise ValueError("dirty clone")
        if (destination / ".git/objects/info/alternates").exists():
            raise ValueError("shared Git object store")
        dev = destination.stat().st_dev
        for folder, dirs, names in os.walk(destination, followlinks=False):
            if cancel.is_set() or time.time() >= deadline:
                raise RuntimeError("cancelled")
            for name in dirs + names:
                entry = Path(folder) / name
                info = entry.lstat()
                if info.st_dev != dev or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
                    raise ValueError("shared filesystem object")
                if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)
                        or stat.S_ISLNK(info.st_mode)):
                    raise ValueError("special file")
        if data_clearance(destination, base) is not True:
            raise ValueError("data clearance unavailable")
        if cancel.is_set() or time.time() >= deadline:
            raise RuntimeError("cancelled")
        return destination
    except BaseException:
        if made:
            shutil.rmtree(destination)
        raise
