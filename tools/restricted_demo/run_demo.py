"""NZ-372 offline preflight. No product launch path."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys

FROZEN = "f535ecdf9f92dab36965cf6942ca76a710a730e5"
FROZEN_TREE = "8167ab41853c3ac31cb862d36a0739d3e170e635"
BASE = "46fbbd74def81fea76244700235c02600f0b5af7"
TREE = "5fe5e521498f7001ddd1c4d15e7b596596db5f59"
BRANCH = "candidate/nz372-offline-startup-boundary"
FILES = {"tools/restricted_demo/" + name for name in
         ("run_demo.py", "test_run_demo.py", "RUNME.md")}
FILES.update({"app.py", "engine.py", "export_guard.py", "gemini_api.py",
              "quotas.py", "restricted_policy.py", "static/ui.js"})
ADDED = {"tools/restricted_demo/test_boundary.py", "tools/restricted_demo/test_ui.js"}
ROOT = Path(__file__).absolute().parents[2]


class Hold(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Hold(reason)


def directory_id(path):
    require(path.is_absolute() and ".." not in path.parts
            and not str(path).startswith("\\\\"), "unsafe local path")
    for part in reversed([path, *path.parents]):
        info = part.lstat()
        require(stat.S_ISDIR(info.st_mode) and not
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "directory link or reparse point")
    require(info.st_ino and path.resolve(strict=True) == path, "directory identity")
    return info.st_dev, info.st_ino


def plan(home, blocked):
    parent_id = directory_id(home)
    child = home / ("NZ372-" + secrets.token_hex(16))
    for other in blocked:
        require(other.is_absolute() and ".." not in other.parts and
                not (child == other or child in other.parents or other in child.parents),
                "profile overlap")
    return child, parent_id


def verify_empty(path, parent_id, owned_id):
    require(directory_id(path.parent) == parent_id and directory_id(path) == owned_id,
            "profile identity changed")
    require(next(path.iterdir(), None) is None, "profile populated")


def reserve(proposal):
    """Synthetic tests only. Never adopt, migrate, or clear an existing directory."""
    path, parent_id = proposal
    require(directory_id(path.parent) == parent_id, "parent changed")
    path.mkdir(mode=0o700, exist_ok=False)
    owned_id = directory_id(path)
    verify_empty(path, parent_id, owned_id)
    return owned_id


def child_env(system, profile):
    # Fresh allowlist. No inherited variables, user home, PATH or provider settings.
    return {"SystemRoot": str(system), "RSA_DATA": str(profile)}


def confirm_handoff(path, parent_id, owned_id, console):
    """Only exercised by isolated fixtures. Never called by the check."""
    require(console.isatty() and console.readline() == "CONFIRM OFFLINE\n",
            "explicit offline confirmation required")
    require(re.fullmatch(r"NZ372-[0-9a-f]{32}", path.name), "profile name")
    verify_empty(path, parent_id, owned_id)


def command(executable, args, env):
    result = subprocess.run([str(executable), *args], cwd=ROOT, env=env,
                            stdin=subprocess.DEVNULL, capture_output=True, check=False)
    require(result.returncode == 0, "local inspection failed")
    return result.stdout


def checkout(pin, git):
    require(re.fullmatch("[0-9a-f]{40}", pin), "full candidate SHA required")
    require(git("symbolic-ref", "HEAD").strip() == ("refs/heads/" + BRANCH).encode(),
            "wrong branch")
    require(git("rev-list", "--parents", "-1", "HEAD").split() ==
            [pin.encode(), BASE.encode()], "wrong candidate or parent")
    require(git("show", "-s", "--format=%T", BASE).strip() == TREE.encode(), "base tree")
    require(git("show", "-s", "--format=%P", BASE).strip() == FROZEN.encode(), "lineage")
    require(git("show", "-s", "--format=%T", FROZEN).strip() == FROZEN_TREE.encode(),
            "frozen tree")
    changes = git("diff-tree", "--no-commit-id", "-r", "--name-status",
                  "--no-renames", BASE, pin).decode().splitlines()
    require(set(changes) == {"M\t" + name for name in FILES} |
            {"A\t" + name for name in ADDED}, "outside kit scope")
    require(not git("status", "--porcelain", "--ignored", "-uall"), "dirty checkout")
    require(all(row.startswith(b"H ") for row in git("ls-files", "-v", "-z").split(b"\0")
                if row), "hidden index entries")
    # Verify actual bytes even when index timestamps look clean.
    for entry in git("ls-tree", "-rz", pin).split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, kind, oid = meta.split()
        path = ROOT / name.decode()
        require(mode == b"100644" and kind == b"blob" and path.is_file()
                and path.resolve(strict=True) == path and not path.is_symlink(),
                "unexpected file type")
        data = path.read_bytes()
        digest = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        require(digest.encode() == oid, "checkout bytes differ from Git")


def port_check(table):
    # Numeric Windows netstat output. Examine local TCP endpoints only.
    seen = False
    for line in table.splitlines():
        fields = line.split()
        if fields and fields[0] == b"TCP":
            seen = True
            port = fields[1].rpartition(b":")[2] if len(fields) >= 4 else b""
            require(port.isdigit(), "unknown TCP table format")
            require(int(port) != 8773, "TCP 8773 occupied")
    require(seen, "no readable TCP table")


def check(pin):
    require(os.name == "nt" and sys.implementation.name == "cpython" and
            (3, 12) <= sys.version_info[:2] <= (3, 14), "Windows CPython 3.12-3.14 required")
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            "use -I -S -B")
    require(not os.environ.get("RSA_DATA"), "inherited RSA_DATA")
    system = Path(os.environ["SystemRoot"])
    home = Path(os.environ["USERPROFILE"])
    local = home / "AppData" / "Local"
    require(Path(os.environ["LOCALAPPDATA"]) == local, "nonstandard local profile")
    directory_id(system)
    directory_id(ROOT)
    require(Path.cwd() == ROOT, "run from kit checkout root")
    env = {"SystemRoot": str(system)}
    git_exe = Path(os.environ["ProgramFiles"]) / "Git" / "cmd" / "git.exe"
    require(git_exe.is_absolute(), "Git path")
    git_env = dict(env, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="NUL",
                   GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0",
                   GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")

    def git(*args):
        return command(git_exe, ["--no-pager", "-c", "core.fsmonitor=false",
                                 "-c", "core.untrackedCache=false", *args], git_env)

    checkout(pin, git)
    port_check(command(system / "System32" / "netstat.exe", ["-an"], env))
    path, _ = plan(home, (ROOT, home / "Desktop" / "NAZERA", local))
    require(child_env(system, path) == dict(env, RSA_DATA=str(path)), "unsafe environment")
    print("CHECK PASS (dry run only) |", sys.version.split()[0], "|", pin)
    print("Base", BASE, "| Frozen", FROZEN, "| Learning OFF | Restricted | Free-only")
    print("No profile created. TCP 8773 snapshot only. No capabilities qualified.")
    print("START HOLD: fixture evidence only. See RUNME.md.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--check", action="store_true", help="dry run (default)")
    parser.add_argument("--commit", required=True, help="trusted NZ-372 delivery SHA")
    args = parser.parse_args(argv)
    try:
        check(args.commit)
    except Hold as exc:
        print("HOLD:", exc)
        return 1
    except (OSError, KeyError, ValueError, RuntimeError):
        print("HOLD: cannot verify local prerequisites")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
