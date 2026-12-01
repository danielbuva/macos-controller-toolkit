"""Independent byte fixtures; no Unity library, game installation or controller."""
import fcntl
import hashlib
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from toolkit import transaction as tx


def digest(data):
    return hashlib.sha256(data).hexdigest()


class SimulatedPowerLoss(BaseException):
    pass


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "Installed Game"
        self.state = self.base / "toolkit state"
        self.before = {"Data/input": b"original mapping", "Data/readers": b"original readers",
                       "Game helper": None}
        self.after = {"Data/input": b"new mapping", "Data/readers": b"new readers",
                      "Game helper": b"new fixture"}
        self.originals = {k: digest(v) if v is not None else None for k, v in self.before.items()}
        self.outputs = {k: digest(v) for k, v in self.after.items()}
        self.args = self.root, self.state, self.originals, self.outputs
        (self.root / "Data").mkdir(parents=True)
        self.write(self.root, self.before)
        (self.root / "keep").write_bytes(b"unrelated")

    def write(self, base, contents):
        for path, data in contents.items():
            if data is not None:
                dest = base / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
                dest.chmod(0o751 if path == "Game helper" else 0o640)

    def build(self, stage):
        self.write(stage, self.after)

    def apply(self):
        return tx.apply(*self.args, self.build)

    def crash_replacing(self, operation, index):
        original_replace = os.replace
        count = 0

        def interrupted(src, dest, *args, **kwargs):
            nonlocal count
            original_replace(src, dest, *args, **kwargs)
            if "dst_dir_fd" in kwargs:
                count += 1
                if count == index:
                    raise SimulatedPowerLoss()

        with patch.object(os, "replace", interrupted), self.assertRaises(SimulatedPowerLoss):
            operation()
        self.assertEqual(tx.inspect(*self.args), "interrupted")

    def test_inspect_is_read_only(self):
        self.assertEqual(tx.inspect(*self.args), "original")
        self.assertEqual(tx.backup_status(*self.args), "missing")
        self.assertFalse(self.state.exists())

    def test_apply_repeat_restore_repeat(self):
        original_time = 1600000000000000000
        os.utime(self.root / "Data/input", ns=(original_time, original_time))
        self.assertEqual(self.apply(), "patched")
        self.assertEqual(tx.inspect(*self.args), "patched")
        self.assertEqual(stat.S_IMODE((self.root / "Game helper").stat().st_mode), 0o751)
        self.assertEqual((self.root / "Data/input").stat().st_mtime_ns, original_time)
        self.assertEqual(tx.apply(*self.args, lambda stage: self.fail("unexpected rebuild")), "patched")
        self.assertEqual(tx.restore(*self.args), "original")
        self.assertEqual(tx.restore(*self.args), "original")
        self.assertFalse((self.root / "Game helper").exists())
        self.assertEqual((self.root / "keep").read_bytes(), b"unrelated")
        self.assertEqual((self.root / "Data/input").stat().st_mtime_ns, original_time)
        self.assertEqual(stat.S_IMODE((self.root / "Data/input").stat().st_mode), 0o640)

    @unittest.skipUnless(sys.platform == "darwin", "macOS file metadata")
    def test_macos_extended_attributes(self):
        import subprocess
        path = self.root / "Data/input"
        subprocess.run(["/usr/bin/xattr", "-w", "test.controller.toolkit", "fixture", str(path)], check=True)
        for operation in (self.apply, lambda: tx.restore(*self.args)):
            operation()
            self.assertEqual(subprocess.check_output(["/usr/bin/xattr", "-p", "test.controller.toolkit",
                                                       str(path)]).strip(), b"fixture")

    def test_reject_broken_and_out_of_scope_builds(self):
        def wrong(stage):
            self.build(stage)
            (stage / "Data/input").write_bytes(b"oops")

        def outside(stage):
            self.build(stage)
            (stage / "extra").write_bytes(b"unexpected")

        def linked(stage):
            self.build(stage)
            (stage / "linked").symlink_to(self.root / "keep")

        def missing(stage):
            pass

        for build in (wrong, outside, linked, missing):
            with self.subTest(build=build), self.assertRaises(tx.TransactionError):
                tx.apply(*self.args, build)
            self.assertEqual(tx.inspect(*self.args), "original")
            self.assertFalse((self.root / "Game helper").exists())
            self.assertFalse(list(self.state.glob("work-*")))

    def test_updated_and_missing_installations_are_classified_and_refused(self):
        target = self.root / "Data/input"
        for data, state in ((b"new game build", "modified"), (None, "unsupported")):
            target.unlink(missing_ok=True)
            if data is not None:
                target.write_bytes(data)
            self.assertEqual(tx.inspect(*self.args), state)
            with self.assertRaisesRegex(tx.TransactionError, state):
                self.apply()

    def test_no_restore_over_game_update(self):
        self.apply()
        (self.root / "Data/readers").write_bytes(b"Steam update")
        with self.assertRaisesRegex(tx.TransactionError, "modified"):
            tx.restore(*self.args)
        self.assertEqual((self.root / "Data/input").read_bytes(), self.after["Data/input"])

    def test_missing_and_corrupt_backup_check_all_before_restore(self):
        self.apply()
        name = hashlib.sha256(b"Data/readers").hexdigest()
        backup = next(self.state.glob("originals-*")) / name
        self.assertEqual(tx.backup_status(*self.args), "verified")
        for replacement in (b"corrupt", None):
            backup.unlink()
            if replacement:
                backup.write_bytes(replacement)
            self.assertEqual(tx.backup_status(*self.args), "damaged")
            with self.assertRaisesRegex(tx.TransactionError, "backup"):
                tx.restore(*self.args)
            self.assertEqual(tx.inspect(*self.args), "patched")
            self.assertEqual((self.root / "Data/input").read_bytes(), self.after["Data/input"])

    def test_installed_bytes_do_not_grant_restore_provenance(self):
        self.write(self.root, self.after)
        self.assertEqual(tx.inspect(*self.args), "patched")
        with self.assertRaises(tx.TransactionError):
            tx.restore(*self.args)
        self.assertEqual(tx.inspect(*self.args), "patched")

    def test_interrupted_install_recovers_verified_originals(self):
        self.crash_replacing(self.apply, 2)
        with self.assertRaisesRegex(tx.TransactionError, "needs recovery"):
            self.apply()
        self.assertEqual((self.root / "Data/readers").read_bytes(), self.after["Data/readers"])
        self.assertEqual(tx.recover(*self.args), "original")
        self.assertEqual(tx.recover(*self.args), "original")
        self.assertEqual(self.apply(), "patched")

    def test_process_death_leaves_partial_sibling_and_recover_cleans_it(self):
        import subprocess
        # This exits the child halfway through writing the second replacement.
        # No context manager, finally block or normal Python cleanup runs.
        worker = """
import json, os, sys
from pathlib import Path
from toolkit import transaction as tx
root, state, originals, outputs, data = json.load(sys.stdin)
def build(stage):
    for name, content in data.items():
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())
copy = tx._copy
def crash(source, dest, metadata):
    if Path(root, "Data/input").read_bytes() == b"new mapping":
        dest.write(b"incomplete")
        dest.flush()
        os._exit(73)
    copy(source, dest, metadata)
tx._copy = crash
tx.apply(Path(root), Path(state), originals, outputs, build)
"""
        payload = [str(self.root), str(self.state), self.originals, self.outputs,
                   {k: v.decode() for k, v in self.after.items()}]
        process = subprocess.run([sys.executable, "-c", worker], check=False, input=json.dumps(payload),
                                 text=True, cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(process.returncode, 73)
        self.assertEqual(tx.inspect(*self.args), "interrupted")
        self.assertEqual(len(list(self.root.rglob(".controller-*.tmp"))), 1)
        self.assertEqual(tx.recover(*self.args), "original")
        self.assertFalse(list(self.root.rglob(".controller-*.tmp")))

    def test_interrupted_restore_finishes_restoring(self):
        self.apply()
        self.crash_replacing(lambda: tx.restore(*self.args), 1)
        self.assertEqual(tx.recover(*self.args), "original")
        self.assertFalse((self.root / "Game helper").exists())

    def test_interrupted_preparation_discards_only_scratch(self):
        def crash(stage):
            self.build(stage)
            raise SimulatedPowerLoss()
        with self.assertRaises(SimulatedPowerLoss):
            tx.apply(*self.args, crash)
        self.assertEqual(tx.recover(*self.args), "original")
        self.assertFalse(list(self.state.glob("work-*")))
        self.assertFalse(list(self.state.glob("originals-*")))

    def test_recovery_rejects_external_change_before_any_restoration(self):
        self.crash_replacing(self.apply, 1)
        (self.root / "Data/readers").write_bytes(b"update during outage")
        with self.assertRaisesRegex(tx.TransactionError, "unrecognized"):
            tx.recover(*self.args)
        self.assertEqual((self.root / "Data/input").read_bytes(), self.after["Data/input"])
        self.assertEqual(tx.inspect(*self.args), "interrupted")

    def test_malformed_or_changed_version_journal_cannot_authorize_rollback(self):
        self.crash_replacing(self.apply, 1)
        journal = next(self.state.glob("*.json"))
        record = journal.read_bytes()
        for value in ("[]", "{", json.dumps({"binding": "unknown", "id": "../../outside"})):
            journal.write_text(value)
            with self.assertRaises(tx.TransactionError):
                tx.recover(*self.args)
            self.assertEqual((self.root / "Data/input").read_bytes(), self.after["Data/input"])
        journal.write_bytes(record)
        changed = {**self.outputs, "Data/readers": digest(b"new build")}
        with self.assertRaisesRegex(tx.TransactionError, "does not match"):
            tx.recover(self.root, self.state, self.originals, changed)
        self.assertEqual(tx.recover(*self.args), "original")

    def test_failed_rename_rolls_back_completely(self):
        replace = os.replace
        failed = False

        def fail_second(src, dest, *args, **kwargs):
            nonlocal failed
            if dest == "readers" and not failed:
                failed = True
                raise OSError("injected write failure")
            return replace(src, dest, *args, **kwargs)

        with patch.object(os, "replace", fail_second), self.assertRaisesRegex(tx.TransactionError, "original"):
            self.apply()
        self.assertEqual(tx.inspect(*self.args), "original")
        self.assertFalse(list(self.root.rglob(".controller-*.tmp")))

    def test_game_update_during_build_stays_in_place(self):
        def update(stage):
            self.build(stage)
            (self.root / "Data/readers").write_bytes(b"Steam moved ahead")
        with self.assertRaises(tx.TransactionError):
            tx.apply(*self.args, update)
        self.assertEqual((self.root / "Data/readers").read_bytes(), b"Steam moved ahead")
        self.assertEqual((self.root / "Data/input").read_bytes(), self.before["Data/input"])
        self.assertEqual(tx.inspect(*self.args), "modified")

    def test_lock_prevents_writers_even_with_different_state_paths(self):
        fd = os.open(self.root, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(tx.TransactionError, "running"):
                self.apply()
        finally:
            os.close(fd)
        self.assertEqual(self.apply(), "patched")

    def test_unsafe_paths_rejected(self):
        for invalid in ("../outside", "/tmp/test", "a//b", "./a", "a/../b", ""):
            with self.subTest(invalid=invalid), self.assertRaises(tx.TransactionError):
                tx.inspect(self.root, self.state, {invalid: digest(b"a")}, {invalid: digest(b"b")})
        for alias in ("DATA/input", "Data"):
            with self.subTest(alias=alias), self.assertRaises(tx.TransactionError):
                tx.inspect(self.root, self.state, {**self.originals, alias: None},
                           {**self.outputs, alias: digest(b"x")})
        with self.assertRaises(tx.TransactionError):
            tx.inspect(self.root, self.root / "state", self.originals, self.outputs)

    def test_symlink_component_and_final_file_refused(self):
        data = self.root / "Data"
        data.rename(self.base / "outside")
        data.symlink_to(self.base / "outside", target_is_directory=True)
        with self.assertRaises(tx.TransactionError):
            self.apply()
        self.assertEqual((self.base / "outside/input").read_bytes(), b"original mapping")
        data.unlink()
        (self.base / "outside").rename(data)
        (data / "input").unlink()
        (data / "input").symlink_to(self.root / "keep")
        with self.assertRaises(tx.TransactionError):
            self.apply()
        self.assertEqual((self.root / "keep").read_bytes(), b"unrelated")
