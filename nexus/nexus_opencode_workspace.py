"""Trusted full-clone provisioner. No provider or remote requests here."""
from pathlib import Path
import os
import hashlib
import shutil
import stat
import subprocess
import time

from nexus_opencode_project import HEX, _valid_branch


def prepare_clone(source: Path, destination: Path, branch: str, base: str,
                  *, deadline: float, cancel, data_clearance,
                  source_branch=None, requested_path=None, expected_blob=None, receipt=None,
                  git_exe=None, git_env=None):
    """Clone a trusted local NAZERA mirror; caller owns source authorization.

    data_clearance(clone, base) is a standing policy check of the committed
    project and history, not operator confirmation for each file or mission.
    False/unknown fails closed. Source must be an independently verified
    mirror, not a model-selected checkout. Destination must be new and outside
    active runtime/source. Never copy a dirty worktree or user environment.
    """
    source_branch = branch if source_branch is None else source_branch
    if not valid_source_branch(source_branch):
        raise ValueError('INVALID_SOURCE_REF')
    if requested_path is not None:
        validate_path(requested_path)
    if expected_blob is not None and (requested_path is None or not HEX.fullmatch(expected_blob)):
        raise ValueError('INVALID_BLOB_PIN')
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
    if git_env is not None:
        # Explicit trusted native Git environment; do not inherit credentials,
        # Git configuration injections, or another checkout's index.
        env.update({k:v for k,v in git_env.items() if k.upper() in
                    ("PATH","SYSTEMROOT","WINDIR","TEMP","TMP","PATHEXT","COMSPEC")})
    def git(*args, cwd):
        if cancel.is_set() or time.time() >= deadline:
            raise RuntimeError("cancelled")
        return subprocess.check_output(
            [str(git_exe or "git"), "-c", "core.hooksPath=" + os.devnull, "-c",
             "protocol.ext.allow=never", *(["-c", "core.autocrlf=false"] if git_exe else []), *map(str, args)], cwd=cwd,
            env=env, stderr=subprocess.DEVNULL,
            timeout=max(.1, min(30, deadline-time.time()))).decode().strip()

    try:
        actual = git("show-ref", "--verify", "--hash", "refs/heads/" + source_branch, cwd=source)
    except subprocess.CalledProcessError:
        raise ValueError("SOURCE_REF_NOT_FOUND") from None
    if actual != base:
        raise ValueError("SOURCE_MOVED")
    made = False
    try:
        # Reserve a fresh directory before any Git operation so cleanup never
        # removes an existing checkout. External supervisor owns this parent.
        destination.mkdir(mode=0o700)
        made = True
        git("clone", "--no-local", "--no-hardlinks", "--single-branch",
            "--no-recurse-submodules", "--no-checkout", "--branch", source_branch,
            "--", source, destination, cwd=parent)
        if git("rev-parse", "HEAD", cwd=destination) != base:
            raise ValueError("SOURCE_MOVED")
        if any(line.startswith("160000 ") for line in
               git("ls-tree", "-r", base, cwd=destination).splitlines()):
            raise ValueError("unprovisioned submodule")
        if source_branch == branch:
            git("checkout", branch, cwd=destination)
        else:
            git("checkout", "-b", branch, base, cwd=destination)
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
        requested = (file_evidence(destination, base, requested_path, expected_blob, git)
                     if requested_path is not None else None)
        if data_clearance(destination, base) is not True:
            raise ValueError("data clearance unavailable")
        if cancel.is_set() or time.time() >= deadline:
            raise RuntimeError("cancelled")
        if receipt is not None:
            receipt.update(source_ref=source_branch, source_commit=base, work_branch=branch,
                           requested_file=requested)
        return destination
    except BaseException as error:
        if made:
            try:
                _remove_owned_clone(destination)
            except Exception as cleanup_error:
                raise error from cleanup_error
        raise


def _remove_owned_clone(destination):
    root = Path(destination).absolute()
    try:
        root_info = root.lstat()
    except FileNotFoundError:
        return
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    if (not stat.S_ISDIR(root_info.st_mode) or stat.S_ISLNK(root_info.st_mode)
            or getattr(root_info, "st_file_attributes", 0) & reparse):
        raise OSError("clone cleanup refused")
    readonly = getattr(stat, "FILE_ATTRIBUTE_READONLY", 0x1)

    def onerror(function, path, exc_info):
        error = exc_info[1]
        if os.name != "nt" or not isinstance(error, PermissionError):
            raise error
        target = Path(path).absolute()
        try:
            relative = target.relative_to(root)
        except ValueError:
            raise error
        if not relative.parts:
            raise error
        current = root
        info = root.lstat()
        if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & reparse
                or info.st_dev != root_info.st_dev):
            raise error
        for index, part in enumerate(relative.parts):
            current = current / part
            info = current.lstat()
            last = index == len(relative.parts) - 1
            if (stat.S_ISLNK(info.st_mode)
                    or getattr(info, "st_file_attributes", 0) & reparse
                    or info.st_dev != root_info.st_dev):
                raise error
            if last:
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                        or not getattr(info, "st_file_attributes", 0) & readonly):
                    raise error
            elif not stat.S_ISDIR(info.st_mode):
                raise error
        os.chmod(target, stat.S_IWRITE)
        function(path)

    shutil.rmtree(root, onerror=onerror)


def valid_source_branch(value):
    return (isinstance(value, str) and 0 < len(value) <= 256
            and not value.startswith("-") and value not in ("HEAD", "@")
            and not any(ord(c) <= 32 or ord(c) == 127 or c in "~^:?*[\\" for c in value)
            and ".." not in value and "//" not in value and "@{" not in value
            and all(p and not p.startswith(".") and not p.endswith((".", ".lock"))
                    for p in value.split("/")))


def validate_path(path):
    if (not isinstance(path, str) or not 0 < len(path) <= 1024
            or any(ord(c) < 32 or ord(c) == 127 or c in "\\:" for c in path)
            or any(p in ("", ".", "..") or p.lower() == ".git" for p in path.split("/"))):
        raise ValueError("INVALID_SOURCE_PATH")


def file_evidence(root, base, path, expected_blob, git):
    validate_path(path)
    entry = git("--literal-pathspecs", "ls-tree", "-z", base, "--", path, cwd=root)
    meta, sep, name = entry.removesuffix("\0").partition("\t")
    fields = meta.split()
    if not sep or name != path or len(fields) != 3 or fields[0] not in ("100644", "100755") or fields[1] != "blob":
        raise ValueError("SOURCE_FILE_NOT_FOUND")
    blob = fields[2]
    target = root / path
    if target.resolve() != target.absolute() or not target.is_file():
        raise ValueError("SOURCE_FILE_UNSAFE")
    size = target.stat().st_size
    git_hash = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
    sha = hashlib.sha256()
    with target.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            git_hash.update(chunk)
            sha.update(chunk)
    actual = git_hash.hexdigest()
    if actual != blob or (expected_blob is not None and blob != expected_blob):
        raise ValueError("SOURCE_BLOB_MISMATCH")
    return {"path": path, "blob": blob, "sha256": sha.hexdigest(), "bytes": size}
