"""Tests for leftover file scanner and strict safety guards."""

from pathlib import Path
import tempfile
import unittest

from core.cleanup_manager import CleanupManager


class TestCleanupManager(unittest.TestCase):
    def test_rejects_unsafe_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cm = CleanupManager(home_dir=home)

            for unsafe in [
                Path("/"),
                Path("/etc"),
                Path("/usr/local"),
                home,
                home / ".config",
                home / ".cache",
                home / ".local" / "share",
                home / ".config" / ".." / ".ssh",
                Path("/usr/lib/libfoo.so.1"),
            ]:
                ok, _ = cm.is_safe_target(unsafe)
                self.assertFalse(ok, f"Expected {unsafe} to be rejected")

    def test_identifies_and_deletes_confirmed_app_leftovers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / ".config" / "mytestapp"
            cfg.mkdir(parents=True)
            (cfg / "prefs.json").write_text("{}", encoding="utf-8")

            cm = CleanupManager(home_dir=home)
            candidates = cm.scan_leftovers(app_name="MyTestApp", package_name="mytestapp")
            self.assertEqual(len(candidates), 1)
            self.assertEqual(candidates[0].scope, "user")
            self.assertFalse(candidates[0].review_required)

            deleted, failed = cm.delete_confirmed_paths([candidates[0].path])
            self.assertEqual(len(deleted), 1)
            self.assertEqual(len(failed), 0)
            self.assertFalse(cfg.exists())

    def test_delete_blocks_unverified_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cm = CleanupManager(home_dir=home)
            deleted, failed = cm.delete_confirmed_paths([str(home), "/etc"])
            self.assertEqual(deleted, [])
            self.assertEqual(len(failed), 2)
