"""Offline recovery checks. Never modify an installed application or contact Google."""
from pathlib import Path
import importlib.util
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("login_recovery", Path(__file__).with_name("antigravity_login_recovery.py"))
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="antigravity-recovery-test-")
        self.root = Path(self.directory.name)
        self.server = self.root / "language_server.exe"
        self.original = b"MZ-fixture-ineligible-one-ineligible-two-ineligible"
        self.patched = self.original.replace(recovery.OLD, recovery.NEW)
        self.build = {"version": "TEST", "size": len(self.original), "count": 3,
                      "original": recovery.digest(self.original), "patched": recovery.digest(self.patched)}
        self.builds = patch.object(recovery, "BUILDS", [self.build])
        self.builds.start()
        self.server.write_bytes(self.original)
        self.backups = self.root / "backups"

    def tearDown(self):
        self.builds.stop()
        self.directory.cleanup()

    def prepare(self):
        return recovery.prepare(self.server, self.backups)

    def test_inspect_is_read_only_and_prepare_preserves_original(self):
        self.assertEqual(recovery.inspect(self.server)["state"], "original")
        self.assertFalse(self.backups.exists())
        self.assertFalse(self.prepare()["installedFileModified"])
        self.assertEqual(self.server.read_bytes(), self.original)
        _, original, prepared = recovery.paths(self.backups, self.build)
        self.assertEqual(original.read_bytes(), self.original)
        self.assertEqual(prepared.read_bytes(), self.patched)
        self.prepare()
        self.assertEqual(original.read_bytes(), self.original)

    def test_apply_restore_and_noop_keep_exact_bytes(self):
        self.prepare()
        with patch.object(recovery, "ensure_idle"):
            self.assertTrue(recovery.change(self.server, self.backups)["modified"])
            self.assertEqual(self.server.read_bytes(), self.patched)
            self.assertFalse(recovery.change(self.server, self.backups)["modified"])
            self.assertTrue(recovery.change(self.server, self.backups, restore=True)["modified"])
            self.assertEqual(self.server.read_bytes(), self.original)
            self.assertFalse(recovery.change(self.server, self.backups, restore=True)["modified"])

    def test_matching_strings_do_not_authorize_unknown_binary(self):
        unknown = b"unexpected-build-with-ineligible"
        self.server.write_bytes(unknown)
        self.assertEqual(recovery.inspect(self.server)["state"], "unknown")
        for action in [lambda: self.prepare(), lambda: recovery.change(self.server, self.backups),
                       lambda: recovery.change(self.server, self.backups, restore=True)]:
            with self.assertRaises(ValueError):
                action()
        self.assertEqual(self.server.read_bytes(), unknown)

    def test_corrupt_backup_is_not_overwritten_or_applied(self):
        self.prepare()
        _, original, _ = recovery.paths(self.backups, self.build)
        original.write_bytes(b"unrelated-existing-file")
        with self.assertRaises(ValueError):
            self.prepare()
        with self.assertRaises(ValueError):
            recovery.change(self.server, self.backups)
        self.assertEqual(original.read_bytes(), b"unrelated-existing-file")
        self.assertEqual(self.server.read_bytes(), self.original)

    def test_corrupt_prepared_copy_is_rejected(self):
        self.prepare()
        _, _, prepared = recovery.paths(self.backups, self.build)
        prepared.write_bytes(b"not-the-reviewed-patch")
        with self.assertRaises(ValueError):
            recovery.change(self.server, self.backups)
        self.assertEqual(self.server.read_bytes(), self.original)

    def test_running_application_is_not_killed_or_overwritten(self):
        self.prepare()
        with patch.object(recovery, "ensure_idle", side_effect=RuntimeError("application is running")):
            with self.assertRaises(RuntimeError):
                recovery.change(self.server, self.backups)
        self.assertEqual(self.server.read_bytes(), self.original)

    def test_concurrent_update_is_preserved_and_staging_file_is_cleaned(self):
        self.prepare()
        update = b"a-new-official-version-arrived"
        with patch.object(recovery, "ensure_idle", side_effect=lambda p: self.server.write_bytes(update)):
            with self.assertRaises(RuntimeError):
                recovery.change(self.server, self.backups)
        self.assertEqual(self.server.read_bytes(), update)
        self.assertEqual(list(self.root.glob("*.recovery-*.tmp")), [])

    def test_backup_file_cannot_be_selected_as_install_target(self):
        self.prepare()
        _, original, _ = recovery.paths(self.backups, self.build)
        with self.assertRaises(ValueError):
            recovery.prepare(original, self.backups)
        self.assertEqual(original.read_bytes(), self.original)


if __name__ == "__main__":
    unittest.main()
