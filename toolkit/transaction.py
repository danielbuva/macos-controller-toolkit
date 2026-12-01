"""Local, hash-pinned file transactions. Callers must stop the game and its updater.

One directory flock serializes toolkit writers even with different state directories.
An additional state lock protects the journal. Each file replacement is atomic.
A durable journal lets a later invocation return an incomplete operation to the
registered originals. There is no cross-file atomic rename or lock on Steam.
"""

from __future__ import annotations

import contextlib
import ctypes
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import unicodedata
import uuid
from pathlib import Path, PurePosixPath


class TransactionError(RuntimeError):
    """Operation refused, or an interrupted operation still needs attention."""


_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
_CREATE = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
_DIGEST = re.compile(r"[0-9a-f]{64}")
_JOURNAL = "transaction-v1.json"


@contextlib.contextmanager
def _directory(path, *, dir_fd=None):
    fd = os.open(path, _DIR, dir_fd=dir_fd)
    try:
        yield fd
    finally:
        os.close(fd)


@contextlib.contextmanager
def _parent(base, name):
    """Anchor every target operation to real directories, including during rename."""
    parts = PurePosixPath(name).parts
    with contextlib.ExitStack() as stack:
        fd = stack.enter_context(_directory(base))
        for part in parts[:-1]:
            fd = stack.enter_context(_directory(part, dir_fd=fd))
        yield fd, parts[-1]


@contextlib.contextmanager
def _reader(fd, name):
    with os.fdopen(os.open(name, _READ, dir_fd=fd), "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise TransactionError(f"Expected a regular file: {name}")
        yield handle


def _digest(handle):
    handle.seek(0)
    digest = hashlib.sha256()
    for block in iter(lambda: handle.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def _current(fd, name):
    try:
        with _reader(fd, name) as handle:
            return _digest(handle)
    except FileNotFoundError:
        return None


def _hashes(base, paths):
    values = {}
    for path in paths:
        with _parent(base, path) as (fd, name):
            values[path] = _current(fd, name)
    return values


def _copy(handle, dest, metadata):
    """Copy data and the selected metadata donor onto a new exclusive file."""
    handle.seek(0)
    if sys.platform == "darwin":
        # fcopyfile(3), copyfile.h: ACL=1, STAT=2, XATTR=4, DATA=8.
        copy = ctypes.CDLL(None, use_errno=True).fcopyfile
        copy.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        for source, flags in ((handle, 8), (metadata, 7)):
            if copy(source.fileno(), dest.fileno(), None, flags):
                err = ctypes.get_errno()
                raise OSError(err, os.strerror(err))
    else:
        shutil.copyfileobj(handle, dest, length=1024 * 1024)
        dest.flush()
        info = os.fstat(metadata.fileno())
        os.fchmod(dest.fileno(), stat.S_IMODE(info.st_mode))
        os.utime(dest.fileno(), ns=(info.st_atime_ns, info.st_mtime_ns))
        if hasattr(os, "listxattr"):
            for key in os.listxattr(metadata.fileno()):
                os.setxattr(dest.fileno(), key, os.getxattr(metadata.fileno(), key))
    os.fsync(dest.fileno())


def _checked_definition(originals, outputs):
    if not originals or originals.keys() != outputs.keys() or originals == outputs:
        raise TransactionError("Expected matching, nonempty lists with at least one change")
    normalized = set()
    for path in originals:
        if not isinstance(path, str):
            raise TransactionError("Expected a relative target path")
        p = PurePosixPath(path)
        if (not p.parts or p.is_absolute() or p.as_posix() != path or ".." in p.parts
                or "\\" in path or "\x00" in path):
            raise TransactionError(f"Invalid relative target: {path!r}")
        key = unicodedata.normalize("NFD", path).casefold()
        if key in normalized:
            raise TransactionError("Target paths overlap on a case-insensitive filesystem")
        normalized.add(key)
        for digest in (outputs[path], originals[path] if originals[path] is not None else outputs[path]):
            if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
                raise TransactionError(f"Invalid SHA-256 for {path}")
    if any(str(p) in normalized for path in normalized for p in PurePosixPath(path).parents):
        raise TransactionError("A target was also named as a directory")


def _location(path):
    path = Path(path).absolute()
    if path.is_symlink():
        raise TransactionError(f"Refusing a linked directory: {path.name}")
    return path.resolve()


class _Install:
    def __init__(self, root, state, originals, outputs):
        _checked_definition(originals, outputs)
        self.root, self.state = _location(root), _location(state)
        if (self.root == self.state or self.root in self.state.parents
                or self.state in self.root.parents):
            raise TransactionError("Use a separate state directory outside the installation")
        self.originals, self.outputs = dict(originals), dict(outputs)
        self.journal = self.state / _JOURNAL

    def _binding(self):
        # The volume device number can change after a reboot on macOS.
        key = [str(self.root), self.root.stat().st_ino, self.originals, self.outputs]
        return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()

    @property
    def backup(self):
        return self.state / ("originals-" + self._binding())

    def snapshot(self):
        if not self.root.is_dir():
            return "unsupported"
        try:
            values = _hashes(self.root, self.originals)
        except (NotADirectoryError, FileNotFoundError):
            return "unsupported"
        if values == self.originals:
            return "original"
        if values == self.outputs:
            return "patched"
        if any(values[k] is None and self.originals[k] is not None for k in values):
            return "unsupported"
        return "modified"

    def interrupted(self):
        return os.path.lexists(self.journal)

    @contextlib.contextmanager
    def lock(self):
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        with _directory(self.root) as root_fd, _directory(self.state) as state_fd:
            try:
                for fd in (root_fd, state_fd):
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise TransactionError("Another installation operation is running") from exc
            yield

    def record(self, token, phase):
        record = {"binding": self._binding(), "id": token, "phase": phase}
        with tempfile.NamedTemporaryFile(mode="w", dir=self.state, prefix=".journal-",
                                         delete=False) as handle:
            try:
                json.dump(record, handle)
                handle.flush()
                os.fsync(handle.fileno())
                os.replace(handle.name, self.journal)
            finally:
                Path(handle.name).unlink(missing_ok=True)
        with _directory(self.state) as fd:
            os.fsync(fd)

    def read_record(self):
        with _directory(self.state) as fd, _reader(fd, _JOURNAL) as handle:
            try:
                record = json.loads(handle.read(4097))
            except (ValueError, UnicodeError) as exc:
                raise TransactionError("Unreadable journal; original files have been retained") from exc
        if (not isinstance(record, dict) or record.get("binding") != self._binding()
                or not re.fullmatch("[0-9a-f]{32}", str(record.get("id")))
                or record.get("phase") not in ("preparing", "writing")):
            raise TransactionError("Journal does not match this installation and patch version")
        return record["id"], record["phase"]

    def finish(self, token):
        work = self.state / ("work-" + token)
        if os.path.lexists(work):
            if work.is_symlink():
                raise TransactionError("Unexpected linked work directory")
            shutil.rmtree(work)
        self.journal.unlink()
        with _directory(self.state) as fd:
            os.fsync(fd)

    def backups(self, token, *, create):
        backup = self.backup
        if create:
            backup.mkdir(mode=0o700, exist_ok=True)
            with _directory(self.state) as fd:
                os.fsync(fd)
        with _directory(backup) as backup_fd:
            for path, expected in self.originals.items():
                if expected is None:
                    continue
                name = _backup_name(path)
                existing = _current(backup_fd, name)
                if create and existing is None:
                    with _parent(self.root, path) as (src_fd, src_name), _reader(src_fd, src_name) as source:
                        scratch = self.state / ("work-" + token) / name
                        with scratch.open("x+b") as dest:
                            _copy(source, dest, source)
                            if _digest(dest) != expected:
                                raise TransactionError(f"Original changed while backing up {path}")
                        os.rename(scratch, name, dst_dir_fd=backup_fd)
                    os.fsync(backup_fd)
                elif existing != expected:
                    raise TransactionError(f"Missing or damaged original backup for {path}")

    def replace(self, path, source_base, source_name, expected, desired, token, *, install):
        with _parent(self.root, path) as (fd, name):
            scratch = ".controller-" + token + ".tmp"
            actual = _current(fd, name)
            if actual not in (expected, desired):
                raise TransactionError(f"File changed during the transaction: {path}")
            # An interrupted copy can leave an incomplete temporary sibling.
            try:
                os.unlink(scratch, dir_fd=fd)
            except FileNotFoundError:
                pass
            if actual == desired:
                return
            if desired is None:
                os.unlink(name, dir_fd=fd)
            else:
                with contextlib.ExitStack() as stack:
                    src_fd, src = stack.enter_context(_parent(source_base, source_name))
                    source = stack.enter_context(_reader(src_fd, src))
                    metadata = source
                    if install and self.originals[path] is not None:
                        backup_fd = stack.enter_context(_directory(self.backup))
                        metadata = stack.enter_context(_reader(backup_fd, _backup_name(path)))
                    try:
                        with os.fdopen(os.open(scratch, _CREATE, 0o600, dir_fd=fd), "w+b") as dest:
                            _copy(source, dest, metadata)
                            if _digest(dest) != desired:
                                raise TransactionError(f"Staged file failed verification: {path}")
                        if _current(fd, name) != expected:
                            raise TransactionError(f"File changed before replacement: {path}")
                        os.replace(scratch, name, src_dir_fd=fd, dst_dir_fd=fd)
                    finally:
                        try:
                            os.unlink(scratch, dir_fd=fd)
                        except FileNotFoundError:
                            pass
            os.fsync(fd)
            if _current(fd, name) != desired:
                raise TransactionError(f"Installed file failed verification: {path}")

    def original(self, token):
        # Inspect the complete set before overwriting any file in a mixed state.
        current = _hashes(self.root, self.originals)
        for path, actual in current.items():
            if actual not in (self.originals[path], self.outputs[path]):
                raise TransactionError(f"Refusing to overwrite an unrecognized file: {path}")
        self.backups(token, create=False)
        for path in self.originals:
            self.replace(path, self.backup, _backup_name(path), self.outputs[path],
                         self.originals[path], token, install=False)
        if self.snapshot() != "original":
            raise TransactionError("Restored set failed verification")

    def recover(self):
        if not self.interrupted():
            return self.snapshot()
        token, phase = self.read_record()
        if phase == "writing":
            self.original(token)
        self.finish(token)
        return self.snapshot()


def _backup_name(path):
    return hashlib.sha256(path.encode()).hexdigest()


def verify_stage(stage, outputs):
    """Require an exact generated file set and match each registered output digest."""
    observed = set()
    for entry in stage.rglob("*"):
        if entry.is_symlink():
            raise TransactionError("Build produced a linked output")
        if not entry.is_dir():
            observed.add(entry.relative_to(stage).as_posix())
    if observed != outputs.keys() or _hashes(stage, outputs) != outputs:
        raise TransactionError("Build contents differ from registered output hashes or file list")


def inspect(root, state, originals, outputs):
    """Read-only. Never creates state, locks, backups, or directories."""
    try:
        target = _Install(root, state, originals, outputs)
        return "interrupted" if target.interrupted() else target.snapshot()
    except OSError as exc:
        raise TransactionError(str(exc)) from exc


def backup_status(root, state, originals, outputs):
    """Hash every required original; a content match alone cannot authorize restore."""
    target = _Install(root, state, originals, outputs)
    if not target.root.is_dir():
        return "missing"
    if not os.path.lexists(target.backup):
        return "missing"
    try:
        target.backups(None, create=False)
    except (TransactionError, FileNotFoundError, NotADirectoryError):
        return "damaged"
    except OSError as exc:
        raise TransactionError(str(exc)) from exc
    return "verified"


def _execute(root, state, originals, outputs, operation, build=None):
    try:
        target = _Install(root, state, originals, outputs)
        with target.lock():
            if operation == "recover":
                return target.recover()
            if target.interrupted():
                raise TransactionError("An interrupted transaction needs recovery")
            current = target.snapshot()
            must_start, final = ("original", "patched") if operation == "apply" else ("patched", "original")
            if current == final:
                return final
            if current != must_start:
                raise TransactionError(f"Cannot {operation}: the installation is {current}")
            token = uuid.uuid4().hex
            target.record(token, "preparing")
            try:
                if operation == "apply":
                    work = target.state / ("work-" + token)
                    stage = work / "output"
                    work.mkdir(mode=0o700)
                    stage.mkdir(mode=0o700)
                    build(stage)
                    verify_stage(stage, target.outputs)
                    target.backups(token, create=True)
                else:
                    target.backups(token, create=False)
                if target.snapshot() != must_start:
                    raise TransactionError("The game changed during preflight")
                target.record(token, "writing")
                if operation == "restore":
                    target.original(token)
                else:
                    for path in target.outputs:
                        target.replace(path, stage, path, target.originals[path], target.outputs[path],
                                       token, install=True)
                if target.snapshot() != final:
                    raise TransactionError("Installed set failed verification")
                target.finish(token)
            except (Exception, SystemExit) as exc:
                if target.interrupted():
                    try:
                        result = target.recover()
                    except (OSError, TransactionError) as recovery:
                        raise TransactionError(f"{exc}. Recovery still needed: {recovery}") from exc
                    raise TransactionError(f"{exc}. Installation state: {result}") from exc
                raise
            return final
    except OSError as exc:
        raise TransactionError(str(exc)) from exc


def apply(root, state, originals, outputs, build):
    """Run build(empty_stage), validate its complete output and install it."""
    return _execute(root, state, originals, outputs, "apply", build)


def restore(root, state, originals, outputs):
    """Replace a recognized patched set with the verified originals."""
    return _execute(root, state, originals, outputs, "restore")


def recover(root, state, originals, outputs):
    """Discard incomplete preparation, or return a known mixed set to originals."""
    return _execute(root, state, originals, outputs, "recover")
