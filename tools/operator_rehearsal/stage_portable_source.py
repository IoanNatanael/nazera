"""Non-destructive portable source staging; never launches NAZERA.

Requires independently obtained external manifest SHA-256, canonical ZIP and
new absent local destination. Linux nonroot descriptor-relative writes only.
Windows native writer remains HOLD pending qualification.
"""
import argparse
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
MAX_ARCHIVE = 16 * 1024 * 1024
MAX_RATIO = 128
CHUNK = 65536
DIR_FLAGS = getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | os.O_RDONLY
LOCAL_FS = {"ext4", "xfs", "btrfs", "tmpfs", "overlay"}
RESERVED_PARENT = {"nazera", "researchstudioai", ".nazera", "profile"}
FORBIDDEN_IMPORTS = {"app", "engine", "autonomous_engine", "external_providers", "gemini_api",
                     "credentials", "storage_paths", "profile_guard", "quotas"}


class Hold(ValueError):
    pass


def need(ok):
    if not ok:
        raise Hold("HOLD_PORTABLE_STAGE")


def _platform():
    return (sys.platform == "linux" and os.geteuid() != 0
            and sys.implementation.name == "cpython" and (3, 12) <= sys.version_info[:2] <= (3, 14)
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and "RSA_DATA" not in os.environ and not FORBIDDEN_IMPORTS & set(sys.modules)
            and os.open in os.supports_dir_fd and os.mkdir in os.supports_dir_fd
            and os.stat in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW")
            and hasattr(os, "O_DIRECTORY"))


def _mount_local(path):
    # Read-only mount snapshot, not a proof of hostile mount namespace safety.
    with open("/proc/self/mountinfo", "r", encoding="utf-8", errors="strict") as f:
        raw = f.read(1024 * 1024 + 1)
    need(len(raw) <= 1024 * 1024)
    matches = []
    for line in raw.splitlines():
        left, right = line.split(" - ", 1)
        fields, filesystem = left.split(), right.split()[0]
        need(len(fields) >= 6)
        mount = re.sub(r"\\(040|011|012|134)", lambda m: chr(int(m.group(1), 8)), fields[4])
        target = Path(mount)
        if path == target or target in path.parents:
            matches.append((len(target.parts), filesystem))
    need(matches)
    depth = max(x[0] for x in matches)
    need(all(fs in LOCAL_FS for d, fs in matches if d == depth))


def _id(info):
    return info.st_dev, info.st_ino, stat.S_IFMT(info.st_mode), info.st_uid


def _directory(info, private=False):
    need(stat.S_ISDIR(info.st_mode) and info.st_ino)
    if private:
        need(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700)


@contextmanager
def _absolute_dir(path):
    # Pin each component independently with no-follow descriptors.
    fd = os.open(path.anchor, DIR_FLAGS)
    try:
        _directory(os.fstat(fd))
        for name in path.parts[1:]:
            before = os.stat(name, dir_fd=fd, follow_symlinks=False)
            _directory(before)
            child = os.open(name, DIR_FLAGS, dir_fd=fd)
            try:
                need(_id(os.fstat(child)) == _id(before))
            except BaseException:
                os.close(child)
                raise
            os.close(fd)
            fd = child
        need(_id(os.fstat(fd)) == _id(path.lstat()))
        yield fd
    finally:
        os.close(fd)


@contextmanager
def _descend(root_fd, relative, identities):
    fd = os.dup(root_fd)
    prefix = ""
    try:
        for name in relative.split("/") if relative else ():
            prefix = prefix + "/" + name if prefix else name
            before = os.stat(name, dir_fd=fd, follow_symlinks=False)
            _directory(before, private=True)
            need(_id(before) == identities[prefix])
            child = os.open(name, DIR_FLAGS, dir_fd=fd)
            try:
                need(_id(os.fstat(child)) == identities[prefix])
            except BaseException:
                os.close(child)
                raise
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _paths(check, archive_arg, manifest_arg, dest_arg):
    archive, manifest, dest = map(check._local_absolute, (archive_arg, manifest_arg, dest_arg))
    for path in (archive, manifest):
        check._parents(path)
        _mount_local(path)
    check._parents(dest)
    _mount_local(dest.parent)
    need(dest != archive and dest != manifest and archive != manifest
         and not (ROOT == dest or ROOT in dest.parents or dest in ROOT.parents)
         and all(part.casefold() not in RESERVED_PARENT for part in dest.parent.parts)
         and dest.name.casefold() not in RESERVED_PARENT and check._segment(dest.name))
    check._outside(dest, archive)
    check._outside(dest, manifest)
    # Never adopt even an existing empty root, nor follow a symlink.
    try:
        dest.lstat()
    except FileNotFoundError:
        pass
    else:
        raise Hold("HOLD_DESTINATION_EXISTS")
    info = dest.parent.lstat()
    need(info.st_uid == os.geteuid() and not info.st_mode & 0o022)
    return archive, manifest, dest


def _manifest(check, path, digest):
    need(check._hex(digest, 64))
    observed, raw = check._read(path, check.MAX_MANIFEST, keep=True)
    need(hmac.compare_digest(observed, digest))
    files, dirs = check._manifest(raw)
    metadata = json.loads(raw)
    return files, dirs, metadata["commit"], metadata["tree"]


@contextmanager
def _archive(check, path):
    before = path.lstat()
    check._regular(before, MAX_ARCHIVE)
    need(before.st_size >= 22)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        need(check._identity(os.fstat(fd)) == check._identity(before))
        with os.fdopen(os.dup(fd), "rb") as stream:
            def current():
                check._parents(path)
                need(check._identity(os.fstat(fd)) == check._identity(before)
                     == check._identity(path.lstat()))
            yield stream, before.st_size, current
            current()
    finally:
        os.close(fd)


def _eocd(stream, size, count):
    # Bound central directory count *before* zipfile constructs its objects;
    # normal canonical source archives only, single disk, no ZIP64/comments.
    stream.seek(size - 22)
    sig, disk, disk_cd, disk_count, total, cd_size, offset, comment = struct.unpack(
        "<4s4H2IH", stream.read(22))
    need(sig == b"PK\x05\x06" and disk == disk_cd == comment == 0
         and disk_count == total == count and total > 0
         and count * 46 <= cd_size <= count * (46 + 240)
         and offset + cd_size == size - 22 and offset >= 30)
    # EOCD count alone is not authoritative. Walk bounded central record
    # framing before giving the archive to zipfile's object parser.
    stream.seek(offset)
    for _ in range(count):
        raw = stream.read(46)
        need(len(raw) == 46 and raw[:4] == b"PK\x01\x02")
        nlen, extra, note, start_disk = struct.unpack_from("<4H", raw, 28)
        need(0 < nlen <= 240 and extra == note == start_disk == 0)
        need(len(stream.read(nlen)) == nlen and stream.tell() <= size - 22)
    need(stream.tell() == size - 22)
    return offset


def _zip_inventory(check, zf, stream, files, cd_offset):
    infos = zf.infolist()
    need(len(infos) == len(files) and not zf.comment)
    seen = set()
    end = 0
    for info in sorted(infos, key=lambda x: x.header_offset):
        name = info.filename
        need(name == info.orig_filename and not info.is_dir() and name not in seen
             and name in files and info.header_offset == end
             and info.create_system == 3 and info.external_attr >> 16 in (0o100644, 0o100755)
             and info.external_attr & 0xFFFF == 0
             and not info.extra and not info.comment and info.flag_bits == 0
             and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
        check._path_parts(name)
        length, _ = files[name]
        need(info.file_size == length and 0 <= info.compress_size <= MAX_ARCHIVE
             and length <= MAX_RATIO * max(1, info.compress_size)
             and (info.compress_type != zipfile.ZIP_STORED or length == info.compress_size))
        # Verify each local header agrees with the central directory, with
        # exact contiguous payloads and no hidden/overlapping extra entries.
        stream.seek(info.header_offset)
        sig, version, flags, method, _, _, crc, compressed, expanded, nlen, extra = struct.unpack(
            "<4s5H3I2H", stream.read(30))
        raw_name = stream.read(nlen)
        need(sig == b"PK\x03\x04" and version == info.extract_version
             and flags == info.flag_bits and method == info.compress_type
             and crc == info.CRC and compressed == info.compress_size
             and expanded == info.file_size and not extra and raw_name == name.encode("ascii"))
        end = info.header_offset + 30 + nlen + compressed
        need(end <= cd_offset)
        seen.add(name)
    need(seen == set(files) and end == cd_offset)
    return {i.filename: i for i in infos}


def _verify_member(zf, entry, expected, output=None):
    length, digest = expected
    count, sha = 0, hashlib.sha256()
    with zf.open(entry, "r") as stream:
        while count <= length:
            data = stream.read(min(CHUNK, length + 1 - count))
            if not data:
                break
            count += len(data)
            need(count <= length)
            sha.update(data)
            if output is not None:
                view = memoryview(data)
                while view:
                    written = os.write(output, view)
                    need(0 < written <= len(view))
                    view = view[written:]
    need(count == length and hmac.compare_digest(sha.hexdigest(), digest))


def _stage(check, zf, entries, files, dirs, dest, current, manifest, digest, on_attempted, on_created):
    oldmask = os.umask(0o077)
    try:
        with _absolute_dir(dest.parent) as parent:
            parent_id = _id(os.fstat(parent))
            need(parent_id == _id(dest.parent.lstat()) and os.fstat(parent).st_uid == os.geteuid()
                 and not os.fstat(parent).st_mode & 0o022)
            vfs = os.fstatvfs(parent)
            need(vfs.f_bavail * vfs.f_frsize >= sum(size for size, _ in files.values()) + 1024 * 1024)
            current()
            # Record the attempt *before* the syscall. An interruption can
            # occur after a successful mkdir but before the success callback.
            # Do not assert no destination was created in that uncertainty.
            on_attempted()
            try:
                os.mkdir(dest.name, 0o700, dir_fd=parent)  # exclusive new name
            except FileExistsError:
                # A concurrent creator may have won since _paths(). This
                # syscall did not create/adopt their directory; never inspect it.
                raise Hold("HOLD_DESTINATION_EXISTS") from None
            on_created()
            created_info = os.stat(dest.name, dir_fd=parent, follow_symlinks=False)
            _directory(created_info, private=True)
            root = os.open(dest.name, DIR_FLAGS, dir_fd=parent)
            try:
                rootinfo = os.fstat(root)
                _directory(rootinfo, private=True)
                need(_id(rootinfo) == _id(created_info) and not os.listdir(root))
                def root_current():
                    check._parents(dest)
                    _directory(os.fstat(root), private=True)
                    need(_id(os.fstat(parent)) == parent_id == _id(dest.parent.lstat())
                         and _id(os.fstat(root)) == _id(rootinfo) == _id(dest.lstat())
                         and _id(os.stat(dest.name, dir_fd=parent, follow_symlinks=False)) == _id(rootinfo))
                identities = {"": _id(rootinfo)}
                root_current()
                for relative in sorted(dirs - {""}, key=lambda v: (v.count("/"), v)):
                    base, _, leaf = relative.rpartition("/")
                    root_current()
                    with _descend(root, base, identities) as folder:
                        os.mkdir(leaf, 0o700, dir_fd=folder)
                        info = os.stat(leaf, dir_fd=folder, follow_symlinks=False)
                        _directory(info, private=True)
                        child = os.open(leaf, DIR_FLAGS, dir_fd=folder)
                        try:
                            _directory(os.fstat(child), private=True)
                            need(_id(os.fstat(child)) == _id(info) and not os.listdir(child))
                        finally:
                            os.close(child)
                        identities[relative] = _id(info)
                file_ids = {}
                for name in sorted(files):
                    base, _, leaf = name.rpartition("/")
                    root_current()
                    with _descend(root, base, identities) as folder:
                        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                        fd = os.open(leaf, flags, 0o600, dir_fd=folder)
                        try:
                            info = os.fstat(fd)
                            need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                                 and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1)
                            _verify_member(zf, entries[name], files[name], output=fd)
                            final = os.fstat(fd)
                            need(_id(final) == _id(info) and final.st_nlink == 1
                                 and final.st_size == files[name][0]
                                 and _id(os.stat(leaf, dir_fd=folder, follow_symlinks=False)) == _id(info))
                            need(stat.S_IMODE(final.st_mode) == 0o600)
                            file_ids[name] = _id(final)
                            os.fsync(fd)
                        finally:
                            os.close(fd)
                current()
                root_current()
                # Exact existing NZ613 verifier performs entire independent
                # inventory and content readback, not a duplicated parser.
                need(check.inspect_distribution(str(dest), str(manifest), digest))
                # Final permissions/inodes, independent of byte-only readback.
                for directory in sorted(dirs):
                    with _descend(root, directory, identities) as folder:
                        need(_id(os.fstat(folder)) == identities[directory])
                        _directory(os.fstat(folder), private=True)
                for name, expected in file_ids.items():
                    base, _, leaf = name.rpartition("/")
                    with _descend(root, base, identities) as folder:
                        info = os.stat(leaf, dir_fd=folder, follow_symlinks=False)
                        need(_id(info) == expected and stat.S_IMODE(info.st_mode) == 0o600
                             and info.st_nlink == 1 and info.st_size == files[name][0])
                current()
                root_current()
            finally:
                os.close(root)
    finally:
        os.umask(oldmask)


def stage(archive_arg, manifest_arg, digest, dest_arg):
    base = {"start": "HOLD_CURRENT_START", "operational_authority": False,
            "launch": "NOT_STARTED", "signature": "NOT_VERIFIED",
            "windows_native": "NOT_QUALIFIED"}
    if not _platform():
        return {**base, "status": "HOLD_REQUIRE_NONROOT_LINUX_ISOLATED_CPYTHON_NO_PROFILE"}
    attempted = False
    created = False
    phase = "SOURCE_PATHS"
    def mark_attempt():
        nonlocal attempted
        attempted = True
    def mark():
        nonlocal created
        created = True
    try:
        sys.path.insert(0, str(ROOT))
        from tools.operator_rehearsal import current_install_preflight as check
        archive, manifest, dest = _paths(check, archive_arg, manifest_arg, dest_arg)
        phase = "EXTERNAL_MANIFEST"
        files, dirs, commit, tree = _manifest(check, manifest, digest)
        phase = "ZIP_INVENTORY_AND_CONTENT_PREFLIGHT"
        with _archive(check, archive) as (stream, size, current):
            cd_offset = _eocd(stream, size, len(files))
            with zipfile.ZipFile(stream, "r") as zf:
                entries = _zip_inventory(check, zf, stream, files, cd_offset)
                # First pass reads/checks all bytes before *any* output.
                for name in sorted(files):
                    _verify_member(zf, entries[name], files[name])
                current()
                phase = "EXCLUSIVE_STAGE_AND_READBACK"
                _stage(check, zf, entries, files, dirs, dest, current, manifest, digest, mark_attempt, mark)
        return {**base, "status": "STAGED_SOURCE_BYTES_MATCH", "commit": commit, "tree": tree,
                "files": len(files), "bytes": sum(size for size, _ in files.values()),
                "manifest_sha256": digest, "permissions": "PRIVATE_DATA_ONLY_NO_EXECUTABLE_BITS",
                "atomicity": "NO_CRASH_ATOMICITY_CLAIM", "native_start": "HOLD"}
    except (Exception, KeyboardInterrupt) as exc:
        conflict = type(exc) is Hold and str(exc) == "HOLD_DESTINATION_EXISTS"
        if created:
            status, reason = "HOLD_PARTIAL_DESTINATION_RETAINED_NO_RETRY", "CHECK_FAILED"
        elif conflict:
            status, reason = "HOLD_NO_DESTINATION_CREATED", "DESTINATION_EXISTS"
        elif attempted:
            status, reason = "HOLD_DESTINATION_CREATION_UNCONFIRMED_NO_RETRY", "CREATION_OUTCOME_UNCONFIRMED"
        else:
            status, reason = "HOLD_NO_DESTINATION_CREATED", "CHECK_FAILED"
        return {**base, "status": status, "phase": phase, "reason": reason,
                "cleanup": "NO_AUTOMATIC_DELETION"}


def _audit(event, args):
    if (event.startswith("socket.") or event in
            {"subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn",
             "os.startfile", "webbrowser.open", "urllib.Request"}):
        raise PermissionError("offline source staging")
    if event == "import" and args and args[0].split(".", 1)[0] in FORBIDDEN_IMPORTS:
        raise PermissionError("product runtime forbidden")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--archive", required=True, help="absolute canonical source ZIP")
    parser.add_argument("--manifest", required=True, help="absolute external manifest")
    parser.add_argument("--manifest-sha256", required=True, help="independently obtained SHA-256")
    parser.add_argument("--destination", required=True, help="absolute NEW absent side-by-side folder")
    args = parser.parse_args(argv)
    sys.addaudithook(_audit)
    result = stage(args.archive, args.manifest, args.manifest_sha256, args.destination)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "STAGED_SOURCE_BYTES_MATCH" else 3


if __name__ == "__main__":
    raise SystemExit(main())
